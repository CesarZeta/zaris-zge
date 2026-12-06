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


# ── Helpers ──────────────────────────────────────────────────────────────────

def _pct(n, d) -> Optional[float]:
    return round(n * 100.0 / d, 1) if d else None


async def _uno(db: AsyncSession, sql: str, params: dict) -> dict:
    return dict((await db.execute(text(sql), params)).mappings().first() or {})


async def _todas(db: AsyncSession, sql: str, params: dict) -> list[dict]:
    return [dict(x) for x in (await db.execute(text(sql), params)).mappings().all()]


def _rango_mes(mes: str) -> dict:
    """'YYYY-MM' → período de ese mes (drill-down del histograma). 422 si el formato no sirve."""
    from fastapi import HTTPException
    try:
        a, m = (int(x) for x in mes.split("-"))
        ini = date(a, m, 1)
    except (ValueError, TypeError):
        raise HTTPException(422, "Parámetro 'mes' inválido. Formato esperado: YYYY-MM.")
    fin = (ini.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return {"desde": ini, "hasta": fin}


_TRAMOS = """COUNT(*) FILTER (WHERE {d} <= 3) AS t0_3,
             COUNT(*) FILTER (WHERE {d} BETWEEN 4 AND 7) AS t4_7,
             COUNT(*) FILTER (WHERE {d} > 7) AS tmas7"""
_DIAS_CIERRE_ENT = "FLOOR(EXTRACT(EPOCH FROM (cierre - alta)) / 86400.0)"
_TOP = 6


async def _pivot(db: AsyncSession, base: str, params: dict, *, periodo_sql: str, clave: str, nombre: str,
                 gran: str, top: int = _TOP) -> dict:
    """Serie temporal apilada por una dimensión (top N + «Otros»), como `_histograma_por_tipo` de
    reclamos: {series: [{key, name}], items: [{mes|dia, total, <key>: n}]}. Agregado en SQL."""
    tops = await _todas(db, f"""{base}
        SELECT {clave} AS k, {nombre} AS nombre, COUNT(*) AS n FROM t
         WHERE {periodo_sql} IS NOT NULL GROUP BY 1, 2 ORDER BY n DESC, nombre LIMIT {int(top)}""", params)
    claves = {str(x["k"]): f"g_{i}" for i, x in enumerate(tops)}
    series = [{"key": f"g_{i}", "name": x["nombre"]} for i, x in enumerate(tops)]
    trunc, fmt = ("month", "YYYY-MM") if gran == "mes" else ("day", "YYYY-MM-DD")
    filas = await _todas(db, f"""{base}
        SELECT to_char(date_trunc('{trunc}', {periodo_sql}), '{fmt}') AS periodo, {clave} AS k, COUNT(*) AS n
          FROM t WHERE {periodo_sql} IS NOT NULL GROUP BY 1, 2 ORDER BY 1""", params)
    items: dict[str, dict] = {}
    hay_otros = False
    for x in filas:
        it = items.setdefault(x["periodo"], {gran: x["periodo"], "total": 0, **{s["key"]: 0 for s in series}, "otros": 0})
        it["total"] += x["n"]
        k = claves.get(str(x["k"]))
        if k:
            it[k] += x["n"]
        else:
            it["otros"] += x["n"]
            hay_otros = True
    if hay_otros:
        series.append({"key": "otros", "name": "Otros"})
    else:
        for it in items.values():
            it.pop("otros", None)
    return {"series": series, "items": list(items.values())}


# ── Operativo: Resumen ───────────────────────────────────────────────────────

@router.get("/resumen")
async def tr_resumen(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Iniciados en el período (por fecha de alta) y su composición."""
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun))
    tot = await _uno(db, f"""{base}
        SELECT COUNT(*) AS iniciados, COUNT(*) FILTER (WHERE terminado) AS terminados,
               COUNT(*) FILTER (WHERE NOT terminado) AS en_curso,
               COUNT(*) FILTER (WHERE situacion = 'espera_vecino') AS espera_vecino,
               COUNT(*) FILTER (WHERE dentro_sla) AS dentro_sla, COUNT(*) FILTER (WHERE cierre IS NOT NULL) AS con_sla
          FROM t""", params)
    def grupo(col: str) -> str:
        return f"{base} SELECT {col} AS clave, COUNT(*) AS total FROM t GROUP BY 1 ORDER BY total DESC"
    sit = await _todas(db, grupo("situacion"), params)
    ini = await _todas(db, grupo("iniciador"), params)
    can = await _todas(db, grupo("canal"), params)
    ges = await _todas(db, f"""{base}
        SELECT gestion, COUNT(*) FILTER (WHERE NOT terminado) AS en_curso,
               COUNT(*) FILTER (WHERE terminado) AS terminados, COUNT(*) AS total
          FROM t GROUP BY 1 ORDER BY total DESC""", params)
    return {
        **{k: tot[k] for k in ("iniciados", "terminados", "en_curso", "espera_vecino")},
        "pct_sla": _pct(tot["dentro_sla"], tot["con_sla"]),
        "por_situacion": [{"situacion": x["clave"], "total": x["total"]} for x in sit],
        "por_iniciador": [{"iniciador": x["clave"], "total": x["total"]} for x in ini],
        "por_canal": [{"canal": x["clave"], "total": x["total"]} for x in can],
        "por_gestion": ges,
    }


async def _serie(db: AsyncSession, base: str, params: dict, gran: str) -> list[dict]:
    trunc, fmt = ("month", "YYYY-MM") if gran == "mes" else ("day", "YYYY-MM-DD")
    return await _todas(db, f"""{base}
        SELECT to_char(date_trunc('{trunc}', dia_alta), '{fmt}') AS {gran}, COUNT(*) AS total,
               COUNT(*) FILTER (WHERE NOT terminado) AS en_curso, COUNT(*) FILTER (WHERE terminado) AS terminados
          FROM t GROUP BY 1 ORDER BY 1""", params)


@router.get("/mensual")
async def tr_mensual(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Iniciados por mes: [{mes, total, en_curso, terminados}]."""
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun))
    return await _serie(db, base, params, "mes")


