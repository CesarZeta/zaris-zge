"""
Router publico del modulo Agenda — endpoints sin JWT para autoservicio.

Acceso por token UUID (no enumerable):
  - eventos.token_publico     : abre el form de reserva del evento.
  - evento_reservas.token_reserva : permite ver, confirmar (POST, página del correo) o cancelar (DELETE,
    causa `vecino`) una reserva individual. El GET solo lee: los antivirus de correo abren los links.
Ninguna respuesta lleva el motivo de cancelación del agente: es interno (spec §5).

La entrada se reserva desde el portal del vecino (`publico_entradas_vecino.py`): toda transacción
empieza por el registro de la persona (César, 2026-11-23). `POST /reservar` responde 410.
"""
from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.sistema import fijar_por_token
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.agenda_v2 import (
    EventoPublicoOut,
    ReservaPublicaOut,
)
from app.middleware.rate_limit import check_rate_limit
from app.services import confirmacion_turnos as conf
from app.api.routes._confirmacion_http import error_estado
from app.services.agenda import cupo_disponible
from app.utils.request_helpers import get_real_ip


router = APIRouter(prefix="/api/v1/agenda/publico", tags=["agenda-publico"])
logger = logging.getLogger("zaris.agenda_publico")

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def _validate_uuid(token: str, label: str) -> None:
    """Token basura -> 404 ANTES de la consulta (un CAST a uuid fallido daría 500, CLAUDE.md §5)."""
    # uuid.UUID es la validación de la regla del proyecto; el regex se conserva porque es más estricto
    # (uuid.UUID acepta también llaves, «urn:uuid:» o sin guiones) y es el formato que emite la base.
    try:
        uuid.UUID(token)
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label} invalido")
    if not UUID_RE.match(token):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{label} invalido")


async def _evento_publico_por_token(db: AsyncSession, token: str) -> Optional[dict[str, Any]]:
    """Devuelve el evento (vista publica) si el token es valido + autoservicio
    abierto + evento activo. Si algo falla, None — el caller decide el error
    (404 generico para no filtrar si existe o no)."""
    _validate_uuid(token, "Token")
    await fijar_por_token(db, token, "evento")  # segunda barrera (IT-01 F6): municipio del token
    row = (await db.execute(text("""
        SELECT e.id_evento, e.nombre, e.descripcion,
               e.fecha, e.hora_inicio, e.hora_fin,
               e.capacidad_ciudadanos, e.tipo_qr, e.admite_autoservicio,
               e.activo, ee.codigo AS estado_codigo, e.id_municipio,
               ea.nombre AS espacio_nombre, ea.direccion AS espacio_direccion
          FROM eventos e
          LEFT JOIN estado_evento ee ON ee.id_estado_evento = e.id_estado_evento
          LEFT JOIN espacios_agenda ea ON ea.id_espacio = e.id_espacio
         WHERE e.token_publico = CAST(:t AS UUID)
    """), {"t": token})).mappings().first()
    if not row:
        return None
    return dict(row)


async def _build_evento_publico_out(db: AsyncSession, evento: dict[str, Any]) -> EventoPublicoOut:
    cupo = await cupo_disponible(db, int(evento["id_evento"]))
    return EventoPublicoOut(
        id_evento=int(evento["id_evento"]),
        nombre=evento["nombre"],
        descripcion=evento.get("descripcion"),
        fecha=evento["fecha"],
        hora_inicio=evento["hora_inicio"],
        hora_fin=evento["hora_fin"],
        cupo_disponible=cupo,
        estado_codigo=evento["estado_codigo"] or "",
        admite_autoservicio=bool(evento["admite_autoservicio"]),
        tipo_qr=evento["tipo_qr"],
        espacio_nombre=evento.get("espacio_nombre"),
        espacio_direccion=evento.get("espacio_direccion"),
    )


# =============================================================================
# GET evento publico
# =============================================================================
@router.get("/evento/{token_publico}", response_model=EventoPublicoOut)
async def obtener_evento_publico(
    token_publico: str,
    db: AsyncSession = Depends(get_db),
):
    """Datos minimos del evento para mostrar al ciudadano antes de reservar.
    Devuelve 404 si el token no existe, si el evento esta inactivo o si
    `admite_autoservicio=FALSE` (no se filtra el motivo a proposito)."""
    ev = await _evento_publico_por_token(db, token_publico)
    if not ev or not ev["activo"] or not ev["admite_autoservicio"]:
        raise HTTPException(404, "Evento no encontrado o no disponible")
    return await _build_evento_publico_out(db, ev)


# =============================================================================
# POST reservar
# =============================================================================
@router.post("/evento/{token_publico}/reservar", status_code=410)
async def reservar_publico(token_publico: str):
    """Cerrado: la reserva sin cuenta creaba personas con solo el DNI y datos de relleno."""
    raise HTTPException(410, "Para reservar tu entrada ingresá al portal del vecino con tu cuenta.")


