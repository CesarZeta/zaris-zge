"""
Cuenta del portal del vecino: baja (Ley 25.326, mig 152).

    GET  /api/v1/publico/cuenta/baja/previa  -> lo que tiene en curso y qué le pasa con la baja
    POST /api/v1/publico/cuenta/baja         -> da de baja la cuenta, confirmando con la clave

La clave equivocada responde 422 (nunca 401: en la PWA un 401 cierra la sesión). La baja es lógica y
la hace `services/baja_cuenta.dar_baja_cuenta`, la misma que usa la ficha del backoffice.
Spec: planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md
"""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_ciudadano, verify_password
from app.core.database import get_db
from app.middleware.rate_limit import check_rate_limit
from app.services import baja_cuenta as svc
from app.utils.request_helpers import get_real_ip

router = APIRouter(prefix="/api/v1/publico/cuenta", tags=["publico-cuenta"])

MSG_CLAVE_BAJA = "La clave no coincide."


class BajaIn(BaseModel):
    password: str = Field(..., min_length=1, max_length=200)


@router.get("/baja/previa")
async def previa_baja(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current: dict = Depends(get_current_ciudadano),
) -> dict:
    check_rate_limit(f"cuentapub:{get_real_ip(request)}", max_requests=20, window_seconds=60)
    return await svc.abierto_del_vecino(db, current["id_ciudadano"], current["id_municipio"])


@router.post("/baja", responses={422: {"description": "La clave no coincide"},
                                 409: {"description": "La cuenta ya está dada de baja"}})
async def dar_baja(
    data: BajaIn,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current: dict = Depends(get_current_ciudadano),
) -> dict:
    check_rate_limit(f"cuentapub:{get_real_ip(request)}", max_requests=10, window_seconds=60)
    check_rate_limit(f"cuentapub-c:{current['id_ciudadano']}", max_requests=5, window_seconds=60)
    hashed = await db.scalar(
        text("SELECT password_hash FROM ciudadano_credencial WHERE id_ciudadano = :c AND activo"),
        {"c": current["id_ciudadano"]},
    )
    if not hashed or not verify_password(data.password, hashed):
        raise HTTPException(status_code=422, detail=MSG_CLAVE_BAJA)
    out = await svc.dar_baja_cuenta(db, id_ciudadano=current["id_ciudadano"], id_municipio=current["id_municipio"],
                                    origen="vecino", id_usuario=None, motivo=None,
                                    background_tasks=background_tasks)
    await db.commit()
    return out
