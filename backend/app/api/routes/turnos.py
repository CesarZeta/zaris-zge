"""
ZARIS API - Router del modulo Turnos (mig 45, replanteado en mig 71).

Una PRESTACION (tipo_prestacion) define el recurso fijo (un agente O un lugar
de atencion), su duracion y su clase (atencion | reserva_espacio). Un turno
reserva un bloque de la disponibilidad efectiva de ese recurso para un
ciudadano. Estados: reservado -> cumplido | cancelado.

Al crear el turno, el backend resuelve el recurso DESDE LA PRESTACION y lo
COPIA al turno (turnos.id_agente / turnos.id_espacio, mig 70), de modo que el
turno queda autocontenido aunque la prestacion cambie de recurso despues.

Cada turno mantiene una fila espejo en `ocupaciones` (tipo='turno') para que
aparezca en la grilla del modulo Agenda. El backend sincroniza ambas tablas:
  - crear turno    -> INSERT turno + INSERT ocupacion espejo
  - cumplir turno  -> UPDATE turno.estado (la ocupacion espejo se mantiene)
  - cancelar turno -> UPDATE turno.estado + soft-delete de la ocupacion espejo
  - reprogramar    -> UPDATE turno + UPDATE ocupacion espejo

Permisos:
  - Gestion de turnos (crear/reprogramar/cumplir/cancelar): nivel 1-3.
  - ABM de prestaciones (crear/editar/baja): nivel 1-2 (supervisor/admin).
  - Lectura (catalogo + turnos): cualquier nivel autenticado.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta
from typing import Any, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response, status

from app.services.municipios.modulos import modulo_habilitado
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


def _error_integridad_turno(e: IntegrityError) -> HTTPException:
    """El único de horario (uq_turnos_slot_*) es «horario tomado» (409); cualquier otra violación de
    integridad es un dato inválido (422 con el motivo), no un choque de horario (guía de arranque, R6)."""
    restriccion = getattr(getattr(e.orig, "__cause__", None), "constraint_name", None) or ""
    if restriccion.startswith("uq_turnos_slot") or "uq_turnos_slot" in str(e.orig):
        return HTTPException(409, "El horario acaba de ser tomado por otra reserva")
    return HTTPException(422, f"No se pudo guardar el turno: dato inválido ({restriccion or 'integridad'})")
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_db
from app.core.municipio import municipio_actual
from app.schemas.turnos import (
    CancelarIn,
    MesaUbicacionOut,
    TipoPrestacionCreate,
    TipoPrestacionOut,
    TipoPrestacionUpdate,
    TurnoAtencionOut,
    TurnoAusenteIn,
    GuardiaAtencionOut,
    GuardiaAtenderIn,
    GuardiaAusenteIn,
    HistoriaClinicaOut,
    HistoriaClinicaPermisoOut,
    TurnoCreate,
    TurnoCumplir,
    TurnoLlamarIn,
    TurnoOut,
    TurnoUpdate,
    UbicacionTurnosOut,
)
from app.services.agenda import (
    advisory_lock_tx,
    disponibilidad_efectiva,
    disponibilidad_efectiva_batch,
    turnos_respeta_disponibilidad,
)
from app.utils.fechas import ahora_local, hoy_local
from app.utils.orden import clausula_orden, descripcion_orden
from app.services.guardia import (
    SELECT_ATENCION, atencion_out as guardia_atencion_out, espacio_guardia,
    id_espacio_guardia, registrar_log_evento,
)
from app.services.historia_clinica import (
    CONTEXTOS, DETALLE_403, SQL_CIUDADANO, SQL_HISTORIA,
    gestion_es_salud, permiso_historia_clinica, registrar_acceso,
)
from app.middleware.rate_limit import check_rate_limit
from app.utils.request_helpers import get_real_ip
from app.services import encuestas_service
from app.services.avisos_turnos import avisar_turno
from app.services import confirmacion_turnos as conf
from app.api.routes._confirmacion_http import error_estado
from app.services.cuenta_vecino import exigir_cuenta_vecino
from app.services.accesos_super import registrar_acceso_super


router = APIRouter(prefix="/api/v1/turnos", tags=["turnos"])


def _require_gestion(user: dict) -> None:
    """Nivel 1-4 puede gestionar turnos (mig 92: 4=Gestión, agente que atiende).
    Nivel 5 (consultor) solo lee."""
    if int(user.get("nivel_acceso", 99)) > 4:
        raise HTTPException(403, "Permiso insuficiente (requiere nivel <= 4)")


def _require_supervisor(user: dict) -> None:
    """Nivel 1-2 (admin/supervisor) puede gestionar el catalogo de prestaciones."""
    if int(user.get("nivel_acceso", 99)) > 2:
        raise HTTPException(403, "Permiso insuficiente (requiere nivel <= 2)")


async def _scope_turnos_para_usuario(db: AsyncSession, user: dict) -> Optional[dict[str, Any]]:
    """Resuelve el alcance de visibilidad de turnos del usuario.

    - Nivel <= 2 (admin/supervisor): None -> ve TODOS los turnos.
    - Nivel 3-4 (operador/consultor): dict con su id_agente + id_subarea.
      Solo ve los turnos donde es el agente involucrado, o los de un lugar de
      atencion (espacio) de su misma subarea. Si el usuario no esta vinculado a
      un agente, queda con id_agente=-1 y id_subarea=None (no ve nada propio).
    """
    if int(user.get("nivel_acceso", 99)) <= 2:
        return None
    row = (await db.execute(text(
        "SELECT id_agente, id_subarea FROM agentes WHERE id_usuario = :u AND activo = TRUE LIMIT 1"
    ), {"u": user["id_usuario"]})).mappings().first()
    if not row:
        return {"id_agente": -1, "id_subarea": None}
    return {"id_agente": row["id_agente"], "id_subarea": row["id_subarea"]}


# =============================================================================
# Helpers de prestaciones
# =============================================================================
_PRESTACION_SELECT = """
    SELECT tp.id_tipo_prestacion, tp.nombre, tp.descripcion, tp.clase,
           tp.duracion_min, tp.tipo_recurso, tp.id_agente, tp.id_espacio,
           CASE WHEN tp.tipo_recurso = 'espacio' THEN e.nombre
                ELSE COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') END AS recurso_nombre,
           tp.id_espacio_ubicacion, eu.nombre AS ubicacion_nombre,
           tp.id_subarea, sa.nombre AS subarea_nombre,
           ar.id_area, ar.nombre AS area_nombre,
           tp.registra_atencion, tp.activo
    FROM tipo_prestacion tp
    LEFT JOIN agentes         a  ON a.id_agente   = tp.id_agente
    LEFT JOIN espacios_agenda e  ON e.id_espacio  = tp.id_espacio
    LEFT JOIN espacios_agenda eu ON eu.id_espacio = tp.id_espacio_ubicacion
    LEFT JOIN subarea         sa ON sa.id_subarea = tp.id_subarea
    LEFT JOIN area            ar ON ar.id_area    = sa.id_area
