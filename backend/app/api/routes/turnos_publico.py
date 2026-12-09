"""
Router publico del modulo Turnos — endpoints sin JWT para autoservicio
(replanteado en mig 71).

El ciudadano elige una PRESTACION (que ya define el recurso fijo: un agente o
un lugar de atencion) y un slot libre. El backend calcula los slots cruzando la
disponibilidad efectiva del recurso de la prestacion con sus ocupaciones.

Flujo del ciudadano:
  1. GET    /api/v1/turnos/publico/prestaciones          -> elige la prestacion
  2. GET    /api/v1/turnos/publico/slots?id_tipo_prestacion= -> elige dia y hora
  3. GET    /api/v1/turnos/publico/turno/{token}         -> consulta despues (NO confirma: los antivirus
                                                             de correo abren los links, spec §6.3)
  4. DELETE /api/v1/turnos/publico/turno/{token}         -> cancela (causa `vecino`)
  5. POST   /api/v1/turnos/publico/turno/{token}/confirmar -> «Confirmo que voy» (página del correo)

Ninguna respuesta lleva el motivo de cancelación del agente: es interno (spec §5).

El turno se saca desde el portal del vecino (`publico_turnos_vecino.py`): toda transacción empieza por
el registro de la persona (César, 2026-11-23). `POST /reservar` responde 410.
"""
from __future__ import annotations

import logging
import re
import uuid
from datetime import date, datetime, time, timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.utils.request_helpers import get_real_ip
from app.middleware.rate_limit import check_rate_limit
from app.core.sistema import fijar_por_token
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.municipio import municipio_de_origen
from app.schemas.turnos import (
    PantallaColeroOut,
    PrestacionPublicaOut,
    SlotLibreOut,
    TurnoPublicoOut,
)
from app.services import confirmacion_turnos as conf
from app.api.routes._confirmacion_http import error_estado
from app.services.agenda import (
    disponibilidad_efectiva,
)
from app.utils.fechas import ahora_local, hoy_local


router = APIRouter(prefix="/api/v1/turnos/publico", tags=["turnos-publico"])
logger = logging.getLogger("zaris.turnos_publico")

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)

MSJ_RESERVA_CON_CUENTA = "Para sacar un turno ingresá al portal del vecino con tu cuenta."

DIAS_VENTANA_DEFAULT = 14
DIAS_VENTANA_MAX = 30


def _validate_uuid(token: str) -> None:
    """Token basura -> 404 ANTES de la consulta (un CAST a uuid fallido daría 500, CLAUDE.md §5)."""
    # uuid.UUID es la validación de la regla del proyecto; el regex se conserva porque es más estricto
    # (uuid.UUID acepta también llaves, «urn:uuid:» o sin guiones) y es el formato que emite la base.
    try:
        uuid.UUID(token)
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Turno no encontrado")
    if not UUID_RE.match(token):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Turno no encontrado")


def _slots_de_rango(
    rango_ini: time, rango_fin: time, duracion_min: int,
) -> list[tuple[time, time]]:
    """Parte un rango horario en slots consecutivos de `duracion_min`.
    Descarta el ultimo slot si no entra completo."""
    out: list[tuple[time, time]] = []
    cursor = datetime.combine(date.min, rango_ini)
    fin = datetime.combine(date.min, rango_fin)
    paso = timedelta(minutes=duracion_min)
    while cursor + paso <= fin:
        out.append((cursor.time(), (cursor + paso).time()))
        cursor += paso
    return out


def _solapa(a_ini: time, a_fin: time, b_ini: time, b_fin: time) -> bool:
    return a_ini < b_fin and a_fin > b_ini