@router.get("/diario")
async def tr_diario(mes: Optional[str] = Query(None, description="YYYY-MM: drill-down a ese mes"),
                    f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Iniciados por día (del mes pedido o de todo el período): [{dia, total, en_curso, terminados}]."""
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun), per=_rango_mes(mes) if mes else USAR_FILTROS)
    return await _serie(db, base, params, "dia")


@router.get("/mensual-por-tipo")
async def tr_mensual_por_tipo(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun))
    return await _pivot(db, base, params, periodo_sql="dia_alta", clave="id_tipo", nombre="tipo", gran="mes")


@router.get("/diario-por-tipo")
async def tr_diario_por_tipo(mes: Optional[str] = Query(None), f: dict = Depends(filtros_tr),
                             mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun), per=_rango_mes(mes) if mes else USAR_FILTROS)
    return await _pivot(db, base, params, periodo_sql="dia_alta", clave="id_tipo", nombre="tipo", gran="dia")


# ── Operativo: Respuesta (por fecha de cierre) ───────────────────────────────

@router.get("/respuesta")
async def tr_respuesta(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Terminados en el período (por fecha de cierre): tiempos, SLA, resultado."""
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun), campo="cierre")
    base += ", tc AS (SELECT * FROM t WHERE terminado AND cierre IS NOT NULL)"
    tot = await _uno(db, f"""{base}
        SELECT COUNT(*) AS terminados, ROUND(AVG(dias_cierre), 1)::float AS prom_dias,
               COUNT(*) FILTER (WHERE dentro_sla) AS dentro_sla, COUNT(*) AS con_sla,
               COUNT(*) FILTER (WHERE resultado = 'aprobado') AS aprobados,
               {_TRAMOS.format(d=_DIAS_CIERRE_ENT)}
          FROM tc""", params)
    res = await _todas(db, f"{base} SELECT situacion AS resultado, COUNT(*) AS total FROM tc GROUP BY 1 ORDER BY total DESC", params)
    tipos = await _todas(db, f"""{base}
        SELECT tipo, COUNT(*) AS terminados, ROUND(AVG(dias_cierre), 1)::float AS prom_dias,
               ROUND(COUNT(*) FILTER (WHERE dentro_sla) * 100.0 / COUNT(*), 1)::float AS pct_sla
          FROM tc GROUP BY 1 ORDER BY terminados DESC, tipo LIMIT 15""", params)
    mensual = await _todas(db, f"""{base}
        SELECT to_char(date_trunc('month', dia_cierre), 'YYYY-MM') AS mes, COUNT(*) AS terminados,
               ROUND(AVG(dias_cierre), 1)::float AS prom_dias,
               ROUND(COUNT(*) FILTER (WHERE dentro_sla) * 100.0 / COUNT(*), 1)::float AS pct_sla
          FROM tc GROUP BY 1 ORDER BY 1""", params)
    return {
        "terminados": tot["terminados"], "prom_dias": tot["prom_dias"], "con_sla": tot["con_sla"],
        "pct_sla": _pct(tot["dentro_sla"], tot["con_sla"]), "pct_aprobados": _pct(tot["aprobados"], tot["terminados"]),
        "tramos": {k: tot[k] for k in ("t0_3", "t4_7", "tmas7")},
        "por_resultado": res, "por_tipo": tipos, "mensual": mensual,
    }


