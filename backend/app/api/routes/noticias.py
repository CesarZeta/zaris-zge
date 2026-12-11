"""
ZARIS API - Noticias del municipio: carga desde el backoffice (módulo «noticias», mig 156).

GET    /api/v1/noticias                    listado (q, estado, desde/hasta de alta, orden, X-Total-Count)
GET    /api/v1/noticias/{id}               una nota
POST   /api/v1/noticias                    alta
PUT    /api/v1/noticias/{id}               edición
PUT    /api/v1/noticias/{id}/estado        baja lógica / reactivación
POST   /api/v1/noticias/imagen-upload-url  URL firmada para subir la foto (bucket config-assets)
POST   /api/v1/noticias/imagenes/descartar borra las fotos subidas que no quedaron en ninguna nota

Publicar no manda ningún aviso: el vecino la ve al entrar al portal (decisión de César, 2026-12-11).
Spec: planes/superpowers/specs/2026-12-11-noticias-portal-design.md
"""
import logging
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import storage
from app.core.auth import require_modulo
from app.core.database import get_db
from app.core.municipio import municipio_actual
from app.services.noticias import (BUCKET, ESTADO_ORDEN_SQL, ESTADO_SQL, ESTADOS, MAX_BYTES, MIME_EXT,
                                   es_imagen_noticia_de, url_imagen, validar_cuerpo)
from app.utils.orden import clausula_orden, descripcion_orden

logger = logging.getLogger("zaris.noticias")

_guard = require_modulo("noticias")
router = APIRouter(prefix="/api/v1/noticias", tags=["noticias"], dependencies=[Depends(_guard)])

_ORDEN = {"titulo": "lower(n.titulo)", "estado": ESTADO_ORDEN_SQL, "fecha_publicacion": "n.fecha_publicacion",
          "visible_hasta": "n.visible_hasta", "fecha_alta": "n.fecha_alta"}
# Una nota programada que se abrió antes de su hora y se guarda después: si la fecha no cambió, ya está
# publicada y no es «una fecha que ya pasó». El formulario manda la fecha al minuto.
_MISMA_FECHA = timedelta(minutes=1)
_ZONA = "America/Argentina/Buenos_Aires"
_COLUMNAS = f"""n.id_noticia, n.titulo, n.resumen, n.cuerpo, n.imagen_path, n.imagen_alt, n.enlace,
    n.enlace_texto, n.publicada, n.fecha_publicacion, n.visible_hasta, n.activo, n.fecha_alta,
    n.fecha_modificacion, {ESTADO_SQL} AS estado"""
NO_ENCONTRADA = HTTPException(404, "Noticia inexistente")


