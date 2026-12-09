# -*- coding: utf-8 -*-
"""
ZARIS API — Datos: tablero «Vecino 360» (spec Vecino 360 §8.2, fase 4b, 2026-12-05).

Panorama de la gente que interactúa con el municipio: cuántos vecinos (o empresas) tuvieron
actividad, quiénes tienen algo abierto, quiénes recurren y cómo califican. Universo (§8.2,
César 2026-11-23): fichas activas; reclamos (sin relevamientos), turnos, entradas y trámites.
Emergencias, relevamientos y la Guardia quedan afuera.

Definiciones (las mismas de la línea de tiempo, services/interacciones, spec §4):
- Fecha de la interacción (la del período): alta del reclamo y del trámite, día del turno y del
  evento. «Hoy» es el día local del municipio.
- Abierto: reclamo Sin asignar / En gestión / En espera; turno reservado o llamado con fecha ≥ hoy;
  entrada reservada con fecha ≥ hoy; trámite no archivado y en un estado no final.
- De una persona: reclamo y turno y entrada por `id_ciudadano`; trámite por iniciador o
  representante. De una empresa: reclamo por `id_empresa`, trámite por empresa iniciadora.
- Canal: el `canal_origen` del reclamo; en turnos y entradas, autoservicio o atención municipal;
  en trámites, portal si lo creó el vecino y si no, atención municipal.

Alcance (spec §8.1b): el de todo Datos, con la dependencia `alcance_bi`. Recortado a una gestión,
cuenta solo las interacciones de esa gestión: el reclamo por la de su tipo; el turno por la de su
ubicación (o su prestación), como el tablero de Atención; la entrada por la del evento (o su
espacio); el trámite por la gestión responsable de su tipo (o la actual) [César, 2026-12-05].
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.bi import _parse_meses, alcance_bi, alcance_subarea
from app.core.auth import require_modulo
from app.core.config_municipio import leer_config
from app.core.database import get_db
from app.core.municipio import municipio_actual
from app.services.interacciones.fuentes import _SUSPENDIDA_ENTRADA
from app.utils.fechas import hoy_local
from app.utils.orden import clausula_orden, descripcion_orden

router = APIRouter(
    prefix="/api/v1/bi/vecino360",
    tags=["BI Vecino 360"],
    # El módulo y el alcance, como los otros tres tableros (§30, spec §8.1b).
    dependencies=[Depends(require_modulo("bi")), Depends(alcance_bi)],
)

TZ = "'America/Argentina/Buenos_Aires'"
TIPOS = ("reclamo", "turno", "entrada", "tramite")
Sujeto = Literal["ciudadano", "empresa"]
CLAVE_RECURRENCIA = "recurrencia_reclamos_12m"
RECURRENCIA_DEFECTO = 10
SIN_LOCALIDAD = "__sin__"

# Localidad de la ficha: texto libre («Vicente Lopez», «Vicente López», vacío). Se agrupa sin
# mayúsculas ni tildes; la etiqueta es la variante más usada (con tildes si las hay).
_CLAVE_LOC = "translate(lower(btrim(COALESCE({col}, ''))), 'áéíóúüñ', 'aeiouun')"

# ── Universo ─────────────────────────────────────────────────────────────────
# Una fila por interacción: tipo, id, suj (persona o empresa), dia (fecha local de la línea),
# alta (timestamp de creación), abierto, canal, gestion (para el alcance).
_TRAMITE_ABIERTO = "tr.fecha_archivado IS NULL AND NOT COALESCE(est.es_final, FALSE)"
_TRAMITE_CANAL = ("CASE WHEN EXISTS (SELECT 1 FROM tramite_movimiento mv WHERE mv.id_tramite = tr.id_tramite "
                  "AND mv.tipo = 'creacion' AND mv.id_ciudadano_actor IS NOT NULL) "
                  "THEN 'portal' ELSE 'atencion_municipal' END")
_TRAMITE_FROM = """
          FROM tramite tr
          JOIN tipo_tramite_version v ON v.id_tipo_tramite_version = tr.id_tipo_tramite_version
          JOIN tipo_tramite tt ON tt.id_tipo_tramite = v.id_tipo_tramite
          LEFT JOIN tipo_tramite_estado est ON est.id_tipo_tramite_estado = tr.id_tipo_tramite_estado_actual"""


def _universo(sujeto: Sujeto) -> str:
    reclamo_suj = "r.id_ciudadano" if sujeto == "ciudadano" else "r.id_empresa"
    partes = [f"""
        SELECT 'reclamo' AS tipo, r.id_reclamo AS id, {reclamo_suj} AS suj,
               (r.fecha_alta AT TIME ZONE {TZ})::date AS dia, r.fecha_alta AS alta,
               r.estado IN ('Sin asignar', 'En gestión', 'En espera') AS abierto,
               COALESCE(r.canal_origen, 'sin_dato') AS canal, tr.id_subarea AS gestion
          FROM reclamos r JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo
         WHERE r.activo AND r.id_municipio = :mun AND {reclamo_suj} IS NOT NULL
           AND NOT COALESCE(r.es_relevamiento, FALSE)"""]
    if sujeto == "ciudadano":
        partes.append("""
        SELECT 'turno', t.id_turno, t.id_ciudadano, t.fecha, t.fecha_alta,
               t.estado IN ('reservado', 'llamado') AND t.fecha >= :hoy,
               CASE WHEN t.origen = 'autoservicio' THEN 'autoservicio' ELSE 'atencion_municipal' END,
               COALESCE(ub.id_subarea, tp.id_subarea)
          FROM turnos t
          LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
          LEFT JOIN espacios_agenda ub ON ub.id_espacio = COALESCE(t.id_espacio_ubicacion, tp.id_espacio_ubicacion, t.id_espacio)
         WHERE t.activo AND t.id_municipio = :mun AND t.id_ciudadano IS NOT NULL""")
        # «Abierta» como en la línea de tiempo: la de un evento suspendido no lo está.
        partes.append(f"""
        SELECT 'entrada', er.id_evento_reserva, er.id_ciudadano, ev.fecha, er.fecha_alta,
               es.codigo = 'reservada' AND ev.fecha >= :hoy AND NOT {_SUSPENDIDA_ENTRADA},
               CASE WHEN er.origen = 'autoservicio' THEN 'autoservicio' ELSE 'atencion_municipal' END,
               COALESCE(ev.id_subarea, esp.id_subarea)
          FROM evento_reservas er
          JOIN eventos ev ON ev.id_evento = er.id_evento AND ev.activo
          JOIN estado_reserva es ON es.id_estado_reserva = er.id_estado_reserva
          LEFT JOIN estado_evento ee ON ee.id_estado_evento = ev.id_estado_evento
          LEFT JOIN espacios_agenda esp ON esp.id_espacio = ev.id_espacio
         WHERE er.activo AND er.id_municipio = :mun AND er.id_ciudadano IS NOT NULL""")
        partes.append(f"""
        SELECT 'tramite', tr.id_tramite, x.suj, (tr.fecha_alta AT TIME ZONE {TZ})::date, tr.fecha_alta,
               {_TRAMITE_ABIERTO}, {_TRAMITE_CANAL}, COALESCE(tt.id_subarea, tr.id_subarea_actual)
          {_TRAMITE_FROM}
          CROSS JOIN LATERAL (SELECT DISTINCT s.suj FROM unnest(ARRAY[tr.id_ciudadano_iniciador,
                                                                     tr.id_ciudadano_representante]) AS s(suj)
                               WHERE s.suj IS NOT NULL) x
         WHERE tr.activo AND tr.id_municipio = :mun""")
    else:
        partes.append(f"""
        SELECT 'tramite', tr.id_tramite, tr.id_empresa_iniciadora, (tr.fecha_alta AT TIME ZONE {TZ})::date,
               tr.fecha_alta, {_TRAMITE_ABIERTO}, {_TRAMITE_CANAL}, COALESCE(tt.id_subarea, tr.id_subarea_actual)
          {_TRAMITE_FROM}
         WHERE tr.activo AND tr.id_municipio = :mun AND tr.id_empresa_iniciadora IS NOT NULL""")
    return " UNION ALL ".join(partes)


def _ficha(sujeto: Sujeto) -> tuple[str, str, str]:
    """(JOIN de la ficha, expresión del nombre, columna de localidad)."""
    if sujeto == "ciudadano":
        return ("JOIN ciudadanos f ON f.id_ciudadano = u.suj AND f.activo AND f.id_municipio = :mun",
                "btrim(COALESCE(f.apellido, '') || ', ' || COALESCE(f.nombre, ''), ', ')", "f.localidad")
    return ("JOIN empresas f ON f.id_empresa = u.suj AND f.activo AND f.id_municipio = :mun",
            "f.nombre", "f.localidad")


def _cte_base(sujeto: Sujeto, tipo: Optional[str], localidad: Optional[str], params: dict,
              *, con_tipo: bool = True) -> str:
    """CTE `base`: el universo con la ficha, recortado por alcance, tipo y localidad (sin período)."""
    join, nombre, col_loc = _ficha(sujeto)
    cond = ["TRUE"]
    sub = alcance_subarea()
    if sub is not None:
        cond.append(f"u.gestion = {int(sub)}")
    if con_tipo and tipo:
        cond.append("u.tipo = :tipo")
        params["tipo"] = tipo
    clave = _CLAVE_LOC.format(col=col_loc)
    if localidad:
        cond.append(f"{clave} = :loc" if localidad != SIN_LOCALIDAD else f"{clave} = ''")
        if localidad != SIN_LOCALIDAD:
            params["loc"] = localidad
    return f"""
        base AS (
            SELECT u.*, {nombre} AS nombre, NULLIF(btrim(COALESCE({col_loc}, '')), '') AS localidad,
                   {clave} AS loc_clave
              FROM ({_universo(sujeto)}) u
              {join}
             WHERE {' AND '.join(cond)}
        )"""


def _cond_periodo(col: str, f: dict, params: dict) -> str:
    """Condición del período sobre la fecha de la línea (mismos parámetros que los otros tableros)."""
    cond = ["TRUE"]
    if f["desde"]:
        cond.append(f"{col} >= :desde")
        params["desde"] = f["desde"]
    if f["hasta"]:
        cond.append(f"{col} <= :hasta")
        params["hasta"] = f["hasta"]
    if f["anio"]:
        cond.append(f"EXTRACT(YEAR FROM {col})::int = :anio")
        params["anio"] = int(f["anio"])
    if f["meses"]:
        cond.append(f"EXTRACT(MONTH FROM {col})::int = ANY(CAST(:meses AS int[]))")
        params["meses"] = list(f["meses"])
    return " AND ".join(cond)


def _filtros(
    sujeto: Sujeto = Query("ciudadano", description="ciudadano (vecinos) | empresa"),
    tipo: Optional[Literal["reclamo", "turno", "entrada", "tramite"]] = Query(None),
    localidad: Optional[str] = Query(None, max_length=120,
                                     description="clave de /catalogo/localidades (o __sin__)"),
    desde: Optional[date] = Query(None),
    hasta: Optional[date] = Query(None),
    anio: Optional[int] = Query(None, ge=2000, le=2100),
    meses: Optional[str] = Query(None, description="1,2,…,12"),
    id_municipio: int = Depends(municipio_actual),
) -> dict:
    return {"sujeto": sujeto, "tipo": tipo, "localidad": localidad, "desde": desde, "hasta": hasta,
            "anio": anio, "meses": _parse_meses(meses), "mun": id_municipio}


def _params(f: dict) -> dict:
    return {"mun": f["mun"], "hoy": hoy_local()}


async def _umbral_recurrencia(db: AsyncSession, id_municipio: int) -> int:
    crudo = await leer_config(db, CLAVE_RECURRENCIA, id_municipio)
    try:
        n = int(str(crudo).strip())
        return n if 1 <= n <= 1000 else RECURRENCIA_DEFECTO
    except (TypeError, ValueError):
        return RECURRENCIA_DEFECTO


# ── Tarjetas ─────────────────────────────────────────────────────────────────

@router.get("/resumen", responses={422: {"description": "Parámetros inválidos"}})  # marker OpenAPI §9
async def v360_resumen(f: dict = Depends(_filtros), db: AsyncSession = Depends(get_db)):
    """Con actividad en el período · con algo abierto hoy · recurrentes · satisfacción del período."""
    params = _params(f)
    base = _cte_base(f["sujeto"], f["tipo"], f["localidad"], params)
    periodo = _cond_periodo("b.dia", f, params)
    umbral = await _umbral_recurrencia(db, f["mun"])
    params["umbral"] = umbral
    params["desde_12m"] = hoy_local() - timedelta(days=365)
    # La recurrencia mira los reclamos de los últimos 12 meses: no la cambian el tipo ni el período.
    base_rec = _cte_base(f["sujeto"], None, f["localidad"], params, con_tipo=False).replace("base AS", "base_rec AS", 1)
    fila = (await db.execute(text(f"""
        WITH {base}, {base_rec},
        enc AS (
            SELECT 'reclamo' AS tipo, env.id_reclamo AS id, resp.clasificacion_inicial AS c
              FROM encuesta_envio env JOIN encuesta_respuesta resp ON resp.id_envio = env.id_encuesta_envio AND resp.activo
             WHERE env.activo AND env.id_municipio = :mun AND env.id_reclamo IS NOT NULL
            UNION ALL
            SELECT 'turno', env.id_turno, resp.clasificacion_inicial
              FROM encuesta_envio env JOIN encuesta_respuesta resp ON resp.id_envio = env.id_encuesta_envio AND resp.activo
             WHERE env.activo AND env.id_municipio = :mun AND env.id_turno IS NOT NULL
            UNION ALL
            SELECT 'entrada', env.id_evento_reserva, resp.clasificacion_inicial
              FROM encuesta_envio env JOIN encuesta_respuesta resp ON resp.id_envio = env.id_encuesta_envio AND resp.activo
             WHERE env.activo AND env.id_municipio = :mun AND env.id_evento_reserva IS NOT NULL
            UNION ALL
            SELECT 'tramite', env.id_tramite, resp.clasificacion_inicial
              FROM encuesta_envio env JOIN encuesta_respuesta resp ON resp.id_envio = env.id_encuesta_envio AND resp.activo
             WHERE env.activo AND env.id_municipio = :mun AND env.id_tramite IS NOT NULL
        ),
        per AS (SELECT DISTINCT b.tipo, b.id FROM base b WHERE {periodo})
        SELECT
          (SELECT COUNT(DISTINCT b.suj) FROM base b WHERE {periodo}) AS activos,
          (SELECT COUNT(*) FROM per) AS interacciones,
          (SELECT COUNT(DISTINCT b.suj) FROM base b WHERE b.abierto) AS con_abiertos,
          (SELECT COUNT(*) FROM (SELECT r.suj FROM base_rec r
                                   WHERE r.tipo = 'reclamo' AND r.dia >= :desde_12m
                                   GROUP BY r.suj HAVING COUNT(*) >= :umbral) x) AS recurrentes,
          (SELECT COUNT(*) FROM per JOIN enc ON enc.tipo = per.tipo AND enc.id = per.id) AS respuestas,
          (SELECT COUNT(*) FROM per JOIN enc ON enc.tipo = per.tipo AND enc.id = per.id WHERE enc.c >= 4) AS satisfechos
    """), params)).mappings().one()
    r = dict(fila)
    r["pct_satisfaccion"] = round(100.0 * r["satisfechos"] / r["respuestas"], 1) if r["respuestas"] else None
    r["umbral_recurrencia"] = umbral
    return r


# ── Gráficos ─────────────────────────────────────────────────────────────────

@router.get("/por-tipo")
async def v360_por_tipo(f: dict = Depends(_filtros), db: AsyncSession = Depends(get_db)):
    """Interacciones y personas distintas por tipo, en el período."""
    params = _params(f)
    base = _cte_base(f["sujeto"], f["tipo"], f["localidad"], params)
    periodo = _cond_periodo("b.dia", f, params)
    filas = (await db.execute(text(f"""
        WITH {base}
        SELECT b.tipo, COUNT(*) AS interacciones, COUNT(DISTINCT b.suj) AS sujetos
          FROM base b WHERE {periodo} GROUP BY 1 ORDER BY 2 DESC
    """), params)).mappings().all()
    return [dict(x) for x in filas]


@router.get("/por-cantidad-tipos")
async def v360_por_cantidad_tipos(f: dict = Depends(_filtros), db: AsyncSession = Depends(get_db)):
    """Cuántas personas usaron 1, 2, 3 o 4 tipos distintos en el período."""
    params = _params(f)
    base = _cte_base(f["sujeto"], f["tipo"], f["localidad"], params)
    periodo = _cond_periodo("b.dia", f, params)
    filas = (await db.execute(text(f"""
        WITH {base}
        SELECT x.tipos, COUNT(*) AS sujetos
          FROM (SELECT b.suj, COUNT(DISTINCT b.tipo) AS tipos FROM base b WHERE {periodo} GROUP BY b.suj) x
         GROUP BY 1 ORDER BY 1
    """), params)).mappings().all()
    return [dict(x) for x in filas]


@router.get("/por-localidad")
async def v360_por_localidad(f: dict = Depends(_filtros), db: AsyncSession = Depends(get_db)):
    """Personas con actividad e interacciones por localidad de la ficha, en el período."""
    params = _params(f)
    base = _cte_base(f["sujeto"], f["tipo"], f["localidad"], params)
    periodo = _cond_periodo("b.dia", f, params)
    filas = (await db.execute(text(f"""
        WITH {base}
        SELECT b.loc_clave AS clave, b.localidad, COUNT(*) AS interacciones, COUNT(DISTINCT b.suj) AS sujetos
          FROM base b WHERE {periodo} GROUP BY 1, 2
    """), params)).mappings().all()
    # La etiqueta sale de todas las fichas, no solo de las del período: así el gráfico y el filtro
    # nombran igual a la misma localidad («Vicente López» aunque en el mes solo haya «Vicente Lopez»).
    etiquetas = {g["clave"]: g["localidad"] for g in await _catalogo_localidades(db, f["sujeto"], f["mun"])}
    out = _agrupar_localidades(filas)
    for g in out:
        g["localidad"] = etiquetas.get(g["clave"], g["localidad"])
    return out


def _agrupar_localidades(filas) -> list[dict]:
    """Une las variantes de una misma localidad y elige la etiqueta: la más usada, con tildes si hay."""
    grupos: dict[str, dict] = {}
    for x in filas:
        clave = x["clave"] or SIN_LOCALIDAD
        g = grupos.setdefault(clave, {"clave": clave, "variantes": {}, "interacciones": 0, "sujetos": 0})
        g["interacciones"] += x["interacciones"]
        g["sujetos"] += x["sujetos"]  # una ficha tiene una sola localidad: no se repite entre variantes
        if x["localidad"]:
            g["variantes"][x["localidad"]] = g["variantes"].get(x["localidad"], 0) + x["sujetos"]
    out = []
    for g in grupos.values():
        variantes = g.pop("variantes")
        if g["clave"] == SIN_LOCALIDAD:
            g["localidad"] = "Sin localidad"
        else:
            con_tilde = {k: v for k, v in variantes.items() if any(ch in k for ch in "áéíóúÁÉÍÓÚñÑ")}
            elegir = con_tilde or variantes
            g["localidad"] = max(elegir.items(), key=lambda kv: kv[1])[0]
        out.append(g)
    return sorted(out, key=lambda g: (-g["sujetos"], g["localidad"]))


@router.get("/por-canal")
async def v360_por_canal(f: dict = Depends(_filtros), db: AsyncSession = Depends(get_db)):
    """Interacciones por canal, en el período."""
    params = _params(f)
    base = _cte_base(f["sujeto"], f["tipo"], f["localidad"], params)
    periodo = _cond_periodo("b.dia", f, params)
    filas = (await db.execute(text(f"""
        WITH {base}
        SELECT b.canal, COUNT(*) AS interacciones FROM base b WHERE {periodo} GROUP BY 1 ORDER BY 2 DESC
    """), params)).mappings().all()
    return [dict(x) for x in filas]


@router.get("/evolucion")
async def v360_evolucion(f: dict = Depends(_filtros), db: AsyncSession = Depends(get_db)):
    """Últimos 12 meses (ventana fija, no sigue al período): personas activas e interacciones por mes."""
    params = _params(f)
    base = _cte_base(f["sujeto"], f["tipo"], f["localidad"], params)
    hoy = hoy_local()
    # Primer día del mes de hace 11 meses: el mes en curso más los 11 anteriores.
    y, m = divmod(hoy.year * 12 + hoy.month - 1 - 11, 12)
    params["desde_12m"] = date(y, m + 1, 1)
    filas = (await db.execute(text(f"""
        WITH {base}
        SELECT to_char(b.dia, 'YYYY-MM') AS mes, COUNT(DISTINCT b.suj) AS sujetos, COUNT(*) AS interacciones
          FROM base b WHERE b.dia >= :desde_12m AND b.dia <= :hoy GROUP BY 1 ORDER BY 1
    """), params)).mappings().all()
    return [dict(x) for x in filas]


# ── Listas de personas (exportables enteras hasta 10.000: César, 2026-12-06) ─

_ORDEN_LISTA = {
    "nombre": "x.nombre", "localidad": "x.localidad", "reclamos": "x.reclamos", "turnos": "x.turnos",
    "entradas": "x.entradas", "tramites": "x.tramites", "total": "x.total", "abiertos": "x.abiertos",
    "dias": "x.dias",
}


@router.get("/lista")
async def v360_lista(
    response: Response,
    vista: Literal["mas_interacciones", "abiertos_antiguos"] = Query("mas_interacciones"),
    orden: Optional[str] = Query(None, description=descripcion_orden(_ORDEN_LISTA, "según la vista")),
    dir: str = Query("desc", pattern="^(asc|desc)$"),
    # Hasta 10.000: la exportación de la lista pide todo de una vez (César, 2026-12-06).
    limit: int = Query(20, ge=1, le=10_000),
    offset: int = Query(0, ge=0, le=1_000_000),
    f: dict = Depends(_filtros),
    db: AsyncSession = Depends(get_db),
):
    """«Con más interacciones»: cantidades por tipo del período. «Con asuntos abiertos más antiguos»:
    cantidades por tipo de lo abierto hoy [César, 2026-12-05: las del período daban casi todas 0].
    En las dos, los abiertos y los días del más antiguo son a hoy."""
    params = _params(f)
    base = _cte_base(f["sujeto"], f["tipo"], f["localidad"], params)
    periodo = _cond_periodo("b.dia", f, params)
    cuenta = periodo if vista == "mas_interacciones" else "b.abierto"
    por_tipo = ", ".join(f"COUNT(*) FILTER (WHERE b.tipo = '{t}' AND ({cuenta})) AS {t}s" for t in TIPOS)
    if vista == "mas_interacciones":
        tener, defecto = "x.total > 0", "x.total DESC, x.nombre ASC, x.suj ASC"
    else:
        tener, defecto = "x.abiertos > 0", "x.dias DESC NULLS LAST, x.nombre ASC, x.suj ASC"
    params.update({"limit": limit, "offset": offset})
    orden_sql = clausula_orden(orden, dir, _ORDEN_LISTA, desempate="x.suj", por_defecto=defecto)
    consulta = f"""
        WITH {base},
        x AS (
            SELECT b.suj, MIN(b.nombre) AS nombre, MIN(b.localidad) AS localidad, {por_tipo},
                   COUNT(*) FILTER (WHERE {periodo}) AS total,
                   COUNT(*) FILTER (WHERE b.abierto) AS abiertos,
                   MAX(CAST(:hoy AS date) - (b.alta AT TIME ZONE {TZ})::date) FILTER (WHERE b.abierto) AS dias
              FROM base b GROUP BY b.suj
        )"""
    total = (await db.execute(text(f"{consulta} SELECT COUNT(*) FROM x WHERE {tener}"), params)).scalar() or 0
    filas = (await db.execute(text(f"""{consulta}
        SELECT x.suj AS id, x.nombre, x.localidad, x.reclamos, x.turnos, x.entradas, x.tramites,
               x.total, x.abiertos, x.dias
          FROM x WHERE {tener} ORDER BY {orden_sql} LIMIT :limit OFFSET :offset
    """), params)).mappings().all()
    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return [dict(x) for x in filas]


# ── Catálogo del filtro ──────────────────────────────────────────────────────

@router.get("/catalogo/localidades")
async def v360_catalogo_localidades(
    sujeto: Sujeto = Query("ciudadano"),
    id_municipio: int = Depends(municipio_actual),
    db: AsyncSession = Depends(get_db),
):
    """Localidades de las fichas con alguna interacción (dentro del alcance), agrupadas."""
    if sujeto not in ("ciudadano", "empresa"):
        raise HTTPException(422, "sujeto inválido")
    return await _catalogo_localidades(db, sujeto, id_municipio)


async def _catalogo_localidades(db: AsyncSession, sujeto: Sujeto, id_municipio: int) -> list[dict]:
    params = {"mun": id_municipio, "hoy": hoy_local()}
    base = _cte_base(sujeto, None, None, params, con_tipo=False)
    filas = (await db.execute(text(f"""
        WITH {base}
        SELECT b.loc_clave AS clave, b.localidad, 0 AS interacciones, COUNT(DISTINCT b.suj) AS sujetos
          FROM base b GROUP BY 1, 2
    """), params)).mappings().all()
    return [{"clave": g["clave"], "localidad": g["localidad"], "sujetos": g["sujetos"]}
            for g in _agrupar_localidades(filas)]
