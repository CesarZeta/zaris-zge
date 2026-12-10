"""
Aviso de privacidad del municipio (Ley 25.326 art. 6, mig 152).

Cada municipio tiene su texto en `municipio_privacidad_version`, una fila por versión: guardar crea una
versión nueva, nunca edita una vieja; la vigente es la de mayor id activa. El responsable de los datos es
el municipio: ZARIS trae un texto modelo y el área legal de cada municipio lo revisa (el corchete del
domicilio lo completa el municipio).

El marcador {municipio} se reemplaza al leer por `municipio_nombre` (o el nombre de la tabla municipios).
Spec: planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md §5.4
"""
from typing import Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config_municipio import leer_config

MARCADOR = "{municipio}"

# El mismo texto que siembra la migración 152b: si se cambia uno, el otro.
RESUMEN_MODELO = (
    "{municipio} usa tus datos para atender tus reclamos, turnos, entradas y trámites, y para avisarte cómo "
    "avanzan. Podés verlos y corregirlos desde tu perfil, y dar de baja tu cuenta cuando quieras."
)
TEXTO_MODELO = "\n\n".join([
    "Quién guarda tus datos. Los datos que cargás en el Portal del Ciudadano, o que cargás en una oficina "
    "municipal, los guarda {municipio}, con domicilio en [completar: domicilio legal de la Municipalidad], que "
    "es la responsable de la base de datos.",
    "Para qué se usan. Para identificarte, atender tus reclamos, turnos, entradas, trámites y emergencias, "
    "avisarte cómo avanzan y medir la calidad de la atención. No se usan para otros fines ni se ceden a "
    "terceros, salvo a quienes el municipio contrate para prestar esos servicios o cuando una ley lo exija.",
    "Qué datos son obligatorios. Nombre, apellido, documento, CUIL, sexo, fecha de nacimiento, nacionalidad, "
    "domicilio, teléfono y correo son necesarios para registrarte: sin ellos no podemos atender tus pedidos. "
    "Los datos de salud solo se registran cuando te atendés en un servicio de salud municipal.",
    "Tus derechos. Podés ver todos tus datos y tus interacciones con el municipio en tu perfil; corregir tu "
    "teléfono y tu domicilio desde ahí, y los demás datos en cualquier oficina municipal; y dar de baja tu "
    "cuenta desde tu perfil. Ejercer estos derechos es gratuito (Ley 25.326).",
    "Qué pasa si das de baja tu cuenta. Tu cuenta se cierra y dejamos de escribirte. Los registros de tus "
    "reclamos, turnos y trámites se conservan, porque el municipio está obligado a guardarlos. Podés volver "
    "cuando quieras.",
    "La Agencia de Acceso a la Información Pública, órgano de control de la Ley 25.326, atiende las denuncias "
    "por incumplimiento de las normas de protección de datos personales.",
])


async def nombre_municipio(db: AsyncSession, id_municipio: int) -> str:
    nombre = (await leer_config(db, "municipio_nombre", id_municipio) or "").strip()
    if nombre:
        return nombre
    return (await db.scalar(text("SELECT nombre FROM municipios WHERE id_municipio = :m"), {"m": id_municipio})) or ""


def con_nombre(texto: str, nombre: str) -> str:
    return (texto or "").replace(MARCADOR, nombre)


async def version_vigente(db: AsyncSession, id_municipio: int) -> Optional[dict]:
    """La vigente tal como está guardada (con el marcador), o None si el municipio no tiene ninguna."""
    f = (await db.execute(text("""
        SELECT v.id_municipio_privacidad_version AS id_version, v.resumen, v.texto, v.fecha_alta AS vigente_desde
          FROM municipio_privacidad_version v
         WHERE v.id_municipio = :m AND v.activo
         ORDER BY v.id_municipio_privacidad_version DESC LIMIT 1"""), {"m": id_municipio})).mappings().first()
    return dict(f) if f else None


async def privacidad_vigente(db: AsyncSession, id_municipio: int) -> dict:
    """Lo que ve el vecino: la vigente con el nombre del municipio. Sin versión, el texto modelo (nunca una
    página vacía) con `vigente_desde` e `id_version` en None."""
    nombre = await nombre_municipio(db, id_municipio)
    v = await version_vigente(db, id_municipio) or {
        "id_version": None, "resumen": RESUMEN_MODELO, "texto": TEXTO_MODELO, "vigente_desde": None}
    return {**v, "resumen": con_nombre(v["resumen"], nombre), "texto": con_nombre(v["texto"], nombre)}


async def guardar_version(db: AsyncSession, *, id_municipio: int, resumen: str, texto: str,
                          id_usuario: Optional[int]) -> int:
    """Crea una versión nueva (nunca edita). No commitea."""
    return (await db.execute(text("""
        INSERT INTO municipio_privacidad_version (resumen, texto, id_municipio, id_usuario_alta)
        VALUES (:r, :t, :m, :u) RETURNING id_municipio_privacidad_version"""),
        {"r": resumen.strip(), "t": texto.strip(), "m": id_municipio, "u": id_usuario})).scalar_one()


async def copiar_privacidad_del_modelo(db: AsyncSession, *, id_municipio: int, id_modelo: int,
                                       id_usuario: Optional[int]) -> None:
    """Alta de municipio: copia SOLO la versión vigente del modelo (la historia del modelo no es del
    municipio nuevo). Sin versión en el modelo, no copia nada: el municipio ve el texto modelo."""
    await db.execute(text("""
        INSERT INTO municipio_privacidad_version (resumen, texto, id_municipio, id_usuario_alta)
        SELECT v.resumen, v.texto, :m, :u
          FROM municipio_privacidad_version v
         WHERE v.id_municipio = :modelo AND v.activo
         ORDER BY v.id_municipio_privacidad_version DESC LIMIT 1"""),
        {"m": id_municipio, "modelo": id_modelo, "u": id_usuario})