async def _resolver_prestacion(
    db: AsyncSession, id_tipo_prestacion: int, id_municipio: int,
) -> dict[str, Any]:
    """Devuelve la prestacion activa del municipio con su recurso resuelto, o 404."""
    prest = (await db.execute(text("""
        SELECT tp.id_tipo_prestacion, tp.tipo_recurso, tp.id_agente, tp.id_espacio,
               tp.duracion_min, tp.id_espacio_ubicacion, tp.id_municipio,
               CASE WHEN tp.tipo_recurso = 'espacio' THEN e.nombre
                    ELSE COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') END AS recurso_nombre,
               tp.id_subarea
        FROM tipo_prestacion tp
        LEFT JOIN agentes         a ON a.id_agente  = tp.id_agente
        LEFT JOIN espacios_agenda e ON e.id_espacio = tp.id_espacio
        WHERE tp.id_tipo_prestacion = :id AND tp.activo = TRUE AND tp.id_municipio = :m
    """), {"id": id_tipo_prestacion, "m": id_municipio})).mappings().first()
    if not prest:
        raise HTTPException(404, "Prestación no encontrada o inactiva")
    tr = prest["tipo_recurso"]
    id_recurso = prest["id_agente"] if tr == "agente" else prest["id_espacio"]
    if id_recurso is None:
        raise HTTPException(422, "La prestación no tiene un recurso válido asignado")
    # Ubicacion de atencion (mig 103): la de la prestacion o, si el recurso es
    # un espacio, ese mismo espacio. Se copia al turno en TODAS las vias.
    id_ubicacion = prest["id_espacio_ubicacion"]
    if id_ubicacion is None and tr == "espacio":
        id_ubicacion = int(id_recurso)
    return {
        "tipo_recurso": tr,
        "id_recurso": int(id_recurso),
        "recurso_nombre": prest["recurso_nombre"],
        "duracion_min": int(prest["duracion_min"]),
        "id_subarea": prest["id_subarea"],
        "id_espacio_ubicacion": id_ubicacion,
        "id_municipio": int(prest["id_municipio"]),
    }


# =============================================================================
# 1. Prestaciones publicables
# =============================================================================
@router.get("/prestaciones", response_model=list[PrestacionPublicaOut])
async def listar_prestaciones_publico(
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_de_origen),
):
    """Prestaciones activas cuyo recurso tiene disponibilidad cargada. Una
    prestacion sin disponibilidad no genera slots, asi que no se ofrece."""
    rows = (await db.execute(text("""
        SELECT tp.id_tipo_prestacion, tp.nombre, tp.descripcion, tp.clase, tp.duracion_min,
               CASE WHEN tp.tipo_recurso = 'espacio' THEN e.nombre
                    ELSE COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') END AS recurso_nombre
        FROM tipo_prestacion tp
        LEFT JOIN agentes         a ON a.id_agente  = tp.id_agente
        LEFT JOIN espacios_agenda e ON e.id_espacio = tp.id_espacio
        WHERE tp.activo = TRUE AND tp.id_municipio = :m
          AND (
            -- recurso agente con disponibilidad propia
            (tp.tipo_recurso = 'agente' AND EXISTS (
              SELECT 1 FROM disponibilidad_recurso d
              WHERE d.tipo_recurso = 'agente' AND d.id_recurso = tp.id_agente AND d.activo = TRUE
                AND d.id_municipio = :m
            ))
            OR
            -- recurso espacio: desatendido con disponibilidad propia, o atendido
            -- con al menos un agente vinculado con disponibilidad.
            (tp.tipo_recurso = 'espacio' AND (
              EXISTS (
                SELECT 1 FROM disponibilidad_recurso d
                WHERE d.tipo_recurso = 'espacio' AND d.id_recurso = tp.id_espacio AND d.activo = TRUE
                  AND d.id_municipio = :m
              )
              OR EXISTS (
                SELECT 1 FROM espacio_agentes ea
                JOIN disponibilidad_recurso d
                  ON d.tipo_recurso = 'agente' AND d.id_recurso = ea.id_agente AND d.activo = TRUE
                 AND d.id_municipio = :m
                WHERE ea.id_espacio = tp.id_espacio AND ea.activo = TRUE
              )
            ))
          )
        ORDER BY tp.nombre
    """), {"m": id_municipio})).mappings().all()
    return [dict(r) for r in rows]


