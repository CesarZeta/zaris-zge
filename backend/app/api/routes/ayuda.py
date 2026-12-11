"""
ZARIS API - Ayuda del personal del municipio (base de conocimiento, fase 2, mig 154).
La lupa del shell del backoffice. Cada cuenta ve las preguntas de los módulos que puede ver, en el
municipio de la sesión (para el super administrador, el elegido en «Operando en»).
Spec: planes/superpowers/specs/2026-12-10-base-conocimiento-design.md
Plan: planes/superpowers/plans/2026-12-10-base-conocimiento-personal.md (Task 2)
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, modulos_permitidos
from app.core.database import get_db
from app.core.municipio import municipio_actual
from app.services.ayuda import (PANTALLAS_AGENTES, PANTALLAS_INTERNO, TEMAS_AGENTES, TEMAS_INTERNO, buscar_ayuda,
                                modulos_ayuda_agentes)

router = APIRouter(prefix="/api/v1/ayuda", tags=["ayuda"])


@router.get("", responses={200: {"description": "Preguntas de ayuda del personal del municipio"},
                           422: {"description": "Pantalla inexistente o texto demasiado largo"}})
async def ayuda(
    response: Response,
    q: Optional[str] = Query(None, max_length=100),
    pantalla: Optional[str] = Query(None, max_length=40),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
    db: AsyncSession = Depends(get_db),
):
    """Preguntas de ZARIS y del municipio para el personal. Sin `q`, todas por tema; con `q`, las que
    coinciden, por relevancia (a igual relevancia, primero las de `pantalla`)."""
    if pantalla is not None and pantalla not in PANTALLAS_INTERNO:
        raise HTTPException(status_code=422, detail="Pantalla inexistente")
    modulos = await modulos_permitidos(db, current_user["id_usuario"], current_user["nivel_real"], id_municipio)
    preguntas = await buscar_ayuda(db, id_municipio, "interno", q, pantalla, modulos=modulos)
    # Sin caché: la misma URL cambia con la cuenta, sus permisos y el municipio que elige el super.
    response.headers["Cache-Control"] = "no-store"
    return {"temas": [{"codigo": c, "nombre": n} for c, n in TEMAS_INTERNO], "preguntas": preguntas}


@router.get("/agentes", responses={200: {"description": "Preguntas de ayuda de la app de agentes"},
                                   422: {"description": "Pantalla inexistente o texto demasiado largo"}})
async def ayuda_agentes(
    response: Response,
    q: Optional[str] = Query(None, max_length=100),
    pantalla: Optional[str] = Query(None, max_length=40),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
    db: AsyncSession = Depends(get_db),
):
    """Preguntas de ZARIS y del municipio para la app de agentes (fase 3, mig 155): solo las de los apartados
    que la app le muestra a esta cuenta. Sin `q`, todas por tema; con `q`, por relevancia."""
    if pantalla is not None and pantalla not in PANTALLAS_AGENTES:
        raise HTTPException(status_code=422, detail="Pantalla inexistente")
    modulos = await modulos_ayuda_agentes(db, id_municipio, current_user["nivel_acceso"])
    preguntas = await buscar_ayuda(db, id_municipio, "agentes", q, pantalla, modulos=modulos)
    response.headers["Cache-Control"] = "no-store"
    return {"temas": [{"codigo": c, "nombre": n} for c, n in TEMAS_AGENTES], "preguntas": preguntas}
