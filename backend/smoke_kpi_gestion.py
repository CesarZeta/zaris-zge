# -*- coding: utf-8 -*-
"""
Smoke — KPI de gestión (planes/PLAN_KPI_GESTION_DISENO.md).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_kpi_gestion.py

SOLO LOCAL. Correr con DB_BARRERA=true y con false.
  A. Fórmulas puras (services/kpi_gestion.py), sin base.
"""
import asyncio
import os
import sys

os.environ.setdefault("ENV_FILE", ".env.local")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")

from app.services.kpi_gestion import (  # noqa: E402
    MUESTRA_MINIMA, PESOS_ENTRADAS, PESOS_EVENTUALES, PESOS_TURNOS, combinar, kpi_fuente,
)

RES: list[bool] = []


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)[:500]) if not ok else ''}")


def parte_a() -> None:
    print("A. Fórmulas")
    check("pesos de la spec", PESOS_EVENTUALES == {"satisfaccion": 45, "cierre": 35, "plazo": 20}
          and PESOS_TURNOS == {"satisfaccion": 45, "cumplimiento": 35, "puntualidad": 20}
          and PESOS_ENTRADAS == {"satisfaccion": 45, "cumplimiento": 35} and MUESTRA_MINIMA == 20)

    k = kpi_fuente({"satisfaccion": (70, 100), "cierre": (80, 100), "plazo": (50, 100)}, PESOS_EVENTUALES, 100)
    check("eventuales 70/80/50 → 69.5", k["kpi"] == 69.5, k)
    check("componente con su valor, peso y conteos",
          k["componentes"]["cierre"] == {"valor": 80.0, "peso": 35.0, "num": 80, "den": 100}, k["componentes"])
    check("completo: no parcial ni muestra chica", not k["parcial"] and not k["muestra_chica"], k)

    k = kpi_fuente({"satisfaccion": (8, 10), "cumplimiento": (96, 100)}, PESOS_ENTRADAS, 100)
    check("entradas: pesos 56.25 y 43.75", k["componentes"]["satisfaccion"]["peso"] == 56.25
          and k["componentes"]["cumplimiento"]["peso"] == 43.75, k["componentes"])
    check("entradas 80/96 → 87.0", k["kpi"] == 87.0, k)

    k = kpi_fuente({"satisfaccion": (0, 0), "cierre": (80, 100), "plazo": (50, 100)}, PESOS_EVENTUALES, 100)
    check("sin respuestas: pesos repartidos 63.64 / 36.36", k["componentes"]["cierre"]["peso"] == 63.64
          and k["componentes"]["plazo"]["peso"] == 36.36 and k["componentes"]["satisfaccion"]["peso"] == 0, k["componentes"])
    check("sin respuestas: KPI 69.1 y parcial", k["kpi"] == 69.1 and k["parcial"] is True, k)
    check("sin respuestas: el componente queda sin valor", k["componentes"]["satisfaccion"]["valor"] is None)

    k = kpi_fuente({"satisfaccion": (0, 0), "cierre": (0, 0), "plazo": (0, 0)}, PESOS_EVENTUALES, 0)
    check("sin nada: KPI None, no parcial", k["kpi"] is None and k["parcial"] is False and k["volumen"] == 0, k)

    k = kpi_fuente({"satisfaccion": (1, 2), "cumplimiento": (12, 12), "puntualidad": (5, 10)}, PESOS_TURNOS, 12)
    check("12 casos: muestra chica", k["muestra_chica"] is True, k)

    fr = kpi_fuente({"satisfaccion": (80, 100), "cierre": (80, 100), "plazo": (80, 100)}, PESOS_EVENTUALES, 300)
    ft = kpi_fuente({"satisfaccion": (60, 100), "cierre": (60, 100), "plazo": (60, 100)}, PESOS_EVENTUALES, 100)
    c = combinar({"reclamos": fr, "tramites": ft})
    check("combinar 80 (300) y 60 (100) → 75.0, volumen 400", c["kpi"] == 75.0 and c["volumen"] == 400, c)
    check("combinar conserva las fuentes", c["fuentes"]["reclamos"] is fr)
    vacio = kpi_fuente({"satisfaccion": (0, 0), "cierre": (0, 0), "plazo": (0, 0)}, PESOS_EVENTUALES, 0)
    c = combinar({"reclamos": fr, "tramites": vacio})
    check("fuente con volumen 0 no pesa", c["kpi"] == 80.0 and c["volumen"] == 300 and not c["parcial"], c)
    c = combinar({"reclamos": vacio, "tramites": vacio})
    check("familia vacía: KPI None", c["kpi"] is None and c["volumen"] == 0, c)
    chica = kpi_fuente({"satisfaccion": (1, 1), "cierre": (5, 6), "plazo": (3, 5)}, PESOS_EVENTUALES, 6)
    c = combinar({"reclamos": chica, "tramites": vacio})
    check("familia con 6 casos: muestra chica", c["muestra_chica"] is True, c)
    parcial = kpi_fuente({"satisfaccion": (0, 0), "cierre": (80, 100), "plazo": (50, 100)}, PESOS_EVENTUALES, 100)
    check("familia con una fuente parcial: parcial", combinar({"reclamos": fr, "tramites": parcial})["parcial"] is True)


