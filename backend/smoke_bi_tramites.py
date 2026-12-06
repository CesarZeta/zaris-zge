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

        sub_orig = sup["id_subarea"]
        try:
            await sql("UPDATE agentes SET id_subarea = :s WHERE id_agente = :a", s=gestion_tr, a=sup["id_agente"])
            r = await c.get(f"{B}/catalogo/gestiones", headers=h(sup["id_usuario"]))
            check("supervisor: el catálogo trae solo su gestión",
                  r.status_code == 200 and [g["id_subarea"] for g in r.json()] == [gestion_tr], r.text[:200])
        finally:
            await sql("UPDATE agentes SET id_subarea = :s WHERE id_agente = :a", s=sub_orig, a=sup["id_agente"])

    print(f"\n{sum(RES)}/{len(RES)} OK (barrera={settings.DB_BARRERA})")
    sys.exit(0 if all(RES) else 1)


if __name__ == "__main__":
    asyncio.run(main())