"""


def _resolver_ubicacion_payload(payload: Any) -> Optional[int]:
    """Ubicacion de la prestacion (mig 103): la explicita del payload o, si el
    recurso es un espacio, ese mismo espacio (la ubicacion es obvia)."""
    if payload.id_espacio_ubicacion is not None:
        return int(payload.id_espacio_ubicacion)
    if payload.tipo_recurso == "espacio" and payload.id_espacio is not None:
        return int(payload.id_espacio)
    return None


async def _prestacion_out(db: AsyncSession, id_prestacion: int, id_municipio: int) -> Optional[dict[str, Any]]:
    row = (await db.execute(text(_PRESTACION_SELECT + " WHERE tp.id_tipo_prestacion = :id AND tp.id_municipio = :m"),
                            {"id": id_prestacion, "m": id_municipio})).mappings().first()
    return dict(row) if row else None


async def _validar_recurso_activo(db: AsyncSession, tipo_recurso: str, id_recurso: int, id_municipio: int) -> None:
    if tipo_recurso == "agente":
        ok = (await db.execute(text(
            "SELECT 1 FROM agentes WHERE id_agente = :id AND activo = TRUE AND id_municipio = :m"
        ), {"id": id_recurso, "m": id_municipio})).first()
        if not ok:
            raise HTTPException(404, "Agente no encontrado o inactivo")
    else:
        ok = (await db.execute(text(
            "SELECT 1 FROM espacios_agenda WHERE id_espacio = :id AND activo = TRUE AND id_municipio = :m"
        ), {"id": id_recurso, "m": id_municipio})).first()
        if not ok:
            raise HTTPException(404, "Espacio no encontrado o inactivo")


# =============================================================================
# CRUD prestaciones (catalogo)
# =============================================================================
@router.get("/prestaciones", response_model=list[TipoPrestacionOut])
async def listar_prestaciones(
    clase: Optional[str] = Query(None, description="atencion|reserva_espacio"),
    q: Optional[str] = Query(None, description="Texto libre sobre nombre"),
    db: AsyncSession = Depends(get_db),
    _user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    where = ["tp.activo = TRUE", "tp.id_municipio = :m"]
    params: dict[str, Any] = {"m": id_municipio}
    if clase:
        where.append("tp.clase = :c"); params["c"] = clase
    if q:
        where.append("tp.nombre ILIKE :q"); params["q"] = f"%{q}%"
    rows = (await db.execute(text(
        _PRESTACION_SELECT + f" WHERE {' AND '.join(where)} ORDER BY tp.nombre"
    ), params)).mappings().all()
    return [dict(r) for r in rows]


@router.get("/prestaciones/{id_prestacion}", response_model=TipoPrestacionOut)
async def detalle_prestacion(
    id_prestacion: int,
    db: AsyncSession = Depends(get_db),
    _user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    out = await _prestacion_out(db, id_prestacion, id_municipio)
    if out is None:
        raise HTTPException(404, "Prestación no encontrada")
    return out


async def _validar_subarea(db: AsyncSession, id_subarea: Optional[int], id_municipio: int) -> None:
    """422 si la subárea del body es de otro municipio o no existe (R4, IT-01)."""
    if id_subarea is not None and not await db.scalar(text(
        "SELECT 1 FROM subarea WHERE id_subarea = :s AND id_municipio = :m"
    ), {"s": id_subarea, "m": id_municipio}):
        raise HTTPException(422, "Subárea inexistente")


async def _registra_atencion_efectivo(db: AsyncSession, payload: Any, id_ubicacion: Optional[int],
                                      id_municipio: int) -> bool:
    """registra_atencion que se persiste: solo clase 'atencion', y FORZADO en las
    prestaciones de la gestion Salud (2026-10-10). Sin esto, lo que el profesional
    anotaba al cumplir iba a turnos.observaciones, que ve cualquiera con alcance
    al turno y el vecino en su app; con la marca, va a turno_atencion (guard HC)."""
    if payload.clase != "atencion":
        return False
    return bool(payload.registra_atencion) or await gestion_es_salud(
        db, payload.id_subarea, id_ubicacion, id_municipio=id_municipio)


@router.post("/prestaciones", response_model=TipoPrestacionOut, status_code=201)
async def crear_prestacion(
    payload: TipoPrestacionCreate,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    _require_supervisor(user)
    id_recurso = payload.id_agente if payload.tipo_recurso == "agente" else payload.id_espacio
    await _validar_recurso_activo(db, payload.tipo_recurso, int(id_recurso), id_municipio)  # type: ignore[arg-type]
    id_ubicacion = _resolver_ubicacion_payload(payload)
    # Regla de negocio (Cesar 2026-09-01): toda prestacion declara DONDE se
    # atiende — el enfoque del modulo es ubicacion-primero.
    if id_ubicacion is None:
        raise HTTPException(422, "La prestación debe declarar su ubicación de atención (donde se atiende)")
    await _validar_recurso_activo(db, "espacio", id_ubicacion, id_municipio)
    await _validar_subarea(db, payload.id_subarea, id_municipio)
    id_prestacion = await db.scalar(text("""
        INSERT INTO tipo_prestacion (
            nombre, descripcion, clase, duracion_min, tipo_recurso,
            id_agente, id_espacio, id_espacio_ubicacion,
            id_municipio, id_subarea, registra_atencion,
            id_usuario_alta, id_usuario_modificacion
        ) VALUES (
            :nom, :desc, :clase, :dur, :tr, :ia, :ie, :iu, :mun, :isa, :reg, :uid, :uid
        ) RETURNING id_tipo_prestacion
    """), {
        "nom": payload.nombre, "desc": payload.descripcion, "clase": payload.clase,
        "dur": payload.duracion_min, "tr": payload.tipo_recurso,
        "ia": payload.id_agente, "ie": payload.id_espacio, "iu": id_ubicacion,
        "mun": id_municipio, "isa": payload.id_subarea,
        "reg": await _registra_atencion_efectivo(db, payload, id_ubicacion, id_municipio),
        "uid": user["id_usuario"],
    })
    await db.commit()
    out = await _prestacion_out(db, int(id_prestacion), id_municipio)
    if out is None:
        raise HTTPException(500, "Prestación creada pero no se pudo releer")
    return out


@router.put("/prestaciones/{id_prestacion}", response_model=TipoPrestacionOut)
async def editar_prestacion(
    id_prestacion: int,
    payload: TipoPrestacionUpdate,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    _require_supervisor(user)
    existe = (await db.execute(text(
        "SELECT 1 FROM tipo_prestacion WHERE id_tipo_prestacion = :id AND activo = TRUE AND id_municipio = :m"
    ), {"id": id_prestacion, "m": id_municipio})).first()
    if not existe:
        raise HTTPException(404, "Prestación no encontrada")
    id_recurso = payload.id_agente if payload.tipo_recurso == "agente" else payload.id_espacio
    await _validar_recurso_activo(db, payload.tipo_recurso, int(id_recurso), id_municipio)  # type: ignore[arg-type]
    id_ubicacion = _resolver_ubicacion_payload(payload)
    # Regla de negocio (Cesar 2026-09-01): ubicacion obligatoria (ver crear).
    if id_ubicacion is None:
        raise HTTPException(422, "La prestación debe declarar su ubicación de atención (donde se atiende)")
    await _validar_recurso_activo(db, "espacio", id_ubicacion, id_municipio)
    await _validar_subarea(db, payload.id_subarea, id_municipio)
    await db.execute(text("""
        UPDATE tipo_prestacion SET
            nombre = :nom, descripcion = :desc, clase = :clase, duracion_min = :dur,
            tipo_recurso = :tr, id_agente = :ia, id_espacio = :ie,
            id_espacio_ubicacion = :iu, id_subarea = :isa,
            registra_atencion = :reg,
            fecha_modificacion = NOW(), id_usuario_modificacion = :uid
        WHERE id_tipo_prestacion = :id
    """), {
        "id": id_prestacion, "nom": payload.nombre, "desc": payload.descripcion,
        "clase": payload.clase, "dur": payload.duracion_min, "tr": payload.tipo_recurso,
        "ia": payload.id_agente, "ie": payload.id_espacio, "iu": id_ubicacion,
        "isa": payload.id_subarea,
        "reg": await _registra_atencion_efectivo(db, payload, id_ubicacion, id_municipio),
        "uid": user["id_usuario"],
    })
    await db.commit()
    out = await _prestacion_out(db, id_prestacion, id_municipio)
    return out  # type: ignore


@router.delete("/prestaciones/{id_prestacion}", status_code=204)
async def baja_prestacion(
    id_prestacion: int,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    _require_supervisor(user)
    res = await db.execute(text("""
        UPDATE tipo_prestacion
        SET activo = FALSE, fecha_modificacion = NOW(), id_usuario_modificacion = :uid
        WHERE id_tipo_prestacion = :id AND activo = TRUE AND id_municipio = :m
    """), {"id": id_prestacion, "uid": user["id_usuario"], "m": id_municipio})
    if res.rowcount == 0:
        raise HTTPException(404, "Prestación no encontrada")
    await db.commit()
    return Response(status_code=204)


# =============================================================================
# Helper de turnos
# =============================================================================
async def _turno_to_out(db: AsyncSession, id_turno: int, id_municipio: int) -> Optional[dict[str, Any]]:
    row = (await db.execute(text(f"""
        SELECT t.id_turno, t.id_ciudadano,
               COALESCE(c.apellido, '') || ', ' || COALESCE(c.nombre, '') AS ciudadano_nombre,
               c.doc_nro AS ciudadano_dni,
               t.id_agente,
               CASE WHEN t.id_agente IS NOT NULL
                    THEN COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') END AS agente_nombre,
               t.id_espacio, e.nombre AS espacio_nombre,
               CASE WHEN t.id_espacio IS NOT NULL THEN 'espacio' ELSE 'agente' END AS recurso_tipo,
               CASE WHEN t.id_espacio IS NOT NULL THEN e.nombre
                    ELSE COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') END AS recurso_nombre,
               t.id_espacio_ubicacion, eu.nombre AS ubicacion_nombre,
               t.id_tipo_prestacion, tp.nombre AS prestacion_nombre, tp.clase AS prestacion_clase,
               tp.registra_atencion,
               pa.id_area AS prestacion_id_area, pa.nombre AS prestacion_area_nombre,
               t.id_ocupacion, t.fecha, t.hora_inicio, t.hora_fin, t.estado,
               t.observaciones, t.activo, t.id_municipio, t.id_subarea,
               -- Colero (mig 105): numero visible + rastro del ultimo llamado.
               -- El log es append-only, asi que "ultimo" = el mas reciente.
               t.numero_diario,
               ll.llamado_en AS ultimo_llamado_en,
               ll.puesto     AS ultimo_llamado_puesto,
               COALESCE(ll.cant, 0) AS cant_llamados,
               {_COLUMNAS_CONFIRMACION},
               t.fecha_alta, t.fecha_modificacion
        FROM turnos t
        LEFT JOIN LATERAL (
            SELECT l.llamado_en, l.puesto,
                   COUNT(*) OVER () AS cant
              FROM turno_llamado l
             WHERE l.id_turno = t.id_turno AND l.activo = TRUE
             ORDER BY l.llamado_en DESC
             LIMIT 1
        ) ll ON TRUE
        LEFT JOIN ciudadanos      c  ON c.id_ciudadano        = t.id_ciudadano
        LEFT JOIN agentes         a  ON a.id_agente           = t.id_agente
        LEFT JOIN espacios_agenda e  ON e.id_espacio          = t.id_espacio
        LEFT JOIN espacios_agenda eu ON eu.id_espacio         = t.id_espacio_ubicacion
        LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
        LEFT JOIN subarea         ps ON ps.id_subarea         = tp.id_subarea
        LEFT JOIN area            pa ON pa.id_area            = ps.id_area
        WHERE t.id_turno = :id AND t.id_municipio = :m
    """), {"id": id_turno, "m": id_municipio})).mappings().first()
    return _con_confirmacion(dict(row)) if row else None


# Confirmación (mig 149): columnas que leen las salidas del backoffice (el motivo es interno, solo acá)
# y si al vecino se le pide confirmación (cuenta activada; si no, «No requiere»).
_COLUMNAS_CONFIRMACION = ("t.confirmacion_pedida_en, t.confirmado_en, t.causa_cancelacion, "
                          "t.motivo_cancelacion, " + conf.sql_pide_confirmacion("t.id_ciudadano"))


def _con_confirmacion(d: dict[str, Any]) -> dict[str, Any]:
    """Suma los campos de confirmación (vencimiento incluido) con el helper único del servicio."""
    d.update(conf.confirmacion_turno(d, backoffice=True))
    return d


# =============================================================================
# CRUD turnos
# =============================================================================
# Columnas ordenables del listado (§23; lista cerrada). El listado tiene tope
# (limit), así que el orden lo resuelve el SQL y no la pantalla.
_ORDEN_TURNOS = {
    "fecha": ("t.fecha", "t.hora_inicio"),
    "ciudadano": "lower(COALESCE(c.apellido, '') || ' ' || COALESCE(c.nombre, ''))",
    "atiende": """lower(CASE WHEN t.id_espacio IS NOT NULL THEN e.nombre
                        ELSE COALESCE(a.apellido, '') || ' ' || COALESCE(a.nombre, '') END)""",
    "prestacion": "lower(tp.nombre)",
    # Orden del ciclo de vida, no alfabético.
    "estado": """CASE t.estado WHEN 'reservado' THEN 1 WHEN 'llamado' THEN 2 WHEN 'cumplido' THEN 3
                               WHEN 'ausente' THEN 4 WHEN 'cancelado' THEN 5 END""",
}


@router.get("", response_model=list[TurnoOut])
async def listar_turnos(
    response: Response,
    estado: Optional[str] = Query(None, description="reservado|llamado|cumplido|ausente|cancelado"),
    id_agente: Optional[int] = None,
    id_espacio: Optional[int] = None,
    id_espacio_ubicacion: Optional[int] = Query(None, description="Ubicación de atención (mig 103)"),
    id_ciudadano: Optional[int] = None,
    id_tipo_prestacion: Optional[int] = None,
    fecha_desde: Optional[date] = None,
    fecha_hasta: Optional[date] = None,
    orden: Optional[str] = Query(None, description=descripcion_orden(_ORDEN_TURNOS, "fecha, la más nueva primero")),
    dir: str = Query("asc", pattern="^(asc|desc)$"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    orden_sql = clausula_orden(orden, dir, _ORDEN_TURNOS, desempate="t.id_turno",
                               por_defecto="t.fecha DESC, t.hora_inicio, t.id_turno")
    where = ["t.activo = TRUE", "t.id_municipio = :m"]
    params: dict[str, Any] = {"m": id_municipio}

    # Scope por nivel: el operador solo ve sus turnos + los de lugares de su
    # subarea; supervisor+ ve todo. El guard es backend (no evadible por curl).
    scope = await _scope_turnos_para_usuario(db, user)
    if scope is not None:
        where.append(
            "(t.id_agente = :scope_agente OR t.id_espacio IN "
            "(SELECT id_espacio FROM espacios_agenda WHERE id_subarea = :scope_subarea AND activo = TRUE))"
        )
        params["scope_agente"] = scope["id_agente"]
        params["scope_subarea"] = scope["id_subarea"]

    if estado:
        where.append("t.estado = :e"); params["e"] = estado
    if id_agente is not None:
        where.append("t.id_agente = :ia"); params["ia"] = id_agente
    if id_espacio is not None:
        where.append("t.id_espacio = :ie"); params["ie"] = id_espacio
    if id_espacio_ubicacion is not None:
        where.append("t.id_espacio_ubicacion = :iu"); params["iu"] = id_espacio_ubicacion
    if id_ciudadano is not None:
        where.append("t.id_ciudadano = :ic"); params["ic"] = id_ciudadano
    if id_tipo_prestacion is not None:
        where.append("t.id_tipo_prestacion = :itp"); params["itp"] = id_tipo_prestacion
    if fecha_desde:
        where.append("t.fecha >= :fd"); params["fd"] = fecha_desde
    if fecha_hasta:
        where.append("t.fecha <= :fh"); params["fh"] = fecha_hasta
    where_sql = " AND ".join(where)
    total = await db.scalar(text(f"SELECT COUNT(*) FROM turnos t WHERE {where_sql}"), params)
    params_page = {**params, "lim": limit, "off": offset}
    rows = (await db.execute(text(f"""
        SELECT t.id_turno, t.id_ciudadano,
               COALESCE(c.apellido, '') || ', ' || COALESCE(c.nombre, '') AS ciudadano_nombre,
               c.doc_nro AS ciudadano_dni,
               t.id_agente,
               CASE WHEN t.id_agente IS NOT NULL
                    THEN COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') END AS agente_nombre,
               t.id_espacio, e.nombre AS espacio_nombre,
               CASE WHEN t.id_espacio IS NOT NULL THEN 'espacio' ELSE 'agente' END AS recurso_tipo,
               CASE WHEN t.id_espacio IS NOT NULL THEN e.nombre
                    ELSE COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') END AS recurso_nombre,
               t.id_espacio_ubicacion, eu.nombre AS ubicacion_nombre,
               t.id_tipo_prestacion, tp.nombre AS prestacion_nombre, tp.clase AS prestacion_clase,
               tp.registra_atencion,
               pa.id_area AS prestacion_id_area, pa.nombre AS prestacion_area_nombre,
               t.id_ocupacion, t.fecha, t.hora_inicio, t.hora_fin, t.estado,
               t.observaciones, t.activo, t.id_municipio, t.id_subarea,
               -- Colero (mig 105): numero visible + rastro del ultimo llamado.
               -- El log es append-only, asi que "ultimo" = el mas reciente.
               t.numero_diario,
               ll.llamado_en AS ultimo_llamado_en,
               ll.puesto     AS ultimo_llamado_puesto,
               COALESCE(ll.cant, 0) AS cant_llamados,
               {_COLUMNAS_CONFIRMACION},
               t.fecha_alta, t.fecha_modificacion
        FROM turnos t
        LEFT JOIN LATERAL (
            SELECT l.llamado_en, l.puesto,
                   COUNT(*) OVER () AS cant
              FROM turno_llamado l
             WHERE l.id_turno = t.id_turno AND l.activo = TRUE
             ORDER BY l.llamado_en DESC
             LIMIT 1
        ) ll ON TRUE
        LEFT JOIN ciudadanos      c  ON c.id_ciudadano        = t.id_ciudadano
        LEFT JOIN agentes         a  ON a.id_agente           = t.id_agente
        LEFT JOIN espacios_agenda e  ON e.id_espacio          = t.id_espacio
        LEFT JOIN espacios_agenda eu ON eu.id_espacio         = t.id_espacio_ubicacion
        LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
        LEFT JOIN subarea         ps ON ps.id_subarea         = tp.id_subarea
        LEFT JOIN area            pa ON pa.id_area            = ps.id_area
        WHERE {where_sql}
        ORDER BY {orden_sql}
        LIMIT :lim OFFSET :off
    """), params_page)).mappings().all()
    response.headers["X-Total-Count"] = str(int(total or 0))
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return [_con_confirmacion(dict(r)) for r in rows]


_DESC_MOTIVO_SUPER = ("Solo el super administrador (IT-01 F3): motivo de la consulta, al menos 10 caracteres. "
                      "Queda registrado y lo ve el administrador del municipio")


async def _registrar_hc_super(request: Request, user: dict, id_municipio: int, id_ciudadano: int,
                              motivo: Optional[str]) -> None:
    """La consulta de historia clínica del super administrador queda también en su registro de
    accesos, con el motivo declarado (historia_clinica_acceso.motivo es VARCHAR(20): ahí va
    'super_admin'). Corre después del commit del registro clínico."""
    if user.get("es_super_admin"):
        await registrar_acceso_super(
            id_usuario=user["id_usuario"], accion="historia_clinica", id_municipio=id_municipio,
            metodo=request.method, ruta=request.url.path,
            detalle=f"ciudadano {id_ciudadano}: {(motivo or '').strip()}",
            ip=get_real_ip(request), user_agent=request.headers.get("user-agent"))


# Segmento fijo: registrado ANTES de GET /{id_turno} (param greedy, §5).
@router.get(
    "/atenciones",
    response_model=list[TurnoAtencionOut],
    responses={
        200: {"description": "Sin permiso de historia clínica, intervención/recomendaciones viajan NULL con reservado=true"},
        429: {"description": "Más de 60 lecturas de contenido clínico por minuto para el mismo usuario"},
    },
)
async def historial_atenciones(
    request: Request,
    # le=int32: el id va al INSERT de historia_clinica_acceso (INTEGER), ver /atenciones/historia.
    id_ciudadano: int = Query(..., ge=1, le=2_147_483_647, description="Ciudadano cuya historia de atenciones se consulta"),
    contexto: str = Query("turno", pattern="^(" + "|".join(CONTEXTOS) + ")$",
                          description="Desde donde se abrio en la UI (queda en el registro de acceso)"),
    exportar: bool = Query(False, description="True si los datos van a un PDF: el acceso queda con origen='export'"),
    limit: int = Query(50, ge=1, le=200),
    motivo: Optional[str] = Query(None, max_length=500, description=_DESC_MOTIVO_SUPER),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Historia de atenciones registradas de un ciudadano (turnos cumplidos de
    prestaciones con registra_atencion, mig 86). Dos capas:
    - Alcance (que atenciones): el mismo scope por nivel que los turnos —
      supervisor+ ve todo; el operador solo las de turnos a su alcance.
    - Contenido clinico (intervencion/recomendaciones, dato sensible Ley 25.326):
      el MISMO guard que la historia clinica F5 (gestion Salud + nivel 1). Sin
      permiso, las filas viajan con esos campos en NULL y reservado=true (la UI
      sigue mostrando que hubo atencion). Con permiso, la lectura queda en
      historia_clinica_acceso antes de responder (origen 'export' si va a PDF).
      Cierra el residuo del plan ATENCION §4 (export "Prestaciones realizadas").
    El super administrador (IT-01 F3) ve el contenido solo declarando `motivo`."""
    p = await permiso_historia_clinica(db, user, id_municipio=id_municipio, motivo_declarado=motivo)
    if p["puede"]:
        check_rate_limit(f"hc:{user['id_usuario']}", max_requests=60, window_seconds=60)
    where = ["ta.activo = TRUE", "ta.id_ciudadano = :ic", "ta.id_municipio = :mun"]
    params: dict[str, Any] = {"ic": id_ciudadano, "lim": limit, "mun": id_municipio}
    scope = await _scope_turnos_para_usuario(db, user)
    if scope is not None:
        where.append(
            "(t.id_agente = :scope_agente OR t.id_espacio IN "
            "(SELECT id_espacio FROM espacios_agenda WHERE id_subarea = :scope_subarea AND activo = TRUE))"
        )
        params["scope_agente"] = scope["id_agente"]
        params["scope_subarea"] = scope["id_subarea"]
    rows = (await db.execute(text(f"""
        SELECT ta.id_turno_atencion, ta.id_turno, ta.id_ciudadano,
               t.fecha, tp.nombre AS prestacion_nombre,
               CASE WHEN t.id_espacio IS NOT NULL THEN e.nombre
                    ELSE COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') END AS recurso_nombre,
               ta.intervencion, ta.recomendaciones,
               u.nombre AS atendido_por,
               ta.fecha_alta
        FROM turno_atencion ta
        JOIN turnos t ON t.id_turno = ta.id_turno
        LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
        LEFT JOIN agentes         a  ON a.id_agente           = t.id_agente
        LEFT JOIN espacios_agenda e  ON e.id_espacio          = t.id_espacio
        LEFT JOIN usuarios        u  ON u.id_usuario          = ta.id_usuario_alta
        WHERE {' AND '.join(where)}
        ORDER BY t.fecha DESC, t.hora_inicio DESC
        LIMIT :lim
    """), params)).mappings().all()
    if not p["puede"]:
        # Sin contenido clinico no hay acceso a la HC que registrar.
        return [{**dict(r), "intervencion": None, "recomendaciones": None, "reservado": True} for r in rows]
    await registrar_acceso(db, id_municipio=id_municipio, id_usuario=user["id_usuario"], id_ciudadano=id_ciudadano, contexto=contexto,
                           resultado="ok", motivo=p["motivo"], n_registros=len(rows),
                           ip=get_real_ip(request), user_agent=request.headers.get("user-agent"),
                           origen="export" if exportar else "historia")
    await db.commit()   # get_db NO commitea solo: sin registro no hay acceso
    await _registrar_hc_super(request, user, id_municipio, id_ciudadano, motivo)
    return [dict(r) for r in rows]