# =============================================================================
# GET reserva publica (por token_reserva)
# =============================================================================
async def _reserva_publica_por_token(
    db: AsyncSession, token_reserva: str,
) -> Optional[dict[str, Any]]:
    _validate_uuid(token_reserva, "Token")
    await fijar_por_token(db, token_reserva, "reserva")  # segunda barrera (IT-01 F6): municipio del token
    row = (await db.execute(text("""
        SELECT r.id_evento_reserva, r.id_evento, r.id_ciudadano,
               r.token_reserva, r.qr_codigo, r.origen, r.activo, r.id_municipio,
               -- Confirmación (mig 149). Sin motivo_cancelacion: es interno.
               r.confirmacion_pedida_en, r.confirmado_en, r.causa_cancelacion,
               er.codigo AS estado_codigo,
               c.apellido AS ciudadano_apellido,
               c.nombre   AS ciudadano_nombre,
               c.doc_nro  AS ciudadano_dni
          FROM evento_reservas r
          LEFT JOIN estado_reserva er ON er.id_estado_reserva = r.id_estado_reserva
          LEFT JOIN ciudadanos     c  ON c.id_ciudadano       = r.id_ciudadano
         WHERE r.token_reserva = CAST(:t AS UUID)
    """), {"t": token_reserva})).mappings().first()
    return dict(row) if row else None


async def _reserva_publica_out(db: AsyncSession, token_reserva: str) -> ReservaPublicaOut:
    """Reserva (incluyendo QR), su confirmación y el evento. 404 si no existe o está dada de baja."""
    rsv = await _reserva_publica_por_token(db, token_reserva)
    if not rsv or not rsv["activo"]:
        raise HTTPException(404, "Reserva no encontrada")
    ev_row = (await db.execute(text("""
        SELECT e.id_evento, e.nombre, e.descripcion,
               e.fecha, e.hora_inicio, e.hora_fin,
               e.capacidad_ciudadanos, e.tipo_qr, e.admite_autoservicio,
               e.activo, ee.codigo AS estado_codigo,
               -- Dónde (spec §8.2): la página del correo lo muestra; con el código alcanza.
               ea.nombre AS espacio_nombre, ea.direccion AS espacio_direccion
          FROM eventos e
          LEFT JOIN estado_evento ee ON ee.id_estado_evento = e.id_estado_evento
          LEFT JOIN espacios_agenda ea ON ea.id_espacio = e.id_espacio
         WHERE e.id_evento = :e
    """), {"e": int(rsv["id_evento"])})).mappings().first()
    if not ev_row:
        raise HTTPException(404, "Evento no encontrado")
    evento_dict = dict(ev_row)
    # Con el estado del evento: si está suspendido, la reserva no se ofrece para confirmar.
    confirmacion = conf.confirmacion_reserva({**rsv, "estado_evento": evento_dict["estado_codigo"]},
                                             evento_dict["fecha"], evento_dict["hora_inicio"], backoffice=False)
    return ReservaPublicaOut(
        id_evento_reserva=int(rsv["id_evento_reserva"]),
        token_reserva=str(rsv["token_reserva"]),
        qr_codigo=rsv.get("qr_codigo"),
        estado_codigo=rsv["estado_codigo"] or "",
        origen=rsv["origen"],
        ciudadano_apellido=rsv.get("ciudadano_apellido"),
        ciudadano_nombre=rsv.get("ciudadano_nombre"),
        ciudadano_dni=rsv.get("ciudadano_dni"),
        evento=await _build_evento_publico_out(db, evento_dict),
        **confirmacion,
    )


@router.get("/reserva/{token_reserva}", response_model=ReservaPublicaOut)
async def obtener_reserva_publica(
    token_reserva: str,
    db: AsyncSession = Depends(get_db),
):
    """Devuelve los datos de la reserva (incluyendo QR), su confirmación y el evento. Solo lee."""
    return await _reserva_publica_out(db, token_reserva)


# =============================================================================
# DELETE reserva publica (cancelar) y POST confirmar
# =============================================================================
async def _reserva_vigente(db: AsyncSession, token_reserva: str) -> dict[str, Any]:
    rsv = await _reserva_publica_por_token(db, token_reserva)
    if not rsv or not rsv["activo"]:
        raise HTTPException(404, "Reserva no encontrada")
    return rsv


@router.delete("/reserva/{token_reserva}", response_model=ReservaPublicaOut)
async def cancelar_reserva_publica(
    token_reserva: str,
    db: AsyncSession = Depends(get_db),
):
    """«No voy a ir»: cancela la reserva con causa `vecino` (no la elimina). Idempotente; una ya
    acreditada no se cancela por esta vía (mig 95). La auditoría de Agenda la escribe el servicio."""
    rsv = await _reserva_vigente(db, token_reserva)
    try:
        # CAS de estado (mig 95) en el servicio: no pisa un acreditar-QR concurrente del backoffice.
        await conf.cancelar_reserva(db, int(rsv["id_evento_reserva"]), causa="vecino", motivo=None, uid=None,
                                    origen="autoservicio_publico", id_municipio=int(rsv["id_municipio"]))
    except conf.EstadoInvalido as e:
        await db.rollback()
        raise error_estado("entrada", e)
    await db.commit()
    return await _reserva_publica_out(db, token_reserva)


@router.post("/reserva/{token_reserva}/confirmar", response_model=ReservaPublicaOut,
             responses={409: {"description": "Estado inválido"}})
async def confirmar_reserva_publica(
    token_reserva: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """«Confirmo que voy» desde la página del correo (sin sesión: el código alcanza). Idempotente;
    cancelada, usada, evento suspendido o terminado, o ya empezado -> 409 con texto claro."""
    check_rate_limit(f"confpub:{get_real_ip(request)}", max_requests=10, window_seconds=60)
    rsv = await _reserva_vigente(db, token_reserva)
    try:
        await conf.confirmar_reserva(db, int(rsv["id_evento_reserva"]), uid=None, origen="autoservicio_publico",
                                     id_municipio=int(rsv["id_municipio"]))
    except conf.EstadoInvalido as e:
        await db.rollback()
        raise error_estado("entrada", e)
    await db.commit()
    return await _reserva_publica_out(db, token_reserva)
