"""
ZARIS API - Ayuda del portal del vecino (base de conocimiento, mig 153).
Sin auth: la lupa está también en el ingreso y el registro.
Spec: planes/superpowers/specs/2026-12-10-base-conocimiento-design.md
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.municipio import municipio_de_origen
from app.middleware.rate_limit import check_rate_limit
from app.services.ayuda import PANTALLAS_VECINO, TEMAS_VECINO, buscar_ayuda
from app.utils.request_helpers import get_real_ip

router = APIRouter(prefix="/api/v1/publico", tags=["publico-ayuda"])


@router.get("/ayuda", responses={200: {"description": "Preguntas de ayuda del portal del vecino"},
                                 422: {"description": "Pantalla inexistente o texto demasiado largo"}})
async def ayuda(
    request: Request,
    response: Response,
    q: Optional[str] = Query(None, max_length=100),
    pantalla: Optional[str] = Query(None, max_length=40),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_de_origen),
):
    """Preguntas de ZARIS y del municipio de la dirección, para el vecino. Sin `q`, todas por tema;
    con `q`, las que coinciden, por relevancia (a igual relevancia, primero las de `pantalla`)."""
    check_rate_limit(f"ayuda:{get_real_ip(request)}", max_requests=60, window_seconds=60)
    if pantalla is not None and pantalla not in PANTALLAS_VECINO:
        raise HTTPException(status_code=422, detail="Pantalla inexistente")
    preguntas = await buscar_ayuda(db, id_municipio, "vecino", q, pantalla)
    response.headers["Cache-Control"] = "public, max-age=60"
    return {"temas": [{"codigo": c, "nombre": n} for c, n in TEMAS_VECINO], "preguntas": preguntas}
