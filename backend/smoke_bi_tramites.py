# -*- coding: utf-8 -*-
"""
Smoke in-process — tableros de Trámites en Datos (spec 2026-12-06-tablero-tramites).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_bi_tramites.py

SOLO LOCAL. Correr con DB_BARRERA=true y con false. Solo lee, salvo la gestión de un supervisor
de prueba, que cambia y repone.

Cuadre: cada número contra una consulta escrita aparte (UNIVERSO, no la del endpoint).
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

M = 1
B = "/api/v1/bi/tramites"
RES: list[bool] = []
PERSONALES = {"nombre", "apellido", "dni", "doc_nro", "cuil", "cuit", "email", "telefono", "datos_jsonb",
              "id_ciudadano_iniciador", "id_empresa_iniciadora", "razon_social", "direccion"}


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


# Una fila por expediente, escrita aparte de la del router (spec §4).
UNIVERSO = """
    SELECT tr.id_tramite AS id, tt.id_tipo_tramite AS id_tipo, tt.nombre AS tipo,
           COALESCE(tt.id_subarea, tr.id_subarea_actual) AS gestion, tr.iniciador_tipo AS iniciador,
           (tr.fecha_alta AT TIME ZONE 'America/Argentina/Buenos_Aires')::date AS dia_alta, tr.fecha_alta AS alta,
           (COALESCE(est.es_final, FALSE) OR tr.fecha_archivado IS NOT NULL) AS terminado,
           CASE WHEN est.es_final THEN COALESCE(
                    (SELECT MIN(m.fecha_alta) FROM tramite_movimiento m
                       JOIN tipo_tramite_estado e2 ON e2.id_tipo_tramite_estado = m.id_estado_destino
                      WHERE m.id_tramite = tr.id_tramite AND e2.es_final), tr.fecha_entrada_estado_actual)
                WHEN tr.fecha_archivado IS NOT NULL THEN tr.fecha_archivado END AS cierre,
           COALESCE(NULLIF(tt.sla_dias, 0), :sla) AS sla,
           tt.sla_dias IS NULL OR tt.sla_dias = 0 AS sla_por_defecto,
           tr.resultado, tr.archivado_motivo,
           (COALESCE(est.espera_iniciador, FALSE) OR EXISTS (
                SELECT 1 FROM tramite_pedido_iniciador p WHERE p.id_tramite = tr.id_tramite AND p.estado = 'abierto'
           )) AS espera
      FROM tramite tr
      JOIN tipo_tramite_version v ON v.id_tipo_tramite_version = tr.id_tipo_tramite_version
      JOIN tipo_tramite tt ON tt.id_tipo_tramite = v.id_tipo_tramite
      LEFT JOIN tipo_tramite_estado est ON est.id_tipo_tramite_estado = tr.id_tipo_tramite_estado_actual
     WHERE tr.activo AND tr.id_municipio = :m