# ── B. Conteos por fuente: cuadre contra consultas escritas aparte ──────────────────────────────

M = 1
TZ = "America/Argentina/Buenos_Aires"

# Una fila por turno pasado del año, con su gestión (la de la ubicación, como Atención), escrita aparte.
U_TURNOS = f"""
    SELECT COALESCE(ub.id_subarea, tp.id_subarea) AS g, t.estado, t.causa_cancelacion AS causa,
           (SELECT EXTRACT(EPOCH FROM (MIN(l.llamado_en) - ((t.fecha + t.hora_inicio) AT TIME ZONE '{TZ}'))) / 60.0
              FROM turno_llamado l WHERE l.id_turno = t.id_turno AND l.activo IS DISTINCT FROM FALSE
               AND (l.llamado_en AT TIME ZONE '{TZ}')::date = t.fecha) AS espera,
           (SELECT rp.clasificacion_inicial FROM encuesta_envio e
              LEFT JOIN encuesta_respuesta rp ON rp.id_envio = e.id_encuesta_envio
             WHERE e.id_turno = t.id_turno AND e.activo ORDER BY e.id_encuesta_envio DESC LIMIT 1) AS csat
      FROM turnos t
      LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
      LEFT JOIN espacios_agenda ub ON ub.id_espacio = COALESCE(t.id_espacio_ubicacion, tp.id_espacio_ubicacion, t.id_espacio)
     WHERE t.activo AND t.id_municipio = :m AND EXTRACT(YEAR FROM t.fecha) = :anio
       AND t.fecha < (NOW() AT TIME ZONE '{TZ}')::date
"""
U_ENTRADAS = f"""
    SELECT COALESCE(ev.id_subarea, esp.id_subarea) AS g, er.codigo AS est, rv.causa_cancelacion AS causa,
           ee.codigo AS est_evento,
           (SELECT rp.clasificacion_inicial FROM encuesta_envio e
              LEFT JOIN encuesta_respuesta rp ON rp.id_envio = e.id_encuesta_envio
             WHERE e.id_evento_reserva = rv.id_evento_reserva AND e.activo ORDER BY e.id_encuesta_envio DESC LIMIT 1) AS csat
      FROM evento_reservas rv
      JOIN eventos ev ON ev.id_evento = rv.id_evento
      LEFT JOIN espacios_agenda esp ON esp.id_espacio = ev.id_espacio
      LEFT JOIN estado_reserva er ON er.id_estado_reserva = rv.id_estado_reserva
      LEFT JOIN estado_evento ee ON ee.id_estado_evento = ev.id_estado_evento
     WHERE rv.activo AND ev.activo AND ev.id_municipio = :m AND EXTRACT(YEAR FROM ev.fecha) = :anio
       AND ev.fecha < (NOW() AT TIME ZONE '{TZ}')::date
"""
AGG_TURNOS = """
    SELECT g,
           COUNT(*) FILTER (WHERE estado IN ('cumplido','ausente') OR (estado = 'cancelado' AND causa = 'municipio')) AS comp,
           COUNT(*) FILTER (WHERE estado = 'cancelado' AND causa = 'municipio') AS falla,
           COUNT(espera) AS llamados, COUNT(*) FILTER (WHERE espera <= 5) AS a_tiempo,
           COUNT(csat) AS resp, COUNT(*) FILTER (WHERE csat >= 4) AS sat
      FROM ({u}) x GROUP BY g
"""
AGG_ENTRADAS = """
    SELECT g,
           COUNT(*) FILTER (WHERE est IN ('asistio','reservada') OR (est = 'cancelada' AND causa = 'municipio')) AS comp,
           COUNT(*) FILTER (WHERE (est = 'cancelada' AND causa = 'municipio')
                              OR (est IN ('asistio','reservada') AND est_evento = 'cancelado')) AS falla,
           COUNT(csat) AS resp, COUNT(*) FILTER (WHERE csat >= 4) AS sat
      FROM ({u}) x GROUP BY g
"""


def _pct(n, d):
    return round(n / d * 100, 1) if d else None