# ── Operativo: Pendientes (ingresados en el período que siguen abiertos) ─────

@router.get("/pendientes")
async def tr_pendientes(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Abiertos hoy entre los ingresados en el período (como el Pendientes de reclamos)."""
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun))
    base += ", ta AS (SELECT * FROM t WHERE NOT terminado)"
    tot = await _uno(db, f"""{base}
        SELECT COUNT(*) AS abiertos, COUNT(*) FILTER (WHERE vencido) AS vencidos,
               COUNT(*) FILTER (WHERE situacion = 'espera_vecino') AS espera_vecino,
               COUNT(*) FILTER (WHERE NOT tomado) AS sin_tomar, ROUND(AVG(dias_abierto), 1)::float AS prom_dias,
               {_TRAMOS.format(d='dias_abierto')}
          FROM ta""", params)
    tipos = await _todas(db, f"""{base}
        SELECT tipo, COUNT(*) AS total, COUNT(*) FILTER (WHERE vencido) AS vencidos
          FROM ta GROUP BY 1 ORDER BY total DESC, tipo LIMIT 15""", params)
    ges = await _todas(db, f"""{base}
        SELECT COALESCE(gestion_actual, 'Sin gestión') AS gestion, COUNT(*) AS total
          FROM ta GROUP BY 1 ORDER BY total DESC""", params)
    meses = await _todas(db, f"""{base}
        SELECT to_char(date_trunc('month', dia_alta), 'YYYY-MM') AS mes, COUNT(*) AS total,
               COUNT(*) FILTER (WHERE vencido) AS vencidos
          FROM ta GROUP BY 1 ORDER BY 1""", params)
    return {
        **{k: tot[k] for k in ("abiertos", "vencidos", "espera_vecino", "sin_tomar", "prom_dias")},
        "tramos": {k: tot[k] for k in ("t0_3", "t4_7", "tmas7")},
        "por_tipo": tipos, "por_gestion_actual": ges, "por_mes_alta": meses,
    }


# ── Operativo: Circuito (pases, visados, pedidos al vecino, devoluciones) ────

_CIRCUITO = """
    cx AS (
        SELECT t.id, t.tipo,
               (SELECT COUNT(*) FROM tramite_movimiento m WHERE m.id_tramite = t.id AND m.tipo = 'pase' AND m.activo) AS pases,
               (SELECT COUNT(*) FROM tramite_movimiento m
                  JOIN tipo_tramite_transicion tx ON tx.id_tipo_tramite_transicion = m.id_tipo_tramite_transicion
                 WHERE m.id_tramite = t.id AND m.tipo = 'transicion' AND m.activo AND tx.tipo_accion = 'derivar') AS devoluciones,
               (SELECT COUNT(*) FROM tramite_aprobacion ap WHERE ap.id_tramite = t.id AND ap.activo) AS visados,
               (SELECT COUNT(*) FROM tramite_aprobacion ap WHERE ap.id_tramite = t.id AND ap.activo AND ap.estado = 'aprobada') AS vis_aprob,
               (SELECT COUNT(*) FROM tramite_aprobacion ap WHERE ap.id_tramite = t.id AND ap.activo AND ap.estado = 'rechazada') AS vis_rech,
               (SELECT COUNT(*) FROM tramite_aprobacion ap WHERE ap.id_tramite = t.id AND ap.activo AND ap.estado = 'pendiente') AS vis_pend,
               (SELECT COUNT(*) FROM tramite_pedido_iniciador p WHERE p.id_tramite = t.id) AS pedidos,
               (SELECT COUNT(*) FROM tramite_pedido_iniciador p WHERE p.id_tramite = t.id AND p.estado = 'respondido') AS ped_resp,
               (SELECT COUNT(*) FROM tramite_pedido_iniciador p WHERE p.id_tramite = t.id AND p.estado = 'cancelado') AS ped_canc
          FROM t
    )"""


@router.get("/circuito")
async def tr_circuito(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Lo que pasó por el circuito de los iniciados en el período."""
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun))
    base += "," + _CIRCUITO
    tot = await _uno(db, f"""{base}
        SELECT COALESCE(SUM(pases), 0)::int AS pases, COALESCE(SUM(devoluciones), 0)::int AS devoluciones,
               COALESCE(SUM(vis_aprob), 0)::int AS vis_aprob, COALESCE(SUM(vis_rech), 0)::int AS vis_rech,
               COALESCE(SUM(vis_pend), 0)::int AS vis_pend, COALESCE(SUM(pedidos), 0)::int AS pedidos,
               COALESCE(SUM(ped_resp), 0)::int AS ped_resp, COALESCE(SUM(ped_canc), 0)::int AS ped_canc,
               COUNT(*) FILTER (WHERE pases + devoluciones + visados + pedidos > 0) AS con_circuito,
               COUNT(*) AS iniciados
          FROM cx""", params)
    horas = await _uno(db, f"""{base}
        SELECT ROUND(AVG(EXTRACT(EPOCH FROM (p.fecha_respuesta - p.fecha_pedido)) / 3600.0)::numeric, 1)::float AS h
          FROM tramite_pedido_iniciador p JOIN t ON t.id = p.id_tramite
         WHERE p.estado = 'respondido' AND p.fecha_respuesta IS NOT NULL""", params)
    tipos = await _todas(db, f"""{base}
        SELECT tipo, SUM(pases)::int AS pases, SUM(visados)::int AS visados, SUM(pedidos)::int AS pedidos,
               SUM(devoluciones)::int AS devoluciones
          FROM cx GROUP BY 1 HAVING SUM(pases + visados + pedidos + devoluciones) > 0
         ORDER BY SUM(pases + visados + pedidos + devoluciones) DESC, tipo LIMIT 15""", params)
    return {
        "iniciados": tot["iniciados"], "con_circuito": tot["con_circuito"],
        "pases": tot["pases"], "devoluciones": tot["devoluciones"],
        "visados": {"aprobados": tot["vis_aprob"], "rechazados": tot["vis_rech"], "pendientes": tot["vis_pend"]},
        "pedidos": {"enviados": tot["pedidos"], "respondidos": tot["ped_resp"], "cancelados": tot["ped_canc"],
                    "prom_horas_respuesta": horas.get("h")},
        "por_tipo": tipos,
    }