# =============================================================================
# 2. Slots libres de la prestacion
# =============================================================================
async def _slots_libres_recurso(
    db: AsyncSession,
    tipo_recurso: str,
    id_recurso: int,
    recurso_nombre: str,
    duracion_min: int,
    fecha: date,
    id_municipio: int,
) -> list[dict[str, Any]]:
    """Slots libres de un recurso para una fecha: parte su disponibilidad
    efectiva en bloques de `duracion_min` y descarta los que se solapan con una
    ocupacion existente del mismo recurso. Para HOY descarta ademas los slots
    cuyo inicio ya paso (hora local del municipio, no UTC del server)."""
    ahora = ahora_local()
    if fecha < ahora.date():
        return []
    hora_corte = ahora.time() if fecha == ahora.date() else None

    rangos = await disponibilidad_efectiva(db, tipo_recurso, id_recurso, fecha, id_municipio=id_municipio)
    if not rangos:
        return []

    ocup = (await db.execute(text("""
        SELECT hora_inicio, hora_fin
        FROM ocupaciones
        WHERE activo = TRUE AND tipo_recurso = :tr AND id_recurso = :ir AND fecha = :f
          AND id_municipio = :m
    """), {"tr": tipo_recurso, "ir": id_recurso, "f": fecha, "m": id_municipio})).mappings().all()
    ocupadas = [(o["hora_inicio"], o["hora_fin"]) for o in ocup]

    out: list[dict[str, Any]] = []
    for r in rangos:
        for (s_ini, s_fin) in _slots_de_rango(r["hora_inicio"], r["hora_fin"], duracion_min):
            if hora_corte is not None and s_ini <= hora_corte:
                continue
            if any(_solapa(s_ini, s_fin, o_ini, o_fin) for (o_ini, o_fin) in ocupadas):
                continue
            out.append({
                "tipo_recurso": tipo_recurso,
                "id_recurso": id_recurso,
                "recurso_nombre": recurso_nombre,
                "fecha": fecha,
                "hora_inicio": s_ini,
                "hora_fin": s_fin,
            })
    return out


@router.get("/slots", response_model=list[SlotLibreOut])
async def listar_slots_publico(
    id_tipo_prestacion: int = Query(..., description="Prestación: define recurso + duración"),
    fecha_desde: Optional[date] = Query(None, description="Default: hoy"),
    dias: int = Query(DIAS_VENTANA_DEFAULT, ge=1, le=DIAS_VENTANA_MAX),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_de_origen),
):
    """Slots libres del recurso de la prestacion en una ventana de `dias`."""
    prest = await _resolver_prestacion(db, id_tipo_prestacion, id_municipio)
    desde = fecha_desde or date.today()
    out: list[dict[str, Any]] = []
    for offset in range(dias):
        f = desde + timedelta(days=offset)
        out.extend(await _slots_libres_recurso(
            db, prest["tipo_recurso"], prest["id_recurso"],
            prest["recurso_nombre"] or "", prest["duracion_min"], f, prest["id_municipio"],
        ))
    return out


# =============================================================================
# 3. Reservar turno
# =============================================================================
async def _turno_publico_out(db: AsyncSession, id_turno: int) -> Optional[dict[str, Any]]:
    row = (await db.execute(text("""
        SELECT t.id_turno, CAST(t.token_turno AS TEXT) AS token_turno,
               t.estado, t.fecha, t.hora_inicio, t.hora_fin,
               tp.nombre AS prestacion_nombre,
               CASE WHEN t.id_espacio IS NOT NULL THEN e.nombre
                    ELSE COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') END AS recurso_nombre,
               c.apellido AS ciudadano_apellido,
               c.nombre   AS ciudadano_nombre,
               c.doc_nro  AS ciudadano_dni
        FROM turnos t
        LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
        LEFT JOIN agentes         a  ON a.id_agente            = t.id_agente
        LEFT JOIN espacios_agenda e  ON e.id_espacio           = t.id_espacio
        LEFT JOIN ciudadanos      c  ON c.id_ciudadano         = t.id_ciudadano
        WHERE t.id_turno = :id
    """), {"id": id_turno})).mappings().first()
    return dict(row) if row else None


@router.post("/reservar", status_code=410)
async def reservar_turno_publico():
    """Cerrado: la reserva sin cuenta creaba personas con solo el DNI y datos de relleno."""
    raise HTTPException(410, MSJ_RESERVA_CON_CUENTA)


