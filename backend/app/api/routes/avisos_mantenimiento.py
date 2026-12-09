"""
ZARIS API — Confirmación y recordatorio de turnos y entradas (cron cada 30 min; planes/PLAN_AVISOS_TURNOS_ENTRADAS.md
y spec planes/superpowers/specs/2026-12-07-confirmacion-turnos-entradas-design.md §6.4).

Cada pasada, por municipio: desiste lo que no se confirmó a tiempo, pide la confirmación (48 h antes),
reitera el pedido (36 h antes) y recuerda lo confirmado para mañana. Solo actúa entre las 8 y las 22 h
del municipio (`VENTANA_AVISOS`).

Auth: header X-Dispatcher-Token (no JWT), como los demás procesos de máquina. Idempotente: cada pedido,
último aviso y recordatorio sale una sola vez (`confirmacion_pedida_en`, `confirmacion_reiterada_en`,
`recordado_en`, migs 144 y 149) y el desistimiento repite sus condiciones en el UPDATE.
"""
from __future__ import annotations

import logging
import secrets as stdlib_secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.municipio import por_cada_municipio, resumen_municipios
from app.services.avisos_turnos import procesar_confirmaciones
from app.utils.request_helpers import get_real_ip

logger = logging.getLogger("zaris.avisos.mantenimiento")

router = APIRouter(prefix="/api/v1/avisos", tags=["avisos-mantenimiento"])

TOTALES = ("pedidos", "segundos", "recordatorios", "desistidos", "fallidos")


@router.post(
    "/mantenimiento/recordatorios",
    summary="Pide la confirmación de turnos y entradas, desiste lo no confirmado y recuerda lo de mañana",
    description="Endpoint llamado por cron. Auth via header X-Dispatcher-Token (no JWT — es máquina).",
    responses={503: {"description": "Dispatcher no configurado"}},
)
async def ejecutar_recordatorios(request: Request, db: AsyncSession = Depends(get_db)):
    expected = settings.DISPATCHER_TOKEN
    if not expected:
        raise HTTPException(503, "Dispatcher no configurado")
    if not stdlib_secrets.compare_digest(request.headers.get("X-Dispatcher-Token", ""), expected):
        logger.warning("Recordatorios: acceso no autorizado desde IP %s", get_real_ip(request))
        raise HTTPException(401, "No autorizado")

    async def _uno(id_m: int) -> dict:
        return await procesar_confirmaciones(db, id_m)

    por_municipio = await por_cada_municipio(db, "Confirmación y recordatorio de turnos y entradas", _uno)
    totales = {k: sum(r.get(k, 0) for r in por_municipio.values()) for k in TOTALES}
    logger.info("Confirmación y recordatorios: %s", totales)
    return {**totales, "por_municipio": por_municipio, **await resumen_municipios(db, por_municipio)}