# ── Operativo: comparativo de cada sección (mismo contrato que /bi/comparativo) ──

def _hace_meses(d: date, n: int) -> date:
    y, m = d.year, d.month - n
    while m <= 0:
        y, m = y - 1, m + 12
    return date(y, m, 1)


def _etiqueta(per: dict) -> str:
    if per.get("pares"):
        ps = sorted(per["pares"])
        a, b = ps[0], ps[-1]
        txt = lambda x: f"{x % 100:02d}/{x // 100}"  # noqa: E731
        return txt(a) if a == b else f"{txt(a)}–{txt(b)}"
    if per.get("anio"):
        m = per.get("meses")
        if m and len(m) < 12:
            return f"{per['anio']} · {'mes' if len(m) == 1 else 'meses'} {', '.join(map(str, m))}"
        return f"{per['anio']}{' · año completo' if m else ''}"
    return f"{per.get('desde') or '…'} a {per.get('hasta') or '…'}"


@router.get("/comparativo", responses={422: {"description": "Parámetros de período inválidos"}})
async def tr_comparativo(
    seccion: Literal["resumen", "respuesta", "pendientes", "circuito"] = Query("resumen"),
    f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db),
):
    """KPIs comparativos de cada sección: total, promedio mensual de los últimos 12 meses y el período
    inmediatamente anterior (`_rango_anterior` del Ejecutivo, la misma regla de los reclamos)."""
    from app.api.routes.bi_ejecutivo import _rango_anterior
    from app.utils.fechas import hoy_local
    sla_def = await sla_por_defecto(db, mun)
    campo = "cierre" if seccion == "respuesta" else "alta"
    extra = {"respuesta": "terminado AND cierre IS NOT NULL", "pendientes": "NOT terminado",
             "circuito": """(EXISTS (SELECT 1 FROM tramite_movimiento m WHERE m.id_tramite = t.id AND m.activo
                                        AND m.tipo IN ('pase', 'transicion') AND (m.tipo = 'pase' OR EXISTS (
                                            SELECT 1 FROM tipo_tramite_transicion tx
                                             WHERE tx.id_tipo_tramite_transicion = m.id_tipo_tramite_transicion
                                               AND tx.tipo_accion = 'derivar')))
                             OR EXISTS (SELECT 1 FROM tramite_aprobacion ap WHERE ap.id_tramite = t.id AND ap.activo)
                             OR EXISTS (SELECT 1 FROM tramite_pedido_iniciador p WHERE p.id_tramite = t.id))""",
             }.get(seccion, "TRUE")

    async def contar(per) -> int:
        base, params = base_tr(f, mun, sla_def, campo=campo, per=per)
        return int((await _uno(db, f"{base} SELECT COUNT(*) AS n FROM t WHERE {extra}", params))["n"] or 0)

    hoy = hoy_local()
    ini_12, ini_24 = _hace_meses(hoy, 11), _hace_meses(hoy, 23)
    fin_prev = ini_12 - timedelta(days=1)
    actual = periodo_de(f)
    total = await contar(USAR_FILTROS)
    n_12 = await contar({"desde": ini_12, "hasta": hoy})
    ant = _rango_anterior(f["desde"], f["hasta"], f["anio"], f["meses"])
    if ant:
        anterior, comparable = await contar(ant), total
        lbl_act, lbl_ant = _etiqueta(actual), _etiqueta(ant if not ant.get("anio") else {**ant, "meses": f["meses"]})
    else:
        anterior, comparable = await contar({"desde": ini_24, "hasta": fin_prev}), n_12
        lbl_act = f"últimos 12 meses ({ini_12.strftime('%m/%Y')}–{hoy.strftime('%m/%Y')})"
        lbl_ant = f"12 meses previos ({ini_24.strftime('%m/%Y')}–{fin_prev.strftime('%m/%Y')})"
    var_pct = round((comparable - anterior) / anterior * 100, 1) if anterior else (100.0 if comparable else 0.0)
    return {"seccion": seccion, "total": total, "prom_mensual_12m": round(n_12 / 12.0, 1), "total_12m": n_12,
            "anio_anterior": anterior, "comparable_actual": comparable, "var_pct": var_pct,
            "periodo_actual": lbl_act, "periodo_anterior": lbl_ant}