# =============================================================================
# 4 + 5. Consultar / cancelar por token
# =============================================================================
async def _turno_por_token(db: AsyncSession, token: str) -> Optional[dict[str, Any]]:
    _validate_uuid(token)
    await fijar_por_token(db, token, "turno")  # segunda barrera (IT-01 F6): municipio del token
    row = (await db.execute(text("""
        SELECT t.id_turno, CAST(t.token_turno AS TEXT) AS token_turno,
               t.id_ocupacion, t.estado, t.fecha, t.hora_inicio, t.hora_fin, t.activo, t.id_municipio,
               -- Confirmación (mig 149). Sin motivo_cancelacion: es interno.
               t.confirmacion_pedida_en, t.confirmado_en, t.causa_cancelacion,
               tp.nombre AS prestacion_nombre,
               CASE WHEN t.id_espacio IS NOT NULL THEN e.nombre
                    ELSE COALESCE(a.apellido, '') || ', ' || COALESCE(a.nombre, '') END AS recurso_nombre,
               -- Dónde (spec §8.2): la página del correo muestra el detalle (con el código alcanza).
               (t.id_espacio IS NOT NULL) AS es_espacio,
               u.nombre    AS ubicacion_nombre,
               u.direccion AS ubicacion_direccion,
               c.apellido AS ciudadano_apellido,
               c.nombre   AS ciudadano_nombre,
               c.doc_nro  AS ciudadano_dni
        FROM turnos t
        LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
        LEFT JOIN agentes         a  ON a.id_agente            = t.id_agente
        LEFT JOIN espacios_agenda e  ON e.id_espacio           = t.id_espacio
        LEFT JOIN espacios_agenda u  ON u.id_espacio           = COALESCE(t.id_espacio_ubicacion, t.id_espacio)
        LEFT JOIN ciudadanos      c  ON c.id_ciudadano         = t.id_ciudadano
        WHERE t.token_turno = CAST(:t AS UUID)
    """), {"t": token})).mappings().first()
    if not row:
        return None
    d = dict(row)
    d.update(conf.confirmacion_turno(d, backoffice=False))
    return d


async def _turno_vigente_por_token(db: AsyncSession, token: str) -> dict[str, Any]:
    t = await _turno_por_token(db, token)
    if not t or not t["activo"]:
        raise HTTPException(404, "Turno no encontrado")
    return t


@router.get("/turno/{token_turno}", response_model=TurnoPublicoOut)
async def obtener_turno_publico(
    token_turno: str,
    db: AsyncSession = Depends(get_db),
):
    """Solo lee: NO confirma ni cancela (los antivirus de correo abren los links)."""
    return await _turno_vigente_por_token(db, token_turno)


@router.delete("/turno/{token_turno}", response_model=TurnoPublicoOut)
async def cancelar_turno_publico(
    token_turno: str,
    db: AsyncSession = Depends(get_db),
):
    """«No voy a ir»: cancela el turno con causa `vecino` y libera la ocupacion espejo. Idempotente."""
    t = await _turno_vigente_por_token(db, token_turno)
    try:
        # CAS de estado (mig 95) en el servicio: no pisa un cumplir concurrente del backoffice.
        await conf.cancelar_turno(db, int(t["id_turno"]), causa="vecino", motivo=None, uid=None,
                                  id_municipio=int(t["id_municipio"]))
    except conf.EstadoInvalido as e:
        await db.rollback()
        raise error_estado("turno", e)
    await db.commit()
    return await _turno_vigente_por_token(db, token_turno)


@router.post("/turno/{token_turno}/confirmar", response_model=TurnoPublicoOut,
             responses={409: {"description": "Estado inválido"}})
