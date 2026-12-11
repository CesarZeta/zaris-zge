# -*- coding: utf-8 -*-
"""
Smoke in-process — ocupación de la agenda en el tablero de Atención
(planes/superpowers/specs/2026-12-11-ocupacion-agenda-atencion-design.md).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_bi_ocupacion.py

SOLO LOCAL. Lo esperado se calcula por otro camino: recursos con su propia consulta, disponibilidad con
`disponibilidad_efectiva` (no la versión por lotes) día por día, y turnos sumados con SQL propio.
"""
import asyncio
import os
import sys
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta

os.environ.setdefault("ENV_FILE", ".env.local")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")

from app.core.auth import create_access_token  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402
from app.services.agenda import disponibilidad_efectiva  # noqa: E402
from app.utils.fechas import hoy_local  # noqa: E402

URL = "/api/v1/bi/atencion/ocupacion"
MUN = 1
RES: list[bool] = []


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


def _min(t) -> int:
    return t.hour * 60 + t.minute


def _dias(desde: date, hasta: date) -> list[date]:
    return [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)] if desde <= hasta else []


async def esperado(db, dias: list[date], id_tipo_prestacion=None, dias_periodo: list[date] | None = None) -> dict:
    """{id_espacio: (disponible_min, reservado_min)} para esos días, calculado aparte. La ubicación de cada
    recurso se decide con los turnos de TODO el período (`dias_periodo`), no solo con los de estos días."""
    if not dias:
        return {}
    dias_periodo = dias_periodo or dias
    filtro_tp = "AND t.id_tipo_prestacion = :tp" if id_tipo_prestacion else ""
    sql_turnos = turnos = f"""
        SELECT COALESCE(t.id_espacio_ubicacion, tp.id_espacio_ubicacion, t.id_espacio) AS ub,
               CASE WHEN t.id_agente IS NOT NULL THEN 'agente' ELSE 'espacio' END AS tipo,
               COALESCE(t.id_agente, t.id_espacio) AS rec,
               COUNT(*) AS n,
               SUM(EXTRACT(EPOCH FROM (t.hora_fin - t.hora_inicio)) / 60) AS minutos
          FROM turnos t LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
         WHERE t.id_municipio = :m AND t.activo AND t.estado <> 'cancelado'
           AND t.fecha = ANY(:dias) {filtro_tp}
         GROUP BY 1, 2, 3"""
    turnos = [r for r in (await db.execute(text(turnos), {"m": MUN, "dias": dias, "tp": id_tipo_prestacion})).fetchall()
              if r.ub is not None]
    del_periodo = [r for r in (await db.execute(text(sql_turnos), {"m": MUN, "dias": dias_periodo, "tp": id_tipo_prestacion})).fetchall()
                   if r.ub is not None]
    filtro_tp2 = "AND id_tipo_prestacion = :tp" if id_tipo_prestacion else ""
    prest = (await db.execute(text(f"""
        SELECT id_espacio_ubicacion AS ub, tipo_recurso AS tipo, COALESCE(id_agente, id_espacio) AS rec
          FROM tipo_prestacion
         WHERE id_municipio = :m AND activo AND clase = 'atencion' AND id_espacio_ubicacion IS NOT NULL
           {filtro_tp2}"""), {"m": MUN, "tp": id_tipo_prestacion})).fetchall()
    # Ubicación de cada recurso: la de más turnos (empate: menor id); sin turnos, la de su prestación (menor id).
    conteo: dict = defaultdict(lambda: defaultdict(int))
    for r in del_periodo:
        conteo[(r.tipo, r.rec)][r.ub] += r.n
    destino: dict = {}
    for clave, por_ub in conteo.items():
        destino[clave] = sorted(por_ub.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    for r in sorted(prest, key=lambda r: r.ub):
        destino.setdefault((r.tipo, r.rec), r.ub)
    out: dict = defaultdict(lambda: [0, 0])
    for (tipo, rec), ub in destino.items():
        for d in dias:
            for f in await disponibilidad_efectiva(db, tipo, rec, d, id_municipio=MUN):
                out[ub][0] += _min(f["hora_fin"]) - _min(f["hora_inicio"])
    for r in turnos:
        out[r.ub][1] += float(r.minutos or 0)
    return {ub: v for ub, v in out.items() if v[0] or v[1]}


def comparar(nombre: str, medida: dict | None, filas: list, clave: str, exp: dict) -> None:
    tot_d = sum(v[0] for v in exp.values()) / 60
    tot_r = sum(v[1] for v in exp.values()) / 60
    if not exp:
        check(f"{nombre}: sin agenda ni turnos → medida vacía o en cero",
              medida is None or (medida["disponible_h"] == 0 and medida["reservado_h"] == 0), medida)
        return
    check(f"{nombre}: total disponible y reservado", medida is not None
          and abs(medida["disponible_h"] - round(tot_d, 1)) <= 0.1 and abs(medida["reservado_h"] - round(tot_r, 1)) <= 0.1,
          f"{medida} vs disp {tot_d:.1f} res {tot_r:.1f}")
    por = {f["id_espacio"]: f[clave] for f in filas if f.get(clave)}
    malas = []
    for ub, (dm, rm) in exp.items():
        f = por.get(ub)
        if not f or abs(f["disponible_h"] - round(dm / 60, 1)) > 0.1 or abs(f["reservado_h"] - round(rm / 60, 1)) > 0.1:
            malas.append((ub, f, round(dm / 60, 1), round(rm / 60, 1)))
    check(f"{nombre}: cada ubicación cuadra ({len(exp)})", not malas, malas[:3])
    if medida and medida["disponible_h"]:
        check(f"{nombre}: % y libres", medida["pct"] == round(100 * medida["reservado_h"] / medida["disponible_h"], 1)
              and medida["libres_h"] == round(max(0.0, medida["disponible_h"] - medida["reservado_h"]), 1), medida)


async def main() -> int:
    print(f"DB_BARRERA={settings.DB_BARRERA}")
    hoy = hoy_local()
    async with SesionSistema() as db:
        admin = (await db.execute(text(
            "SELECT id_usuario FROM usuarios WHERE id_municipio = :m AND nivel_acceso = 1 AND activo "
            "AND NOT COALESCE(debe_cambiar_password, FALSE) ORDER BY id_usuario LIMIT 1"), {"m": MUN})).scalar()
        tp = (await db.execute(text(
            "SELECT t.id_tipo_prestacion FROM turnos t WHERE t.id_municipio = :m AND t.activo "
            "AND t.fecha >= :d GROUP BY 1 ORDER BY count(*) DESC LIMIT 1"),
            {"m": MUN, "d": hoy - timedelta(days=60)})).scalar()
    h = {"Authorization": "Bearer " + create_access_token({"sub": str(admin), "mun": MUN, "sf": True})}

    mes_pasado = (hoy.replace(day=1) - timedelta(days=1)).replace(day=1)
    fin_pasado = mes_pasado.replace(day=monthrange(mes_pasado.year, mes_pasado.month)[1])
    fin_mes = hoy.replace(day=monthrange(hoy.year, hoy.month)[1])
    prox = fin_mes + timedelta(days=1)
    fin_prox = prox.replace(day=monthrange(prox.year, prox.month)[1])

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://smoke.local") as c:
        r = await c.get(URL)
        check("sin sesión → 401", r.status_code == 401, r.status_code)

        # 1) Mes pasado: solo «ya pasó».
        r = await c.get(URL, headers=h, params={"anio": mes_pasado.year, "meses": str(mes_pasado.month)})
        d = r.json() if r.status_code == 200 else {}
        check("mes pasado: 200", r.status_code == 200, r.text[:200])
        check("mes pasado: sin «desde hoy»", d.get("futuro") is None and all(f.get("futuro") is None for f in d.get("por_ubicacion", [])))
        check("mes pasado: rango del mes", (d.get("pasado") or {}).get("desde") == mes_pasado.isoformat()
              and (d.get("pasado") or {}).get("hasta") == fin_pasado.isoformat(), d.get("pasado"))
        async with SesionSistema() as db:
            exp = await esperado(db, _dias(mes_pasado, fin_pasado))
        comparar("mes pasado", d.get("pasado"), d.get("por_ubicacion", []), "pasado", exp)
        filas = d.get("por_ubicacion", [])
        check("totales = suma de las filas", abs(sum((f["pasado"] or {}).get("disponible_h", 0) for f in filas)
                                                 - (d.get("pasado") or {}).get("disponible_h", 0)) <= 0.1 * max(1, len(filas)))

        # 2) Mes en curso: hoy va a «desde hoy».
        r = await c.get(URL, headers=h, params={"anio": hoy.year, "meses": str(hoy.month)})
        d = r.json() if r.status_code == 200 else {}
        check("mes en curso: hoy en «desde hoy»", (d.get("futuro") or {}).get("desde") == hoy.isoformat()
              and (d.get("futuro") or {}).get("hasta") == fin_mes.isoformat(), d.get("futuro"))
        if hoy.day > 1:
            check("mes en curso: «ya pasó» hasta ayer", (d.get("pasado") or {}).get("hasta") == (hoy - timedelta(days=1)).isoformat(),
                  d.get("pasado"))
        else:
            check("mes en curso el día 1: sin «ya pasó»", d.get("pasado") is None, d.get("pasado"))
        async with SesionSistema() as db:
            todo_mes = _dias(hoy.replace(day=1), fin_mes)
            exp_p = await esperado(db, _dias(hoy.replace(day=1), hoy - timedelta(days=1)), dias_periodo=todo_mes)
            exp_f = await esperado(db, _dias(hoy, fin_mes), dias_periodo=todo_mes)
        if hoy.day > 1:
            comparar("mes en curso, ya pasó", d.get("pasado"), d.get("por_ubicacion", []), "pasado", exp_p)
        comparar("mes en curso, desde hoy", d.get("futuro"), d.get("por_ubicacion", []), "futuro", exp_f)

        # 3) Mes próximo: solo «desde hoy».
        r = await c.get(URL, headers=h, params={"anio": prox.year, "meses": str(prox.month)})
        d = r.json() if r.status_code == 200 else {}
        check("mes próximo: sin «ya pasó»", r.status_code == 200 and d.get("pasado") is None, r.text[:200])
        async with SesionSistema() as db:
            exp = await esperado(db, _dias(prox, fin_prox))
        comparar("mes próximo", d.get("futuro"), d.get("por_ubicacion", []), "futuro", exp)

        # 4) Filtro de prestación.
        if tp:
            r = await c.get(URL, headers=h, params={"anio": mes_pasado.year, "meses": str(mes_pasado.month),
                                                    "id_tipo_prestacion": tp})
            d = r.json() if r.status_code == 200 else {}
            async with SesionSistema() as db:
                exp = await esperado(db, _dias(mes_pasado, fin_pasado), id_tipo_prestacion=tp)
            comparar(f"prestación {tp}", d.get("pasado"), d.get("por_ubicacion", []), "pasado", exp)

        # 5) Sin período: 365 días hasta ayer y 30 desde hoy.
        r = await c.get(URL, headers=h)
        d = r.json() if r.status_code == 200 else {}
        check("sin período: marca y rangos", d.get("sin_periodo") is True
              and (d.get("pasado") or {}).get("desde") == (hoy - timedelta(days=365)).isoformat()
              and (d.get("pasado") or {}).get("hasta") == (hoy - timedelta(days=1)).isoformat()
              and (d.get("futuro") or {}).get("hasta") == (hoy + timedelta(days=29)).isoformat(),
              {k: d.get(k) for k in ("sin_periodo", "pasado", "futuro")} if d else r.text[:200])

        # 6) Rango manual que cruza hoy.
        r = await c.get(URL, headers=h, params={"desde": (hoy - timedelta(days=3)).isoformat(),
                                                "hasta": (hoy + timedelta(days=3)).isoformat()})
        d = r.json() if r.status_code == 200 else {}
        check("rango manual: 3 días antes y 4 desde hoy", (d.get("pasado") or {}).get("desde") == (hoy - timedelta(days=3)).isoformat()
              and (d.get("futuro") or {}).get("hasta") == (hoy + timedelta(days=3)).isoformat(), d)

    print(f"\n== {sum(RES)}/{len(RES)} OK ==")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