# ── Detalle para exportar (sin datos de la persona) ──────────────────────────

@router.get("/detalle")
async def tr_detalle(
    universo: Literal["todos", "terminados", "pendientes", "circuito"] = Query("todos"),
    limit: int = Query(10_000, ge=1, le=10_000),
    f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db),
):
    """Expedientes filtrados para el CSV: número, tipo, gestión, situación, iniciador (tipo), canal,
    fechas, días y SLA. Nunca nombre, documento, contacto ni lo cargado por la persona."""
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun), campo="cierre" if universo == "terminados" else "alta")
    cond = {"terminados": "terminado AND cierre IS NOT NULL", "pendientes": "NOT terminado"}.get(universo, "TRUE")
    params["lim"] = limit
    return await _todas(db, f"""{base}
        SELECT numero, tipo, gestion, area, situacion, resultado, estado, iniciador, canal,
               to_char(dia_alta, 'YYYY-MM-DD') AS fecha_alta, to_char(dia_cierre, 'YYYY-MM-DD') AS fecha_cierre,
               COALESCE(dias_cierre, dias_abierto)::float AS dias, sla AS sla_dias, dentro_sla, vencido,
               gestion_actual
          FROM t WHERE {cond} ORDER BY alta DESC, id DESC LIMIT :lim""", params)