async def confirmar_turno_publico(
    token_turno: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """«Confirmo que voy» desde la página del correo (sin sesión: el código alcanza). Idempotente;
    cancelado, cerrado o pasado -> 409 con texto claro."""
    check_rate_limit(f"confpub:{get_real_ip(request)}", max_requests=10, window_seconds=60)
    t = await _turno_vigente_por_token(db, token_turno)
    try:
        await conf.confirmar_turno(db, int(t["id_turno"]), uid=None, id_municipio=int(t["id_municipio"]))
    except conf.EstadoInvalido as e:
        await db.rollback()
        raise error_estado("turno", e)
    await db.commit()
    return await _turno_vigente_por_token(db, token_turno)


# =============================================================================
# Pantalla del colero (mig 105, F3 plan ATENCION) — TV de la sala de espera.
#
# Va en ESTE router (publico, sin auth y registrado ANTES de turnos_router en
# main.py) y no como `/turnos/pantalla/{token}` dentro del router autenticado:
# abrir un hueco sin `Depends(get_current_user)` ahi seria fragil ante un guard
# futuro a nivel router, que ademas no se puede anular por handler
# ([[reference_fastapi_router_dependencies_no_override]]).
#
# PRIVACIDAD (decision de Cesar 2026-09-01): la pantalla es un monitor a la
# vista de cualquiera en la sala. Muestra SOLO numero + "Nombre I." — nunca
# apellido completo, DNI, prestacion, agente ni id de turno. La proyeccion se
# hace EN SQL para que no haya forma de que un campo sensible viaje al cliente.
# =============================================================================
@router.get("/pantalla/{token_pantalla}", response_model=PantallaColeroOut)
async def pantalla_colero(
    token_pantalla: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Estado del colero de una ubicacion, para la TV de la sala (sin auth).

    La pantalla la refresca un polling corto, por eso el rate limit es mas
    holgado que el de reservas y usa **prefijo propio** (`pantalla:`): sin el,
    compartiria bucket por IP con los otros endpoints publicos y una TV
    consumiria el cupo de las reservas de esa misma IP (§5).
    """
    check_rate_limit(f"pantalla:{get_real_ip(request)}", max_requests=60, window_seconds=60)

    # Un token que no es UUID hace explotar el CAST en Postgres (500). Es un
    # endpoint publico: cualquiera puede pegarle con basura y llenar los logs de
    # excepciones. Un token invalido y uno inexistente son el MISMO caso para
    # quien mira: 404. (Cazado probando prod, 2026-09-06.)
    try:
        uuid.UUID(token_pantalla)
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(404, "Pantalla no encontrada")

    await fijar_por_token(db, token_pantalla, "pantalla")  # segunda barrera (IT-01 F6): municipio del token
    espacio = (await db.execute(text("""
        SELECT id_espacio, nombre FROM espacios_agenda
         WHERE token_pantalla = CAST(:tok AS uuid) AND activo = TRUE
    """), {"tok": token_pantalla})).mappings().first()
    if not espacio:
        raise HTTPException(404, "Pantalla no encontrada")

    hoy = hoy_local()

    # Una sola pasada: el ultimo llamado de cada turno del dia con numero.
    # `nombre_display` se arma en SQL (ver nota de privacidad arriba).
    filas = (await db.execute(text("""
        SELECT t.numero_diario AS numero,
               TRIM(COALESCE(c.nombre, '')) ||
                   CASE WHEN COALESCE(c.apellido, '') <> ''
                        THEN ' ' || UPPER(LEFT(TRIM(c.apellido), 1)) || '.'
                        ELSE '' END AS nombre_display,
               ll.puesto, ll.llamado_en,
               t.estado
          FROM turnos t
          JOIN LATERAL (
              SELECT l.llamado_en, l.puesto FROM turno_llamado l
               WHERE l.id_turno = t.id_turno AND l.activo = TRUE
               ORDER BY l.llamado_en DESC LIMIT 1
          ) ll ON TRUE
          LEFT JOIN ciudadanos c ON c.id_ciudadano = t.id_ciudadano
         WHERE t.id_espacio_ubicacion = :ie
           AND t.fecha = CAST(:f AS date)
           AND t.activo = TRUE
           AND t.numero_diario IS NOT NULL
         ORDER BY ll.llamado_en DESC
         LIMIT 12
    """), {"ie": espacio["id_espacio"], "f": hoy})).mappings().all()

    llamando: list[dict[str, Any]] = []
    previos: list[dict[str, Any]] = []
    for f in filas:
        item = {
            "numero": f["numero"],
            "nombre_display": (f["nombre_display"] or "").strip() or "—",
            "puesto": f["puesto"],
            "llamado_en": f["llamado_en"],
        }
        # "Llamando" = los que siguen en estado llamado (nadie los cerro aun).
        if f["estado"] == "llamado" and len(llamando) < 3:
            llamando.append(item)
        elif len(previos) < 8:
            previos.append(item)

    return {
        "ubicacion_nombre": espacio["nombre"],
        "fecha": hoy,
        "llamando": llamando,
        "previos": previos,
    }
