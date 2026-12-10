"""
Configuración → Identidad → Aviso de privacidad (Ley 25.326 art. 6, mig 152). Solo administradores.

    GET  /api/v1/config/privacidad               -> vigente (con el marcador {municipio}) + lista de versiones
    GET  /api/v1/config/privacidad/{id_version}  -> una versión
    POST /api/v1/config/privacidad               -> guarda una versión nueva (nunca edita una vieja)

Spec: planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md §5.4
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_admin
from app.core.database import get_db
from app.core.municipio import municipio_actual
from app.services import privacidad as svc

router = APIRouter(prefix="/api/v1/config/privacidad", tags=["Config - Privacidad"])


class PrivacidadIn(BaseModel):
    resumen: str = Field(..., min_length=20, max_length=600)
    texto: str = Field(..., min_length=100, max_length=20000)


async def _versiones(db: AsyncSession, id_municipio: int) -> list[dict]:
    filas = await db.execute(text("""
        SELECT v.id_municipio_privacidad_version AS id_version, v.fecha_alta, u.nombre AS usuario
          FROM municipio_privacidad_version v
          LEFT JOIN usuarios u ON u.id_usuario = v.id_usuario_alta
         WHERE v.id_municipio = :m AND v.activo
         ORDER BY v.id_municipio_privacidad_version DESC"""), {"m": id_municipio})
    return [dict(f) for f in filas.mappings().all()]


async def _estado(db: AsyncSession, id_municipio: int) -> dict:
    vigente = await svc.version_vigente(db, id_municipio) or {
        "id_version": None, "resumen": svc.RESUMEN_MODELO, "texto": svc.TEXTO_MODELO, "vigente_desde": None}
    return {"vigente": vigente, "municipio_nombre": await svc.nombre_municipio(db, id_municipio),
            "versiones": await _versiones(db, id_municipio)}


@router.get("", responses={403: {"description": "Solo el administrador"}})
async def leer(db: AsyncSession = Depends(get_db), _admin: dict = Depends(require_admin),
               id_municipio: int = Depends(municipio_actual)) -> dict:
    return await _estado(db, id_municipio)


@router.get("/{id_version}", responses={403: {"description": "Solo el administrador"}, 404: {"description": "No existe"}})
async def ver_version(id_version: int, db: AsyncSession = Depends(get_db), _admin: dict = Depends(require_admin),
                      id_municipio: int = Depends(municipio_actual)) -> dict:
    f = (await db.execute(text("""
        SELECT id_municipio_privacidad_version AS id_version, resumen, texto, fecha_alta AS vigente_desde
          FROM municipio_privacidad_version WHERE id_municipio_privacidad_version = :i AND id_municipio = :m"""),
        {"i": id_version, "m": id_municipio})).mappings().first()
    if not f:
        raise HTTPException(404, "Versión inexistente")
    return dict(f)


@router.post("", status_code=201, responses={403: {"description": "Solo el administrador"}})
async def guardar(data: PrivacidadIn, db: AsyncSession = Depends(get_db), admin: dict = Depends(require_admin),
                  id_municipio: int = Depends(municipio_actual)) -> dict:
    await svc.guardar_version(db, id_municipio=id_municipio, resumen=data.resumen, texto=data.texto,
                              id_usuario=admin.get("id_usuario"))
    await db.commit()
    return await _estado(db, id_municipio)
