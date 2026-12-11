# -*- coding: utf-8 -*-
"""
Smoke in-process — accesos a historias clínicas vistos por el administrador
(planes/superpowers/specs/2026-12-11-accesos-historia-clinica-design.md).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_accesos_hc.py

SOLO LOCAL. `historia_clinica_acceso` es append-only (no se borra): cada corrida inserta sus filas con un día
propio al azar entre 2000 y 2009 y filtra por ese día, así no se mezcla con corridas anteriores.
"""
import asyncio
import os
import random
import sys
from datetime import date, datetime, timedelta, timezone

os.environ.setdefault("ENV_FILE", ".env.local")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")

from app.core.sistema import SesionSistema  # noqa: E402
from smoke_alta_municipio import _cliente, _municipio_c, _super_headers, _token  # noqa: E402

URL = "/api/v1/auditoria/accesos-historia-clinica"
INEXISTENTE = 2_000_000_000
RES: list[bool] = []


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


async def _uno(db, sql: str, **p):
    return (await db.execute(text(sql), p)).first()


async def main() -> int:
    print(f"DB_BARRERA={settings.DB_BARRERA}")
    dia = date(2000, 1, 1) + timedelta(days=random.randrange(3650))
    # 15 h UTC = 12 h en Argentina: el mismo día en la zona horaria del municipio.
    momento = datetime(dia.year, dia.month, dia.day, 15, 0, tzinfo=timezone.utc)
    C = await _municipio_c()
    async with SesionSistema() as db:
        admin = (await _uno(db, "SELECT id_usuario FROM usuarios WHERE id_municipio = 1 AND nivel_acceso = 1 "
                                "AND activo AND NOT COALESCE(debe_cambiar_password, FALSE) ORDER BY id_usuario LIMIT 1"))[0]
        n2 = (await _uno(db, "SELECT id_usuario FROM usuarios WHERE id_municipio = 1 AND nivel_acceso = 2 "
                             "AND activo AND NOT COALESCE(debe_cambiar_password, FALSE) ORDER BY id_usuario LIMIT 1"))[0]
        superadmin = (await _uno(db, "SELECT id_usuario FROM usuarios WHERE nivel_acceso = 0 AND id_municipio IS NULL "
                                     "AND activo ORDER BY id_usuario LIMIT 1"))[0]
        pac = await _uno(db, "SELECT id_ciudadano, apellido, nombre, doc_nro FROM ciudadanos WHERE id_municipio = 1 "
                             "AND activo AND doc_nro IS NOT NULL ORDER BY id_ciudadano LIMIT 1")
        ajeno = await _uno(db, "SELECT id_ciudadano FROM ciudadanos WHERE id_municipio <> 1 AND NOT EXISTS ("
                               "SELECT 1 FROM ciudadanos c2 WHERE c2.id_ciudadano = ciudadanos.id_ciudadano "
                               "AND c2.id_municipio = 1) ORDER BY id_ciudadano LIMIT 1")
        filas = [
            (1, admin, pac.id_ciudadano, "historia", "consulta", "ok", "admin", 3),
            (1, n2, pac.id_ciudadano, "historia", "turno", "denegado", "fuera_salud", None),
            (1, admin, INEXISTENTE, "historia", "otro", "inexistente", "admin", None),
            (1, superadmin, pac.id_ciudadano, "export", "consulta", "ok", "super_admin", 2),
            (C["id"], C["n1"], pac.id_ciudadano, "historia", "consulta", "ok", "admin", 1),
        ]
        if ajeno:
            filas.append((1, admin, ajeno.id_ciudadano, "historia", "consulta", "ok", "admin", 1))
        for mun, u, ciu, origen, ctx, res, mot, n in filas:
            await db.execute(text("""
                INSERT INTO historia_clinica_acceso (id_usuario, id_ciudadano, fecha_hora, origen, contexto, resultado,
                                                     motivo, n_registros, ip, user_agent, id_municipio)
                VALUES (:u, :c, :f, :o, :ctx, :r, :m, :n, '10.0.0.1', 'smoke-accesos-hc', :mun)"""),
                {"u": u, "c": ciu, "f": momento, "o": origen, "ctx": ctx, "r": res, "m": mot, "n": n, "mun": mun})
        await db.commit()
    propias = len(filas) - 1   # las del municipio 1
    dias = {"desde": dia.isoformat(), "hasta": dia.isoformat()}
    h1 = _token(admin, 1)

    async with _cliente() as c:
        r = await c.get(URL, headers=h1, params=dias)
        datos = r.json() if r.status_code == 200 else []
        check(f"admin: 200 con las {propias} filas del día y X-Total-Count",
              r.status_code == 200 and len(datos) == propias and r.headers.get("x-total-count") == str(propias),
              f"{r.status_code} {len(datos)} {r.headers.get('x-total-count')} {r.text[:200]}")
        check("expone X-Total-Count al navegador",
              "X-Total-Count" in (r.headers.get("access-control-expose-headers") or ""))
        ok = next((d for d in datos if d["resultado"] == "ok" and d["motivo"] == "admin"
                   and d["id_ciudadano"] == pac.id_ciudadano), None)
        check("paciente con apellido, nombre y documento", ok is not None
              and ok["paciente"] == f"{pac.apellido}, {pac.nombre}" and ok["documento"] == pac.doc_nro, ok)
        check("trae usuario, dónde, registros, IP y navegador", ok is not None and ok["usuario"]
              and ok["contexto"] == "consulta" and ok["n_registros"] == 3 and ok["ip"] == "10.0.0.1"
              and ok["user_agent"] == "smoke-accesos-hc", ok)
        check("no trae contenido clínico", all(not ({"intervencion", "recomendaciones"} & set(d)) for d in datos))
        ine = next((d for d in datos if d["id_ciudadano"] == INEXISTENTE), None)
        check("paciente inexistente: sin nombre, con su id", ine is not None and ine["paciente"] is None
              and ine["resultado"] == "inexistente", ine)
        sup = next((d for d in datos if d["motivo"] == "super_admin"), None)
        check("la fila del super administrador viaja con su motivo y el PDF", sup is not None
              and sup["origen"] == "export", sup)
        if ajeno:
            fa = next((d for d in datos if d["id_ciudadano"] == ajeno.id_ciudadano), None)
            check("un ciudadano de otro municipio no aporta su nombre", fa is not None and fa["paciente"] is None, fa)
        check("la más nueva primero por defecto (mismo instante: desempate por id descendente)",
              [d["id_historia_clinica_acceso"] for d in datos]
              == sorted((d["id_historia_clinica_acceso"] for d in datos), reverse=True))

        r = await c.get(URL, headers=h1, params={**dias, "resultado": "denegado"})
        check("filtro por resultado", r.status_code == 200 and [d["motivo"] for d in r.json()] == ["fuera_salud"],
              r.text[:200])
        r = await c.get(URL, headers=h1, params={**dias, "id_usuario": n2})
        check("filtro por usuario", r.status_code == 200 and len(r.json()) == 1 and r.json()[0]["id_usuario"] == n2,
              r.text[:200])
        r = await c.get(URL, headers=h1, params={**dias, "id_ciudadano": INEXISTENTE})
        check("filtro por paciente", r.status_code == 200 and len(r.json()) == 1, r.text[:200])
        r = await c.get(URL, headers=h1, params={"desde": dia.isoformat(), "hasta": (dia - timedelta(days=1)).isoformat()})
        check("desde posterior a hasta: vacío, sin error", r.status_code == 200 and r.json() == [], r.text[:200])
        r = await c.get(URL, headers=h1, params={**dias, "orden": "paciente", "dir": "asc"})
        nombres = [d["paciente"] for d in r.json()] if r.status_code == 200 else []
        con = [n for n in nombres if n]
        check("orden por paciente", r.status_code == 200 and con == sorted(con), nombres)
        r = await c.get(URL, headers=h1, params={**dias, "limit": 2})
        check("limit acota y el total sigue siendo el de todo", r.status_code == 200 and len(r.json()) == 2
              and r.headers.get("x-total-count") == str(propias), f"{r.status_code} {r.headers.get('x-total-count')}")

        for nombre, params in (("resultado fuera de lista", {"resultado": "basura"}),
                               ("orden fuera de lista", {"orden": "basura"}),
                               ("id de paciente fuera de int32", {"id_ciudadano": 3_000_000_000}),
                               ("limit mayor a 200", {"limit": 201})):
            r = await c.get(URL, headers=h1, params=params)
            check(f"{nombre} → 422", r.status_code == 422, f"{r.status_code} {r.text[:150]}")

        r = await c.get(URL, headers=_token(n2, 1), params=dias)
        check("nivel 2 → 403", r.status_code == 403, f"{r.status_code} {r.text[:150]}")
        r = await c.get(URL, params=dias)
        check("sin sesión → 401", r.status_code == 401, r.status_code)
        r = await c.get(URL, headers=_token(C["n1"], C["id"]), params=dias)
        otro = r.json() if r.status_code == 200 else []
        check("el administrador de otro municipio ve solo la suya", r.status_code == 200 and len(otro) == 1
              and otro[0]["id_usuario"] == C["n1"], f"{r.status_code} {len(otro)}")
        r = await c.get(URL, headers={**_token(C["n1"], C["id"]), "X-Municipio": "1"}, params=dias)
        check("con X-Municipio ajeno sigue viendo solo la suya", r.status_code == 200 and len(r.json()) == 1,
              f"{r.status_code} {len(r.json()) if r.status_code == 200 else ''}")
        async with SesionSistema() as db:
            hs = await _super_headers(db)
        r = await c.get(URL, headers={**hs, "X-Municipio": "1"}, params=dias)
        check("el super administrador operando en el municipio ve sus filas", r.status_code == 200
              and len(r.json()) == propias, f"{r.status_code} {r.text[:150]}")

    print(f"\n== {sum(RES)}/{len(RES)} OK ==")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
