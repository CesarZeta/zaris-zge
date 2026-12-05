# -*- coding: utf-8 -*-
"""
Smoke in-process — tablero «Vecino 360» de Datos (spec Vecino 360 §8.2, fase 4b).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_bi_vecino360.py

SOLO LOCAL. Correr con DB_BARRERA=true y con false. Solo lee, salvo la gestión de un supervisor
de prueba, que cambia y repone.

Cuadre: cada número del tablero contra una consulta escrita aparte (no la del endpoint), por tipo.
Además: alcance por gestión, filtros, paginado sin repetidos ni faltantes, orden inválido, permisos.
"""
import asyncio
import os
import sys

import httpx

os.environ.setdefault("ENV_FILE", ".env.local")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")

from app.core.auth import create_access_token  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402
from app.utils.fechas import hoy_local  # noqa: E402

M = 1
B = "/api/v1/bi/vecino360"
ANIO = hoy_local().year
RES: list[bool] = []


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)[:500]) if not ok else ''}")


async def sql(q: str, **p):
    async with SesionSistema() as db:
        r = await db.execute(text(q), p)
        filas = r.mappings().all() if r.returns_rows else []
        await db.commit()
        return [dict(f) for f in filas]


def h(uid: int) -> dict:
    return {"Authorization": "Bearer " + create_access_token({"sub": str(uid), "mun": M, "sf": True})}


# Interacciones de personas, escritas aparte (spec §4): (tipo, id, persona, día local, abierto, gestión).
UNIVERSO = """
    SELECT 'reclamo' AS tipo, r.id_reclamo AS id, r.id_ciudadano AS suj,
           (r.fecha_alta AT TIME ZONE 'America/Argentina/Buenos_Aires')::date AS dia,
           r.estado IN ('Sin asignar','En gestión','En espera') AS abierto, tr.id_subarea AS gestion
      FROM reclamos r JOIN tipo_reclamo tr USING (id_tipo_reclamo)
      JOIN ciudadanos c ON c.id_ciudadano = r.id_ciudadano AND c.activo
     WHERE r.activo AND r.id_municipio = :m AND NOT r.es_relevamiento
    UNION ALL
    SELECT 'turno', t.id_turno, t.id_ciudadano, t.fecha,
           t.estado IN ('reservado','llamado') AND t.fecha >= :hoy,
           COALESCE((SELECT e.id_subarea FROM espacios_agenda e
                      WHERE e.id_espacio = COALESCE(t.id_espacio_ubicacion, tp.id_espacio_ubicacion, t.id_espacio)),
                    tp.id_subarea)
      FROM turnos t LEFT JOIN tipo_prestacion tp USING (id_tipo_prestacion)
      JOIN ciudadanos c ON c.id_ciudadano = t.id_ciudadano AND c.activo
     WHERE t.activo AND t.id_municipio = :m
    UNION ALL
    SELECT 'entrada', er.id_evento_reserva, er.id_ciudadano, ev.fecha,
           es.codigo = 'reservada' AND ev.fecha >= :hoy,
           COALESCE(ev.id_subarea, (SELECT e.id_subarea FROM espacios_agenda e WHERE e.id_espacio = ev.id_espacio))
      FROM evento_reservas er JOIN eventos ev ON ev.id_evento = er.id_evento AND ev.activo
      JOIN estado_reserva es ON es.id_estado_reserva = er.id_estado_reserva
      JOIN ciudadanos c ON c.id_ciudadano = er.id_ciudadano AND c.activo
     WHERE er.activo AND er.id_municipio = :m
    UNION ALL
    SELECT 'tramite', tr.id_tramite, c.id_ciudadano,
           (tr.fecha_alta AT TIME ZONE 'America/Argentina/Buenos_Aires')::date,
           tr.fecha_archivado IS NULL AND NOT COALESCE(est.es_final, FALSE),
           COALESCE(tt.id_subarea, tr.id_subarea_actual)
      FROM tramite tr
      JOIN tipo_tramite_version v ON v.id_tipo_tramite_version = tr.id_tipo_tramite_version
      JOIN tipo_tramite tt ON tt.id_tipo_tramite = v.id_tipo_tramite
      LEFT JOIN tipo_tramite_estado est ON est.id_tipo_tramite_estado = tr.id_tipo_tramite_estado_actual
      JOIN ciudadanos c ON c.activo AND c.id_ciudadano IN (tr.id_ciudadano_iniciador, tr.id_ciudadano_representante)
     WHERE tr.activo AND tr.id_municipio = :m
"""


