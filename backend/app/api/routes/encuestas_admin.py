# -*- coding: utf-8 -*-
"""
ZARIS API - Router admin del modulo Encuestas (CSAT). Fase 2C.

Listados, dashboard y acciones para el backoffice. NO incluye el form publico
del ciudadano (fase 2D) ni el dispatcher (fase 2E).

Auth (César 2026-12-05, spec Vecino 360 §8.1b; services/alcance_datos.py): todo el router exige el
módulo `encuestas` (desde el nivel 2, mig 148) y es del administrador y del supervisor JERÁRQUICO.
Única excepción, `_RUTAS_SUPERVISOR`: el supervisor sin el tilde ve y atiende los pedidos de
contacto de los RECLAMOS de su gestión (los demás circuitos y gestiones, no). Ruta nueva: queda
solo para jerárquicos salvo que se la sume a esa lista. Los envíos traen el correo y el enlace
personal del vecino (token_unico): con él se responde en su nombre.

Multi-municipio (IT-01): todo se filtra por el municipio de la request
(municipio_actual, claim `mun` del JWT); no hay query param id_municipio.

Registrar en main.py ANTES de admin_tablas_router (evita el {tabla} greedy, §5).
"""
from __future__ import annotations

import logging
import secrets as stdlib_secrets
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.routing import APIRoute
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, require_modulo
from app.core.config import settings
from app.core.database import get_db
from app.core.municipio import por_cada_municipio, resumen_municipios
from app.core.municipio import municipio_actual
from app.utils.orden import clausula_orden, descripcion_orden
from app.utils.request_helpers import get_real_ip
from app.schemas.encuestas import (
    DashboardComentarioItem,
    DashboardDistribucionItem,
    DashboardEvolucionItem,
    DashboardPeriodoOut,
    DashboardPorAreaItem,
    DashboardPorCircuitoItem,
    DashboardMotivoItem,
    DashboardResumenOut,
    DispararEncuestaIn,
    EncuestaEnvioConRespuestaOut,
    EncuestaEnvioOut,
    EncuestaPlantillaDetalleOut,
    EncuestaPlantillaOut,
    EncuestaRespuestaOut,
    RespuestaPendienteContactoOut,
)
from app.services import encuestas_service as svc

def _require_supervisor(current_user: dict) -> None:
    """Encuestas es de Admin (1) y Supervisor (2).
    Espeja el patrón de ordenes_trabajo._require_supervisor (§3)."""
    if current_user.get("nivel_acceso", 99) > 2:
        raise HTTPException(403, "Acceso restringido a administrador o supervisor")


# Rutas que también usa el supervisor SIN el tilde, recortadas a los reclamos de su gestión.
_PREFIJO = "/api/v1/admin/encuestas"
_RUTAS_SUPERVISOR = {
    f"{_PREFIJO}/mi-alcance",
    f"{_PREFIJO}/respuestas/pendientes-contacto",
    f"{_PREFIJO}/respuestas/{{id_respuesta}}/atender",
}