# ══ Ejecutivo (/ejecutivo/*): espejo de bi_ejecutivo.py, por gestión y tipo ══════════════════

# Encuestas por expediente (un envío por trámite; la respuesta existe si el vecino completó).
_ENC = """LEFT JOIN LATERAL (
        SELECT COUNT(*) AS env, COUNT(rp.id_encuesta_respuesta) AS resp,
               COUNT(rp.id_encuesta_respuesta) FILTER (WHERE rp.clasificacion_inicial >= 4) AS sat
          FROM encuesta_envio ev LEFT JOIN encuesta_respuesta rp ON rp.id_envio = ev.id_encuesta_envio
         WHERE ev.id_tramite = t.id AND ev.activo) e ON TRUE"""
_AGG = """COUNT(*) AS total, COUNT(*) FILTER (WHERE terminado) AS terminados,
          ROUND(AVG(dias_cierre), 1)::float AS prom_dias,
          COUNT(*) FILTER (WHERE dentro_sla) AS dentro_sla, COUNT(*) FILTER (WHERE cierre IS NOT NULL) AS con_sla,
          COALESCE(SUM(e.env), 0)::int AS enviadas, COALESCE(SUM(e.resp), 0)::int AS respuestas,
          COALESCE(SUM(e.sat), 0)::int AS satisfechos"""


async def _agregado(db: AsyncSession, base: str, params: dict, grp: list[str]) -> list[dict]:
    cols = ", ".join(grp + [_AGG])
    group = f"GROUP BY {', '.join(str(i + 1) for i in range(len(grp)))}" if grp else ""
    return await _todas(db, f"{base} SELECT {cols} FROM t {_ENC} {group}", params)


def _indicadores(b: dict) -> dict:
    return {"total": b["total"], "prom_dias": b["prom_dias"], "pct_cierre": _pct(b["terminados"], b["total"]),
            "pct_sla": _pct(b["dentro_sla"], b["con_sla"]), "pct_sat": _pct(b["satisfechos"], b["respuestas"])}


def _fila(b: dict, ant: Optional[dict]) -> dict:
    from app.api.routes.bi_ejecutivo import _var_pct
    return {**_indicadores(b), "var_pct": _var_pct(b["total"], (ant or {}).get("total")),
            "pct_rep": _pct(b["respuestas"], b["enviadas"]), "ant": ant}


def _anterior(f: dict) -> Optional[dict]:
    from app.api.routes.bi_ejecutivo import _rango_anterior
    return _rango_anterior(f["desde"], f["hasta"], f["anio"], f["meses"])


def _sumar(filas: list[dict]) -> dict:
    claves = ("total", "terminados", "dentro_sla", "con_sla", "enviadas", "respuestas", "satisfechos")
    out = {k: sum(x[k] for x in filas) for k in claves}
    out["prom_dias"] = None
    return out