async def parte_b(c, ha, anio: int) -> None:
    from sqlalchemy import text
    from app.api.routes import bi as bi_mod
    from app.api.routes.bi_kpi import conteos
    from app.core.sistema import SesionSistema

    print("B. Conteos por fuente (año", anio, ")")
    f = {"anio": anio, "meses": None, "desde": None, "hasta": None, "id_area": None, "id_subarea": None}
    bi_mod._ALCANCE_SUBAREA.set(None)
    async with SesionSistema() as db:
        try:
            cn = await conteos(db, f, M, ("gestion",))
            check("cuatro fuentes", set(cn) == {"reclamos", "tramites", "turnos", "entradas"}, list(cn))
            p = {"m": M, "anio": anio}

            esp_t = {r.g: r for r in (await db.execute(text(AGG_TURNOS.format(u=U_TURNOS)), p)).fetchall()}
            got_t = {r["id_gestion"]: r for r in cn["turnos"]}
            check("turnos: mismas gestiones", set(esp_t) == set(got_t), (sorted(esp_t, key=str), sorted(got_t, key=str)))
            malos = [g for g, e in esp_t.items() if g in got_t and (
                got_t[g]["volumen"] != e.comp
                or got_t[g]["partes"]["cumplimiento"] != (e.comp - e.falla, e.comp)
                or got_t[g]["partes"]["puntualidad"] != (e.a_tiempo, e.llamados)
                or got_t[g]["partes"]["satisfaccion"] != (e.sat, e.resp))]
            check("turnos: comprometido, falla, puntualidad y satisfacción cuadran por gestión", not malos,
                  [(g, got_t[g], esp_t[g]) for g in malos[:2]])

            esp_e = {r.g: r for r in (await db.execute(text(AGG_ENTRADAS.format(u=U_ENTRADAS)), p)).fetchall()}
            got_e = {r["id_gestion"]: r for r in cn["entradas"]}
            check("entradas: mismas gestiones", set(esp_e) == set(got_e), (sorted(esp_e, key=str), sorted(got_e, key=str)))
            malos = [g for g, e in esp_e.items() if g in got_e and (
                got_e[g]["volumen"] != e.comp
                or got_e[g]["partes"]["cumplimiento"] != (e.comp - e.falla, e.comp)
                or got_e[g]["partes"]["satisfaccion"] != (e.sat, e.resp))]
            check("entradas: comprometido, falla y satisfacción cuadran por gestión", not malos,
                  [(g, got_e[g], esp_e[g]) for g in malos[:2]])
            check("entradas: sin puntualidad", all("puntualidad" not in r["partes"] for r in cn["entradas"]))

            # Eventuales = Ejecutivos (mismo período).
            for fuente, ruta in (("reclamos", "/api/v1/bi/ejecutivo/matriz"), ("tramites", "/api/v1/bi/tramites/ejecutivo/matriz")):
                r = await c.get(ruta, headers=ha, params={"anio": anio})
                filas = {x["id_subarea"]: x for x in r.json()["filas"]} if r.status_code == 200 else {}
                got = {x["id_gestion"]: x for x in cn[fuente]}
                check(f"{fuente}: mismas gestiones que el Ejecutivo", r.status_code == 200 and set(filas) == set(got),
                      (r.status_code, sorted(filas, key=str), sorted(got, key=str)))
                malos = [g for g, x in filas.items() if g in got and (
                    got[g]["volumen"] != x["total"]
                    or _pct(*got[g]["partes"]["cierre"]) != x["pct_cierre"]
                    or _pct(*got[g]["partes"]["plazo"]) != x["pct_sla"]
                    or (_pct(*got[g]["partes"]["satisfaccion"]) or 0) != (x["pct_sat"] or 0))]
                check(f"{fuente}: volumen, cierre, plazo y satisfacción iguales al Ejecutivo", not malos,
                      [(g, got[g], filas[g]) for g in malos[:2]])

            print("   Casos sembrados (se revierten)")
            ev = (await db.execute(text(f"""
                SELECT ev.id_evento, COALESCE(ev.id_subarea, esp.id_subarea) AS g,
                       COUNT(*) FILTER (WHERE er.codigo IN ('asistio','reservada')) AS n
                  FROM eventos ev JOIN evento_reservas rv ON rv.id_evento = ev.id_evento AND rv.activo
                  LEFT JOIN espacios_agenda esp ON esp.id_espacio = ev.id_espacio
                  LEFT JOIN estado_reserva er ON er.id_estado_reserva = rv.id_estado_reserva
                  JOIN estado_evento ee ON ee.id_estado_evento = ev.id_estado_evento AND ee.codigo <> 'cancelado'
                 WHERE ev.activo AND ev.id_municipio = :m AND EXTRACT(YEAR FROM ev.fecha) = :anio
                   AND ev.fecha < (NOW() AT TIME ZONE '{TZ}')::date
                 GROUP BY 1, 2 HAVING COUNT(*) FILTER (WHERE er.codigo IN ('asistio','reservada')) > 0
                 ORDER BY 1 DESC LIMIT 1"""), p)).fetchone()
            tu = (await db.execute(text(f"""
                SELECT t.id_turno, COALESCE(ub.id_subarea, tp.id_subarea) AS g FROM turnos t
                  LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
                  LEFT JOIN espacios_agenda ub ON ub.id_espacio = COALESCE(t.id_espacio_ubicacion, tp.id_espacio_ubicacion, t.id_espacio)
                 WHERE t.activo AND t.id_municipio = :m AND t.estado = 'cumplido' AND EXTRACT(YEAR FROM t.fecha) = :anio
                   AND t.fecha < (NOW() AT TIME ZONE '{TZ}')::date ORDER BY t.id_turno DESC LIMIT 1"""), p)).fetchone()
            check("hay un evento pasado con reservas y un turno cumplido", ev is not None and tu is not None)

            def fila(cn_, fuente, g):
                return next((x for x in cn_[fuente] if x["id_gestion"] == g), {"volumen": 0, "partes": {"cumplimiento": (0, 0)}})

            antes_e = fila(cn, "entradas", ev.g)
            await db.execute(text("""UPDATE eventos SET id_estado_evento = (SELECT id_estado_evento FROM estado_evento
                                      WHERE codigo = 'cancelado' LIMIT 1) WHERE id_evento = :e"""), {"e": ev.id_evento})
            despues_e = fila(await conteos(db, f, M, ("gestion",)), "entradas", ev.g)
            falla_antes = antes_e["partes"]["cumplimiento"][1] - antes_e["partes"]["cumplimiento"][0]
            falla_desp = despues_e["partes"]["cumplimiento"][1] - despues_e["partes"]["cumplimiento"][0]
            check("evento cancelado: sus reservas vigentes pasan a falla", falla_desp - falla_antes == ev.n
                  and despues_e["volumen"] == antes_e["volumen"], (falla_antes, falla_desp, ev.n))

            base_t = fila(cn, "turnos", tu.g)
            casos = (("estado = 'reservado'", -1, 0, "turno pasado sin desenlace: fuera de lo comprometido"),
                     ("estado = 'cancelado', causa_cancelacion = 'vecino'", -1, 0, "cancelado por el vecino: fuera"),
                     ("estado = 'cancelado', causa_cancelacion = 'sin_confirmar'", -1, 0, "desistido: fuera"),
                     ("estado = 'cancelado', causa_cancelacion = NULL", -1, 0, "cancelado sin causa: fuera"),
                     ("estado = 'ausente'", 0, 0, "ausente: cuenta como cumplido"),
                     ("estado = 'cancelado', causa_cancelacion = 'municipio'", 0, 1, "cancelado por el municipio: falla"))
            for set_sql, d_comp, d_falla, nombre in casos:
                await db.execute(text("SAVEPOINT caso"))
                await db.execute(text(f"UPDATE turnos SET {set_sql} WHERE id_turno = :t"), {"t": tu.id_turno})
                x = fila(await conteos(db, f, M, ("gestion",)), "turnos", tu.g)
                d_c = x["volumen"] - base_t["volumen"]
                d_f = ((x["partes"]["cumplimiento"][1] - x["partes"]["cumplimiento"][0])
                       - (base_t["partes"]["cumplimiento"][1] - base_t["partes"]["cumplimiento"][0]))
                check(nombre, (d_c, d_f) == (d_comp, d_falla), (d_c, d_f))
                await db.execute(text("ROLLBACK TO SAVEPOINT caso"))

            cm = await conteos(db, f, M, ("mes",))
            check("por mes: claves YYYY-MM del año", all(str(x["mes"]).startswith(str(anio)) for k in cm for x in cm[k]))
            tot_g = sum(x["volumen"] for x in cn["turnos"])
            tot_m = sum(x["volumen"] for x in cm["turnos"])
            check("por mes suma lo mismo que por gestión (turnos)", tot_g == tot_m, (tot_g, tot_m))
        finally:
            await db.rollback()


async def main() -> None:
    parte_a()
    import httpx
    from datetime import date
    from sqlalchemy import text
    from app.core.auth import create_access_token
    from app.core.sistema import SesionSistema
    from app.main import app

    async with SesionSistema() as db:
        admin = (await db.execute(text(
            "SELECT id_usuario FROM usuarios WHERE id_municipio = :m AND nivel_acceso = 1 AND activo "
            "AND NOT COALESCE(debe_cambiar_password, FALSE) ORDER BY id_usuario LIMIT 1"), {"m": M})).scalar()
    ha = {"Authorization": "Bearer " + create_access_token({"sub": str(admin), "mun": M, "sf": True})}
    anio = date.today().year
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=180) as c:
        await parte_b(c, ha, anio)
    print(f"\n{sum(RES)}/{len(RES)} OK")
    sys.exit(0 if all(RES) else 1)


if __name__ == "__main__":
    asyncio.run(main())