"""


async def main() -> None:
    sla_def = int((await sql("SELECT valor FROM configuracion_general WHERE clave = 'tramite_sla_dias_default' "
                             "AND activo AND (id_municipio = :m OR id_municipio IS NULL) "
                             "ORDER BY id_municipio NULLS LAST LIMIT 1", m=M) or [{"valor": "30"}])[0]["valor"])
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
    U = f"({UNIVERSO})"
    gestion_tr = (await sql(f"SELECT gestion FROM {U} u WHERE gestion IS NOT NULL GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1",
                            m=M, sla=sla_def))[0]["gestion"]
    ha = h(admin)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=180) as c:
        print("1. Catálogos y permisos")
        r = await c.get(f"{B}/catalogo/gestiones", headers=ha)
        gest = r.json() if r.status_code == 200 else []
        check("admin /catalogo/gestiones: 200 y no vacío", r.status_code == 200 and len(gest) > 0, r.text[:200])
        check("la gestión con más trámites está en el catálogo", any(g["id_subarea"] == gestion_tr for g in gest), gest)
        r = await c.get(f"{B}/catalogo/tipos", headers=ha, params={"id_subarea": gestion_tr})
        tipos = r.json() if r.status_code == 200 else []
        check("/catalogo/tipos de la gestión: 200 y todos de esa gestión",
              r.status_code == 200 and tipos and all(t["id_subarea"] == gestion_tr for t in tipos), r.text[:200])
        check("sin sesión /catalogo/gestiones: 401", (await c.get(f"{B}/catalogo/gestiones")).status_code == 401)
        check("nivel 3 /catalogo/gestiones: 403", (await c.get(f"{B}/catalogo/gestiones", headers=h(n3))).status_code == 403)

        print("2. Operativo: cuadre contra el universo escrito aparte (año en curso)")
        anio = (await sql(f"SELECT MAX(EXTRACT(YEAR FROM dia_alta))::int AS a FROM {U} u", m=M, sla=sla_def))[0]["a"]
        p = {"anio": anio}
        esp = (await sql(f"""
            SELECT COUNT(*) AS iniciados, COUNT(*) FILTER (WHERE terminado) AS terminados,
                   COUNT(*) FILTER (WHERE NOT terminado) AS en_curso
              FROM {U} u WHERE EXTRACT(YEAR FROM dia_alta) = :a""", m=M, sla=sla_def, a=anio))[0]
        r = await c.get(f"{B}/resumen", headers=ha, params=p)
        res = r.json() if r.status_code == 200 else {}
        check("/resumen 200", r.status_code == 200, r.text[:300])
        for k in ("iniciados", "terminados", "en_curso"):
            check(f"resumen.{k} = {esp[k]}", res.get(k) == esp[k], res.get(k))
        check("resumen.por_situacion suma iniciados", sum(x["total"] for x in res.get("por_situacion", [])) == esp["iniciados"])
        r = await c.get(f"{B}/mensual", headers=ha, params=p)
        check("/mensual suma iniciados", r.status_code == 200 and sum(x["total"] for x in r.json()) == esp["iniciados"], r.text[:200])
        r = await c.get(f"{B}/mensual-por-tipo", headers=ha, params=p)
        check("/mensual-por-tipo suma iniciados",
              r.status_code == 200 and sum(x["total"] for x in r.json()["items"]) == esp["iniciados"], r.text[:200])

        cierre = """(CASE WHEN cierre IS NOT NULL THEN (cierre AT TIME ZONE 'America/Argentina/Buenos_Aires')::date END)"""
        esp_r = (await sql(f"""
            SELECT COUNT(*) AS terminados,
                   COUNT(*) FILTER (WHERE FLOOR(EXTRACT(EPOCH FROM (cierre - alta)) / 86400) <= sla) AS dentro,
                   COUNT(*) FILTER (WHERE sla_por_defecto) AS con_default
              FROM {U} u WHERE terminado AND EXTRACT(YEAR FROM {cierre}) = :a""", m=M, sla=sla_def, a=anio))[0]
        r = await c.get(f"{B}/respuesta", headers=ha, params=p)
        rp = r.json() if r.status_code == 200 else {}
        check("/respuesta 200", r.status_code == 200, r.text[:300])
        check(f"respuesta.terminados = {esp_r['terminados']}", rp.get("terminados") == esp_r["terminados"], rp.get("terminados"))
        pct = round(esp_r["dentro"] * 100 / esp_r["terminados"], 1) if esp_r["terminados"] else None
        check(f"respuesta.pct_sla = {pct}", rp.get("pct_sla") == pct, rp.get("pct_sla"))
        check("tipos sin SLA cuentan con el plazo por defecto (con_sla = terminados)",
              rp.get("con_sla") == esp_r["terminados"], f"{rp.get('con_sla')} / con default: {esp_r['con_default']}")
        check("respuesta.tramos suman terminados", sum((rp.get("tramos") or {}).values()) == esp_r["terminados"], rp.get("tramos"))

        # Un tipo sin plazo propio entra con el del municipio: se le saca el plazo un rato y se repone.
        tipo_sla = (await sql(f"""
            SELECT u.id_tipo, tt.sla_dias FROM {U} u JOIN tipo_tramite tt ON tt.id_tipo_tramite = u.id_tipo
             WHERE terminado AND EXTRACT(YEAR FROM {cierre}) = :a AND tt.sla_dias > 0
             GROUP BY 1, 2 ORDER BY COUNT(*) DESC LIMIT 1""", m=M, sla=sla_def, a=anio))[0]
        try:
            await sql("UPDATE tipo_tramite SET sla_dias = NULL WHERE id_tipo_tramite = :t", t=tipo_sla["id_tipo"])
            e2 = (await sql(f"""
                SELECT COUNT(*) AS n, COUNT(*) FILTER (WHERE FLOOR(EXTRACT(EPOCH FROM (cierre - alta)) / 86400) <= sla) AS d,
                       COUNT(*) FILTER (WHERE sla_por_defecto) AS con_default
                  FROM {U} u WHERE terminado AND EXTRACT(YEAR FROM {cierre}) = :a""", m=M, sla=sla_def, a=anio))[0]
            r = await c.get(f"{B}/respuesta", headers=ha, params=p)
            pct2 = round(e2["d"] * 100 / e2["n"], 1)
            check(f"tipo sin plazo: entra con el del municipio ({sla_def} d) — pct_sla {pct2}, con_sla {e2['n']}",
                  e2["con_default"] > 0 and r.json().get("pct_sla") == pct2 and r.json().get("con_sla") == e2["n"],
                  f"{r.json().get('pct_sla')} / {r.json().get('con_sla')}")
        finally:
            await sql("UPDATE tipo_tramite SET sla_dias = :s WHERE id_tipo_tramite = :t",
                      s=tipo_sla["sla_dias"], t=tipo_sla["id_tipo"])

        esp_p = (await sql(f"""
            SELECT COUNT(*) AS abiertos,
                   COUNT(*) FILTER (WHERE FLOOR(EXTRACT(EPOCH FROM (NOW() - alta)) / 86400) > sla) AS vencidos,
                   COUNT(*) FILTER (WHERE espera) AS espera
              FROM {U} u WHERE NOT terminado AND EXTRACT(YEAR FROM dia_alta) = :a""", m=M, sla=sla_def, a=anio))[0]
        r = await c.get(f"{B}/pendientes", headers=ha, params=p)
        pe = r.json() if r.status_code == 200 else {}
        check("/pendientes 200", r.status_code == 200, r.text[:300])
        check(f"pendientes.abiertos = {esp_p['abiertos']} (ingresados en el período, abiertos hoy)", pe.get("abiertos") == esp_p["abiertos"], pe.get("abiertos"))
        check(f"pendientes.vencidos = {esp_p['vencidos']}", pe.get("vencidos") == esp_p["vencidos"], pe.get("vencidos"))
        check(f"pendientes.espera_vecino = {esp_p['espera']}", pe.get("espera_vecino") == esp_p["espera"], pe.get("espera_vecino"))
        r = await c.get(f"{B}/pendientes", headers=ha, params={**p, "situacion": "aprobado"})
        check("situacion=aprobado deja Pendientes en 0, sin error",
              r.status_code == 200 and r.json().get("abiertos") == 0, r.text[:200])

        esp_c = (await sql(f"""
            SELECT COUNT(*) AS pases FROM tramite_movimiento m
             WHERE m.tipo = 'pase' AND m.id_tramite IN (SELECT id FROM {U} u WHERE EXTRACT(YEAR FROM dia_alta) = :a)""",
                           m=M, sla=sla_def, a=anio))[0]
        r = await c.get(f"{B}/circuito", headers=ha, params=p)
        check("/circuito 200", r.status_code == 200, r.text[:300])
        check(f"circuito.pases = {esp_c['pases']}", r.status_code == 200 and r.json().get("pases") == esp_c["pases"], r.text[:200])

        for sec in ("resumen", "respuesta", "pendientes", "circuito"):
            r = await c.get(f"{B}/comparativo", headers=ha, params={**p, "seccion": sec})
            check(f"/comparativo {sec} 200", r.status_code == 200 and "periodo_anterior" in r.json(), r.text[:200])
        r = await c.get(f"{B}/comparativo", headers=ha, params={"seccion": "resumen"})
        check("/comparativo sin período: 200", r.status_code == 200, r.text[:200])
        r = await c.get(f"{B}/comparativo", headers=ha, params={**p, "seccion": "resumen"})
        check("comparativo.total = iniciados", r.status_code == 200 and r.json()["total"] == esp["iniciados"], r.text[:200])

        r = await c.get(f"{B}/detalle", headers=ha, params={**p, "universo": "todos", "limit": 10000})
        det = r.json() if r.status_code == 200 else []
        check("/detalle trae todos los iniciados", r.status_code == 200 and len(det) == esp["iniciados"], r.text[:200])
        check("/detalle sin datos de la persona", det and not (set(det[0]) & PERSONALES), det[:1])

        print("3. Ejecutivo: mismos números que el Operativo y cuadre propio")
        E = f"{B}/ejecutivo"
        r = await c.get(f"{E}/score", headers=ha, params=p)
        sc = r.json() if r.status_code == 200 else {}
        check("/ejecutivo/score 200", r.status_code == 200, r.text[:300])
        check("score.total = resumen.iniciados (mismos filtros)", sc.get("total") == res.get("iniciados"), sc.get("total"))
        check("score.pct_sla = resumen.pct_sla", sc.get("pct_sla") == res.get("pct_sla"), f"{sc.get('pct_sla')} vs {res.get('pct_sla')}")
        enc = (await sql(f"""
            SELECT COUNT(*) AS enviadas, COUNT(rp.id_encuesta_respuesta) AS respuestas,
                   COUNT(rp.id_encuesta_respuesta) FILTER (WHERE rp.clasificacion_inicial >= 4) AS satisfechos
              FROM encuesta_envio ev LEFT JOIN encuesta_respuesta rp ON rp.id_envio = ev.id_encuesta_envio
             WHERE ev.activo AND ev.id_tramite IN (SELECT id FROM {U} u WHERE EXTRACT(YEAR FROM dia_alta) = :a)""",
                         m=M, sla=sla_def, a=anio))[0]
        check(f"score encuestas = {enc['enviadas']}/{enc['respuestas']}",
              (sc.get("encuestas_enviadas"), sc.get("encuestas_respondidas")) == (enc["enviadas"], enc["respuestas"]),
              (sc.get("encuestas_enviadas"), sc.get("encuestas_respondidas")))
        pct_sat = round(enc["satisfechos"] * 100 / enc["respuestas"], 1) if enc["respuestas"] else None
        check(f"score.pct_sat = {pct_sat}", sc.get("pct_sat") == pct_sat, sc.get("pct_sat"))
        r = await c.get(f"{E}/matriz", headers=ha, params=p)
        mz = r.json() if r.status_code == 200 else {"filas": [], "total": {}}
        check("/ejecutivo/matriz: filas suman el total",
              r.status_code == 200 and sum(x["total"] for x in mz["filas"]) == mz["total"].get("total") == res.get("iniciados"),
              r.text[:200])
        check("matriz: los tipos de cada gestión suman la gestión",
              all(sum(t["total"] for t in x["tipos"]) == x["total"] for x in mz["filas"]))
        mes_ult = (await sql(f"SELECT MAX(EXTRACT(MONTH FROM dia_alta))::int AS m FROM {U} u WHERE EXTRACT(YEAR FROM dia_alta) = :a",
                             m=M, sla=sla_def, a=anio))[0]["m"]
        a2, m2 = (anio, mes_ult - 1) if mes_ult > 1 else (anio - 1, 12)
        n_ant = (await sql(f"SELECT COUNT(*) AS n FROM {U} u WHERE EXTRACT(YEAR FROM dia_alta) = :a AND EXTRACT(MONTH FROM dia_alta) = :mm",
                           m=M, sla=sla_def, a=a2, mm=m2))[0]["n"]
        r = await c.get(f"{E}/matriz", headers=ha, params={"anio": anio, "meses": str(mes_ult)})
        ant = (r.json().get("total") or {}).get("ant") if r.status_code == 200 else None
        check(f"matriz con un mes compara con el mes anterior ({m2}/{a2}: {n_ant})",
              (ant or {}).get("total", 0 if n_ant == 0 else None) == n_ant, ant)
        r = await c.get(f"{E}/top-tipos", headers=ha, params={**p, "orden": "cantidad"})
        check("/ejecutivo/top-tipos ≤ 10 y ordenado", r.status_code == 200 and len(r.json()) <= 10
              and [x["total"] for x in r.json()] == sorted((x["total"] for x in r.json()), reverse=True), r.text[:200])
        r = await c.get(f"{E}/top-tipos", headers=ha, params={**p, "orden": "demora"})
        check("/ejecutivo/top-tipos por demora 200", r.status_code == 200, r.text[:200])
        r = await c.get(f"{E}/altas-cierres", headers=ha, params=p)
        check("altas-cierres: altas suman iniciados y cierres suman terminados por cierre",
              r.status_code == 200 and sum(x["altas"] for x in r.json()) == esp["iniciados"]
              and sum(x["cierres"] for x in r.json()) == esp_r["terminados"], r.text[:200])
        r = await c.get(f"{E}/evolucion-indicadores", headers=ha, params=p)
        check("evolucion-indicadores: los meses suman iniciados",
              r.status_code == 200 and sum(x["total"] for x in r.json()) == esp["iniciados"], r.text[:200])
        r = await c.get(f"{E}/cierres-por-resultado", headers=ha, params=p)
        check("cierres-por-resultado suma los terminados por cierre",
              r.status_code == 200 and sum(x["total"] for x in r.json()) == esp_r["terminados"], r.text[:200])
        for dim in ("gestion", "iniciador", "canal"):
            r = await c.get(f"{E}/historico", headers=ha, params={**p, "dim": dim})
            check(f"historico dim={dim} suma iniciados",
                  r.status_code == 200 and sum(x["total"] for x in r.json()["items"]) == esp["iniciados"], r.text[:200])
        check("historico dim inválida: 422", (await c.get(f"{E}/historico", headers=ha, params={"dim": "x"})).status_code == 422)
        for dim in ("gestion", "tipo"):
            r = await c.get(f"{E}/sat-cierre", headers=ha, params={**p, "dim": dim})
            check(f"sat-cierre dim={dim} suma iniciados",
                  r.status_code == 200 and sum(x["total"] for x in r.json()) == esp["iniciados"], r.text[:200])
        r = await c.get(f"{E}/score", headers=ha)
        check("score sin período: 200", r.status_code == 200, r.text[:200])

        sub_orig = sup["id_subarea"]
        try:
            await sql("UPDATE agentes SET id_subarea = :s WHERE id_agente = :a", s=gestion_tr, a=sup["id_agente"])
            hs = h(sup["id_usuario"])
            r = await c.get(f"{B}/catalogo/gestiones", headers=hs)
            check("supervisor: el catálogo trae solo su gestión",
                  r.status_code == 200 and [g["id_subarea"] for g in r.json()] == [gestion_tr], r.text[:200])
            print("4. Alcance: el supervisor ve solo su gestión")
            n_ges = (await sql(f"SELECT COUNT(*) AS n FROM {U} u WHERE gestion = :g AND EXTRACT(YEAR FROM dia_alta) = :a",
                               m=M, sla=sla_def, g=gestion_tr, a=anio))[0]["n"]
            r = await c.get(f"{B}/resumen", headers=hs, params=p)
            check(f"supervisor /resumen = los de su gestión ({n_ges})", r.status_code == 200 and r.json()["iniciados"] == n_ges, r.text[:200])
            r = await c.get(f"{B}/resumen", headers=hs, params={**p, "id_subarea": gestion_tr + 100000})
            check("supervisor pidiendo otra gestión: 0", r.status_code == 200 and r.json()["iniciados"] == 0, r.text[:200])
            r = await c.get(f"{B}/ejecutivo/matriz", headers=hs, params=p)
            check("supervisor /ejecutivo/matriz: solo su gestión",
                  r.status_code == 200 and {x["id_subarea"] for x in r.json()["filas"]} <= {gestion_tr}, r.text[:200])
            r = await c.get(f"{B}/detalle", headers=hs, params={**p, "universo": "todos"})
            check("supervisor /detalle: solo su gestión", r.status_code == 200 and len(r.json()) == n_ges, len(r.json()))
            vacia = (await sql("""SELECT s.id_subarea FROM subarea s WHERE s.id_municipio = :m AND s.activo
                                   AND NOT EXISTS (SELECT 1 FROM tipo_tramite tt WHERE tt.id_subarea = s.id_subarea)
                                   AND NOT EXISTS (SELECT 1 FROM tramite tr WHERE tr.id_subarea_actual = s.id_subarea)
                                 ORDER BY 1 LIMIT 1""", m=M))[0]["id_subarea"]
            await sql("UPDATE agentes SET id_subarea = :s WHERE id_agente = :a", s=vacia, a=sup["id_agente"])
            for ruta in ("resumen", "respuesta", "pendientes", "circuito", "ejecutivo/score"):
                r = await c.get(f"{B}/{ruta}", headers=hs, params=p)
                j = r.json() if r.status_code == 200 else {}
                n = j.get("iniciados", j.get("terminados", j.get("abiertos", j.get("total"))))
                check(f"gestión sin trámites: /{ruta} en 0", r.status_code == 200 and n == 0, r.text[:200])
        finally:
            await sql("UPDATE agentes SET id_subarea = :s WHERE id_agente = :a", s=sub_orig, a=sup["id_agente"])

    print(f"\n{sum(RES)}/{len(RES)} OK (barrera={settings.DB_BARRERA})")
    sys.exit(0 if all(RES) else 1)


if __name__ == "__main__":
    asyncio.run(main())