@router.get("/ejecutivo/score", responses={422: {"description": "Parámetros de período inválidos"}})
async def tr_ej_score(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Tarjetas: total vs período anterior, % cierre / % SLA / % satisfacción y niveles 1-5 (cohorte de alta)."""
    sla_def = await sla_por_defecto(db, mun)
    base, params = base_tr(f, mun, sla_def)
    u = (await _agregado(db, base, params, []))[0]
    abiertos = (await _uno(db, f"{base} SELECT COUNT(*) AS n FROM t WHERE NOT terminado", params))["n"]
    niveles = await _todas(db, f"""{base}
        SELECT rp.clasificacion_inicial AS clasificacion, COUNT(*) AS total
          FROM t JOIN encuesta_envio ev ON ev.id_tramite = t.id AND ev.activo
          JOIN encuesta_respuesta rp ON rp.id_envio = ev.id_encuesta_envio
         GROUP BY 1 ORDER BY 1""", params)
    total_ant = None
    if (ant := _anterior(f)):
        base_a, params_a = base_tr(f, mun, sla_def, per=ant)
        total_ant = int((await _uno(db, f"{base_a} SELECT COUNT(*) AS n FROM t", params_a))["n"])
    from app.api.routes.bi_ejecutivo import _var_pct
    return {"total": u["total"], "abiertos": abiertos, "total_anterior": total_ant, "var_pct": _var_pct(u["total"], total_ant),
            "prom_dias": u["prom_dias"], "pct_cierre": _pct(u["terminados"], u["total"]),
            "pct_sla": _pct(u["dentro_sla"], u["con_sla"]), "pct_sat": _pct(u["satisfechos"], u["respuestas"]),
            "tasa_respuesta": _pct(u["respuestas"], u["enviadas"]), "encuestas_enviadas": u["enviadas"],
            "encuestas_respondidas": u["respuestas"], "niveles": niveles}


@router.get("/ejecutivo/matriz")
async def tr_ej_matriz(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Una fila por GESTIÓN, expandible a TIPO, con cada indicador y su valor del período anterior (`ant`).
    Mismo contrato que /bi/ejecutivo/matriz (`id_subarea`/`subarea` = la gestión)."""
    sla_def = await sla_por_defecto(db, mun)
    g_ges, g_tipo = ["id_gestion", "gestion"], ["id_gestion", "id_tipo", "tipo"]
    base, params = base_tr(f, mun, sla_def)
    b_ges = await _agregado(db, base, params, g_ges)
    b_tipo = await _agregado(db, base, params, g_tipo)
    ant_ges: dict = {}
    ant_tipo: dict = {}
    ant_tot = None
    if (ant := _anterior(f)):
        base_a, params_a = base_tr(f, mun, sla_def, per=ant)
        a_ges = await _agregado(db, base_a, params_a, g_ges)
        ant_ges = {x["id_gestion"]: _indicadores(x) for x in a_ges}
        ant_tipo = {(x["id_gestion"], x["id_tipo"]): _indicadores(x) for x in await _agregado(db, base_a, params_a, g_tipo)}
        if a_ges:
            ant_tot = _indicadores(_sumar(a_ges))
    tipos: dict = {}
    for x in sorted(b_tipo, key=lambda y: -y["total"]):
        tipos.setdefault(x["id_gestion"], []).append(
            {**_fila(x, ant_tipo.get((x["id_gestion"], x["id_tipo"]))), "id_tipo": x["id_tipo"], "tipo": x["tipo"]})
    filas = [{**_fila(x, ant_ges.get(x["id_gestion"])), "id_subarea": x["id_gestion"], "subarea": x["gestion"],
              "tipos": tipos.get(x["id_gestion"], [])} for x in sorted(b_ges, key=lambda y: -y["total"])]
    return {"filas": filas, "total": _fila(_sumar(b_ges), ant_tot)}


@router.get("/ejecutivo/top-tipos")
async def tr_ej_top_tipos(
    orden: Literal["cantidad", "demora"] = Query("cantidad"), limit: int = Query(10, ge=1, le=50),
    f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db),
):
    """Tipos con más trámites o con más días promedio de cierre, con su gestión y su % Var."""
    sla_def = await sla_por_defecto(db, mun)
    base, params = base_tr(f, mun, sla_def)
    filas = await _agregado(db, base, params, ["id_tipo", "tipo", "gestion"])
    ant_map: dict = {}
    if (ant := _anterior(f)):
        base_a, params_a = base_tr(f, mun, sla_def, per=ant)
        ant_map = {x["id_tipo"]: {"total": x["total"]} for x in await _agregado(db, base_a, params_a, ["id_tipo"])}
    if orden == "demora":
        filas = sorted((x for x in filas if x["prom_dias"] is not None), key=lambda x: (-x["prom_dias"], -x["total"]))
    else:
        filas = sorted(filas, key=lambda x: (-x["total"], x["tipo"]))
    return [{**_fila(x, ant_map.get(x["id_tipo"])), "id_tipo": x["id_tipo"], "tipo": x["tipo"], "subarea": x["gestion"]}
            for x in filas[:limit]]