async def main() -> None:
    hoy = hoy_local()
    admin = (await sql("SELECT id_usuario FROM usuarios WHERE id_municipio = :m AND nivel_acceso = 1 AND activo "
                       "AND NOT COALESCE(debe_cambiar_password, FALSE) ORDER BY id_usuario LIMIT 1", m=M))[0]["id_usuario"]
    n3 = (await sql("SELECT id_usuario FROM usuarios WHERE id_municipio = :m AND nivel_acceso = 3 AND activo "
                    "AND NOT COALESCE(debe_cambiar_password, FALSE) ORDER BY id_usuario LIMIT 1", m=M))[0]["id_usuario"]
    sup = (await sql("""
        SELECT u.id_usuario, ag.id_agente, ag.id_subarea FROM usuarios u
          JOIN agentes ag ON ag.id_usuario = u.id_usuario AND ag.activo AND ag.id_subarea IS NOT NULL
         WHERE u.id_municipio = :m AND u.activo AND u.nivel_acceso = 2 AND NOT u.es_jerarquico
           AND NOT COALESCE(u.debe_cambiar_password, FALSE)
           AND NOT EXISTS (SELECT 1 FROM usuario_modulos x WHERE x.id_usuario = u.id_usuario AND x.activo)
         ORDER BY u.id_usuario LIMIT 1""", m=M))[0]
    # Gestión con turnos (la de más turnos de vecinos): el supervisor la toma un rato.
    gestion_turnos = (await sql(f"SELECT gestion FROM ({UNIVERSO}) u WHERE tipo = 'turno' AND gestion IS NOT NULL "
                                "GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1", m=M, hoy=hoy))[0]["gestion"]
    ha = h(admin)
    p = {"anio": ANIO}

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=180) as c:
        print("1. Cuadre por tipo (administrador, año en curso)")
        esperado = {f["tipo"]: f for f in await sql(f"""
            SELECT tipo, COUNT(*) AS interacciones, COUNT(DISTINCT suj) AS sujetos FROM ({UNIVERSO}) u
             WHERE EXTRACT(YEAR FROM dia) = :a GROUP BY 1""", m=M, hoy=hoy, a=ANIO)}
        r = await c.get(f"{B}/por-tipo", headers=ha, params=p)
        got = {f["tipo"]: f for f in r.json()} if r.status_code == 200 else {}
        for tipo in ("reclamo", "turno", "entrada", "tramite"):
            e, g = esperado.get(tipo, {}), got.get(tipo, {})
            check(f"{tipo}: interacciones y personas", (e.get("interacciones"), e.get("sujetos"))
                  == (g.get("interacciones"), g.get("sujetos")), (e, g))

        print("2. Tarjetas")
        res = (await c.get(f"{B}/resumen", headers=ha, params=p)).json()
        tot = (await sql(f"""SELECT COUNT(DISTINCT suj) AS activos, COUNT(*) AS n FROM ({UNIVERSO}) u
                              WHERE EXTRACT(YEAR FROM dia) = :a""", m=M, hoy=hoy, a=ANIO))[0]
        check("vecinos con actividad", res["activos"] == tot["activos"], (res["activos"], tot))
        check("interacciones", res["interacciones"] == tot["n"], (res["interacciones"], tot))
        ab = (await sql(f"SELECT COUNT(DISTINCT suj) AS n FROM ({UNIVERSO}) u WHERE abierto", m=M, hoy=hoy))[0]["n"]
        check("con algo abierto hoy", res["con_abiertos"] == ab, (res["con_abiertos"], ab))
        rec = (await sql(f"""SELECT COUNT(*) AS n FROM (SELECT suj FROM ({UNIVERSO}) u
                               WHERE tipo = 'reclamo' AND dia >= CAST(:d AS date) GROUP BY suj HAVING COUNT(*) >= :n) x""",
                         m=M, hoy=hoy, d=hoy.replace(year=hoy.year - 1) if not (hoy.month == 2 and hoy.day == 29)
                         else hoy.replace(year=hoy.year - 1, day=28), n=res["umbral_recurrencia"]))[0]["n"]
        check(f"recurrentes (≥ {res['umbral_recurrencia']} reclamos en 12 meses)", abs(res["recurrentes"] - rec) <= 0
              or res["recurrentes"] == rec, (res["recurrentes"], rec))
        sat = (await sql(f"""
            SELECT COUNT(*) AS resp, COUNT(*) FILTER (WHERE resp.clasificacion_inicial >= 4) AS sat
              FROM ({UNIVERSO}) u
              JOIN encuesta_envio env ON env.activo AND env.id_municipio = :m AND (
                   (u.tipo = 'reclamo' AND env.id_reclamo = u.id) OR (u.tipo = 'turno' AND env.id_turno = u.id)
                OR (u.tipo = 'entrada' AND env.id_evento_reserva = u.id) OR (u.tipo = 'tramite' AND env.id_tramite = u.id))
              JOIN encuesta_respuesta resp ON resp.id_envio = env.id_encuesta_envio AND resp.activo
             WHERE EXTRACT(YEAR FROM u.dia) = :a""", m=M, hoy=hoy, a=ANIO))[0]
        check("satisfacción (respuestas y de 4 o 5)", (res["respuestas"], res["satisfechos"]) == (sat["resp"], sat["sat"]),
              (res["respuestas"], res["satisfechos"], sat))

        print("3. Lista «Con más interacciones»: paginado sin repetidos ni faltantes")
        vistos: list[int] = []
        offset, total = 0, None
        while True:
            r = await c.get(f"{B}/lista", headers=ha, params={**p, "limit": 100, "offset": offset})
            total = int(r.headers.get("X-Total-Count", -1))
            filas = r.json()
            vistos += [f["id"] for f in filas]
            if len(filas) < 100:
                break
            offset += 100
        check("total = vecinos con actividad", total == res["activos"], (total, res["activos"]))
        check("sin repetidos ni faltantes", len(vistos) == len(set(vistos)) == total, (len(vistos), len(set(vistos)), total))
        primeras = (await c.get(f"{B}/lista", headers=ha, params={**p, "limit": 5})).json()
        check("ordenada por total", [f["total"] for f in primeras] == sorted([f["total"] for f in primeras], reverse=True),
              [f["total"] for f in primeras])
        r = await c.get(f"{B}/lista", headers=ha, params={**p, "orden": "nombre", "dir": "asc", "limit": 5})
        nombres = [f["nombre"] for f in r.json()]
        check("orden por nombre", r.status_code == 200 and nombres == sorted(nombres, key=lambda x: x or ""), nombres)
        r = await c.get(f"{B}/lista", headers=ha, params={"orden": "id_ciudadano"})
        check("orden fuera de la lista: 422", r.status_code == 422, r.status_code)

        print("4. Lista «Con asuntos abiertos más antiguos»")
        r = await c.get(f"{B}/lista", headers=ha, params={"vista": "abiertos_antiguos", "limit": 10})
        filas = r.json()
        check("total = con algo abierto hoy", int(r.headers.get("X-Total-Count", -1)) == res["con_abiertos"],
              (r.headers.get("X-Total-Count"), res["con_abiertos"]))
        check("todos tienen abiertos y vienen del más antiguo", all(f["abiertos"] > 0 for f in filas)
              and [f["dias"] for f in filas] == sorted([f["dias"] for f in filas], reverse=True), [f["dias"] for f in filas])

        print("5. Filtros")
        r = await c.get(f"{B}/por-tipo", headers=ha, params={**p, "tipo": "turno"})
        check("tipo = turno: solo turnos", r.status_code == 200 and {f["tipo"] for f in r.json()} <= {"turno"}, r.text[:200])
        cat = (await c.get(f"{B}/catalogo/localidades", headers=ha)).json()
        loc = cat[0]
        r = (await c.get(f"{B}/resumen", headers=ha, params={**p, "localidad": loc["clave"]})).json()
        por_loc = {x["clave"]: x for x in (await c.get(f"{B}/por-localidad", headers=ha, params=p)).json()}
        check(f"localidad «{loc['localidad']}»: las personas cuadran con el gráfico",
              r["activos"] == por_loc.get(loc["clave"], {}).get("sujetos"), (r["activos"], por_loc.get(loc["clave"])))
        check("sin variantes repetidas en el catálogo", len({x["clave"] for x in cat}) == len(cat), len(cat))
        r = await c.get(f"{B}/resumen", headers=ha, params={"sujeto": "empresa", **p})
        emp = (await sql("""
            SELECT COUNT(DISTINCT s) AS n FROM (
              SELECT r.id_empresa AS s FROM reclamos r JOIN empresas e ON e.id_empresa = r.id_empresa AND e.activo
               WHERE r.activo AND r.id_municipio = :m AND NOT r.es_relevamiento
                 AND EXTRACT(YEAR FROM (r.fecha_alta AT TIME ZONE 'America/Argentina/Buenos_Aires')) = :a
              UNION
              SELECT tr.id_empresa_iniciadora FROM tramite tr JOIN empresas e ON e.id_empresa = tr.id_empresa_iniciadora AND e.activo
               WHERE tr.activo AND tr.id_municipio = :m
                 AND EXTRACT(YEAR FROM (tr.fecha_alta AT TIME ZONE 'America/Argentina/Buenos_Aires')) = :a) x""",
                         m=M, a=ANIO))[0]["n"]
        check("empresas con actividad", r.status_code == 200 and r.json()["activos"] == emp, (r.text[:200], emp))
        evo = (await c.get(f"{B}/evolucion", headers=ha)).json()
        check("evolución: a lo sumo 12 meses, el último es el actual",
              0 < len(evo) <= 12 and evo[-1]["mes"] <= hoy.strftime("%Y-%m"), [e["mes"] for e in evo])

        print("6. Alcance: supervisor recortado a una gestión con turnos")
        await sql("UPDATE agentes SET id_subarea = :s WHERE id_agente = :a", s=gestion_turnos, a=sup["id_agente"])
        try:
            esperado = {f["tipo"]: f["n"] for f in await sql(f"""
                SELECT tipo, COUNT(*) AS n FROM ({UNIVERSO}) u
                 WHERE EXTRACT(YEAR FROM dia) = :a AND gestion = :g GROUP BY 1""", m=M, hoy=hoy, a=ANIO, g=gestion_turnos)}
            r = await c.get(f"{B}/por-tipo", headers=h(sup["id_usuario"]), params=p)
            got = {f["tipo"]: f["interacciones"] for f in r.json()} if r.status_code == 200 else None
            check("solo las interacciones de su gestión", got == esperado, (got, esperado))
            r = await c.get(f"{B}/lista", headers=h(sup["id_usuario"]), params={**p, "limit": 100})
            check("la lista también", r.status_code == 200 and sum(f["total"] for f in r.json()) <= sum(esperado.values()),
                  r.status_code)
        finally:
            await sql("UPDATE agentes SET id_subarea = :s WHERE id_agente = :a", s=sup["id_subarea"], a=sup["id_agente"])

        print("7. Permisos")
        for ruta in ("/resumen", "/lista", "/catalogo/localidades"):
            r = await c.get(B + ruta, headers=h(n3))
            check(f"nivel 3 {ruta}: 403", r.status_code == 403, r.status_code)
            r = await c.get(B + ruta)
            check(f"sin sesión {ruta}: 401", r.status_code == 401, r.status_code)


asyncio.run(main())
print(f"\n{sum(RES)}/{len(RES)} OK (barrera={settings.DB_BARRERA})")
sys.exit(0 if RES and all(RES) else 1)
