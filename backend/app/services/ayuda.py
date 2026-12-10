"""
Base de conocimiento de ayudas (mig 153).

Preguntas de ZARIS (`ayuda_pregunta_global`, iguales para todos los municipios) y propias de
cada municipio (`ayuda_pregunta`). La búsqueda usa el texto en español de PostgreSQL sobre la
columna generada `busqueda`, con los acentos plegados por `ayuda_plegar`.

Las listas TEMAS y PANTALLAS_VECINO son también CHECK de la base (mig 153) y opciones de
Maestros (frontend/admin_tablas.html); smoke_ayuda.py verifica que coincidan.
Spec: planes/superpowers/specs/2026-12-10-base-conocimiento-design.md
"""
import re
import unicodedata

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.municipios.modulos import modulos_habilitados

TEMAS: list[tuple[str, str]] = [
    ("portal", "Usar el portal"),
    ("cuenta", "Tu cuenta"),
    ("reclamos", "Reclamos"),
    ("tramites", "Trámites"),
    ("turnos", "Turnos"),
    ("entradas", "Entradas y eventos"),
    ("emergencias", "Emergencias"),
    ("empresas", "Empresas"),
    ("avisos", "Avisos"),
    ("privacidad", "Tus datos y privacidad"),
]

PANTALLAS_VECINO: tuple[str, ...] = (
    "ingreso", "registro", "activar", "recuperar", "confirmar", "privacidad",
    "cuenta_dada_de_baja", "inicio", "reclamos", "reclamo_nuevo", "reclamo_detalle",
    "tramites", "tramite_nuevo", "tramite_detalle", "turnos", "turno_nuevo", "entradas",
    "eventos", "emergencias", "emergencia_nueva", "historial", "alertas", "configuracion",
    "datos_personales", "baja_cuenta", "empresas", "empresa_nueva", "acerca",
)

MODULOS_AYUDA: tuple[str, ...] = ("reclamos", "tramites", "turnos", "entradas", "emergencias")

AUDIENCIAS: tuple[str, ...] = ("vecino", "interno")

_MAX_PALABRAS = 8


def _plegar(texto: str) -> str:
    """Lo mismo que ayuda_plegar en la base: minúsculas y sin acentos."""
    base = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in base if unicodedata.category(c) != "Mn")


def consulta_tsquery(q: str) -> tuple[str, str] | None:
    """(consulta con todas las palabras, consulta con alguna) para to_tsquery, o None si no queda
    ninguna palabra. Solo letras y números: nada de lo que escriba la persona llega como sintaxis.
    La última palabra va con prefijo, para encontrar mientras se escribe."""
    palabras = re.findall(r"[a-z0-9]+", _plegar(q or ""))[:_MAX_PALABRAS]
    if not palabras:
        return None
    terminos = palabras[:-1] + [palabras[-1] + ":*"]
    return " & ".join(terminos), " | ".join(terminos)


_COLUMNAS = "tema, pantalla, pregunta, respuesta, enlace, enlace_texto, orden, busqueda"

_UNION = f"""
    SELECT 'g' || id_ayuda_pregunta_global AS id, 'zaris' AS origen, {_COLUMNAS}
      FROM ayuda_pregunta_global
     WHERE activo AND audiencia = :aud AND (modulo IS NULL OR modulo = ANY(:mods))
    UNION ALL
    SELECT 'm' || id_ayuda_pregunta AS id, 'municipio' AS origen, {_COLUMNAS}
      FROM ayuda_pregunta
     WHERE activo AND audiencia = :aud AND id_municipio = :mun AND (modulo IS NULL OR modulo = ANY(:mods))
"""

_ORDEN_TEMA = "array_position(CAST(:temas AS text[]), tema::text)"


def _fila(r) -> dict:
    return {"id": r.id, "origen": r.origen, "tema": r.tema, "pantalla": r.pantalla, "pregunta": r.pregunta,
            "respuesta": r.respuesta, "enlace": r.enlace, "enlace_texto": r.enlace_texto}


async def buscar_ayuda(db: AsyncSession, id_municipio: int, audiencia: str, q: str | None,
                       pantalla: str | None, limite: int = 30) -> list[dict]:
    """Preguntas de ZARIS más las del municipio, de esa audiencia, sin las de módulos que el
    municipio no tiene. Sin `q`, todas (por tema y orden). Con `q`, por relevancia; si ninguna tiene
    todas las palabras, las que tienen alguna. A igual relevancia, primero las de `pantalla`.

    La relevancia es ts_rank_cd y no ts_rank: con varias palabras y un prefijo que coincide con más de
    una palabra de la fila («corre…» → «correo», «corregirlo»), ts_rank le da 0 a la fila que mejor
    coincide (caso real «no me llegó el correo»; lo cubre smoke_ayuda.py)."""
    params = {"aud": audiencia, "mun": id_municipio,
              "mods": [m for m in await modulos_habilitados(db, id_municipio) if m in MODULOS_AYUDA],
              "temas": [t for t, _ in TEMAS]}
    if not (q or "").strip():
        filas = (await db.execute(text(
            f"SELECT * FROM ({_UNION}) p ORDER BY {_ORDEN_TEMA}, orden, pregunta"), params)).fetchall()
        return [_fila(r) for r in filas]

    consultas = consulta_tsquery(q)
    if consultas is None:
        return []
    for consulta in consultas:
        filas = (await db.execute(text(f"""
            SELECT p.*, ts_rank_cd(p.busqueda, c.tq) AS rango
              FROM ({_UNION}) p, to_tsquery('spanish', :tq) AS c(tq)
             WHERE p.busqueda @@ c.tq
             ORDER BY rango DESC, (p.pantalla IS NOT DISTINCT FROM :pantalla) DESC, {_ORDEN_TEMA}, p.orden
             LIMIT :limite"""), {**params, "tq": consulta, "pantalla": pantalla, "limite": limite})).fetchall()
        if filas:
            return [_fila(r) for r in filas]
    return []
