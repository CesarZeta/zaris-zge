# -*- coding: utf-8 -*-
"""
ZARIS API — Tableros de Trámites en Datos (spec 2026-12-06-tablero-tramites).
Prefijo: /api/v1/bi/tramites/*

«El mismo tratamiento que los reclamos» (César, 2026-12-06): un Operativo (Resumen, Respuesta,
Pendientes, Circuito) y un Ejecutivo (/ejecutivo/*: score, matriz, evolución, histórico, mayores,
satisfacción), con los mismos filtros, el mismo período anterior y el mismo alcance por gestión.

Una sola base por expediente (`base_tr`): todas las rutas agregan sobre la CTE `t`, ya filtrada
por municipio, alcance, filtros y período. Definiciones (spec §4):
  - gestión = la responsable del tipo o, si el tipo no tiene, la actual (como Vecino 360);
  - cierre = primera entrada a un estado final (historial); si no hay movimiento, la entrada al
    estado actual; un archivado sin estado final cierra en `fecha_archivado`;
  - situación = en_municipio | espera_vecino | aprobado | rechazado | desistido | sin_resultado
    | archivado (por inactividad);
  - SLA = `sla_dias` del tipo o `tramite_sla_dias_default`; dentro = FLOOR(días) <= SLA;
  - canal = portal si lo creó el vecino desde el portal; si no, ventanilla.
Solo lectura. Las exportaciones no llevan datos de la persona.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.bi import _parse_meses, alcance_bi, alcance_subarea
from app.core.auth import require_modulo
from app.core.config_municipio import leer_config
from app.core.database import get_db
from app.core.municipio import municipio_actual

router = APIRouter(
    prefix="/api/v1/bi/tramites",
    tags=["BI Trámites"],
    # El módulo, también en el servidor (§30); alcance: todo el municipio o la gestión de quien mira.
    dependencies=[Depends(require_modulo("bi")), Depends(alcance_bi)],
)

TZ = "'America/Argentina/Buenos_Aires'"
SITUACIONES = ("en_municipio", "espera_vecino", "aprobado", "rechazado", "desistido", "sin_resultado", "archivado")
SITUACIONES_ABIERTAS = ("en_municipio", "espera_vecino")
# Valor centinela: «usar el período de los filtros».
USAR_FILTROS = object()


# ── Filtros ──────────────────────────────────────────────────────────────────

async def filtros_tr(
    desde: Optional[date] = Query(None), hasta: Optional[date] = Query(None),
    anio: Optional[int] = Query(None, ge=2000, le=2100), meses: Optional[str] = Query(None),
    id_area: Optional[int] = Query(None, le=2_147_483_647), id_subarea: Optional[int] = Query(None, le=2_147_483_647),
    id_tipo_tramite: Optional[int] = Query(None, le=2_147_483_647),
    iniciador: Optional[Literal["ciudadano", "empresa", "area_interna"]] = Query(None),
    canal: Optional[Literal["portal", "ventanilla"]] = Query(None),
    situacion: Optional[Literal[SITUACIONES]] = Query(None),  # type: ignore[valid-type]
) -> dict:
    return {"desde": desde, "hasta": hasta, "anio": anio, "meses": _parse_meses(meses), "id_area": id_area,
            "id_subarea": id_subarea, "id_tipo_tramite": id_tipo_tramite, "iniciador": iniciador,
            "canal": canal, "situacion": situacion}


async def sla_por_defecto(db: AsyncSession, mun: int) -> int:
    """Plazo de los tipos sin `sla_dias` (el mismo que usa el ciclo de vida); 30 si falta o es basura."""
    valor = (await leer_config(db, "tramite_sla_dias_default", mun) or "").strip()
    return int(valor) if valor.isdigit() and int(valor) > 0 else 30


def periodo_de(f: dict) -> dict:
    return {k: f.get(k) for k in ("anio", "meses", "desde", "hasta")}


def base_tr(f: dict, mun: int, sla_def: int, *, campo: Literal["alta", "cierre"] = "alta",
            per=USAR_FILTROS) -> tuple[str, dict]:
    """`WITH ...` que termina en la CTE `t`: una fila por expediente del municipio, recortada al
    alcance y a los filtros, y al período sobre `dia_<campo>`. `per`: dict con anio/meses/desde/
    hasta/pares (otro período, p. ej. el anterior) o `{}` para no recortar por fecha."""
    params: dict = {"mun": mun, "sla_def": sla_def}
    alcance = ""
    if (sub := alcance_subarea()) is not None:
        alcance = f" AND COALESCE(tt.id_subarea, tr.id_subarea_actual) = {int(sub)}"
    cond = ["TRUE"]
    for clave, col in (("id_area", "id_area"), ("id_subarea", "id_gestion"), ("id_tipo_tramite", "id_tipo"),
                       ("iniciador", "iniciador"), ("canal", "canal"), ("situacion", "situacion")):
        if f.get(clave) is not None:
            cond.append(f"{col} = :f_{clave}")
            params[f"f_{clave}"] = f[clave]
    p = periodo_de(f) if per is USAR_FILTROS else per
    dia = f"dia_{campo}"
    if p.get("desde"):
        cond.append(f"{dia} >= :p_desde")
        params["p_desde"] = p["desde"]
    if p.get("hasta"):
        cond.append(f"{dia} <= :p_hasta")
        params["p_hasta"] = p["hasta"]
    if p.get("anio"):
        cond.append(f"EXTRACT(YEAR FROM {dia})::int = :p_anio")
        params["p_anio"] = int(p["anio"])
    if p.get("meses"):
        cond.append(f"EXTRACT(MONTH FROM {dia})::int = ANY(CAST(:p_meses AS int[]))")
        params["p_meses"] = [int(m) for m in p["meses"]]
    if p.get("pares"):
        cond.append(f"(EXTRACT(YEAR FROM {dia})::int * 100 + EXTRACT(MONTH FROM {dia})::int) = ANY(CAST(:p_pares AS int[]))")
        params["p_pares"] = [int(x) for x in p["pares"]]
    sql = f"""
    WITH t0 AS (
        SELECT tr.id_tramite AS id, tr.numero_expediente AS numero, tt.id_tipo_tramite AS id_tipo, tt.nombre AS tipo,
               g.id_subarea AS id_gestion, COALESCE(g.nombre, 'Sin gestión') AS gestion,
               a.id_area, COALESCE(a.nombre, 'Sin área') AS area, tr.iniciador_tipo AS iniciador,
               CASE WHEN EXISTS (SELECT 1 FROM tramite_movimiento mv WHERE mv.id_tramite = tr.id_tramite
                                    AND mv.tipo = 'creacion' AND mv.id_ciudadano_actor IS NOT NULL)
                    THEN 'portal' ELSE 'ventanilla' END AS canal,
               tr.fecha_alta AS alta,
               (COALESCE(est.es_final, FALSE) OR tr.fecha_archivado IS NOT NULL) AS terminado,
               CASE WHEN est.es_final THEN COALESCE(fin.f, tr.fecha_entrada_estado_actual)
                    WHEN tr.fecha_archivado IS NOT NULL THEN tr.fecha_archivado END AS cierre,
               (COALESCE(est.espera_iniciador, FALSE) OR EXISTS (
                    SELECT 1 FROM tramite_pedido_iniciador pi
                     WHERE pi.id_tramite = tr.id_tramite AND pi.estado = 'abierto')) AS espera,
               tr.resultado, tr.archivado_motivo, est.etiqueta AS estado,
               COALESCE(NULLIF(tt.sla_dias, 0), CAST(:sla_def AS int)) AS sla,
               tr.id_agente_tomado_por IS NOT NULL AS tomado,
               tr.id_subarea_actual AS id_gestion_actual, ga.nombre AS gestion_actual
          FROM tramite tr
          JOIN tipo_tramite_version v ON v.id_tipo_tramite_version = tr.id_tipo_tramite_version
          JOIN tipo_tramite tt ON tt.id_tipo_tramite = v.id_tipo_tramite
          LEFT JOIN tipo_tramite_estado est ON est.id_tipo_tramite_estado = tr.id_tipo_tramite_estado_actual
          LEFT JOIN subarea g ON g.id_subarea = COALESCE(tt.id_subarea, tr.id_subarea_actual)
          LEFT JOIN area a ON a.id_area = g.id_area
          LEFT JOIN subarea ga ON ga.id_subarea = tr.id_subarea_actual
          LEFT JOIN LATERAL (
              SELECT MIN(m.fecha_alta) AS f FROM tramite_movimiento m
                JOIN tipo_tramite_estado e2 ON e2.id_tipo_tramite_estado = m.id_estado_destino
               WHERE m.id_tramite = tr.id_tramite AND e2.es_final) fin ON est.es_final
         WHERE tr.activo AND tr.id_municipio = :mun{alcance}
    ),
    t1 AS (
        SELECT t0.*,
               CASE WHEN NOT terminado THEN (CASE WHEN espera THEN 'espera_vecino' ELSE 'en_municipio' END)
                    WHEN archivado_motivo = 'inactividad' THEN 'archivado'
                    WHEN resultado IN ('aprobado', 'rechazado', 'desistido') THEN resultado
                    ELSE 'sin_resultado' END AS situacion,
               (alta AT TIME ZONE {TZ})::date AS dia_alta,
               (cierre AT TIME ZONE {TZ})::date AS dia_cierre,
               ROUND((EXTRACT(EPOCH FROM (cierre - alta)) / 86400.0)::numeric, 1) AS dias_cierre,
               CASE WHEN cierre IS NOT NULL THEN FLOOR(EXTRACT(EPOCH FROM (cierre - alta)) / 86400.0) <= sla END AS dentro_sla,
               CASE WHEN NOT terminado THEN FLOOR(EXTRACT(EPOCH FROM (NOW() - alta)) / 86400.0)::int END AS dias_abierto,
               (NOT terminado AND FLOOR(EXTRACT(EPOCH FROM (NOW() - alta)) / 86400.0) > sla) AS vencido
          FROM t0
    ),
    t AS (SELECT * FROM t1 WHERE {' AND '.join(cond)})"""
    return sql, params


# ── Catálogos ────────────────────────────────────────────────────────────────

@router.get("/catalogo/gestiones")
async def tr_catalogo_gestiones(id_municipio: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Gestiones con tipos de trámite activos o con trámites, dentro del alcance; agrupables por área."""
    alcance = "" if (sub := alcance_subarea()) is None else f" AND s.id_subarea = {int(sub)}"
    filas = (await db.execute(text(f"""
        SELECT s.id_subarea, s.nombre AS subarea, a.id_area, a.nombre AS area
          FROM subarea s LEFT JOIN area a ON a.id_area = s.id_area
         WHERE s.id_municipio = :mun{alcance}
           AND (EXISTS (SELECT 1 FROM tipo_tramite tt WHERE tt.id_subarea = s.id_subarea AND tt.activo)
             OR EXISTS (SELECT 1 FROM tramite tr
                          JOIN tipo_tramite_version v ON v.id_tipo_tramite_version = tr.id_tipo_tramite_version
                          JOIN tipo_tramite tt ON tt.id_tipo_tramite = v.id_tipo_tramite
                         WHERE tr.activo AND tr.id_municipio = :mun
                           AND COALESCE(tt.id_subarea, tr.id_subarea_actual) = s.id_subarea))
         ORDER BY a.nombre NULLS LAST, s.nombre
    """), {"mun": id_municipio})).mappings().all()
    return [dict(x) for x in filas]


@router.get("/catalogo/tipos")
async def tr_catalogo_tipos(
    id_subarea: Optional[int] = Query(None, le=2_147_483_647),
    id_municipio: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db),
):
    """Tipos de trámite (activos o con trámites) de la gestión elegida, dentro del alcance."""
    cond = ["tt.id_municipio = :mun", "(tt.activo OR EXISTS (SELECT 1 FROM tipo_tramite_version v JOIN tramite tr "
            "ON tr.id_tipo_tramite_version = v.id_tipo_tramite_version AND tr.activo WHERE v.id_tipo_tramite = tt.id_tipo_tramite))"]
    params: dict = {"mun": id_municipio}
    if (sub := alcance_subarea()) is not None:
        cond.append(f"tt.id_subarea = {int(sub)}")
    if id_subarea is not None:
        cond.append("tt.id_subarea = :sub")
        params["sub"] = id_subarea
    filas = (await db.execute(text(f"""
        SELECT tt.id_tipo_tramite, tt.nombre, tt.id_subarea FROM tipo_tramite tt
         WHERE {' AND '.join(cond)} ORDER BY tt.nombre
    """), params)).mappings().all()
    return [dict(x) for x in filas]