def _limpio(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    v = v.strip()
    return v or None


class NoticiaIn(BaseModel):
    titulo: str = Field(max_length=120)
    resumen: str = Field(max_length=280)
    cuerpo: str = Field(max_length=20000)
    imagen_path: Optional[str] = Field(None, max_length=200)
    imagen_alt: Optional[str] = Field(None, max_length=200)
    enlace: Optional[str] = Field(None, max_length=500)
    enlace_texto: Optional[str] = Field(None, max_length=60)
    publicacion: Literal["borrador", "ahora", "programada"]
    fecha_publicacion: Optional[datetime] = None
    visible_hasta: Optional[datetime] = None

    @field_validator("titulo", "resumen", "cuerpo")
    @classmethod
    def _obligatorio(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("No puede quedar vacío.")
        return v

    @field_validator("imagen_path", "imagen_alt", "enlace", "enlace_texto")
    @classmethod
    def _opcional(cls, v: Optional[str]) -> Optional[str]:
        return _limpio(v)

    @field_validator("enlace")
    @classmethod
    def _https(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.startswith("https://"):
            raise ValueError("El enlace tiene que empezar con https://")
        return v

    @field_validator("fecha_publicacion", "visible_hasta")
    @classmethod
    def _utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        if v is not None and v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        return v


class NoticiaFila(BaseModel):
    id_noticia: int
    titulo: str
    resumen: str
    imagen_path: Optional[str]
    imagen_url: Optional[str]
    imagen_alt: Optional[str]
    enlace: Optional[str]
    enlace_texto: Optional[str]
    publicada: bool
    fecha_publicacion: Optional[datetime]
    visible_hasta: Optional[datetime]
    estado: str
    activo: bool
    fecha_alta: datetime
    fecha_modificacion: datetime


class NoticiaOut(NoticiaFila):
    cuerpo: str


class ImagenUploadRequest(BaseModel):
    mime_type: str = Field(max_length=50)
    tamano_bytes: int = Field(ge=1)


class ImagenUploadResponse(BaseModel):
    upload_url: str
    public_url: str
    path: str


def _salida(fila, modelo=NoticiaOut):
    datos = dict(fila._mapping)
    datos["imagen_url"] = url_imagen(datos.get("imagen_path"))
    return modelo(**datos)


async def _leer(db: AsyncSession, id_noticia: int, id_municipio: int) -> NoticiaOut:
    fila = (await db.execute(text(f"SELECT {_COLUMNAS} FROM noticia n "
                                  "WHERE n.id_noticia = :i AND n.id_municipio = :m"),
                             {"i": id_noticia, "m": id_municipio})).first()
    if fila is None:
        raise NO_ENCONTRADA
    return _salida(fila)


def _publicacion(datos: NoticiaIn, anterior: Optional[dict]) -> tuple[bool, Optional[datetime]]:
    """(publicada, fecha_publicacion) según lo que se eligió; valida las fechas (422)."""
    ahora = datetime.now(timezone.utc)
    if datos.publicacion == "borrador":
        publicada, fecha = False, None
    elif datos.publicacion == "ahora":
        publicada = True
        ya = anterior and anterior["publicada"] and anterior["fecha_publicacion"] \
            and anterior["fecha_publicacion"] <= ahora
        fecha = anterior["fecha_publicacion"] if ya else ahora  # editar una publicada no la sube al primer lugar
    else:
        if datos.fecha_publicacion is None:
            raise HTTPException(422, "Falta la fecha de publicación.")
        previa = anterior["fecha_publicacion"] if anterior and anterior["publicada"] else None
        if previa is not None and abs(datos.fecha_publicacion - previa) < _MISMA_FECHA:
            publicada, fecha = True, previa  # la misma fecha de antes: puede haber llegado mientras se editaba
        elif datos.fecha_publicacion <= ahora:
            raise HTTPException(422, "La fecha programada ya pasó.")
        else:
            publicada, fecha = True, datos.fecha_publicacion
    if datos.visible_hasta is not None:
        if datos.visible_hasta <= (fecha or ahora):
            raise HTTPException(422, "«Visible hasta» tiene que ser posterior a la publicación.")
    return publicada, fecha


def _validar(datos: NoticiaIn, id_municipio: int) -> None:
    validar_cuerpo(datos.cuerpo)
    if datos.imagen_path is not None and not es_imagen_noticia_de(datos.imagen_path, id_municipio):
        raise HTTPException(422, "Foto inválida.")


async def _borrar_foto(ruta: Optional[str]) -> None:
    if not ruta:
        return
    try:
        await storage.borrar_objeto(ruta, bucket=BUCKET)
    except Exception as e:  # noqa: BLE001 — la nota ya se guardó; la foto huérfana no la frena
        logger.warning("No se pudo borrar la foto vieja de una noticia (%s): %s", ruta, type(e).__name__)


@router.get("", response_model=list[NoticiaFila])
async def listar(
    response: Response,
    q: Optional[str] = Query(None, max_length=100, description="Cada palabra en el título o el resumen"),
    estado: Optional[str] = Query(None, description="baja, borrador, programada, vencida o publicada. "
                                                    "Sin valor: todas menos las dadas de baja."),
    desde: Optional[date] = Query(None, description="Fecha de alta desde (inclusive)"),
    hasta: Optional[date] = Query(None, description="Fecha de alta hasta (inclusive)"),
    orden: Optional[str] = Query(None, description=descripcion_orden(_ORDEN, "la más reciente primero")),
    dir: str = Query("asc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100_000),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    if estado is not None and estado not in ESTADOS:
        raise HTTPException(422, f"estado inválido: {estado}")
    orden_sql = clausula_orden(orden, dir, _ORDEN, desempate="n.id_noticia",
                               por_defecto="n.fecha_alta DESC, n.id_noticia DESC")
    conds = ["n.id_municipio = :m"]
    params: dict = {"m": id_municipio}
    conds.append(f"({ESTADO_SQL}) = :estado" if estado else "n.activo")
    if estado:
        params["estado"] = estado
    if desde is not None:
        conds.append(f"(n.fecha_alta AT TIME ZONE '{_ZONA}')::date >= :desde")
        params["desde"] = desde
    if hasta is not None:
        conds.append(f"(n.fecha_alta AT TIME ZONE '{_ZONA}')::date <= :hasta")
        params["hasta"] = hasta
    for i, tok in enumerate((q or "").split()):
        conds.append(f"(n.titulo ILIKE :q{i} OR n.resumen ILIKE :q{i})")
        params[f"q{i}"] = f"%{tok}%"
    where = " AND ".join(conds)
    total = (await db.execute(text(f"SELECT count(*) FROM noticia n WHERE {where}"), params)).scalar_one()
    filas = (await db.execute(text(f"SELECT {_COLUMNAS} FROM noticia n WHERE {where} "
                                   f"ORDER BY {orden_sql} LIMIT :lim OFFSET :off"),
                              {**params, "lim": limit, "off": offset})).fetchall()
    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return [_salida(f, NoticiaFila) for f in filas]


@router.post("/imagen-upload-url", response_model=ImagenUploadResponse)
async def crear_upload_url_imagen(
    payload: ImagenUploadRequest,
    id_municipio: int = Depends(municipio_actual),
):
    """URL firmada para que el navegador suba la foto directo a Storage (el backend no recibe el binario)."""
    if payload.mime_type not in MIME_EXT:
        raise HTTPException(422, "La foto tiene que ser JPG, PNG o WebP.")
    if payload.tamano_bytes > MAX_BYTES:
        raise HTTPException(422, "La foto no puede pesar más de 2 MB.")
    path = storage.ruta_de_municipio(id_municipio, f"noticias/{uuid.uuid4()}.{MIME_EXT[payload.mime_type]}")
    firmada = await storage.crear_signed_upload_url(path, bucket=BUCKET)
    return ImagenUploadResponse(upload_url=firmada["upload_url"], public_url=storage.url_publica(path, BUCKET),
                                path=path)


class DescartarImagenes(BaseModel):
    rutas: list[str] = Field(max_length=20)


@router.post("/imagenes/descartar")
async def descartar_imagenes(
    payload: DescartarImagenes,
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Borra de Storage las fotos que el formulario subió y no quedaron guardadas (cancelar, «Quitar foto»,
    cambiarla antes de guardar). Solo de la carpeta de noticias del municipio y solo si ninguna nota la
    usa: una ruta ajena, inventada o en uso se ignora sin error."""
    rutas = {r for r in payload.rutas if es_imagen_noticia_de(r, id_municipio)}
    if rutas:
        en_uso = set((await db.execute(text(
            "SELECT imagen_path FROM noticia WHERE id_municipio = :m AND imagen_path = ANY(:r)"),
            {"m": id_municipio, "r": list(rutas)})).scalars())
        rutas -= en_uso
    for ruta in sorted(rutas):
        await _borrar_foto(ruta)
    return {"borradas": len(rutas)}


_ID = Path(..., ge=1, le=2_147_483_647)


@router.get("/{id_noticia}", response_model=NoticiaOut)
async def obtener(
    id_noticia: int = _ID,
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    return await _leer(db, id_noticia, id_municipio)


@router.post("", response_model=NoticiaOut, status_code=201)
async def crear(
    datos: NoticiaIn,
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
    usuario: dict = Depends(_guard),
):
    _validar(datos, id_municipio)
    publicada, fecha = _publicacion(datos, None)
    id_noticia = (await db.execute(text("""
        INSERT INTO noticia (titulo, resumen, cuerpo, imagen_path, imagen_alt, enlace, enlace_texto, publicada,
                             fecha_publicacion, visible_hasta, id_municipio, id_usuario_alta, id_usuario_modificacion)
        VALUES (:titulo, :resumen, :cuerpo, :imagen_path, :imagen_alt, :enlace, :enlace_texto, :publicada,
                :fecha, :visible_hasta, :m, :u, :u)
        RETURNING id_noticia"""), {
        **datos.model_dump(exclude={"publicacion", "fecha_publicacion"}),
        "publicada": publicada, "fecha": fecha, "m": id_municipio, "u": usuario["id_usuario"]})).scalar_one()
    await db.commit()
    return await _leer(db, id_noticia, id_municipio)


@router.put("/{id_noticia}", response_model=NoticiaOut)
async def editar(
    datos: NoticiaIn,
    id_noticia: int = _ID,
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
    usuario: dict = Depends(_guard),
):
    anterior = (await db.execute(text(
        "SELECT publicada, fecha_publicacion, imagen_path FROM noticia "
        "WHERE id_noticia = :i AND id_municipio = :m FOR UPDATE"), {"i": id_noticia, "m": id_municipio})).first()
    if anterior is None:
        raise NO_ENCONTRADA
    anterior = dict(anterior._mapping)
    _validar(datos, id_municipio)
    publicada, fecha = _publicacion(datos, anterior)
    await db.execute(text("""
        UPDATE noticia SET titulo = :titulo, resumen = :resumen, cuerpo = :cuerpo, imagen_path = :imagen_path,
               imagen_alt = :imagen_alt, enlace = :enlace, enlace_texto = :enlace_texto, publicada = :publicada,
               fecha_publicacion = :fecha, visible_hasta = :visible_hasta, fecha_modificacion = NOW(),
               id_usuario_modificacion = :u
         WHERE id_noticia = :i AND id_municipio = :m"""), {
        **datos.model_dump(exclude={"publicacion", "fecha_publicacion"}),
        "publicada": publicada, "fecha": fecha, "i": id_noticia, "m": id_municipio, "u": usuario["id_usuario"]})
    await db.commit()
    if anterior["imagen_path"] and anterior["imagen_path"] != datos.imagen_path:
        await _borrar_foto(anterior["imagen_path"])
    return await _leer(db, id_noticia, id_municipio)


@router.put("/{id_noticia}/estado", response_model=NoticiaOut)
async def cambiar_estado(
    activo: bool = Query(...),
    id_noticia: int = _ID,
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
    usuario: dict = Depends(_guard),
):
    """Baja lógica (activo=false) o reactivación. La foto queda: la nota se puede reactivar."""
    hecho = (await db.execute(text(
        "UPDATE noticia SET activo = :a, fecha_modificacion = NOW(), id_usuario_modificacion = :u "
        "WHERE id_noticia = :i AND id_municipio = :m RETURNING id_noticia"),
        {"a": activo, "u": usuario["id_usuario"], "i": id_noticia, "m": id_municipio})).first()
    if hecho is None:
        raise NO_ENCONTRADA
    await db.commit()
    return await _leer(db, id_noticia, id_municipio)
