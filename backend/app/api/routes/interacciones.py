"""Vecino 360, fase 2: interacciones de una persona o de una empresa para la ficha del backoffice.

Spec: planes/superpowers/specs/2026-11-24-vecino-360-design.md §5 y §6. El servicio aplica los
permisos de cada módulo; acá se exige el padrón, se valida la ficha y se suman los vínculos.
"""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user, require_modulo
from app.core.database import get_db
from app.core.municipio import municipio_actual
from app.services.interacciones import listar_interacciones, resolver_alcance

router = APIRouter(
    prefix="/api/v1/interacciones",
    tags=["interacciones"],
    dependencies=[Depends(get_current_user)],
)

TipoParam = Literal["reclamo", "turno", "entrada", "tramite", "emergencia"]
SIN_TIPOS = "No tenés acceso a ningún tipo de interacción."


@router.get("/tipos")
async def tipos_visibles(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_modulo("padrones")),
    id_municipio: int = Depends(municipio_actual),
):
    """Tipos que el usuario ve: la pantalla muestra la pestaña solo si hay alguno."""
    alcance = await resolver_alcance(db, user, id_municipio)
    return {"tipos": list(alcance.tipos)}


async def _responder(db: AsyncSession, user: dict, id_municipio: int, sujeto, tipos, solo_abiertos, limit, offset,
                     vinculos: list[dict]) -> dict:
    alcance = await resolver_alcance(db, user, id_municipio)
    if not alcance.tipos:
        raise HTTPException(status_code=403, detail=SIN_TIPOS)
    datos = await listar_interacciones(db, alcance, sujeto, id_municipio=id_municipio, tipos=tipos,
                                       solo_abiertos=solo_abiertos, limit=limit, offset=offset)
    return {**datos, "vinculos": vinculos}


@router.get("/ciudadano/{id_ciudadano}", responses={404: {"description": "Ciudadano no encontrado"},
                                                    403: {"description": SIN_TIPOS}})
async def interacciones_ciudadano(
    id_ciudadano: int = Path(..., ge=1, le=2_147_483_647),
    tipos: Optional[list[TipoParam]] = Query(None),
    solo_abiertos: bool = False,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100_000),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_modulo("padrones")),
    id_municipio: int = Depends(municipio_actual),
):
    if not await db.scalar(text("SELECT 1 FROM ciudadanos WHERE id_ciudadano = :id AND id_municipio = :m AND activo"),
                           {"id": id_ciudadano, "m": id_municipio}):
        raise HTTPException(status_code=404, detail="Ciudadano no encontrado")
    vinculos = (await db.execute(text("""
        SELECT DISTINCT em.id_empresa, em.nombre, em.cuit FROM ciudadano_empresa ce
          JOIN empresas em ON em.id_empresa = ce.id_empresa AND em.activo AND em.id_municipio = :m
         WHERE ce.id_ciudadano = :id AND ce.activo AND ce.id_municipio = :m
         ORDER BY em.nombre
    """), {"id": id_ciudadano, "m": id_municipio})).mappings().all()
    return await _responder(db, user, id_municipio, ("ciudadano", id_ciudadano), tipos, solo_abiertos, limit, offset,
                            [dict(v) for v in vinculos])


@router.get("/empresa/{id_empresa}", responses={404: {"description": "Empresa no encontrada"},
                                                403: {"description": SIN_TIPOS}})
async def interacciones_empresa(
    id_empresa: int = Path(..., ge=1, le=2_147_483_647),
    tipos: Optional[list[TipoParam]] = Query(None),
    solo_abiertos: bool = False,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100_000),
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_modulo("padrones")),
    id_municipio: int = Depends(municipio_actual),
):
    if not await db.scalar(text("SELECT 1 FROM empresas WHERE id_empresa = :id AND id_municipio = :m AND activo"),
                           {"id": id_empresa, "m": id_municipio}):
        raise HTTPException(status_code=404, detail="Empresa no encontrada")
    vinculos = (await db.execute(text("""
        SELECT DISTINCT ci.id_ciudadano, ci.apellido, ci.nombre, ci.doc_nro FROM ciudadano_empresa ce
          JOIN ciudadanos ci ON ci.id_ciudadano = ce.id_ciudadano AND ci.activo AND ci.id_municipio = :m
         WHERE ce.id_empresa = :id AND ce.activo AND ce.id_municipio = :m
         ORDER BY ci.apellido, ci.nombre
    """), {"id": id_empresa, "m": id_municipio})).mappings().all()
    return await _responder(db, user, id_municipio, ("empresa", id_empresa), tipos, solo_abiertos, limit, offset,
                            [dict(v) for v in vinculos])
