"""
Noticias del municipio para el portal del vecino (mig 156).
Spec: planes/superpowers/specs/2026-12-11-noticias-portal-design.md

El estado no es columna: se deriva con ESTADO_SQL. Lo que ve el vecino es lo que cumple VISIBLE_SQL.
La foto vive en el bucket público config-assets, en m{id_municipio}/noticias/; se guarda la ruta.
"""
import re

from fastapi import HTTPException

from app.core import storage

BUCKET = "config-assets"
MIME_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_BYTES = 2_097_152  # límite del bucket config-assets en prod

ESTADOS = ("baja", "borrador", "programada", "vencida", "publicada")

ESTADO_SQL = """CASE
    WHEN NOT n.activo THEN 'baja'
    WHEN NOT n.publicada THEN 'borrador'
    WHEN n.fecha_publicacion > now() THEN 'programada'
    WHEN n.visible_hasta IS NOT NULL AND n.visible_hasta <= now() THEN 'vencida'
    ELSE 'publicada' END"""

# Para ordenar por estado en el orden del ciclo de una nota (no alfabético): las mismas condiciones y en
# el mismo orden que ESTADO_SQL.
ESTADO_ORDEN_SQL = """CASE
    WHEN NOT n.activo THEN 5
    WHEN NOT n.publicada THEN 1
    WHEN n.fecha_publicacion > now() THEN 2
    WHEN n.visible_hasta IS NOT NULL AND n.visible_hasta <= now() THEN 4
    ELSE 3 END"""

VISIBLE_SQL = ("n.activo AND n.publicada AND n.fecha_publicacion <= now() "
               "AND (n.visible_hasta IS NULL OR n.visible_hasta > now())")

# Un enlace de la marca: [texto](url). La URL tiene que empezar con https:// (el portal dibuja como
# texto cualquier otro; acá se rechaza para que quien carga lo vea antes de publicar). La dirección
# admite paréntesis balanceados de un nivel (las de Wikipedia: …/Foo_(bar)), igual que marcaNoticia.ts.
_ENLACE = re.compile(r"\[[^\]\n]+\]\(((?:[^()\n]|\([^()\n]*\))*)\)")
# La misma dirección que acepta el parser del portal (marcaNoticia.ts): https:// y algo más, sin espacios.
_URL_VALIDA = re.compile(r"https://(?:[^\s()]|\([^\s()]*\))+")


def validar_cuerpo(cuerpo: str) -> None:
    for m in _ENLACE.finditer(cuerpo or ""):
        if not _URL_VALIDA.fullmatch(m.group(1)):
            raise HTTPException(422, "Cada enlace del texto necesita una dirección completa, sin espacios, "
                                     "que empiece con https://")


def es_imagen_noticia_de(ruta: str, id_municipio: int) -> bool:
    return storage.ruta_valida(ruta) and re.fullmatch(
        rf"m{int(id_municipio)}/noticias/[0-9a-f-]{{36}}\.(jpg|png|webp)", ruta or "") is not None


def url_imagen(ruta: str | None) -> str | None:
    return storage.url_publica(ruta, BUCKET) if ruta else None
