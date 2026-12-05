"""Vecino 360, fase 3: el «Historial» del portal del vecino (spec §7).

Reutiliza el servicio de interacciones con la vista del vecino (`alcance_vecino`): estados como los
ve hoy en cada pantalla, sin nada interno. La respuesta sale por una lista cerrada de campos.
Con `empresa`, lo de una empresa que el vecino representa hoy (representación activa, comprobada
en cada pedido), sin detalle; una que no representa responde 404, como una inexistente.
"""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_ciudadano
from app.core.database import get_db
from app.core.municipio import municipio_vecino
from app.services.interacciones import alcance_vecino, listar_interacciones

router = APIRouter(prefix="/api/v1/publico/interacciones", tags=["publico-interacciones"])

TipoParam = Literal["reclamo", "turno", "entrada", "tramite", "emergencia"]
# Lo único que viaja al vecino: lo que pinta la app. Gestión, canal, calificación, marcas internas y
# lo que se calcula sobre el estado real (abierto, fecha de cierre) quedan afuera: delatarían un
# estado oculto para el iniciador.
CAMPOS_MIOS = ("tipo", "id", "numero", "titulo", "estado", "color", "fecha")
CAMPOS_EMPRESA = ("tipo", "numero", "titulo", "estado", "fecha")
EMPRESA_NO_ENCONTRADA = "Empresa no encontrada"


@router.get("", responses={404: {"description": EMPRESA_NO_ENCONTRADA}})
async def mi_historial(
    tipos: Optional[list[TipoParam]] = Query(None),
    empresa: Optional[int] = Query(None, ge=1, le=2_147_483_647,
                                   description="Una empresa que el vecino representa: lo de la empresa, sin detalle"),
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0, le=100_000),
    db: AsyncSession = Depends(get_db),
    ciudadano: dict = Depends(get_current_ciudadano),
    id_municipio: int = Depends(municipio_vecino),
):
    if empresa is not None:
        representa = await db.scalar(text("""
            SELECT 1 FROM ciudadano_empresa ce
              JOIN empresas e ON e.id_empresa = ce.id_empresa AND e.activo AND e.id_municipio = :m
             WHERE ce.id_ciudadano = :c AND ce.id_empresa = :e AND ce.activo AND ce.id_municipio = :m
             LIMIT 1
        """), {"c": ciudadano["id_ciudadano"], "e": empresa, "m": id_municipio})
        if not representa:
            raise HTTPException(status_code=404, detail=EMPRESA_NO_ENCONTRADA)
        sujeto, campos = ("empresa", empresa), CAMPOS_EMPRESA
    else:
        sujeto, campos = ("ciudadano", ciudadano["id_ciudadano"]), CAMPOS_MIOS

    alcance = await alcance_vecino(db, id_municipio)
    datos = await listar_interacciones(db, alcance, sujeto, id_municipio=id_municipio, tipos=tipos,
                                       limit=limit, offset=offset)
    return {
        "tipos_visibles": datos["tipos_visibles"],
        "total": datos["total"],
        "items": [{k: item.get(k) for k in campos} for item in datos["items"]],
    }