@router.get("/ejecutivo/altas-cierres")
async def tr_ej_altas_cierres(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Por mes: iniciados (fecha de alta) vs terminados (fecha de cierre); cada serie con su fecha."""
    sla_def = await sla_por_defecto(db, mun)
    base, params = base_tr(f, mun, sla_def)
    altas = {x["mes"]: x["n"] for x in await _todas(db, f"{base} SELECT to_char(date_trunc('month', dia_alta), 'YYYY-MM') AS mes, COUNT(*) AS n FROM t GROUP BY 1", params)}
    base_c, params_c = base_tr(f, mun, sla_def, campo="cierre")
    cierres = {x["mes"]: x["n"] for x in await _todas(db, f"{base_c} SELECT to_char(date_trunc('month', dia_cierre), 'YYYY-MM') AS mes, COUNT(*) AS n FROM t WHERE terminado AND cierre IS NOT NULL GROUP BY 1", params_c)}
    return [{"mes": m, "altas": altas.get(m, 0), "cierres": cierres.get(m, 0)} for m in sorted(set(altas) | set(cierres))]


@router.get("/ejecutivo/evolucion-indicadores")
async def tr_ej_evolucion(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """% cierre, % SLA y % satisfacción por mes de ingreso (cohorte)."""
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun))
    filas = await _agregado(db, base, params, ["to_char(date_trunc('month', dia_alta), 'YYYY-MM') AS mes"])
    return [{"mes": x["mes"], **{k: v for k, v in _indicadores(x).items() if k != "prom_dias"}}
            for x in sorted(filas, key=lambda y: y["mes"])]


@router.get("/ejecutivo/cierres-por-resultado")
async def tr_ej_cierres(f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Terminados en el período (por fecha de cierre) según el resultado."""
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun), campo="cierre")
    return await _todas(db, f"""{base} SELECT situacion AS resultado, COUNT(*) AS total FROM t
                                  WHERE terminado AND cierre IS NOT NULL GROUP BY 1 ORDER BY total DESC""", params)


_DIMS = {"gestion": ("id_gestion", "gestion", 8), "iniciador": ("iniciador", "iniciador", 3), "canal": ("canal", "canal", 2)}


@router.get("/ejecutivo/historico")
async def tr_ej_historico(dim: Literal["gestion", "iniciador", "canal"] = Query("gestion"),
                          f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Serie mensual apilada por gestión, iniciador o canal (top N + «Otros»): {series, items}.
    Para iniciador y canal las series llegan con el valor crudo; el front pone la etiqueta."""
    clave, nombre, top = _DIMS[dim]
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun))
    return await _pivot(db, base, params, periodo_sql="dia_alta", clave=clave, nombre=nombre, gran="mes", top=top)


@router.get("/ejecutivo/sat-cierre")
async def tr_ej_sat_cierre(dim: Literal["gestion", "tipo"] = Query("gestion"),
                           f: dict = Depends(filtros_tr), mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """% satisfacción vs % cierre por gestión o por tipo."""
    base, params = base_tr(f, mun, await sla_por_defecto(db, mun))
    filas = await _agregado(db, base, params, [f"{dim} AS nombre"])
    return [{"nombre": x["nombre"], "total": x["total"], "pct_cierre": _pct(x["terminados"], x["total"]),
             "pct_sat": _pct(x["satisfechos"], x["respuestas"]), "respuestas": x["respuestas"]}
            for x in sorted(filas, key=lambda y: -y["total"])]