async def exigir_supervisor(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    _require_supervisor(current_user)
    ruta = request.scope.get("route")
    if isinstance(ruta, APIRoute) and ruta.path in _RUTAS_SUPERVISOR:
        return  # el recorte por gestión lo hace cada handler (`_alcance_contacto`)
    from app.services.alcance_datos import exigir_encuestas
    await exigir_encuestas(db, current_user)  # administrador o supervisor jerárquico


async def _alcance_contacto(db: AsyncSession, user: dict, id_municipio: int) -> Optional[int]:
    """None = todos los pedidos (administrador o jerárquico); si no, la gestión de quien mira:
    solo los pedidos de RECLAMOS cuyo tipo es de esa gestión (César 2026-12-05). Sin gestión, 403."""
    from app.services.alcance_datos import alcance_datos
    alcance = await alcance_datos(db, user, id_municipio)
    return None if alcance.todo_municipio else int(alcance.id_subarea)


# Pedido de contacto dentro de la gestión `:sub_alc` (reclamos, por la gestión de su tipo).
_COND_CONTACTO_GESTION = """
    rsp.id_envio IN (SELECT ee2.id_encuesta_envio FROM encuesta_envio ee2
                       JOIN reclamos r2 ON r2.id_reclamo = ee2.id_reclamo
                       JOIN tipo_reclamo tr2 ON tr2.id_tipo_reclamo = r2.id_tipo_reclamo
                      WHERE tr2.id_subarea = :sub_alc)
"""


router = APIRouter(
    prefix="/api/v1/admin/encuestas",
    tags=["Encuestas Admin"],
    # Primero el rol (su 403 dice por qué), después el módulo (habilitado y sin permiso en contra).
    dependencies=[Depends(exigir_supervisor), Depends(require_modulo("encuestas"))],
)

# Router SEPARADO para el dispatcher: NO lleva el guard JWT del router admin.
# FastAPI aplica las dependencies del APIRouter a TODAS sus rutas de forma aditiva;
# `dependencies=[]` en el decorador del path NO las anula. Por eso el dispatcher
# (autenticado por header X-Dispatcher-Token, no JWT) vive en su propio router sin
# guard global. Mismo prefix para mantener la URL /api/v1/admin/encuestas/dispatcher.
dispatcher_router = APIRouter(
    prefix="/api/v1/admin/encuestas",
    tags=["Encuestas Dispatcher"],
)

logger = logging.getLogger("zaris.encuestas.admin")

ESTADOS_ENVIO = {"pendiente", "enviada", "abierta", "completada", "expirada", "error_envio"}

# Filtro «Circuito» del Resumen: un valor fuera de la lista da 422, no un tablero vacío.
Circuito = Literal["reclamos", "turnos", "tramites", "entradas"]

# Gestión de una respuesta en los cuatro circuitos. En un reclamo manda su tipo (sus números no cambian
# por sumar a los otros); turnos, trámites y entradas usan la que quedó en el envío al crearlo.
JOIN_SUBAREA_ENVIO = """
    LEFT JOIN reclamos r      ON r.id_reclamo = ee.id_reclamo
    LEFT JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo
    LEFT JOIN subarea s       ON s.id_subarea = COALESCE(tr.id_subarea, r.id_subarea, ee.id_subarea)
"""


def _filtro_circuito(tipo: Optional[str]) -> tuple[str, str]:
    """JOIN y condición para filtrar por circuito; la consulta tiene que tener `ee` y el param :tipo."""
    if tipo is None:
        return "", ""
    return (" JOIN encuesta_plantilla pl ON pl.id_encuesta_plantilla = ee.id_plantilla ",
            " AND pl.tipo = :tipo")


# ===========================================================================
# Listados
# ===========================================================================

@router.get("/plantillas", response_model=list[EncuestaPlantillaOut])
async def listar_plantillas(
    id_municipio: int = Depends(municipio_actual),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(text("""
        SELECT id_encuesta_plantilla, nombre, descripcion, version, tipo,
               activo, id_municipio, id_subarea, fecha_alta, fecha_modificacion
          FROM encuesta_plantilla
         WHERE activo = TRUE AND id_municipio = :mun
         ORDER BY id_encuesta_plantilla
    """), {"mun": id_municipio})).fetchall()
    return [EncuestaPlantillaOut.model_validate(r._mapping) for r in rows]


@router.get("/plantillas/{id_plantilla}", response_model=EncuestaPlantillaDetalleOut)
async def detalle_plantilla(
    id_plantilla: int,
    id_municipio: int = Depends(municipio_actual),
    db: AsyncSession = Depends(get_db),
):
    plantilla = (await db.execute(text("""
        SELECT id_encuesta_plantilla, nombre, descripcion, version, tipo,
               activo, id_municipio, id_subarea, fecha_alta, fecha_modificacion
          FROM encuesta_plantilla
         WHERE id_encuesta_plantilla = :id AND activo = TRUE
           AND id_municipio = :mun
         LIMIT 1
    """), {"id": id_plantilla, "mun": id_municipio})).fetchone()
    if plantilla is None:
        raise HTTPException(404, "Plantilla no encontrada")

    preguntas = (await db.execute(text("""
        SELECT id_encuesta_pregunta, id_plantilla, texto, tipo, orden, rama,
               obligatoria, activo, fecha_alta, fecha_modificacion
          FROM encuesta_pregunta
         WHERE id_plantilla = :id AND activo = TRUE
         ORDER BY rama, orden
    """), {"id": id_plantilla})).fetchall()

    opciones = (await db.execute(text("""
        SELECT o.id_encuesta_opcion, o.id_pregunta, o.texto, o.valor, o.orden,
               o.activo, o.fecha_alta, o.fecha_modificacion
          FROM encuesta_opcion o
          JOIN encuesta_pregunta p ON p.id_encuesta_pregunta = o.id_pregunta
         WHERE p.id_plantilla = :id AND o.activo = TRUE
         ORDER BY o.id_pregunta, o.orden
    """), {"id": id_plantilla})).fetchall()

    opciones_por_pregunta: dict[int, list] = {}
    for o in opciones:
        opciones_por_pregunta.setdefault(o._mapping["id_pregunta"], []).append(dict(o._mapping))

    preguntas_out = []
    for p in preguntas:
        pm = dict(p._mapping)
        pm["opciones"] = opciones_por_pregunta.get(pm["id_encuesta_pregunta"], [])
        preguntas_out.append(pm)

    detalle = dict(plantilla._mapping)
    detalle["preguntas"] = preguntas_out
    return EncuestaPlantillaDetalleOut.model_validate(detalle)


# Envíos (§23): listado con tope → el orden lo resuelve el SQL.
_ORDEN_ENVIOS = {
    "envio": "ee.id_encuesta_envio",
    "tipo": "pl.tipo",
    "referencia": "lower(COALESCE(r.nro_reclamo, tp.nombre, ev.nombre, trm.numero_expediente))",
    "email": "lower(ee.email_destino_snapshot)",
    "estado": "ee.estado",
    "enviada": "ee.fecha_envio",
    "completada": "ee.fecha_completada",
    "vence": "ee.fecha_expiracion",
}


@router.get("/envios", response_model=list[EncuestaEnvioOut])
async def listar_envios(
    response: Response,
    id_reclamo: Optional[int] = Query(None),
    id_turno: Optional[int] = Query(None),
    id_evento_reserva: Optional[int] = Query(None),
    id_tramite: Optional[int] = Query(None),
    tipo: Optional[str] = Query(None, description="reclamos | turnos | tramites | entradas"),
    id_plantilla: Optional[int] = Query(None),
    estado: Optional[str] = Query(None),
    desde: Optional[date] = Query(None),
    hasta: Optional[date] = Query(None),
    orden: Optional[str] = Query(None, description=descripcion_orden(_ORDEN_ENVIOS, "más reciente primero")),
    dir: str = Query("asc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=1_000_000),
    id_municipio: int = Depends(municipio_actual),
    db: AsyncSession = Depends(get_db),
):
    if estado is not None and estado not in ESTADOS_ENVIO:
        raise HTTPException(422, f"estado inválido. Valores: {sorted(ESTADOS_ENVIO)}")
    order_sql = clausula_orden(orden, dir, _ORDEN_ENVIOS,
                               desempate="ee.id_encuesta_envio",
                               por_defecto="ee.fecha_alta DESC")

    # LEFT JOIN a reclamos/turnos/prestacion/eventos: el envio es polimorfico
    # (mig 72 + 98). Inner JOIN excluiria silenciosamente los otros origenes.
    conds = ["ee.activo = TRUE", "ee.id_municipio = :mun"]
    params: dict = {"mun": id_municipio, "limit": limit, "offset": offset}
    if id_reclamo is not None:
        conds.append("ee.id_reclamo = :rid"); params["rid"] = id_reclamo
    if id_turno is not None:
        conds.append("ee.id_turno = :tid"); params["tid"] = id_turno
    if id_evento_reserva is not None:
        conds.append("ee.id_evento_reserva = :evrid"); params["evrid"] = id_evento_reserva
    if id_tramite is not None:
        conds.append("ee.id_tramite = :trid"); params["trid"] = id_tramite
    if tipo is not None:
        conds.append("pl.tipo = :tipo"); params["tipo"] = tipo
    if id_plantilla is not None:
        conds.append("ee.id_plantilla = :pid"); params["pid"] = id_plantilla
    if estado is not None:
        conds.append("ee.estado = :est"); params["est"] = estado
    if desde is not None:
        conds.append("ee.fecha_envio >= :desde"); params["desde"] = desde
    if hasta is not None:
        conds.append("ee.fecha_envio < :hasta_excl"); params["hasta_excl"] = hasta + timedelta(days=1)
    where = " AND ".join(conds)

    join = """
          JOIN encuesta_plantilla pl   ON pl.id_encuesta_plantilla = ee.id_plantilla
          LEFT JOIN reclamos r         ON r.id_reclamo = ee.id_reclamo
          LEFT JOIN turnos t           ON t.id_turno = ee.id_turno
          LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
          LEFT JOIN evento_reservas evr ON evr.id_evento_reserva = ee.id_evento_reserva
          LEFT JOIN eventos ev         ON ev.id_evento = evr.id_evento
          LEFT JOIN tramite trm        ON trm.id_tramite = ee.id_tramite
    """

    total = (await db.execute(text(
        f"SELECT COUNT(*) FROM encuesta_envio ee {join} WHERE {where}"), params)).scalar() or 0

    rows = (await db.execute(text(f"""
        SELECT ee.id_encuesta_envio, ee.id_plantilla, ee.id_ciudadano, ee.id_reclamo,
               ee.id_turno, ee.id_evento_reserva, ee.id_tramite, ee.token_unico,
               ee.email_destino_snapshot, ee.fecha_envio,
               ee.fecha_apertura, ee.fecha_completada, ee.fecha_expiracion, ee.estado,
               ee.intentos_envio, ee.ultimo_error_envio, ee.activo, ee.fecha_alta,
               ee.fecha_modificacion,
               pl.tipo AS tipo,
               r.nro_reclamo AS nro_reclamo,
               COALESCE(r.nro_reclamo, tp.nombre, ev.nombre, trm.numero_expediente) AS referencia
          FROM encuesta_envio ee
          {join}
         WHERE {where}
         ORDER BY {order_sql}
         LIMIT :limit OFFSET :offset
    """), params)).fetchall()

    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return [EncuestaEnvioOut.model_validate(r._mapping) for r in rows]


@router.get("/envios/{id_encuesta_envio}", response_model=EncuestaEnvioConRespuestaOut)
async def detalle_envio(
    id_encuesta_envio: int,
    id_municipio: int = Depends(municipio_actual),
    db: AsyncSession = Depends(get_db),
):
    env = (await db.execute(text("""
        SELECT ee.id_encuesta_envio, ee.id_plantilla, ee.id_ciudadano, ee.id_reclamo,
               ee.id_turno, ee.id_evento_reserva, ee.id_tramite, ee.token_unico,
               ee.email_destino_snapshot, ee.fecha_envio,
               ee.fecha_apertura, ee.fecha_completada, ee.fecha_expiracion, ee.estado,
               ee.intentos_envio, ee.ultimo_error_envio, ee.activo, ee.fecha_alta,
               ee.fecha_modificacion,
               pl.tipo AS tipo,
               r.nro_reclamo AS nro_reclamo,
               COALESCE(r.nro_reclamo, tp.nombre, ev.nombre, trm.numero_expediente) AS referencia
          FROM encuesta_envio ee
          JOIN encuesta_plantilla pl   ON pl.id_encuesta_plantilla = ee.id_plantilla
          LEFT JOIN reclamos r         ON r.id_reclamo = ee.id_reclamo
          LEFT JOIN turnos t           ON t.id_turno = ee.id_turno
          LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
          LEFT JOIN evento_reservas evr ON evr.id_evento_reserva = ee.id_evento_reserva
          LEFT JOIN eventos ev         ON ev.id_evento = evr.id_evento
          LEFT JOIN tramite trm        ON trm.id_tramite = ee.id_tramite
         WHERE ee.id_encuesta_envio = :id AND ee.activo = TRUE
           AND ee.id_municipio = :mun
         LIMIT 1
    """), {"id": id_encuesta_envio, "mun": id_municipio})).fetchone()
    if env is None:
        raise HTTPException(404, "Envío no encontrado")

    out = dict(env._mapping)
    resp = (await db.execute(text("""
        SELECT id_encuesta_respuesta, id_envio, clasificacion_inicial, rama_seguida,
               tiempo_completado_seg, solicita_contacto, ip_origen, atendida,
               atendida_por, fecha_atendida, activo, fecha_alta, fecha_modificacion
          FROM encuesta_respuesta
         WHERE id_envio = :id AND activo = TRUE
         LIMIT 1
    """), {"id": id_encuesta_envio})).fetchone()
    if resp is not None:
        out["respuesta"] = dict(resp._mapping)
        detalles = (await db.execute(text("""
            SELECT id_encuesta_respuesta_detalle, id_respuesta, id_pregunta,
                   valor_numerico, valor_texto, id_opcion_seleccionada,
                   activo, fecha_alta, fecha_modificacion
              FROM encuesta_respuesta_detalle
             WHERE id_respuesta = :rid AND activo = TRUE
             ORDER BY id_encuesta_respuesta_detalle
        """), {"rid": resp._mapping["id_encuesta_respuesta"]})).fetchall()
        out["detalles_respuesta"] = [dict(d._mapping) for d in detalles]
    return EncuestaEnvioConRespuestaOut.model_validate(out)


@router.get("/mi-alcance")
async def mi_alcance(
    id_municipio: int = Depends(municipio_actual),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Qué ve la cuenta en Encuestas: todo (administrador o jerárquico) o solo los pedidos de
    contacto de los reclamos de su gestión. La pantalla oculta las demás pestañas con esto."""
    from app.services.alcance_datos import alcance_datos
    return (await alcance_datos(db, user, id_municipio)).dict()


@router.get("/respuestas/pendientes-contacto",
            response_model=list[RespuestaPendienteContactoOut])
async def pendientes_contacto(
    response: Response,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    id_municipio: int = Depends(municipio_actual),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_supervisor(user)
    where = """
        rsp.solicita_contacto = TRUE AND rsp.atendida = FALSE AND rsp.activo = TRUE
        AND rsp.id_municipio = :mun
    """
    params: dict = {"mun": id_municipio, "limit": limit, "offset": offset}
    sub = await _alcance_contacto(db, user, id_municipio)
    if sub is not None:
        where += " AND " + _COND_CONTACTO_GESTION
        params["sub_alc"] = sub

    total = (await db.execute(text(
        f"SELECT COUNT(*) FROM encuesta_respuesta rsp WHERE {where}"), params)).scalar() or 0

    # LEFT JOIN a reclamos + turnos/prestacion + eventos: el envio es polimorfico
    # (mig 72 + 98). El inner JOIN a reclamos excluia silenciosamente los pedidos
    # de contacto provenientes de encuestas de turno (y ahora de entradas).
    rows = (await db.execute(text(f"""
        SELECT rsp.id_encuesta_respuesta, rsp.id_envio AS id_encuesta_envio,
               rsp.clasificacion_inicial, rsp.rama_seguida,
               rsp.fecha_alta AS fecha_respuesta, rsp.atendida,
               ee.id_reclamo, r.nro_reclamo,
               ee.id_turno, ee.id_evento_reserva, ee.id_tramite, pl.tipo AS tipo,
               COALESCE(r.nro_reclamo, tp.nombre, ev.nombre, trm.numero_expediente) AS referencia,
               c.id_ciudadano, c.nombre AS ciudadano_nombre,
               c.apellido AS ciudadano_apellido, c.email AS ciudadano_email,
               c.telefono AS ciudadano_telefono
          FROM encuesta_respuesta rsp
          JOIN encuesta_envio ee   ON ee.id_encuesta_envio = rsp.id_envio
          JOIN encuesta_plantilla pl ON pl.id_encuesta_plantilla = ee.id_plantilla
          LEFT JOIN reclamos r     ON r.id_reclamo = ee.id_reclamo
          LEFT JOIN turnos t       ON t.id_turno = ee.id_turno
          LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
          LEFT JOIN evento_reservas evr ON evr.id_evento_reserva = ee.id_evento_reserva
          LEFT JOIN eventos ev     ON ev.id_evento = evr.id_evento
          LEFT JOIN tramite trm    ON trm.id_tramite = ee.id_tramite
          JOIN ciudadanos c        ON c.id_ciudadano = ee.id_ciudadano
         WHERE {where}
         ORDER BY rsp.fecha_alta ASC
         LIMIT :limit OFFSET :offset
    """), params)).fetchall()

    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return [RespuestaPendienteContactoOut.model_validate(r._mapping) for r in rows]


# ===========================================================================
# Dashboard
# ===========================================================================

@router.get("/dashboard/resumen", response_model=DashboardResumenOut)
async def dashboard_resumen(
    desde: Optional[date] = Query(None),
    hasta: Optional[date] = Query(None),
    id_area: Optional[int] = Query(None),
    tipo: Optional[Circuito] = Query(None, description="reclamos | turnos | tramites | entradas"),
    id_municipio: int = Depends(municipio_actual),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_supervisor(user)
    hasta = hasta or date.today()
    desde = desde or (hasta - timedelta(days=30))

    params: dict = {"mun": id_municipio, "desde": desde,
                    "hasta_excl": hasta + timedelta(days=1), "id_area": id_area,
                    "tipo": tipo}
    # filtro de area opcional, en los cuatro circuitos (JOIN_SUBAREA_ENVIO).
    join_area = ""
    cond_area = ""
    if id_area is not None:
        join_area = JOIN_SUBAREA_ENVIO
        cond_area = " AND s.id_area = :id_area"
    join_tipo, cond_tipo = _filtro_circuito(tipo)

    # total enviadas en el periodo (por fecha_envio)
    total_enviadas = (await db.execute(text(f"""
        SELECT COUNT(*)
          FROM encuesta_envio ee
          {join_tipo}
          {join_area}
         WHERE ee.activo = TRUE
           AND ee.id_municipio = :mun
           AND ee.fecha_envio >= :desde AND ee.fecha_envio < :hasta_excl
           {cond_area}
           {cond_tipo}
    """), params)).scalar() or 0

    # metricas de respuestas completadas en el periodo (por fecha de respuesta)
    agg = (await db.execute(text(f"""
        SELECT COUNT(*) AS total_completadas,
               COALESCE(AVG(rsp.clasificacion_inicial), 0) AS csat,
               COALESCE(SUM(CASE WHEN rsp.clasificacion_inicial <= 2 THEN 1 ELSE 0 END), 0) AS insat
          FROM encuesta_respuesta rsp
          JOIN encuesta_envio ee ON ee.id_encuesta_envio = rsp.id_envio
          {join_tipo}
          {join_area}
         WHERE rsp.activo = TRUE
           AND rsp.id_municipio = :mun
           AND rsp.fecha_alta >= :desde AND rsp.fecha_alta < :hasta_excl
           {cond_area}
           {cond_tipo}
    """), params)).fetchone()._mapping

    total_completadas = int(agg["total_completadas"])
    csat = round(float(agg["csat"]), 2) if total_completadas else 0.0
    insat = int(agg["insat"])
    tasa_resp = round(total_completadas * 100.0 / total_enviadas, 1) if total_enviadas else 0.0
    pct_insat = round(insat * 100.0 / total_completadas, 1) if total_completadas else 0.0

    # distribucion 1..5
    dist_rows = (await db.execute(text(f"""
        SELECT rsp.clasificacion_inicial AS clasificacion, COUNT(*) AS count
          FROM encuesta_respuesta rsp
          JOIN encuesta_envio ee ON ee.id_encuesta_envio = rsp.id_envio
          {join_tipo}
          {join_area}
         WHERE rsp.activo = TRUE
           AND rsp.id_municipio = :mun
           AND rsp.fecha_alta >= :desde AND rsp.fecha_alta < :hasta_excl
           {cond_area}
           {cond_tipo}
         GROUP BY rsp.clasificacion_inicial
    """), params)).fetchall()
    dist_map = {int(r._mapping["clasificacion"]): int(r._mapping["count"]) for r in dist_rows}
    distribucion = [
        DashboardDistribucionItem(clasificacion=i, count=dist_map.get(i, 0))
        for i in range(1, 6)
    ]

    # alertas de contacto pendientes (no acotadas al periodo: son una cola viva)
    alertas = (await db.execute(text(f"""
        SELECT COUNT(*) FROM encuesta_respuesta rsp
          JOIN encuesta_envio ee ON ee.id_encuesta_envio = rsp.id_envio
          {join_tipo}
         WHERE rsp.activo = TRUE AND rsp.solicita_contacto = TRUE AND rsp.atendida = FALSE
           AND rsp.id_municipio = :mun
           {cond_tipo}
    """), {"mun": id_municipio, "tipo": tipo})).scalar() or 0

    return DashboardResumenOut(
        periodo=DashboardPeriodoOut(desde=desde, hasta=hasta),
        csat_promedio=csat,
        tasa_respuesta_pct=tasa_resp,
        pct_insatisfechos=pct_insat,
        alertas_contacto_pendientes=int(alertas),
        total_enviadas=int(total_enviadas),
        total_completadas=total_completadas,
        distribucion=distribucion,
    )


@router.get("/dashboard/por-area", response_model=list[DashboardPorAreaItem])
async def dashboard_por_area(
    desde: Optional[date] = Query(None),
    hasta: Optional[date] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    tipo: Optional[Circuito] = Query(None, description="reclamos | turnos | tramites | entradas"),
    id_municipio: int = Depends(municipio_actual),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_supervisor(user)
    hasta = hasta or date.today()
    desde = desde or (hasta - timedelta(days=30))
    join_tipo, cond_tipo = _filtro_circuito(tipo)
    rows = (await db.execute(text(f"""
        SELECT a.id_area, a.nombre AS nombre_area,
               COUNT(*) AS total_respuestas,
               ROUND(AVG(rsp.clasificacion_inicial)::numeric, 2) AS csat_promedio
          FROM encuesta_respuesta rsp
          JOIN encuesta_envio ee ON ee.id_encuesta_envio = rsp.id_envio
          {join_tipo}
          {JOIN_SUBAREA_ENVIO}
          LEFT JOIN area a       ON a.id_area = s.id_area
         WHERE rsp.activo = TRUE
           AND rsp.id_municipio = :mun
           AND rsp.fecha_alta >= :desde AND rsp.fecha_alta < :hasta_excl
           {cond_tipo}
         GROUP BY a.id_area, a.nombre
         ORDER BY csat_promedio DESC NULLS LAST
         LIMIT :limit
    """), {"mun": id_municipio, "desde": desde, "tipo": tipo,
           "hasta_excl": hasta + timedelta(days=1), "limit": limit})).fetchall()
    return [
        DashboardPorAreaItem(
            id_area=r._mapping["id_area"],
            nombre_area=r._mapping["nombre_area"],
            total_respuestas=int(r._mapping["total_respuestas"]),
            csat_promedio=float(r._mapping["csat_promedio"] or 0),
        )
        for r in rows
    ]


@router.get("/dashboard/por-circuito", response_model=list[DashboardPorCircuitoItem])
async def dashboard_por_circuito(
    desde: Optional[date] = Query(None),
    hasta: Optional[date] = Query(None),
    id_municipio: int = Depends(municipio_actual),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Los cuatro circuitos siempre, aunque alguno no tenga envíos en el período. Mismos criterios de
    fecha que /dashboard/resumen: los envíos por fecha_envio y las respuestas por su fecha."""
    _require_supervisor(user)
    hasta = hasta or date.today()
    desde = desde or (hasta - timedelta(days=30))
    rows = (await db.execute(text("""
        WITH env AS (
            SELECT pl.tipo, COUNT(*) AS enviadas
              FROM encuesta_envio ee
              JOIN encuesta_plantilla pl ON pl.id_encuesta_plantilla = ee.id_plantilla
             WHERE ee.activo = TRUE AND ee.id_municipio = :mun
               AND ee.fecha_envio >= :desde AND ee.fecha_envio < :hasta_excl
             GROUP BY pl.tipo
        ), res AS (
            SELECT pl.tipo, COUNT(*) AS respuestas,
                   AVG(rsp.clasificacion_inicial) AS csat,
                   SUM(CASE WHEN rsp.clasificacion_inicial <= 2 THEN 1 ELSE 0 END) AS insat
              FROM encuesta_respuesta rsp
              JOIN encuesta_envio ee ON ee.id_encuesta_envio = rsp.id_envio
              JOIN encuesta_plantilla pl ON pl.id_encuesta_plantilla = ee.id_plantilla
             WHERE rsp.activo = TRUE AND rsp.id_municipio = :mun
               AND rsp.fecha_alta >= :desde AND rsp.fecha_alta < :hasta_excl
             GROUP BY pl.tipo
        )
        SELECT c.tipo, COALESCE(env.enviadas, 0) AS enviadas,
               COALESCE(res.respuestas, 0) AS respuestas,
               COALESCE(res.csat, 0) AS csat, COALESCE(res.insat, 0) AS insat
          FROM (VALUES (1, 'reclamos'), (2, 'turnos'), (3, 'tramites'), (4, 'entradas')) AS c(n, tipo)
          LEFT JOIN env ON env.tipo = c.tipo
          LEFT JOIN res ON res.tipo = c.tipo
         ORDER BY c.n
    """), {"mun": id_municipio, "desde": desde, "hasta_excl": hasta + timedelta(days=1)})).fetchall()
    salida: list[DashboardPorCircuitoItem] = []
    for r in rows:
        m = r._mapping
        enviadas, respuestas = int(m["enviadas"]), int(m["respuestas"])
        salida.append(DashboardPorCircuitoItem(
            tipo=m["tipo"],
            total_enviadas=enviadas,
            total_respuestas=respuestas,
            tasa_respuesta_pct=round(respuestas * 100.0 / enviadas, 1) if enviadas else 0.0,
            csat_promedio=round(float(m["csat"]), 2),
            pct_insatisfechos=round(int(m["insat"]) * 100.0 / respuestas, 1) if respuestas else 0.0,
        ))
    return salida


# Respuestas de la pregunta «¿La resolución fue lo que esperabas?» (rama neutra): no son motivos.
_VALORES_EXPECTATIVA = ("si", "parcialmente", "no")


@router.get("/dashboard/motivos", response_model=list[DashboardMotivoItem])
async def dashboard_motivos(
    desde: Optional[date] = Query(None),
    hasta: Optional[date] = Query(None),
    id_area: Optional[int] = Query(None),
    tipo: Optional[Circuito] = Query(None, description="reclamos | turnos | tramites | entradas"),
    id_municipio: int = Depends(municipio_actual),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Motivos elegidos en la pregunta de opción múltiple de cada rama: el principal problema
    (insatisfechos), qué faltó (neutrales) y qué destacan (satisfechos). Mismos filtros que
    /dashboard/resumen. Todos los valores de la plantilla aparecen, aunque nadie los eligió."""
    _require_supervisor(user)
    hasta = hasta or date.today()
    desde = desde or (hasta - timedelta(days=30))
    join_area, cond_area = ("", "")
    if id_area is not None:
        join_area, cond_area = JOIN_SUBAREA_ENVIO, " AND s.id_area = :id_area"
    cond_tipo = " AND pl.tipo = :tipo" if tipo else ""
    rows = (await db.execute(text(f"""
        WITH det AS (
            SELECT pr.rama, op.valor, pl.tipo
              FROM encuesta_respuesta_detalle d
              JOIN encuesta_respuesta rsp ON rsp.id_encuesta_respuesta = d.id_respuesta
              JOIN encuesta_envio ee      ON ee.id_encuesta_envio = rsp.id_envio
              JOIN encuesta_plantilla pl  ON pl.id_encuesta_plantilla = ee.id_plantilla
              JOIN encuesta_pregunta pr   ON pr.id_encuesta_pregunta = d.id_pregunta
              JOIN encuesta_opcion op     ON op.id_encuesta_opcion = d.id_opcion_seleccionada
              {join_area}
             WHERE d.activo AND rsp.activo AND rsp.id_municipio = :mun
               AND rsp.fecha_alta >= :desde AND rsp.fecha_alta < :hasta_excl
               AND pr.tipo = 'multiple' AND op.valor <> ALL(CAST(:expectativa AS text[]))
               {cond_area}
               {cond_tipo}
        ), cat AS (
            SELECT DISTINCT ON (pr.rama, op.valor) pr.rama, op.valor, op.texto, op.orden
              FROM encuesta_opcion op
              JOIN encuesta_pregunta pr  ON pr.id_encuesta_pregunta = op.id_pregunta
              JOIN encuesta_plantilla pl ON pl.id_encuesta_plantilla = pr.id_plantilla
             WHERE pl.id_municipio = :mun AND pl.activo AND pr.activo AND op.activo
               AND pr.tipo = 'multiple' AND op.valor <> ALL(CAST(:expectativa AS text[]))
             ORDER BY pr.rama, op.valor, (pl.tipo = COALESCE(CAST(:tipo AS text), 'reclamos')) DESC, op.orden
        )
        SELECT cat.rama, cat.valor, cat.texto AS etiqueta, cat.orden,
               COUNT(det.valor) AS total,
               COUNT(det.valor) FILTER (WHERE det.tipo = 'reclamos') AS reclamos,
               COUNT(det.valor) FILTER (WHERE det.tipo = 'turnos')   AS turnos,
               COUNT(det.valor) FILTER (WHERE det.tipo = 'tramites') AS tramites,
               COUNT(det.valor) FILTER (WHERE det.tipo = 'entradas') AS entradas
          FROM cat
          LEFT JOIN det ON det.rama = cat.rama AND det.valor = cat.valor
         GROUP BY cat.rama, cat.valor, cat.texto, cat.orden
    """), {"mun": id_municipio, "desde": desde, "hasta_excl": hasta + timedelta(days=1),
           "id_area": id_area, "tipo": tipo, "expectativa": list(_VALORES_EXPECTATIVA)})).fetchall()

    por_rama: dict[str, int] = {}
    for r in rows:
        por_rama[r.rama] = por_rama.get(r.rama, 0) + int(r.total)
    orden_rama = {"insatisfechos": 0, "neutrales": 1, "satisfechos": 2}
    # Dentro de cada rama, el más elegido primero; «otro» al final; a igual cantidad, el orden
    # de la plantilla.
    filas = sorted(rows, key=lambda r: (orden_rama.get(r.rama, 9), r.valor == "otro", -int(r.total), r.orden))
    return [
        DashboardMotivoItem(
            rama=r.rama, valor=r.valor, etiqueta=r.etiqueta, total=int(r.total),
            pct=round(int(r.total) * 100.0 / por_rama[r.rama], 1) if por_rama.get(r.rama) else 0.0,
            reclamos=int(r.reclamos), turnos=int(r.turnos),
            tramites=int(r.tramites), entradas=int(r.entradas),
        )
        for r in filas
    ]


@router.get("/dashboard/evolucion", response_model=list[DashboardEvolucionItem])
async def dashboard_evolucion(
    meses: int = Query(6, ge=1, le=24),
    tipo: Optional[Circuito] = Query(None, description="reclamos | turnos | tramites | entradas"),
    id_municipio: int = Depends(municipio_actual),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_supervisor(user)
    join_tipo, cond_tipo = _filtro_circuito(tipo)
    rows = (await db.execute(text(f"""
        SELECT TO_CHAR(rsp.fecha_alta, 'YYYY-MM') AS anio_mes,
               ROUND(AVG(rsp.clasificacion_inicial)::numeric, 2) AS csat_promedio,
               COUNT(*) AS total_respuestas
          FROM encuesta_respuesta rsp
          JOIN encuesta_envio ee ON ee.id_encuesta_envio = rsp.id_envio
          {join_tipo}
         WHERE rsp.activo = TRUE
           AND rsp.id_municipio = :mun
           AND rsp.fecha_alta >= date_trunc('month', NOW()) - make_interval(months => :meses)
           {cond_tipo}
         GROUP BY TO_CHAR(rsp.fecha_alta, 'YYYY-MM')
         ORDER BY anio_mes ASC
    """), {"mun": id_municipio, "meses": meses, "tipo": tipo})).fetchall()
    return [
        DashboardEvolucionItem(
            anio_mes=r._mapping["anio_mes"],
            csat_promedio=float(r._mapping["csat_promedio"] or 0),
            total_respuestas=int(r._mapping["total_respuestas"]),
        )
        for r in rows
    ]


@router.get("/dashboard/comentarios", response_model=list[DashboardComentarioItem])
async def dashboard_comentarios(
    response: Response,
    clasificacion: Optional[int] = Query(None, ge=1, le=5),
    tipo: Optional[Circuito] = Query(None, description="reclamos | turnos | tramites | entradas"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    id_municipio: int = Depends(municipio_actual),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_supervisor(user)
    # El comentario es el detalle de la pregunta texto_libre (P8).
    conds = [
        "p.tipo = 'texto_libre'",
        "d.valor_texto IS NOT NULL",
        "d.valor_texto <> ''",
        "rsp.activo = TRUE",
        "rsp.id_municipio = :mun",
    ]
    params: dict = {"mun": id_municipio, "limit": limit, "offset": offset, "tipo": tipo}
    if clasificacion is not None:
        conds.append("rsp.clasificacion_inicial = :clf"); params["clf"] = clasificacion
    where = " AND ".join(conds)
    join_tipo, cond_tipo = _filtro_circuito(tipo)
    joins = f"""
          JOIN encuesta_pregunta p  ON p.id_encuesta_pregunta = d.id_pregunta
          JOIN encuesta_respuesta rsp ON rsp.id_encuesta_respuesta = d.id_respuesta
          JOIN encuesta_envio ee ON ee.id_encuesta_envio = rsp.id_envio
          {join_tipo}
    """

    total = (await db.execute(text(f"""
        SELECT COUNT(*)
          FROM encuesta_respuesta_detalle d
          {joins}
         WHERE {where} {cond_tipo}
    """), params)).scalar() or 0

    rows = (await db.execute(text(f"""
        SELECT rsp.id_envio AS id_envio, rsp.fecha_alta AS fecha_respuesta,
               rsp.clasificacion_inicial, d.valor_texto AS comentario
          FROM encuesta_respuesta_detalle d
          {joins}
         WHERE {where} {cond_tipo}
         ORDER BY rsp.fecha_alta DESC
         LIMIT :limit OFFSET :offset
    """), params)).fetchall()

    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return [
        DashboardComentarioItem(
            id_envio=int(r._mapping["id_envio"]),
            fecha_respuesta=r._mapping["fecha_respuesta"],
            clasificacion_inicial=int(r._mapping["clasificacion_inicial"]),
            comentario=r._mapping["comentario"],
        )
        for r in rows
    ]


# ===========================================================================
# Acciones
# ===========================================================================

@router.post("/disparar", status_code=201, response_model=EncuestaEnvioOut)
async def disparar_encuesta(
    body: DispararEncuestaIn,
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    # Exactamente uno de los tres (mig 72 + 98: reclamo XOR turno XOR entrada).
    provistos = [x for x in (body.id_reclamo, body.id_turno, body.id_evento_reserva, body.id_tramite)
                 if x is not None]
    if len(provistos) != 1:
        raise HTTPException(
            422, "Indicá exactamente uno: id_reclamo, id_turno, id_evento_reserva o id_tramite")
    # El origen tiene que ser del municipio de la request (R4, IT-01).
    tabla, pk, valor, nombre = (
        ("reclamos", "id_reclamo", body.id_reclamo, "Reclamo") if body.id_reclamo is not None else
        ("turnos", "id_turno", body.id_turno, "Turno") if body.id_turno is not None else
        ("tramite", "id_tramite", body.id_tramite, "Trámite") if body.id_tramite is not None else
        ("evento_reservas", "id_evento_reserva", body.id_evento_reserva, "Reserva"))
    if not await db.scalar(text(f"SELECT 1 FROM {tabla} WHERE {pk} = :v AND id_municipio = :m"),
                           {"v": valor, "m": id_municipio}):
        raise HTTPException(422, f"{nombre} inexistente")

    if body.id_reclamo is not None:
        envio, motivo = await svc.crear_envio_para_reclamo(db, body.id_reclamo)
    elif body.id_turno is not None:
        envio, motivo = await svc.crear_envio_para_turno(db, body.id_turno)
    elif body.id_tramite is not None:
        envio, motivo = await svc.crear_envio_para_tramite(db, body.id_tramite)
    else:
        envio, motivo = await svc.crear_envio_para_entrada(db, body.id_evento_reserva)
    if envio is None:
        # 422 con el motivo concreto. MOTIVO_ERROR -> 500.
        if motivo == svc.MOTIVO_ERROR:
            raise HTTPException(500, motivo)
        raise HTTPException(422, motivo)
    # crear_envio_* devuelve solo algunas columnas (RETURNING acotado);
    # releer la fila completa (con tipo + referencia) para el response.
    row = (await db.execute(text("""
        SELECT ee.id_encuesta_envio, ee.id_plantilla, ee.id_ciudadano, ee.id_reclamo,
               ee.id_turno, ee.id_evento_reserva, ee.id_tramite, ee.token_unico,
               ee.email_destino_snapshot, ee.fecha_envio,
               ee.fecha_apertura, ee.fecha_completada, ee.fecha_expiracion, ee.estado,
               ee.intentos_envio, ee.ultimo_error_envio, ee.activo, ee.fecha_alta,
               ee.fecha_modificacion,
               pl.tipo AS tipo,
               r.nro_reclamo AS nro_reclamo,
               COALESCE(r.nro_reclamo, tp.nombre, ev.nombre, trm.numero_expediente) AS referencia
          FROM encuesta_envio ee
          JOIN encuesta_plantilla pl   ON pl.id_encuesta_plantilla = ee.id_plantilla
          LEFT JOIN reclamos r         ON r.id_reclamo = ee.id_reclamo
          LEFT JOIN turnos t           ON t.id_turno = ee.id_turno
          LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
          LEFT JOIN evento_reservas evr ON evr.id_evento_reserva = ee.id_evento_reserva
          LEFT JOIN eventos ev         ON ev.id_evento = evr.id_evento
          LEFT JOIN tramite trm        ON trm.id_tramite = ee.id_tramite
         WHERE ee.id_encuesta_envio = :id
    """), {"id": envio["id_encuesta_envio"]})).fetchone()
    return EncuestaEnvioOut.model_validate(row._mapping)


@router.patch("/respuestas/{id_respuesta}/atender", response_model=EncuestaRespuestaOut)
async def atender_respuesta(
    id_respuesta: int,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    if user.get("nivel_acceso", 99) > 2:
        raise HTTPException(403, "Solo Admin o Supervisor pueden marcar una respuesta como atendida")

    # Fuera de su alcance (otra gestión u otro circuito) responde como inexistente.
    sub = await _alcance_contacto(db, user, id_municipio)
    filtro = "" if sub is None else " AND " + _COND_CONTACTO_GESTION
    resp = (await db.execute(text(f"""
        SELECT id_encuesta_respuesta, atendida, solicita_contacto
          FROM encuesta_respuesta rsp
         WHERE id_encuesta_respuesta = :id AND activo = TRUE AND id_municipio = :m{filtro}
         LIMIT 1
    """), {"id": id_respuesta, "m": id_municipio, **({} if sub is None else {"sub_alc": sub})})).fetchone()
    if resp is None:
        raise HTTPException(404, "Respuesta no encontrada")
    if resp._mapping["atendida"]:
        raise HTTPException(422, "Ya marcada como atendida")

    await db.execute(text("""
        UPDATE encuesta_respuesta
           SET atendida = TRUE, atendida_por = :uid, fecha_atendida = NOW(),
               fecha_modificacion = NOW()
         WHERE id_encuesta_respuesta = :id
    """), {"id": id_respuesta, "uid": user["id_usuario"]})
    await db.commit()

    row = (await db.execute(text("""
        SELECT id_encuesta_respuesta, id_envio, clasificacion_inicial, rama_seguida,
               tiempo_completado_seg, solicita_contacto, ip_origen, atendida,
               atendida_por, fecha_atendida, activo, fecha_alta, fecha_modificacion
          FROM encuesta_respuesta WHERE id_encuesta_respuesta = :id
    """), {"id": id_respuesta})).fetchone()
    return EncuestaRespuestaOut.model_validate(row._mapping)


# ===========================================================================
# Dispatcher (fase 2E) — llamado por cron (GitHub Actions)
# ===========================================================================

@dispatcher_router.post(
    "/dispatcher/ejecutar",
    summary="Procesa envíos pendientes y expiraciones de encuestas",
    description="Endpoint llamado por cron. Auth via header X-Dispatcher-Token (no JWT — es máquina).",
)
async def ejecutar_dispatcher(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Procesa la cola de encuestas:
      1. Envíos 'pendiente' con fecha_alta < NOW() - 24h → envía email.
      2. Envíos 'enviada'/'abierta' con fecha_expiracion < NOW() → marca 'expirada'.
    Típicamente cada hora por GitHub Actions.
    """
    expected = settings.DISPATCHER_TOKEN
    if not expected:
        # Token no configurado en el entorno → endpoint deshabilitado (no abrir sin auth).
        raise HTTPException(503, "Dispatcher no configurado")

    token = request.headers.get("X-Dispatcher-Token", "")
    if not stdlib_secrets.compare_digest(token, expected):
        logger.warning("Dispatcher: acceso no autorizado desde IP %s", get_real_ip(request))
        raise HTTPException(401, "No autorizado")

    try:
        # Por municipio (IT-01): cada uno con sus envios; un fallo no frena a los demas.
        async def _uno(id_m: int) -> dict:
            # Sin el módulo encuestas habilitado (IT-01 F4), el municipio no se procesa.
            from app.services.municipios.modulos import modulo_esta_habilitado
            if not await modulo_esta_habilitado(db, id_m, "encuestas"):
                return {"omitido": "módulo encuestas deshabilitado"}
            envios = await svc.procesar_envios_pendientes(db, id_municipio=id_m, limite=50)
            return {"envios": envios, "expirados": await svc.expirar_envios_vencidos(db, id_municipio=id_m)}

        por_municipio = await por_cada_municipio(db, "Dispatcher encuestas", _uno)
        resultado_envios = {"procesados": 0, "exitosos": 0, "fallidos": 0}
        cantidad_expirados = 0
        for r in por_municipio.values():
            for k in resultado_envios:
                resultado_envios[k] += r.get("envios", {}).get(k, 0)
            cantidad_expirados += r.get("expirados", 0)
        logger.info(
            "Dispatcher OK: procesados=%s exitosos=%s fallidos=%s expirados=%s municipios=%s",
            resultado_envios.get("procesados", 0),
            resultado_envios.get("exitosos", 0),
            resultado_envios.get("fallidos", 0),
            cantidad_expirados,
            len(por_municipio),
        )
        return {
            "envios": resultado_envios,
            "expirados": cantidad_expirados,
            "por_municipio": por_municipio,
            **await resumen_municipios(db, por_municipio),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Dispatcher: error inesperado")
        raise HTTPException(500, "Error procesando dispatcher")
