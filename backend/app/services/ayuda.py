"""
Base de conocimiento de ayudas (mig 153).

Preguntas de ZARIS (`ayuda_pregunta_global`, iguales para todos los municipios) y propias de
cada municipio (`ayuda_pregunta`). La búsqueda usa el texto en español de PostgreSQL sobre la
columna generada `busqueda`, con los acentos plegados por `ayuda_plegar`.

Las listas de temas y pantallas (por audiencia) son también CHECK de la base (migs 153 y 154) y opciones de
Maestros (frontend/admin_tablas.html); smoke_ayuda.py verifica que coincidan.
Spec: planes/superpowers/specs/2026-12-10-base-conocimiento-design.md
"""
import re
import unicodedata

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.municipios.modulos import modulos_habilitados

TEMAS_VECINO: list[tuple[str, str]] = [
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
    "datos_personales", "baja_cuenta", "empresas", "empresa_nueva", "acerca", "noticias", "noticia_detalle",
)

# Personal del municipio (fase 2, mig 154). Los códigos de pantalla del personal empiezan con «bo_»
# y los del vecino nunca: así Maestros los ofrece en un solo desplegable sin confundirlos.
TEMAS_INTERNO: list[tuple[str, str]] = [
    ("ingreso", "Ingresar a ZARIS"),
    ("sistema", "Usar ZARIS"),
    ("cuenta", "Tu cuenta"),
    ("emergencias", "Emergencias"),
    ("reclamos", "Reclamos"),
    ("ot", "Órdenes de trabajo"),
    ("turnos", "Turnos"),
    ("entradas", "Entradas y eventos"),
    ("tramites", "Trámites"),
    ("agenda", "Agenda"),
    ("padron", "Vecinos y empresas"),
    ("datos", "Datos"),
    ("encuestas", "Encuestas"),
    ("maestros", "Maestros"),
    ("usuarios", "Usuarios y permisos"),
    ("configuracion", "Configuración"),
    ("municipios", "Municipios"),
]

# Pantallas del ingreso (frontend/login.html): las únicas que ve la ayuda sin sesión.
PANTALLAS_INGRESO: tuple[str, ...] = (
    "bo_ingreso", "bo_segundo_factor", "bo_vincular_app", "bo_codigo_emergencia",
    "bo_recuperar_clave", "bo_recuperar_usuario", "bo_clave_temporal",
)

# Pantallas del shell; la tabla de rutas que las marca está en frontend/js/ayuda.js (PANTALLAS_SHELL).
PANTALLAS_INTERNO: tuple[str, ...] = PANTALLAS_INGRESO + (
    "bo_inicio", "bo_perfil",
    "bo_emergencias", "bo_emergencia_recepcion", "bo_emergencia_detalle",
    "bo_reclamos", "bo_reclamo_form", "bo_reclamo_detalle",
    "bo_ot_supervisor", "bo_ot_agente", "bo_ot_auditoria",
    "bo_turnos", "bo_turnos_mesa", "bo_turnos_lista", "bo_mis_turnos", "bo_turnos_agenda",
    "bo_turnos_atendidos", "bo_turnos_consultas", "bo_turnos_prestaciones",
    "bo_entradas",
    "bo_tramites", "bo_tramites_mi_bandeja", "bo_tramite_nuevo", "bo_tramites_config", "bo_tramite_detalle",
    "bo_agenda", "bo_agenda_eventos", "bo_agenda_disponibilidad", "bo_agenda_conflictos", "bo_agenda_config",
    "bo_contactos", "bo_ciudadanos", "bo_ciudadano_ficha", "bo_empresas", "bo_empresa_ficha",
    "bo_datos", "bo_datos_operativo", "bo_datos_ejecutivo", "bo_datos_atencion", "bo_datos_vecino360",
    "bo_datos_tramites", "bo_datos_kpi",
    "bo_encuestas", "bo_encuestas_contacto", "bo_encuestas_envios", "bo_encuestas_plantillas",
    "bo_maestros",
    "bo_usuarios", "bo_usuarios_modulos", "bo_accesos_super",
    "bo_config_sistema", "bo_config_identidad",
    "bo_municipios", "bo_municipio_alta", "bo_super_administradores", "bo_municipio_ficha",
    "bo_noticias", "bo_noticia_form",
    "bo_accesos_hc",
)

# App de agentes (fase 3, mig 155). Los códigos de pantalla empiezan con «ag_». La tabla de rutas
# que las marca está en zaris-agentes/src/lib/ayuda.ts; smoke_ayuda.py verifica que coincidan.
TEMAS_AGENTES: list[tuple[str, str]] = [
    ("ingreso", "Ingresar a la app"),
    ("app", "Usar la app"),
    ("ot", "Órdenes de trabajo"),
    ("relevamientos", "Relevamientos"),
    ("entradas", "Control de entradas"),
    ("cuenta", "Tu cuenta"),
]