# =============================================================================
# HISTORIA CLINICA unificada (F5, migs 107 + 107b). Segmentos fijos de 2 y 3
# niveles: no los atrapa GET /{id_turno} (un solo segmento) ni GET /atenciones
# (regex exacta); igual quedan ANTES por convencion §5. NO reemplaza
# /atenciones (mig 86), que conserva su scope generico para HistorialAtenciones.
# =============================================================================
@router.get("/atenciones/historia/permiso", response_model=HistoriaClinicaPermisoOut)
async def permiso_historia(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Capacidad del usuario actual para consultar historias clinicas. Misma
    funcion que el guard del GET de datos (una sola fuente). La UI oculta el
    boton si puede=false; el backend igual rechaza con 403 (§30). No registra
    acceso: no hay ciudadano involucrado."""
    p = await permiso_historia_clinica(db, user, id_municipio=id_municipio)
    return {"puede": p["puede"], "motivo": p["motivo"]}


@router.get(
    "/atenciones/historia",
    response_model=HistoriaClinicaOut,
    responses={
        403: {"description": "Solo gestión Salud (agentes.id_subarea bajo id_area_salud) y nivel 1 (F5, mig 107)"},
        404: {"description": "Ciudadano no encontrado"},
        429: {"description": "Más de 60 consultas de historia clínica por minuto para el mismo usuario"},
    },
)
async def historia_clinica(
    request: Request,
    # le=int32: la columna historia_clinica_acceso.id_ciudadano es INTEGER y asyncpg tipa el
    # bind como int4 -> un id mayor daba 500 en el INSERT del log y el intento NO quedaba
    # registrado (rompia "todo acceso deja fila"). Con la cota es 422 antes del guard.
    id_ciudadano: int = Query(..., ge=1, le=2_147_483_647, description="Ciudadano cuya historia clínica se consulta"),
    # El enum de contexto tiene UNA fuente (CONTEXTOS del servicio = CHECK de la mig 107).
    contexto: str = Query("otro", pattern="^(" + "|".join(CONTEXTOS) + ")$",
                          description="Desde donde se abrio en la UI (queda en el registro de acceso)"),
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0, le=1_000_000),
    motivo: Optional[str] = Query(None, max_length=500, description=_DESC_MOTIVO_SUPER),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Historia clinica minima viable (F5): turno_atencion (mig 86) UNION
    emergencia_atencion atendida|ausente (mig 106), orden cronologico DESC, con
    origen. Dato sensible (Ley 25.326 / 26.529): guard Salud + nivel 1 evaluado
    ANTES de tocar la BUC (403 accionable), 404 si el ciudadano no existe, 200 con
    items=[] si no tiene registros. TODO acceso (ok | denegado | inexistente) queda
    en historia_clinica_acceso dentro de la misma transaccion, antes de responder."""
    # Bucket POR USUARIO y con prefijo (§5): un humano no supera 60/min; un script si.
    check_rate_limit(f"hc:{user['id_usuario']}", max_requests=60, window_seconds=60)
    ip, ua = get_real_ip(request), request.headers.get("user-agent")

    p = await permiso_historia_clinica(db, user, id_municipio=id_municipio, motivo_declarado=motivo)
    if not p["puede"]:
        await registrar_acceso(db, id_municipio=id_municipio, id_usuario=user["id_usuario"], id_ciudadano=id_ciudadano, contexto=contexto,
                               resultado="denegado", motivo=p["motivo"], n_registros=None, ip=ip, user_agent=ua)
        await db.commit()            # el intento se persiste ANTES del 403
        raise HTTPException(status.HTTP_403_FORBIDDEN, DETALLE_403.get(p["motivo"], DETALLE_403["nivel"]))

    ciud = (await db.execute(SQL_CIUDADANO, {"ic": id_ciudadano, "mun": id_municipio})).mappings().first()
    if ciud is None:
        # Con el guard ya pasado, el 404 no revela nada nuevo: la BUC expone existencia a
        # cualquier autenticado via /buc/ciudadanos/buscar.
        await registrar_acceso(db, id_municipio=id_municipio, id_usuario=user["id_usuario"], id_ciudadano=id_ciudadano, contexto=contexto,
                               resultado="inexistente", motivo=p["motivo"], n_registros=0, ip=ip, user_agent=ua)
        await db.commit()
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ciudadano no encontrado")

    rows = (await db.execute(SQL_HISTORIA, {"ic": id_ciudadano, "lim": limit, "off": offset,
                                            "mun": id_municipio})).mappings().all()
    total = int(rows[0]["total"]) if rows else 0
    items = [{k: v for k, v in r.items() if k != "total"} for r in rows]

    await registrar_acceso(db, id_municipio=id_municipio, id_usuario=user["id_usuario"], id_ciudadano=id_ciudadano, contexto=contexto,
                           resultado="ok", motivo=p["motivo"], n_registros=len(items), ip=ip, user_agent=ua)
    await db.commit()   # get_db NO commitea solo (app/core/database.py): sin registro no hay acceso
    await _registrar_hc_super(request, user, id_municipio, id_ciudadano, motivo)
    return {"ciudadano": dict(ciud), "total": total, "limit": limit, "offset": offset, "items": items}


# =============================================================================
# Ubicaciones de atencion (F2 plan ATENCION, 2026-09-01) — navegacion
# ubicacion-primero. Segmentos fijos: registrados ANTES de /{id_turno} (§5).
# =============================================================================
@router.get("/ubicaciones", response_model=list[UbicacionTurnosOut])
async def listar_ubicaciones_atencion(
    fecha: Optional[date] = Query(None, description="Día de los contadores (default: hoy local del municipio)"),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Ubicaciones de atencion: espacios activos que son ubicacion de alguna
    prestacion activa o tienen agentes vinculados (espacio_agentes), con su
    gestion (area via subarea del espacio) y los contadores de turnos del dia.
    Los contadores respetan el scope por nivel (mismo criterio que GET /turnos:
    nivel 3-4 solo cuenta turnos propios o de espacios de su subarea)."""
    f = fecha or hoy_local()
    scope = await _scope_turnos_para_usuario(db, user)
    scope_sql = ""
    # Guardia (mig 106): entra a la landing por la clave de config aunque no
    # tenga prestaciones ni agentes; su contador es de derivaciones pendientes.
    params: dict[str, Any] = {"f": f, "guardia": (await id_espacio_guardia(db, id_municipio)) or -1,
                              "mun": id_municipio}
    if scope is not None:
        scope_sql = (
            " AND (t.id_agente = :scope_agente OR t.id_espacio IN "
            "(SELECT id_espacio FROM espacios_agenda WHERE id_subarea = :scope_subarea AND activo = TRUE))"
        )
        params["scope_agente"] = scope["id_agente"]
        params["scope_subarea"] = scope["id_subarea"]
    rows = (await db.execute(text(f"""
        SELECT e.id_espacio, e.nombre, e.direccion, e.id_subarea,
               sa.nombre AS subarea_nombre, ar.id_area, ar.nombre AS area_nombre,
               (SELECT COUNT(*) FROM tipo_prestacion tp
                 WHERE tp.activo = TRUE AND tp.id_espacio_ubicacion = e.id_espacio) AS prestaciones,
               (SELECT COUNT(*) FROM espacio_agentes ea
                 WHERE ea.activo = TRUE AND ea.id_espacio = e.id_espacio) AS agentes,
               COALESCE(cnt.reservados, 0) AS reservados,
               COALESCE(cnt.llamados, 0) AS llamados,
               COALESCE(cnt.cumplidos, 0) AS cumplidos,
               COALESCE(cnt.ausentes, 0) AS ausentes,
               COALESCE(cnt.cancelados, 0) AS cancelados,
               (e.id_espacio = :guardia) AS es_guardia,
               (SELECT COUNT(*) FROM emergencia_atencion x
                 WHERE x.activo = TRUE AND x.estado = 'pendiente'
                   AND x.id_espacio_ubicacion = e.id_espacio) AS guardia_pendientes
        FROM espacios_agenda e
        LEFT JOIN subarea sa ON sa.id_subarea = e.id_subarea
        LEFT JOIN area    ar ON ar.id_area    = sa.id_area
        LEFT JOIN LATERAL (
            SELECT COUNT(*) FILTER (WHERE t.estado = 'reservado') AS reservados,
                   COUNT(*) FILTER (WHERE t.estado = 'llamado') AS llamados,
                   COUNT(*) FILTER (WHERE t.estado = 'cumplido') AS cumplidos,
                   COUNT(*) FILTER (WHERE t.estado = 'ausente') AS ausentes,
                   COUNT(*) FILTER (WHERE t.estado = 'cancelado') AS cancelados
            FROM turnos t
            WHERE t.activo = TRUE AND t.id_espacio_ubicacion = e.id_espacio
              AND t.fecha = :f{scope_sql}
        ) cnt ON TRUE
        WHERE e.activo = TRUE AND e.id_municipio = :mun AND (
            EXISTS (SELECT 1 FROM tipo_prestacion tp2
                     WHERE tp2.activo = TRUE AND tp2.id_espacio_ubicacion = e.id_espacio)
            OR EXISTS (SELECT 1 FROM espacio_agentes ea2
                        WHERE ea2.activo = TRUE AND ea2.id_espacio = e.id_espacio)
            OR e.id_espacio = :guardia
        )
        ORDER BY ar.nombre NULLS LAST, e.nombre
    """), params)).mappings().all()
    return [dict(r) for r in rows]


_CAMPOS_CONFIRMACION = ("confirmacion_pedida_en", "confirmado_en", "vence_confirmacion", "causa_cancelacion",
                        "motivo_cancelacion", "pide_confirmacion")


@router.get("/ubicaciones/{id_espacio}/mesa", response_model=MesaUbicacionOut)
async def mesa_ubicacion(
    id_espacio: int,
    fecha: Optional[date] = Query(None, description="Día a consultar (default: hoy local del municipio)"),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Mesa del dia de una ubicacion: disponibilidad efectiva + ocupaciones de
    cada recurso que atiende ahi (el espacio mismo y los agentes vinculados via
    espacio_agentes o via prestaciones cuya ubicacion es este espacio).

    Scope por nivel: nivel <= 2 ve cualquier ubicacion; nivel 3-4 solo la de su
    subarea o aquella donde figura como agente (404 identico para no filtrar
    existencia — la mesa expone nombres de ciudadanos)."""
    esp = (await db.execute(text("""
        SELECT id_espacio, nombre, direccion, atendido, id_subarea,
               token_pantalla::text AS token_pantalla
        FROM espacios_agenda WHERE id_espacio = :id AND activo = TRUE AND id_municipio = :m
    """), {"id": id_espacio, "m": id_municipio})).mappings().first()
    if not esp:
        raise HTTPException(404, "Ubicación no encontrada")

    ag_rows = (await db.execute(text("""
        SELECT DISTINCT a.id_agente,
               COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') AS nombre
        FROM agentes a
        WHERE a.activo = TRUE AND a.id_municipio = :m AND (
            a.id_agente IN (SELECT id_agente FROM espacio_agentes
                             WHERE activo = TRUE AND id_espacio = :ie)
            OR a.id_agente IN (SELECT id_agente FROM tipo_prestacion
                                WHERE activo = TRUE AND id_espacio_ubicacion = :ie
                                  AND tipo_recurso = 'agente' AND id_agente IS NOT NULL)
        )
        ORDER BY nombre
    """), {"ie": id_espacio, "m": id_municipio})).mappings().all()
    ids_agentes = [int(r["id_agente"]) for r in ag_rows]

    scope = await _scope_turnos_para_usuario(db, user)
    if scope is not None:
        en_subarea = scope.get("id_subarea") is not None and esp["id_subarea"] == scope["id_subarea"]
        es_agente_de_aca = scope["id_agente"] in ids_agentes
        if not en_subarea and not es_agente_de_aca:
            raise HTTPException(404, "Ubicación no encontrada")

    f = fecha or hoy_local()

    # Disponibilidad efectiva de todos los recursos en UNA pasada (helper batch
    # §27 — evita el O(recursos) de round-trips contra Supabase).
    recursos_batch: list[tuple[str, int, Optional[bool]]] = [("espacio", id_espacio, bool(esp["atendido"]))]
    recursos_batch += [("agente", aid, None) for aid in ids_agentes]
    disp = await disponibilidad_efectiva_batch(db, recursos_batch, [f], id_municipio=id_municipio)

    ocup_rows = (await db.execute(text(f"""
        SELECT o.id_ocupacion, o.tipo, o.tipo_recurso, o.id_recurso,
               o.hora_inicio, o.hora_fin, o.motivo,
               t.id_turno, t.estado AS turno_estado, t.id_espacio_ubicacion,
               CASE WHEN t.id_turno IS NOT NULL
                    THEN COALESCE(c.apellido, '') || ', ' || COALESCE(c.nombre, '') END AS ciudadano_nombre,
               tp.nombre AS prestacion_nombre,
               t.fecha, t.hora_inicio AS turno_hora_inicio, t.estado,
               {_COLUMNAS_CONFIRMACION}
        FROM ocupaciones o
        LEFT JOIN turnos t ON t.id_ocupacion = o.id_ocupacion AND t.activo = TRUE
        LEFT JOIN ciudadanos c ON c.id_ciudadano = t.id_ciudadano
        LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
        WHERE o.activo = TRUE AND o.fecha = :f AND o.id_municipio = :m AND (
            (o.tipo_recurso = 'espacio' AND o.id_recurso = :ie)
            OR (o.tipo_recurso = 'agente' AND o.id_recurso = ANY(:ags))
        )
        ORDER BY o.hora_inicio
    """), {"f": f, "ie": id_espacio, "ags": ids_agentes or [-1], "m": id_municipio})).mappings().all()
    ocup_por_recurso: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for row in ocup_rows:
        o = dict(row)
        fecha_t, hora_t, estado_t = o.pop("fecha"), o.pop("turno_hora_inicio"), o.pop("estado")
        if o["id_turno"] is not None:
            # Confirmación del turno (mig 149, spec §8.3), con el helper único del servicio.
            o.update(conf.confirmacion_turno({**o, "fecha": fecha_t, "hora_inicio": hora_t, "estado": estado_t},
                                             backoffice=True))
        else:
            for k in _CAMPOS_CONFIRMACION:
                o[k] = None
        # Turno de OTRA ubicacion (el agente atiende en varios lugares): el
        # bloque horario importa para la disponibilidad, pero el detalle
        # (ciudadano, prestacion, estado, id) pertenece a la otra mesa — se
        # enmascara en el backend, no solo en la UI.
        if o["id_turno"] is not None and o["id_espacio_ubicacion"] != id_espacio:
            o["de_otra_ubicacion"] = True
            o["id_turno"] = None
            o["turno_estado"] = None
            o["ciudadano_nombre"] = None
            o["prestacion_nombre"] = None
            for k in _CAMPOS_CONFIRMACION:
                o[k] = None
            o["motivo"] = "Ocupado en otra ubicación"
        o.pop("id_espacio_ubicacion", None)
        ocup_por_recurso.setdefault((o["tipo_recurso"], int(o["id_recurso"])), []).append(o)

    recursos_out: list[dict[str, Any]] = [{
        "tipo": "espacio", "id_recurso": id_espacio, "nombre": esp["nombre"],
        "disponibilidad": disp.get(("espacio", id_espacio, f), []),
        "ocupaciones": ocup_por_recurso.get(("espacio", id_espacio), []),
    }]
    for r in ag_rows:
        aid = int(r["id_agente"])
        recursos_out.append({
            "tipo": "agente", "id_recurso": aid, "nombre": r["nombre"],
            "disponibilidad": disp.get(("agente", aid, f), []),
            "ocupaciones": ocup_por_recurso.get(("agente", aid), []),
        })

    return {
        "id_espacio": id_espacio, "nombre": esp["nombre"], "direccion": esp["direccion"],
        "fecha": f,
        # El link de la pantalla es publico: solo se lo damos a quien administra
        # la mesa (nivel <= 2), no a todo operador con acceso a la grilla.
        "token_pantalla": esp["token_pantalla"] if int(user.get("nivel_acceso") or 9) <= 2 else None,
        "recursos": recursos_out,
        # Guardia (mig 106): la mesa muestra el panel de derivaciones del COM.
        "es_guardia": (await id_espacio_guardia(db, id_municipio)) == id_espacio,
    }


# =============================================================================
# GUARDIA (mig 106, F4): atenciones derivadas desde el COM, SIN turno.
# Segmentos fijos ANTES de /{id_turno} (§5). El COM deriva desde
# emergencias.py (POST /eventos/{id}/derivar-guardia); aca la Guardia atiende.
# =============================================================================
async def _guardia_o_404(db: AsyncSession, user: dict, id_municipio: int) -> dict[str, Any]:
    """La Guardia configurada, con el MISMO alcance que la mesa: nivel <= 2
    siempre; nivel 3-4 solo si su subarea es la de la Guardia o figura como
    agente vinculado. 404 generico (no filtra existencia: la mesa expone
    pacientes)."""
    g = await espacio_guardia(db, id_municipio)
    if not g:
        raise HTTPException(404, "No hay una Guardia configurada")
    scope = await _scope_turnos_para_usuario(db, user)
    if scope is not None:
        en_subarea = scope.get("id_subarea") is not None and g["id_subarea"] == scope["id_subarea"]
        es_agente = await db.scalar(text(
            "SELECT 1 FROM espacio_agentes WHERE activo = TRUE AND id_espacio = :e AND id_agente = :a"
        ), {"e": g["id_espacio"], "a": scope["id_agente"]})
        if not en_subarea and not es_agente:
            raise HTTPException(404, "No hay una Guardia configurada")
    return g


async def _atencion_for_update(db: AsyncSession, id_atencion: int, id_guardia: int) -> dict[str, Any]:
    row = (await db.execute(text("""
        SELECT ea.id_emergencia_atencion, ea.estado, ea.id_emergencia_evento,
               ea.id_espacio_ubicacion, ea.id_municipio, est.codigo AS estado_evento
          FROM emergencia_atencion ea
          JOIN emergencia_evento ev ON ev.id_emergencia_evento = ea.id_emergencia_evento
          JOIN emergencia_estado est ON est.id_emergencia_estado = ev.id_estado
         WHERE ea.id_emergencia_atencion = :id AND ea.activo = TRUE
         FOR UPDATE OF ea
    """), {"id": id_atencion})).mappings().first()
    if not row or int(row["id_espacio_ubicacion"]) != int(id_guardia):
        raise HTTPException(404, "Derivación no encontrada")
    if row["estado"] != "pendiente":
        raise HTTPException(409, f"La derivacion ya esta cerrada ({row['estado']})")
    return dict(row)


# La Guardia vive dentro de Turnos y además exige Emergencias habilitado (IT-01 F4).
_GUARDIA = [Depends(modulo_habilitado("emergencias"))]


@router.get(
    "/guardia/atenciones",
    response_model=list[GuardiaAtencionOut],
    dependencies=_GUARDIA,
    responses={
        403: {"description": "contenido=true sin permiso de historia clinica (gestion Salud, nivel 1 o super administrador con motivo)"},
        429: {"description": "Más de 60 lecturas de contenido clínico por minuto para el mismo usuario"},
    },
)
async def listar_atenciones_guardia(
    request: Request,
    fecha: Optional[date] = Query(None, description="Día de las atenciones cerradas (default: hoy local). Las pendientes salen siempre."),
    estado: Optional[str] = Query(None, pattern="^(pendiente|atendida|ausente)$"),
    contenido: bool = Query(False, description="True para recibir intervención/recomendaciones: pasa por el guard de historia clínica y queda registrado"),
    motivo: Optional[str] = Query(None, max_length=500, description=_DESC_MOTIVO_SUPER),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Mesa de la Guardia: todas las derivaciones PENDIENTES (de cualquier dia —
    una derivacion de anoche sigue esperando) + las cerradas del dia pedido.

    El contenido clinico (intervencion/recomendaciones, dato sensible Ley 25.326)
    NO viaja en la lista que la mesa refresca cada 30 s: sale NULL con
    reservado=true. Con contenido=true pasa por el MISMO guard que la historia
    clinica (gestion Salud + nivel 1; el super administrador declara `motivo`) y
    cada paciente de la BUC queda en historia_clinica_acceso (contexto 'guardia')
    antes de responder; sin permiso, 403 con el intento registrado. Una atencion
    sin paciente de la BUC no tiene a quien asociarse en ese registro: la del
    super administrador queda igual en su registro de accesos."""
    g = await _guardia_o_404(db, user, id_municipio)
    f = fecha or hoy_local()
    # Dia local AR (UTC-3 fijo, mismo criterio que app/utils/fechas.py).
    dia_cierre = "(COALESCE(ea.atendido_en, ea.fecha_modificacion) AT TIME ZONE 'UTC' - INTERVAL '3 hours')::date = CAST(:f AS date)"
    where = ["ea.activo = TRUE", "ea.id_espacio_ubicacion = :g"]
    params: dict[str, Any] = {"g": g["id_espacio"], "f": f}
    if estado == "pendiente":
        where.append("ea.estado = 'pendiente'")
    elif estado:
        where.append("ea.estado = :st"); params["st"] = estado
        where.append(dia_cierre)
    else:
        where.append(f"(ea.estado = 'pendiente' OR {dia_cierre})")
    rows = (await db.execute(text(
        SELECT_ATENCION + " WHERE " + " AND ".join(where)
        + " ORDER BY (ea.estado = 'pendiente') DESC, ea.derivado_en ASC"
    ), params)).mappings().all()
    filas = [dict(r) for r in rows]
    clinicas = [a for a in filas if a["intervencion"] is not None or a["recomendaciones"] is not None]
    if not contenido:
        for a in clinicas:
            a.update(intervencion=None, recomendaciones=None, reservado=True)
        return filas

    check_rate_limit(f"hc:{user['id_usuario']}", max_requests=60, window_seconds=60)
    p = await permiso_historia_clinica(db, user, id_municipio=id_municipio, motivo_declarado=motivo)
    por_ciudadano = Counter(a["id_ciudadano"] for a in clinicas if a["id_ciudadano"] is not None)
    ip, ua = get_real_ip(request), request.headers.get("user-agent")
    for id_ciudadano, n in por_ciudadano.items():
        await registrar_acceso(db, id_municipio=id_municipio, id_usuario=user["id_usuario"], id_ciudadano=id_ciudadano,
                               contexto="guardia", resultado="ok" if p["puede"] else "denegado", motivo=p["motivo"],
                               n_registros=n if p["puede"] else None, ip=ip, user_agent=ua)
    await db.commit()   # get_db NO commitea solo: sin registro no hay acceso
    if not p["puede"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, DETALLE_403.get(p["motivo"], DETALLE_403["nivel"]))
    if user.get("es_super_admin"):
        await registrar_acceso_super(
            id_usuario=user["id_usuario"], accion="historia_clinica", id_municipio=id_municipio,
            metodo=request.method, ruta=request.url.path,
            detalle=(f"Guardia {f.isoformat()}: {len(clinicas)} atenciones, ciudadanos "
                     f"{sorted(por_ciudadano) or '-'}: {(motivo or '').strip()}"),
            ip=ip, user_agent=ua)
    return filas


@router.patch("/guardia/atenciones/{id_atencion}/atender", response_model=GuardiaAtencionOut, dependencies=_GUARDIA,
              responses={409: {"description": "La derivación ya estaba cerrada"}})
async def atender_en_guardia(
    id_atencion: int,
    body: GuardiaAtenderIn,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Cierra la derivacion como ATENDIDA con la intervencion (obligatoria) y
    recomendaciones. Opcionalmente vincula el paciente a un ciudadano BUC.
    Deja en el log del evento una entrada ATENCION_GUARDIA SIN el detalle
    clinico (el log lo lee el COM; la intervencion queda en la atencion)."""
    _require_gestion(user)
    g = await _guardia_o_404(db, user, id_municipio)
    at = await _atencion_for_update(db, id_atencion, g["id_espacio"])
    if body.id_ciudadano is not None:
        existe = await db.scalar(text(
            "SELECT 1 FROM ciudadanos WHERE id_ciudadano = :c AND activo = TRUE AND id_municipio = :m"
        ), {"c": body.id_ciudadano, "m": id_municipio})
        if not existe:
            raise HTTPException(422, "El ciudadano indicado como paciente no existe")
    id_agente = await db.scalar(text(
        "SELECT id_agente FROM agentes WHERE id_usuario = :u AND activo = TRUE LIMIT 1"
    ), {"u": user["id_usuario"]})
    res = await db.execute(text("""
        UPDATE emergencia_atencion
           SET estado = 'atendida', intervencion = :i, recomendaciones = :r,
               id_agente_atiende = :ag, atendido_en = NOW(),
               id_ciudadano = COALESCE(:c, id_ciudadano),
               paciente_nombre = COALESCE(:pn, paciente_nombre),
               fecha_modificacion = NOW(), id_usuario_modificacion = :u
         WHERE id_emergencia_atencion = :id AND estado = 'pendiente'
    """), {
        "i": body.intervencion.strip(), "r": (body.recomendaciones or "").strip() or None,
        "ag": id_agente, "c": body.id_ciudadano,
        "pn": (body.paciente_nombre or "").strip() or None,
        "u": user["id_usuario"], "id": id_atencion,
    })
    if res.rowcount == 0:
        await db.rollback()
        raise HTTPException(409, "La derivación ya estaba cerrada")
    await registrar_log_evento(
        db, int(at["id_emergencia_evento"]), user["id_usuario"], "ATENCION_GUARDIA",
        estado=at["estado_evento"],
        payload={"id_emergencia_atencion": id_atencion, "resultado": "atendida",
                 "id_agente_atiende": id_agente},
        observaciones="Atendido en la Guardia",
        id_municipio=at.get("id_municipio"))
    await db.commit()
    out = await guardia_atencion_out(db, id_atencion)
    if out is None:
        raise HTTPException(500, "Atención registrada pero no se pudo releer")
    return out


@router.patch("/guardia/atenciones/{id_atencion}/ausente", response_model=GuardiaAtencionOut, dependencies=_GUARDIA,
              responses={409: {"description": "La derivación ya estaba cerrada"}})
async def ausente_en_guardia(
    id_atencion: int,
    body: Optional[GuardiaAusenteIn] = None,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Cierra la derivacion como AUSENTE: el vecino no llego a la Guardia."""
    _require_gestion(user)
    g = await _guardia_o_404(db, user, id_municipio)
    at = await _atencion_for_update(db, id_atencion, g["id_espacio"])
    obs = ((body.observaciones if body else None) or "").strip() or None
    res = await db.execute(text("""
        UPDATE emergencia_atencion
           SET estado = 'ausente', fecha_modificacion = NOW(), id_usuario_modificacion = :u
         WHERE id_emergencia_atencion = :id AND estado = 'pendiente'
    """), {"u": user["id_usuario"], "id": id_atencion})
    if res.rowcount == 0:
        await db.rollback()
        raise HTTPException(409, "La derivación ya estaba cerrada")
    await registrar_log_evento(
        db, int(at["id_emergencia_evento"]), user["id_usuario"], "ATENCION_GUARDIA",
        estado=at["estado_evento"],
        payload={"id_emergencia_atencion": id_atencion, "resultado": "ausente"},
        observaciones="No se presento en la Guardia" + (f": {obs}" if obs else ""),
        id_municipio=at.get("id_municipio"))
    await db.commit()
    out = await guardia_atencion_out(db, id_atencion)
    if out is None:
        raise HTTPException(500, "Atención actualizada pero no se pudo releer")
    return out


@router.get("/{id_turno}", response_model=TurnoOut)
async def detalle_turno(
    id_turno: int,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    out = await _turno_to_out(db, id_turno, id_municipio)
    if out is None:
        raise HTTPException(404, "Turno no encontrado")
    # Scope por nivel: operador no puede ver turnos fuera de su alcance.
    scope = await _scope_turnos_para_usuario(db, user)
    if scope is not None and not await _turno_en_scope(db, out, scope):
        raise HTTPException(404, "Turno no encontrado")
    return out


async def _turno_en_scope(db: AsyncSession, turno: dict[str, Any], scope: dict[str, Any]) -> bool:
    """True si el turno cae dentro del alcance del usuario (agente propio o
    espacio de su subarea)."""
    if turno.get("id_agente") is not None and turno["id_agente"] == scope["id_agente"]:
        return True
    if turno.get("id_espacio") is not None and scope.get("id_subarea") is not None:
        ok = (await db.execute(text(
            "SELECT 1 FROM espacios_agenda WHERE id_espacio = :ie AND id_subarea = :sub AND activo = TRUE"
        ), {"ie": turno["id_espacio"], "sub": scope["id_subarea"]})).first()
        return bool(ok)
    return False


async def _validar_turno_en_scope(db: AsyncSession, user: dict, turno: dict[str, Any]) -> None:
    """Guard de MUTACION (scope-subarea 2026-07-18, pendiente (d) de Fase 3):
    las escrituras respetan el MISMO alcance que la lectura — nivel <= 2 sin
    limite; nivel 3-4 solo turnos donde es el agente involucrado o de espacios
    de su subarea (_scope_turnos_para_usuario + _turno_en_scope, los helpers que
    ya scopean los GET). Antes, un nivel 3/4 podia reprogramar/cumplir/cancelar
    por id turnos ajenos que ni siquiera podia LISTAR (ids secuenciales), y al
    cumplir insertaba historia de atencion cross-subarea (dato sensible §33).
    404 identico al GET /{id} para no filtrar existencia."""
    scope = await _scope_turnos_para_usuario(db, user)
    if scope is not None and not await _turno_en_scope(db, turno, scope):
        raise HTTPException(404, "Turno no encontrado")


@router.post("", response_model=TurnoOut, status_code=201)
async def crear_turno(
    payload: TurnoCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Crea un turno + su ocupacion espejo en la grilla de Agenda. El recurso y
    la duracion salen de la prestacion; el recurso se copia al turno."""
    _require_gestion(user)

    # Validar ciudadano
    ciu = (await db.execute(text(
        "SELECT 1 FROM ciudadanos WHERE id_ciudadano = :id AND activo = TRUE AND id_municipio = :m"
    ), {"id": payload.id_ciudadano, "m": id_municipio})).first()
    if not ciu:
        raise HTTPException(404, "Ciudadano no encontrado o inactivo")
    await exigir_cuenta_vecino(db, payload.id_ciudadano)

    # Resolver la prestacion: recurso fijo + duracion + ubicacion (mig 103).
    prest = (await db.execute(text("""
        SELECT tipo_recurso, id_agente, id_espacio, id_espacio_ubicacion, duracion_min
        FROM tipo_prestacion WHERE id_tipo_prestacion = :id AND activo = TRUE AND id_municipio = :m
    """), {"id": payload.id_tipo_prestacion, "m": id_municipio})).mappings().first()
    if not prest:
        raise HTTPException(404, "Prestación no encontrada o inactiva")
    tipo_recurso = prest["tipo_recurso"]
    id_recurso = prest["id_agente"] if tipo_recurso == "agente" else prest["id_espacio"]
    if id_recurso is None:
        raise HTTPException(422, "La prestación no tiene un recurso válido asignado")
    await _validar_recurso_activo(db, tipo_recurso, int(id_recurso), id_municipio)
    await _validar_subarea(db, payload.id_subarea, id_municipio)

    # Scope de escritura (2026-07-18): nivel 3-4 solo reserva sobre recursos de
    # su alcance (mismo criterio que la lectura). Nivel <= 2 sin limite.
    scope = await _scope_turnos_para_usuario(db, user)
    if scope is not None and not await _turno_en_scope(db, {
        "id_agente": int(id_recurso) if tipo_recurso == "agente" else None,
        "id_espacio": int(id_recurso) if tipo_recurso == "espacio" else None,
    }, scope):
        raise HTTPException(403, "La prestación elegida atiende con un recurso fuera de tu alcance (otra subárea)")

    # hora_fin: usa la del payload o la calcula con la duracion de la prestacion.
    hora_fin = payload.hora_fin
    if hora_fin is None:
        base = datetime.combine(payload.fecha, payload.hora_inicio)
        hora_fin = (base + timedelta(minutes=int(prest["duracion_min"]))).time()
        if hora_fin <= payload.hora_inicio:
            raise HTTPException(422, "La duración de la prestación excede el día")

    # Anti-carrera (mig 95): serializa las reservas concurrentes del mismo
    # recurso+dia ANTES de los checks — el segundo request espera el commit del
    # primero y su anti-solape ya ve la ocupacion nueva. Se libera al commit.
    await advisory_lock_tx(db, f"turno:{tipo_recurso}:{int(id_recurso)}:{payload.fecha}")

    # Switch global (mig 69): el turno debe caer dentro de la disponibilidad
    # efectiva del recurso (horario - feriados - novedades). Apagable.
    if await turnos_respeta_disponibilidad(db, id_municipio=id_municipio):
        rangos = await disponibilidad_efectiva(db, tipo_recurso, int(id_recurso), payload.fecha,
                                               id_municipio=id_municipio)
        dentro = any(
            r["hora_inicio"] <= payload.hora_inicio and hora_fin <= r["hora_fin"]
            for r in rangos
        )
        if not dentro:
            que = "del espacio" if tipo_recurso == "espacio" else "del agente"
            if not rangos:
                # Sin ningún horario ese día: el caso típico es un espacio atendido sin
                # agentes con horario (prueba de cierre de F4+F5); el mensaje dice qué falta.
                falta = ("Si el espacio es atendido, vinculale agentes con horario en Agenda → Espacios; "
                         "si no, cargá su disponibilidad." if tipo_recurso == "espacio"
                         else "Cargá su disponibilidad en Agenda → Disponibilidad.")
                raise HTTPException(409, f"Ese dia no hay ningun horario disponible {que} "
                                         f"(feriado, inasistencia o sin horario cargado). {falta}")
            raise HTTPException(409, f"El horario no esta dentro de la disponibilidad {que} (feriado, inasistencia o fuera de horario)")

    # Solapamiento contra la ocupacion del mismo recurso.
    solapado = await db.scalar(text("""
        SELECT 1 FROM ocupaciones
        WHERE activo = TRUE AND tipo_recurso = :tr AND id_recurso = :ir
          AND fecha = :f AND hora_inicio < :hf AND hora_fin > :hi
        LIMIT 1
    """), {"tr": tipo_recurso, "ir": int(id_recurso), "f": payload.fecha, "hi": payload.hora_inicio, "hf": hora_fin})
    if solapado:
        que = "El espacio" if tipo_recurso == "espacio" else "El agente"
        raise HTTPException(409, f"{que} ya tiene una ocupacion en ese horario")

    # Copiar el recurso de la prestacion al turno (turno autocontenido).
    id_agente_turno = int(id_recurso) if tipo_recurso == "agente" else None
    id_espacio_turno = int(id_recurso) if tipo_recurso == "espacio" else None
    # Ubicacion (mig 103): la de la prestacion o, si el recurso es un espacio,
    # ese mismo espacio. Prestacion por agente sin ubicacion cargada -> NULL.
    id_ubicacion_turno = (
        int(prest["id_espacio_ubicacion"]) if prest["id_espacio_ubicacion"] is not None
        else id_espacio_turno
    )

    # UNIQUE parcial de slot (mig 95): si otra reserva gano la carrera pese al
    # lock (p.ej. una via futura sin lock), el INSERT viola el indice -> 409.
    try:
        # Ocupacion espejo en la grilla de Agenda
        id_ocupacion = await db.scalar(text("""
            INSERT INTO ocupaciones (
                tipo, tipo_recurso, id_recurso, fecha, hora_inicio, hora_fin,
                id_ciudadano, motivo, id_municipio, id_usuario_alta
            ) VALUES (
                'turno', :tr, :ir, :f, :hi, :hf, :ic, :mot, :mun, :uid
            )
            RETURNING id_ocupacion
        """), {
            "tr": tipo_recurso, "ir": int(id_recurso), "f": payload.fecha,
            "hi": payload.hora_inicio, "hf": hora_fin, "ic": payload.id_ciudadano,
            "mot": f"Turno: {payload.observaciones}" if payload.observaciones else "Turno",
            "mun": id_municipio, "uid": user["id_usuario"],
        })

        # A menos de 48 h, reservar es confirmar (spec §4.3).
        id_turno = await db.scalar(text("""
            INSERT INTO turnos (
                id_ciudadano, id_agente, id_espacio, id_espacio_ubicacion,
                id_tipo_prestacion, id_ocupacion,
                fecha, hora_inicio, hora_fin, estado, observaciones,
                id_municipio, id_subarea, id_usuario_alta, id_usuario_modificacion, confirmado_en
            ) VALUES (
                :ic, :ia, :ie, :iu, :itp, :iocup,
                :f, :hi, :hf, 'reservado', :obs,
                :mun, :isa, :uid, :uid, :conf
            )
            RETURNING id_turno
        """), {
            "ic": payload.id_ciudadano, "ia": id_agente_turno, "ie": id_espacio_turno,
            "iu": id_ubicacion_turno,
            "itp": payload.id_tipo_prestacion, "iocup": id_ocupacion,
            "f": payload.fecha, "hi": payload.hora_inicio, "hf": hora_fin,
            "obs": payload.observaciones, "mun": id_municipio, "isa": payload.id_subarea,
            "uid": user["id_usuario"],
            "conf": conf.confirmado_al_reservar(datetime.combine(payload.fecha, payload.hora_inicio), ahora_local()),
        })
        await db.commit()
    except IntegrityError as e:
        await db.rollback()
        raise _error_integridad_turno(e)
    background_tasks.add_task(avisar_turno, int(id_turno), "confirmado")
    out = await _turno_to_out(db, int(id_turno), id_municipio)
    if out is None:
        raise HTTPException(500, "Turno creado pero no se pudo releer")
    return out


@router.put("/{id_turno}", response_model=TurnoOut)
async def reprogramar_turno(
    id_turno: int,
    payload: TurnoUpdate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Reprograma un turno 'reservado'. El recurso es el de la prestacion: si se
    cambia la prestacion, se re-resuelve recurso + duracion. Sincroniza la
    ocupacion espejo."""
    _require_gestion(user)
    turno = (await db.execute(text("""
        SELECT id_turno, id_agente, id_espacio, id_tipo_prestacion, id_ocupacion, id_espacio_ubicacion,
               fecha, hora_inicio, hora_fin, estado, id_municipio
        FROM turnos WHERE id_turno = :id AND activo = TRUE AND id_municipio = :m
    """), {"id": id_turno, "m": id_municipio})).mappings().first()
    if not turno:
        raise HTTPException(404, "Turno no encontrado")
    await _validar_turno_en_scope(db, user, dict(turno))
    if turno["estado"] != "reservado":
        raise HTTPException(409, f"Solo se puede reprogramar un turno 'reservado' (estado actual: '{turno['estado']}')")

    data = payload.model_dump(exclude_unset=True)
    if not data:
        out = await _turno_to_out(db, id_turno, id_municipio)
        return out  # type: ignore

    fecha = data.get("fecha", turno["fecha"])
    hora_inicio = data.get("hora_inicio", turno["hora_inicio"])

    # Recurso + duracion: si cambia la prestacion, se re-resuelven desde ella.
    cambia_prest = "id_tipo_prestacion" in data and data["id_tipo_prestacion"] is not None
    id_tipo_prestacion = data.get("id_tipo_prestacion", turno["id_tipo_prestacion"])
    prest = (await db.execute(text("""
        SELECT tipo_recurso, id_agente, id_espacio, id_espacio_ubicacion, duracion_min
        FROM tipo_prestacion WHERE id_tipo_prestacion = :id AND activo = TRUE AND id_municipio = :m
    """), {"id": id_tipo_prestacion, "m": id_municipio})).mappings().first()
    if not prest:
        raise HTTPException(404, "Prestación no encontrada o inactiva")
    tipo_recurso = prest["tipo_recurso"]
    id_recurso = prest["id_agente"] if tipo_recurso == "agente" else prest["id_espacio"]
    if id_recurso is None:
        raise HTTPException(422, "La prestación no tiene un recurso válido asignado")

    # Scope de escritura (2026-07-18): si cambia la prestacion, el recurso
    # DESTINO tambien debe caer en el alcance del usuario (guard en las dos
    # puntas — feedback_guard_subarea_cubre_todas_las_vias).
    if cambia_prest:
        scope_dest = await _scope_turnos_para_usuario(db, user)
        if scope_dest is not None and not await _turno_en_scope(db, {
            "id_agente": int(id_recurso) if tipo_recurso == "agente" else None,
            "id_espacio": int(id_recurso) if tipo_recurso == "espacio" else None,
        }, scope_dest):
            raise HTTPException(403, "La prestación nueva atiende con un recurso fuera de tu alcance (otra subárea)")

    # hora_fin: explicita, o recalculada con la duracion de la prestacion cuando
    # cambio algo que la afecta (prestacion, fecha u hora).
    hora_fin = data.get("hora_fin")
    if hora_fin is None:
        if cambia_prest or "hora_inicio" in data or "fecha" in data:
            base = datetime.combine(fecha, hora_inicio)
            hora_fin = (base + timedelta(minutes=int(prest["duracion_min"]))).time()
        else:
            hora_fin = turno["hora_fin"]
    if hora_fin <= hora_inicio:
        raise HTTPException(422, "hora_fin debe ser mayor que hora_inicio")

    # Anti-carrera (mig 95): lock sobre el recurso NUEVO resuelto de la
    # prestacion (si cambio la prestacion, cambia el recurso a serializar).
    await advisory_lock_tx(db, f"turno:{tipo_recurso}:{int(id_recurso)}:{fecha}")

    # Switch global: el nuevo horario debe caer en la disponibilidad efectiva.
    if await turnos_respeta_disponibilidad(db, id_municipio=id_municipio):
        rangos = await disponibilidad_efectiva(db, tipo_recurso, int(id_recurso), fecha,
                                               id_municipio=id_municipio)
        if not any(r["hora_inicio"] <= hora_inicio and hora_fin <= r["hora_fin"] for r in rangos):
            raise HTTPException(409, "El nuevo horario no está dentro de la disponibilidad del recurso")

    # Solapamiento contra la ocupacion del mismo recurso (excluyendo la propia).
    # CAST obligatorio: asyncpg no infiere el tipo de :io usado en "IS NULL"
    # (AmbiguousParameterError -> 500; bug de Roy "Failed to fetch", 2026-06-11).
    # Familia de feedback_asyncpg_extract_cast_date.
    solapado = await db.scalar(text("""
        SELECT 1 FROM ocupaciones
        WHERE activo = TRUE AND tipo_recurso = :tr AND id_recurso = :ir
          AND fecha = :f AND hora_inicio < :hf AND hora_fin > :hi
          AND (CAST(:io AS integer) IS NULL OR id_ocupacion <> CAST(:io AS integer))
        LIMIT 1
    """), {"tr": tipo_recurso, "ir": int(id_recurso), "f": fecha, "hi": hora_inicio, "hf": hora_fin,
           "io": turno["id_ocupacion"]})
    if solapado:
        que = "El espacio" if tipo_recurso == "espacio" else "El agente"
        raise HTTPException(409, f"{que} ya tiene una ocupacion en ese horario")

    id_agente_turno = int(id_recurso) if tipo_recurso == "agente" else None
    id_espacio_turno = int(id_recurso) if tipo_recurso == "espacio" else None
    id_ubicacion_turno = (
        int(prest["id_espacio_ubicacion"]) if prest["id_espacio_ubicacion"] is not None
        else id_espacio_turno
    )

    sets = ["fecha = :f", "hora_inicio = :hi", "hora_fin = :hf",
            "id_tipo_prestacion = :itp", "id_agente = :ia", "id_espacio = :ie",
            "id_espacio_ubicacion = :iu",
            "fecha_modificacion = NOW()", "id_usuario_modificacion = :uid"]
    params: dict[str, Any] = {
        "id": id_turno, "f": fecha, "hi": hora_inicio, "hf": hora_fin,
        "itp": id_tipo_prestacion, "ia": id_agente_turno, "ie": id_espacio_turno,
        "iu": id_ubicacion_turno,
        "uid": user["id_usuario"],
    }
    # Lo que le cambia al vecino (no la duración ni las observaciones). Con fecha u hora nuevas la
    # confirmación, los pedidos y el recordatorio vuelven a empezar (spec §4.3, campos_al_reprogramar).
    cambio_de_horario = fecha != turno["fecha"] or hora_inicio != turno["hora_inicio"]
    avisar = (cambio_de_horario or id_tipo_prestacion != turno["id_tipo_prestacion"]
              or id_ubicacion_turno != turno["id_espacio_ubicacion"])
    if cambio_de_horario:
        for col, valor in conf.campos_al_reprogramar(datetime.combine(fecha, hora_inicio), ahora_local()).items():
            sets.append(f"{col} = :rp_{col}"); params[f"rp_{col}"] = valor
    if "observaciones" in data:
        sets.append("observaciones = :obs"); params["obs"] = data["observaciones"]
    try:
        # CAS de estado (mig 95): el WHERE repite estado='reservado' para que un
        # cancelar/cumplir concurrente no quede pisado (el SELECT de arriba pudo
        # leer un estado ya viejo). rowcount 0 => el estado cambio en el medio.
        res = await db.execute(text(
            f"UPDATE turnos SET {', '.join(sets)} WHERE id_turno = :id AND estado = 'reservado'"
        ), params)
        if res.rowcount == 0:
            await db.rollback()
            raise HTTPException(409, "El turno cambio de estado mientras se reprogramaba; actualiza la lista")

        # Sincronizar ocupacion espejo (recurso puede haber cambiado).
        if turno["id_ocupacion"]:
            await db.execute(text("""
                UPDATE ocupaciones
                SET tipo_recurso = :tr, id_recurso = :ir,
                    fecha = :f, hora_inicio = :hi, hora_fin = :hf,
                    fecha_modificacion = NOW(), id_usuario_modificacion = :uid
                WHERE id_ocupacion = :io
            """), {"tr": tipo_recurso, "ir": int(id_recurso), "f": fecha,
                   "hi": hora_inicio, "hf": hora_fin,
                   "uid": user["id_usuario"], "io": turno["id_ocupacion"]})
        await db.commit()
    except IntegrityError as e:
        await db.rollback()
        raise _error_integridad_turno(e)
    if avisar:
        background_tasks.add_task(avisar_turno, id_turno, "cambiado")
    out = await _turno_to_out(db, id_turno, id_municipio)
    return out  # type: ignore


@router.patch(
    "/{id_turno}/cumplir",
    response_model=TurnoOut,
    responses={422: {"description": "Prestación con historia de atención: intervención obligatoria y observaciones rechazadas (van a turno_atencion)"}},
)
async def cumplir_turno(
    id_turno: int,
    payload: Optional[TurnoCumplir] = None,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Marca el turno como cumplido (el ciudadano se presento y se atendio).

    Acepta una observacion opcional de la atencion (se anexa a la observacion
    del turno). Si la prestacion del turno tiene registra_atencion=TRUE
    (mig 86), exige `intervencion` (422 si falta) y registra la atencion en
    turno_atencion (historia del ciudadano) en la misma transaccion.
    Al cumplir dispara la encuesta de satisfaccion de turnos (best-effort,
    no bloquea el cumplimiento)."""
    _require_gestion(user)
    turno = (await db.execute(text("""
        SELECT t.estado, t.observaciones, t.id_ciudadano, t.id_municipio, t.id_subarea,
               t.id_agente, t.id_espacio,
               COALESCE(tp.registra_atencion, FALSE) AS registra_atencion
        FROM turnos t
        LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
        WHERE t.id_turno = :id AND t.activo = TRUE AND t.id_municipio = :m
    """), {"id": id_turno, "m": id_municipio})).mappings().first()
    if not turno:
        raise HTTPException(404, "Turno no encontrado")
    await _validar_turno_en_scope(db, user, dict(turno))
    if turno["estado"] == "cumplido":
        out = await _turno_to_out(db, id_turno, id_municipio)
        return out  # type: ignore
    # mig 105: se cumple desde 'reservado' (mesa sin colero, flujo historico) o
    # desde 'llamado' (el ciudadano fue llamado y se presento).
    if turno["estado"] not in ("reservado", "llamado"):
        raise HTTPException(409, f"Solo se puede cumplir un turno 'reservado' o 'llamado' (estado actual: '{turno['estado']}')")

    # Prestacion con historia de atencion: la intervencion es OBLIGATORIA
    # (decidido con el usuario 2026-06-11 — la historia nunca queda con huecos).
    intervencion = (payload.intervencion or "").strip() if payload else ""
    recomendaciones = (payload.recomendaciones or "").strip() if payload else ""
    if turno["registra_atencion"] and not intervencion:
        raise HTTPException(422, "Esta prestación registra historia de atención: la intervención es obligatoria para cumplir el turno")

    obs_nueva = (payload.observaciones or "").strip() if payload else ""
    # Con historia de atencion, lo que se anota al atender es dato clinico: va a
    # intervencion/recomendaciones (turno_atencion, guard HC), NUNCA a
    # turnos.observaciones, que ve el vecino y cualquiera con alcance al turno.
    if turno["registra_atencion"] and obs_nueva:
        raise HTTPException(422, "Esta prestación registra historia de atención: anotá lo atendido en intervención o recomendaciones, no en observaciones del turno (las ve el vecino)")
    sets = ["estado = 'cumplido'", "fecha_modificacion = NOW()", "id_usuario_modificacion = :uid"]
    params: dict[str, Any] = {"id": id_turno, "uid": user["id_usuario"]}
    if obs_nueva:
        prev = (turno["observaciones"] or "").strip()
        obs_final = f"{prev}\nAtención: {obs_nueva}" if prev else obs_nueva
        sets.append("observaciones = :obs"); params["obs"] = obs_final
    # CAS de estado (mig 95): sin repetir estado='reservado' en el WHERE, un
    # cancelar concurrente quedaba pisado (last-write-wins).
    res = await db.execute(text(
        f"UPDATE turnos SET {', '.join(sets)} "
        f"WHERE id_turno = :id AND estado IN ('reservado', 'llamado')"
    ), params)
    if res.rowcount == 0:
        await db.rollback()
        estado_actual = await db.scalar(text(
            "SELECT estado FROM turnos WHERE id_turno = :id"
        ), {"id": id_turno})
        if estado_actual == "cumplido":
            out = await _turno_to_out(db, id_turno, id_municipio)
            return out  # type: ignore
        raise HTTPException(409, f"Solo se puede cumplir un turno 'reservado' o 'llamado' (estado actual: '{estado_actual}')")

    if turno["registra_atencion"]:
        await db.execute(text("""
            INSERT INTO turno_atencion (
                id_turno, id_ciudadano, intervencion, recomendaciones,
                id_municipio, id_subarea, id_usuario_alta, id_usuario_modificacion
            ) VALUES (:it, :ic, :inter, :reco, :mun, :isa, :uid, :uid)
            ON CONFLICT (id_turno) DO NOTHING
        """), {
            "it": id_turno, "ic": turno["id_ciudadano"], "inter": intervencion,
            "reco": recomendaciones or None, "mun": turno["id_municipio"],
            "isa": turno["id_subarea"], "uid": user["id_usuario"],
        })
    await db.commit()

    # Dispara la encuesta de turnos (delay 24h lo maneja el dispatcher).
    # Best-effort: el cumplimiento del turno nunca falla por la encuesta.
    try:
        await encuestas_service.crear_envio_para_turno(db, id_turno)
    except Exception:
        pass

    out = await _turno_to_out(db, id_turno, id_municipio)
    return out  # type: ignore


@router.patch("/{id_turno}/llamar", response_model=TurnoOut)
async def llamar_turno(
    id_turno: int,
    payload: Optional[TurnoLlamarIn] = None,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Llama al turno en la mesa de atencion (colero, mig 105).

    - Asigna `numero_diario` la PRIMERA vez (secuencia diaria por ubicacion):
      un turno que nunca se llama no consume numero.
    - Inserta una fila en `turno_llamado` (log append-only): **re-llamar es el
      MISMO endpoint** — no cambia el estado, suma una fila y actualiza la
      pantalla.
    - Pasa el estado a 'llamado' si venia de 'reservado'.
    """
    _require_gestion(user)
    turno = (await db.execute(text("""
        SELECT t.id_turno, t.estado, t.numero_diario, t.fecha,
               t.id_espacio_ubicacion, t.id_agente, t.id_espacio,
               COALESCE(NULLIF(TRIM(eu.prefijo_colero), ''), '') AS prefijo
          FROM turnos t
          LEFT JOIN espacios_agenda eu ON eu.id_espacio = t.id_espacio_ubicacion
         WHERE t.id_turno = :id AND t.activo = TRUE AND t.id_municipio = :m
    """), {"id": id_turno, "m": id_municipio})).mappings().first()
    if not turno:
        raise HTTPException(404, "Turno no encontrado")
    await _validar_turno_en_scope(db, user, dict(turno))
    if turno["estado"] not in ("reservado", "llamado"):
        raise HTTPException(
            409,
            f"Solo se puede llamar un turno 'reservado' o 'llamado' (estado actual: '{turno['estado']}')",
        )

    numero = turno["numero_diario"]
    if not numero:
        # Secuencia diaria por UBICACION. El advisory lock evita que dos
        # operadores de la misma mesa saquen el mismo numero (mismo criterio
        # anti-carrera que la mig 95; se libera al commit).
        if not turno["id_espacio_ubicacion"]:
            raise HTTPException(
                422,
                "El turno no tiene ubicación de atención: no se le puede asignar número de colero. "
                "Asigná la ubicación en la prestación (mig 103).",
            )
        await advisory_lock_tx(
            db, f"colero:{int(turno['id_espacio_ubicacion'])}:{turno['fecha']}"
        )
        ultimo = await db.scalar(text("""
            SELECT MAX(SUBSTRING(numero_diario FROM '[0-9]+$')::int)
              FROM turnos
             WHERE id_espacio_ubicacion = :iu AND fecha = CAST(:f AS date)
               AND numero_diario IS NOT NULL
        """), {"iu": turno["id_espacio_ubicacion"], "f": turno["fecha"]})
        correlativo = int(ultimo or 0) + 1
        prefijo = turno["prefijo"] or ""
        numero = f"{prefijo}-{correlativo:03d}" if prefijo else f"{correlativo:03d}"

    puesto = (payload.puesto or "").strip() if payload and payload.puesto else None

    # CAS de estado: si alguien cumplio/cancelo el turno en el medio, no lo
    # revivimos como 'llamado'.
    res = await db.execute(text("""
        UPDATE turnos
           SET estado = 'llamado', numero_diario = :num,
               fecha_modificacion = NOW(), id_usuario_modificacion = :uid
         WHERE id_turno = :id AND estado IN ('reservado', 'llamado')
    """), {"id": id_turno, "num": numero, "uid": user["id_usuario"]})
    if res.rowcount == 0:
        await db.rollback()
        estado_actual = await db.scalar(text(
            "SELECT estado FROM turnos WHERE id_turno = :id"
        ), {"id": id_turno})
        raise HTTPException(
            409,
            f"Solo se puede llamar un turno 'reservado' o 'llamado' (estado actual: '{estado_actual}')",
        )

    await db.execute(text("""
        INSERT INTO turno_llamado (id_turno, puesto, id_usuario_llama,
                                   id_usuario_alta, id_usuario_modificacion, id_municipio)
        VALUES (:it, :pu, :uid, :uid, :uid, :m)
    """), {"it": id_turno, "pu": puesto, "uid": user["id_usuario"], "m": id_municipio})
    await db.commit()

    out = await _turno_to_out(db, id_turno, id_municipio)
    return out  # type: ignore


@router.patch("/{id_turno}/ausente", response_model=TurnoOut)
async def marcar_ausente(
    id_turno: int,
    payload: Optional[TurnoAusenteIn] = None,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Marca que el ciudadano no se presento (colero, mig 105).

    Se acepta desde 'llamado' (lo llamamos y no vino) y tambien desde
    'reservado' (la mesa cierra el turno sin haberlo llamado). La ocupacion
    espejo se MANTIENE: el turno ocurrio y su slot es historico, igual que un
    cumplido — solo cancelar libera la grilla.
    """
    _require_gestion(user)
    turno = (await db.execute(text(
        "SELECT estado, observaciones, id_agente, id_espacio FROM turnos "
        " WHERE id_turno = :id AND activo = TRUE AND id_municipio = :m"
    ), {"id": id_turno, "m": id_municipio})).mappings().first()
    if not turno:
        raise HTTPException(404, "Turno no encontrado")
    await _validar_turno_en_scope(db, user, dict(turno))
    if turno["estado"] == "ausente":
        out = await _turno_to_out(db, id_turno, id_municipio)
        return out  # type: ignore
    if turno["estado"] not in ("reservado", "llamado"):
        raise HTTPException(
            409,
            f"Solo se puede marcar ausente un turno 'reservado' o 'llamado' (estado actual: '{turno['estado']}')",
        )

    sets = ["estado = 'ausente'", "fecha_modificacion = NOW()", "id_usuario_modificacion = :uid"]
    params: dict[str, Any] = {"id": id_turno, "uid": user["id_usuario"]}
    obs_nueva = (payload.observaciones or "").strip() if payload and payload.observaciones else ""
    if obs_nueva:
        prev = (turno["observaciones"] or "").strip()
        sets.append("observaciones = :obs")
        params["obs"] = f"{prev}\nAusente: {obs_nueva}" if prev else f"Ausente: {obs_nueva}"

    res = await db.execute(text(
        f"UPDATE turnos SET {', '.join(sets)} "
        f"WHERE id_turno = :id AND estado IN ('reservado', 'llamado')"
    ), params)
    if res.rowcount == 0:
        await db.rollback()
        estado_actual = await db.scalar(text(
            "SELECT estado FROM turnos WHERE id_turno = :id"
        ), {"id": id_turno})
        if estado_actual == "ausente":
            out = await _turno_to_out(db, id_turno, id_municipio)
            return out  # type: ignore
        raise HTTPException(
            409,
            f"Solo se puede marcar ausente un turno 'reservado' o 'llamado' (estado actual: '{estado_actual}')",
        )
    await db.commit()
    out = await _turno_to_out(db, id_turno, id_municipio)
    return out  # type: ignore


async def _turno_para_mutar(db: AsyncSession, user: dict, id_turno: int, id_municipio: int) -> None:
    """Pre-chequeo de cancelar y confirmar: existe en el municipio y cae en el alcance del usuario."""
    turno = (await db.execute(text(
        "SELECT id_agente, id_espacio FROM turnos "
        "WHERE id_turno = :id AND activo = TRUE AND id_municipio = :m"
    ), {"id": id_turno, "m": id_municipio})).mappings().first()
    if not turno:
        raise HTTPException(404, "Turno no encontrado")
    await _validar_turno_en_scope(db, user, dict(turno))


@router.patch("/{id_turno}/cancelar", response_model=TurnoOut)
async def cancelar_turno(
    id_turno: int,
    background_tasks: BackgroundTasks,
    payload: Optional[CancelarIn] = None,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Cancela el turno y soft-deletea su ocupacion espejo (libera la grilla). Body opcional con la causa
    («A pedido del vecino» / «Por decisión del municipio») y un motivo interno; sin body, `municipio`.
    También se cancela un turno ya llamado (mig 105: el ciudadano se fue). Repetirla es idempotente."""
    _require_gestion(user)
    datos = payload or CancelarIn()
    await _turno_para_mutar(db, user, id_turno, id_municipio)
    try:
        # CAS de estado (mig 95) en el servicio: un cumplir concurrente no queda pisado.
        cancelado = await conf.cancelar_turno(
            db, id_turno, causa=datos.causa, motivo=datos.motivo, uid=user["id_usuario"],
            desde_estados=("reservado", "llamado"), id_municipio=id_municipio)
    except conf.EstadoInvalido as e:
        await db.rollback()
        raise error_estado("turno", e)
    await db.commit()
    if cancelado:
        background_tasks.add_task(avisar_turno, id_turno,
                                  "cancelado_a_pedido" if datos.causa == "vecino" else "cancelado")
    out = await _turno_to_out(db, id_turno, id_municipio)
    return out  # type: ignore


@router.patch("/{id_turno}/confirmar", response_model=TurnoOut,
              responses={409: {"description": "Estado inválido"}})
async def confirmar_turno(
    id_turno: int,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """«Confirmó»: el vecino avisó por teléfono o en ventanilla que va a ir (spec §4.6). Mismo guard que
    cancelar. Confirmar algo ya confirmado devuelve el turno; cancelado, cerrado o pasado → 409."""
    _require_gestion(user)
    await _turno_para_mutar(db, user, id_turno, id_municipio)
    try:
        await conf.confirmar_turno(db, id_turno, uid=user["id_usuario"], id_municipio=id_municipio)
    except conf.EstadoInvalido as e:
        await db.rollback()
        raise error_estado("turno", e)
    await db.commit()
    out = await _turno_to_out(db, id_turno, id_municipio)
    return out  # type: ignore
