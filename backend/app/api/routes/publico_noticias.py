"""
ZARIS API - Noticias del municipio para el portal del vecino (mig 156). Sin sesión: son información
pública del municipio (spec, «Portal»).

GET /api/v1/publico/noticias           las publicadas y vigentes, la más reciente primero (X-Total-Count)
GET /api/v1/publico/noticias/{id}      una nota completa

El municipio sale del Origin y, con ese mismo id, se mira si tiene el módulo (404 si no). Un borrador,
una nota programada, vencida, dada de baja, de otro municipio o un id basura dan el mismo 404.
Spec: planes/superpowers/specs/2026-12-11-noticias-portal-design.md
"""
import re
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.municipio import municipio_de_origen
from app.middleware.rate_limit import check_rate_limit
from app.services.municipios.modulos import modulo_esta_habilitado
from app.services.noticias import VISIBLE_SQL, url_imagen
from app.utils.request_helpers import get_real_ip

router = APIRouter(prefix="/api/v1/publico", tags=["publico-noticias"])

NO_ENCONTRADA = HTTPException(404, "Noticia inexistente")
_ID_VALIDO = re.compile(r"[0-9]{1,9}")


class NoticiaPublica(BaseModel):
    id_noticia: int
    titulo: str
    resumen: str
    fecha_publicacion: datetime
    imagen_url: Optional[str]
    imagen_alt: Optional[str]


class NoticiaPublicaCompleta(NoticiaPublica):
    cuerpo: str
    enlace: Optional[str]
    enlace_texto: Optional[str]


async def _preparar(request: Request, response: Response, db: AsyncSession, id_municipio: int) -> None:
    check_rate_limit(f"noticias:{get_real_ip(request)}", max_requests=120, window_seconds=60)
    if not await modulo_esta_habilitado(db, id_municipio, "noticias"):
        raise NO_ENCONTRADA
    response.headers["Cache-Control"] = "public, max-age=60"
    response.headers["Vary"] = "Origin"


def _salida(fila, modelo):
    datos = dict(fila._mapping)
    datos["imagen_url"] = url_imagen(datos.pop("imagen_path"))
    return modelo(**datos)


@router.get("/noticias", response_model=list[NoticiaPublica],
            responses={404: {"description": "El municipio no tiene el módulo Noticias"}})
async def listar_noticias(
    request: Request,
    response: Response,
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0, le=10_000),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_de_origen),
):
    await _preparar(request, response, db, id_municipio)
    where = f"n.id_municipio = :m AND {VISIBLE_SQL}"
    total = (await db.execute(text(f"SELECT count(*) FROM noticia n WHERE {where}"), {"m": id_municipio})).scalar_one()
    filas = (await db.execute(text(f"""
        SELECT n.id_noticia, n.titulo, n.resumen, n.fecha_publicacion, n.imagen_path, n.imagen_alt
          FROM noticia n WHERE {where}
         ORDER BY n.fecha_publicacion DESC, n.id_noticia DESC LIMIT :lim OFFSET :off"""),
        {"m": id_municipio, "lim": limit, "off": offset})).fetchall()
    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return [_salida(f, NoticiaPublica) for f in filas]


@router.get("/noticias/{id_noticia}", response_model=NoticiaPublicaCompleta,
            responses={404: {"description": "Noticia inexistente o no publicada"}})
async def obtener_noticia(
    id_noticia: str,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_de_origen),
):
    await _preparar(request, response, db, id_municipio)
    if not _ID_VALIDO.fullmatch(id_noticia):
        raise NO_ENCONTRADA
    fila = (await db.execute(text(f"""
        SELECT n.id_noticia, n.titulo, n.resumen, n.cuerpo, n.fecha_publicacion, n.imagen_path, n.imagen_alt,
               n.enlace, n.enlace_texto
          FROM noticia n WHERE n.id_noticia = :i AND n.id_municipio = :m AND {VISIBLE_SQL}"""),
        {"i": int(id_noticia), "m": id_municipio})).first()
    if fila is None:
        raise NO_ENCONTRADA
    return _salida(fila, NoticiaPublicaCompleta)