# Bienvenida, ingreso (sus tres pasos) y cambio de clave: las únicas que ve la ayuda sin sesión.
PANTALLAS_INGRESO_AGENTES: tuple[str, ...] = (
    "ag_bienvenida", "ag_ingreso", "ag_codigo", "ag_aviso_vincular", "ag_cambiar_clave",
)

PANTALLAS_AGENTES: tuple[str, ...] = PANTALLAS_INGRESO_AGENTES + (
    "ag_inicio", "ag_ot", "ag_ot_detalle", "ag_relevamientos", "ag_relevamiento_nuevo",
    "ag_relevamiento_detalle", "ag_entradas", "ag_escanear", "ag_avisos", "ag_cuenta", "ag_acerca",
)

MODULOS_AYUDA: tuple[str, ...] = ("reclamos", "tramites", "turnos", "entradas", "emergencias", "noticias")

AUDIENCIAS: tuple[str, ...] = ("vecino", "interno", "agentes")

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
     WHERE activo AND audiencia = :aud AND tema = ANY(:solo_temas) AND (modulo IS NULL OR modulo = ANY(:mods))
    UNION ALL
    SELECT 'm' || id_ayuda_pregunta AS id, 'municipio' AS origen, {_COLUMNAS}
      FROM ayuda_pregunta
     WHERE activo AND audiencia = :aud AND id_municipio = :mun AND tema = ANY(:solo_temas)
       AND (modulo IS NULL OR modulo = ANY(:mods))
"""

_ORDEN_TEMA = "array_position(CAST(:temas AS text[]), tema::text)"


def _fila(r) -> dict:
    return {"id": r.id, "origen": r.origen, "tema": r.tema, "pantalla": r.pantalla, "pregunta": r.pregunta,
            "respuesta": r.respuesta, "enlace": r.enlace, "enlace_texto": r.enlace_texto}


def temas_de(audiencia: str) -> list[tuple[str, str]]:
    """Temas de una audiencia, en el orden en que los muestra el panel."""
    if audiencia == "agentes":
        return TEMAS_AGENTES
    return TEMAS_INTERNO if audiencia == "interno" else TEMAS_VECINO


async def modulos_ayuda_vecino(db: AsyncSession, id_municipio: int) -> list[str]:
    """Módulos cuyas preguntas ve el vecino: los habilitados en el municipio."""
    return [m for m in await modulos_habilitados(db, id_municipio) if m in MODULOS_AYUDA]


async def modulos_ayuda_agentes(db: AsyncSession, id_municipio: int, nivel: int) -> list[str]:
    """Módulos cuyas preguntas ve una cuenta en la app de agentes: los apartados que la app le muestra.
    Mismo criterio que zaris-agentes/src/lib/permisos.ts (si cambia uno, cambia el otro): Mis OT si el
    municipio tiene `ot_agente`; Relevamientos (`reclamos`) y Entradas si el municipio los tiene y la cuenta
    opera (nivel efectivo ≤ 4; el Consultor solo consulta)."""
    habilitados = await modulos_habilitados(db, id_municipio)
    modulos = ["ot_agente"] if "ot_agente" in habilitados else []
    if nivel <= 4:
        modulos += [m for m in ("reclamos", "entradas") if m in habilitados]
    return modulos


async def buscar_ayuda(db: AsyncSession, id_municipio: int, audiencia: str, q: str | None,
                       pantalla: str | None, modulos: list[str], temas: list[str] | None = None,
                       limite: int = 30) -> list[dict]:
    """Preguntas de ZARIS más las del municipio, de esa audiencia. Una pregunta con `modulo` sale solo
    si ese módulo está en `modulos` (el vecino: los habilitados del municipio; el personal: los que su
    cuenta puede ver). `temas`, si viene, limita a esos temas (la ayuda del ingreso). Sin `q`, todas (por tema y orden). Con `q`, por relevancia; si ninguna tiene
    todas las palabras, las que tienen alguna. A igual relevancia, primero las de `pantalla`.

    La relevancia es ts_rank_cd y no ts_rank: con varias palabras y un prefijo que coincide con más de
    una palabra de la fila («corre…» → «correo», «corregirlo»), ts_rank le da 0 a la fila que mejor
    coincide (caso real «no me llegó el correo»; lo cubre smoke_ayuda.py)."""
    orden_temas = [t for t, _ in temas_de(audiencia)]
    params = {"aud": audiencia, "mun": id_municipio, "mods": list(modulos), "temas": orden_temas,
              "solo_temas": list(temas) if temas is not None else orden_temas}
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
