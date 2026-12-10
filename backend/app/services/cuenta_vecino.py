"""
Servicio: crear la cuenta de App Vecinos (credencial + canal + mail de activación)
para un ciudadano YA existente.

Se usa cuando un agente da de alta un ciudadano desde el frontend de Ciudadanos
(BUC): además de la persona en el padrón, se le crea automáticamente la cuenta de
portal y se le manda el mail de activación al email cargado. El vecino abre el mail,
se loguea y elige su propia clave (activación por token, NO clave temporal — §38
Camino B). Es el mismo mecanismo de POST /publico/auth/registrar, pero acá el
ciudadano ya viene con su ficha completa cargada por el agente.

Idempotente: si el ciudadano ya tiene credencial activa, no la duplica
(ciudadano_credencial es 1:1). Si existe sin activar, regenera el token y reenvía.

Fichas demo (mig 118): la persona con DNI del rango reservado 99.000.000 + id_agente no
tiene cuenta de App Vecinos por ninguna vía. El vecino entra con su DNI y ese DNI es
ficticio, y el email es el de la cuenta ZARIS (`@municipio.gob.ar`, que no recibe mail).
Al cargar el DNI real en la ficha, el próximo guardado le crea la cuenta como a cualquiera.
"""
import logging
import re

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.config_municipio import leer_configs
from app.core.urls import base_app
from app.services.agenda import advisory_lock_tx
from app.services.email import enviar_mail_activacion_ciudadano

logger = logging.getLogger("zaris.cuenta_vecino")

DIAS_ACTIVACION = 7

# Rango reservado de las fichas demo de funcionarios (mig 118): 99.000.000 + id_agente.
_DNI_FICHA_DEMO = re.compile(r"^99\d{6}$")
MSG_FICHA_DEMO = (
    "Esta ficha tiene un DNI de prueba (rango 99.000.000): no se le crea la cuenta de "
    "App Vecinos. Cargá el DNI real de la persona y guardá la ficha."
)


def es_ficha_demo(doc_tipo: str | None, doc_nro: str | None) -> bool:
    """True si la ficha es una de las fichas demo de funcionarios (DNI del rango reservado)."""
    return (doc_tipo or "").upper() == "DNI" and bool(_DNI_FICHA_DEMO.match((doc_nro or "").strip()))


MSG_SIN_CUENTA = (
    "El vecino no tiene cuenta en el portal: abrí su ficha, completá los datos y guardala "
    "para crearla"
)
MSG_SIN_CUENTA_FICHA_DEMO = (
    "El vecino no tiene cuenta en el portal: su ficha tiene un DNI de prueba (rango "
    "99.000.000). Cargá el DNI real de la persona y guardá la ficha"
)
MSG_VECINO_DE_BAJA = "El vecino está dado de baja: reactivá su ficha antes de seguir"
# Baja de la cuenta del portal (Ley 25.326, mig 152): la ficha sigue activa, la credencial no.
MSG_CUENTA_DE_BAJA = (
    "El vecino dio de baja su cuenta del portal. Para cargarle algo tiene que volver: con su conformidad, "
    "reenviale el correo de activación desde su ficha (Ciudadanos)."
)
MSG_YA_DE_BAJA = "La cuenta ya está dada de baja."
MSG_LOGIN_DE_BAJA = (
    "Tu cuenta está dada de baja. Si querés volver, usá «Ya estoy registrado» en la pantalla de registro."
)


async def cuenta_de_baja(db: AsyncSession, id_ciudadano: int) -> bool:
    """True si el vecino tiene credencial del portal y está dada de baja (activo = FALSE)."""
    return bool(await db.scalar(
        text("SELECT 1 FROM ciudadano_credencial WHERE id_ciudadano = :c AND activo = FALSE LIMIT 1"),
        {"c": id_ciudadano},
    ))


async def acepta_correos(db: AsyncSession, id_ciudadano: int) -> bool:
    """¿Se le puede escribir al vecino? (spec de la baja, §5.2). Sin credencial, sí (vecino de mostrador,
    como siempre); con la cuenta dada de baja o con `canal_email` apagado, no. TODO envío de correo a un
    vecino pasa por acá: `tools/barrido_correos_vecino.py` lo controla."""
    fila = (await db.execute(
        text("""SELECT k.activo, p.canal_email
                  FROM ciudadano_credencial k
                  LEFT JOIN ciudadano_canal_preferido p ON p.id_ciudadano = k.id_ciudadano
                 WHERE k.id_ciudadano = :c LIMIT 1"""),
        {"c": id_ciudadano},
    )).fetchone()
    if fila is None:
        return True
    return bool(fila.activo) and fila.canal_email is not False


async def vecino_tiene_cuenta(db: AsyncSession, id_ciudadano: int) -> bool:
    """True si el vecino está activo y tiene una credencial del portal activa (ya activada o
    pendiente de activación)."""
    fila = (await db.execute(
        text("SELECT 1 FROM ciudadano_credencial cc "
             "JOIN ciudadanos c ON c.id_ciudadano = cc.id_ciudadano "
             "WHERE cc.id_ciudadano = :c AND cc.activo = TRUE AND c.activo = TRUE LIMIT 1"),
        {"c": id_ciudadano},
    )).fetchone()
    return fila is not None


async def vecinos_con_cuenta(db: AsyncSession, ids: list[int]) -> set[int]:
    """De `ids`, los que tienen una credencial del portal activa (una sola consulta)."""
    if not ids:
        return set()
    filas = await db.execute(
        text("SELECT id_ciudadano FROM ciudadano_credencial "
             "WHERE activo = TRUE AND id_ciudadano = ANY(CAST(:ids AS integer[]))"),
        {"ids": ids},
    )
    return {f.id_ciudadano for f in filas.fetchall()}


async def vecinos_de_baja(db: AsyncSession, ids: list[int]) -> set[int]:
    """De `ids`, los que dieron de baja su cuenta del portal (credencial inactiva, mig 152)."""
    if not ids:
        return set()
    filas = await db.execute(
        text("SELECT id_ciudadano FROM ciudadano_credencial "
             "WHERE NOT activo AND id_ciudadano = ANY(CAST(:ids AS integer[]))"),
        {"ids": ids},
    )
    return {f.id_ciudadano for f in filas.fetchall()}


async def asignar_numero_usuario(db: AsyncSession, id_ciudadano_credencial: int, id_municipio: int) -> int:
    """Número de usuario del vecino (mig 143): el que ya tenía o el siguiente del municipio. Se
    llama en la misma transacción que activa la cuenta; el lock serializa dos activaciones a la
    vez y el índice único por municipio es la red."""
    await advisory_lock_tx(db, f"usuario_vecino:{id_municipio}")
    return (await db.execute(
        text("""
            UPDATE ciudadano_credencial k
               SET numero_usuario = COALESCE(k.numero_usuario, (
                     SELECT COALESCE(MAX(m.numero_usuario), 100000) + 1
                       FROM ciudadano_credencial m WHERE m.id_municipio = :mun))
             WHERE k.id_ciudadano_credencial = :id AND k.id_municipio = :mun
         RETURNING k.numero_usuario
        """),
        {"id": id_ciudadano_credencial, "mun": id_municipio},
    )).scalar_one()


async def exigir_cuenta_vecino(db: AsyncSession, id_ciudadano: int) -> None:
    """422 si el vecino no puede ser el remitente de una transacción (planes/PLAN_REGISTRO_PREVIO.md §4:
    la cuenta es requisito). La llama TODA vía del backoffice que cargue un reclamo, un turno,
    una reserva o un trámite a nombre de un vecino; las emergencias quedan exceptuadas. Se llama
    después de validar que el vecino existe en el municipio."""
    if await vecino_tiene_cuenta(db, id_ciudadano):
        return
    c = (await db.execute(
        text("SELECT doc_tipo, doc_nro, activo FROM ciudadanos WHERE id_ciudadano = :id"),
        {"id": id_ciudadano},
    )).fetchone()
    if c and not c.activo:
        raise HTTPException(422, MSG_VECINO_DE_BAJA)
    if await cuenta_de_baja(db, id_ciudadano):
        raise HTTPException(422, MSG_CUENTA_DE_BAJA)
    if c and es_ficha_demo(c.doc_tipo, c.doc_nro):
        raise HTTPException(422, MSG_SIN_CUENTA_FICHA_DEMO)
    raise HTTPException(422, MSG_SIN_CUENTA)


async def _municipio_branding(db: AsyncSession, id_municipio: int) -> tuple[str, str | None]:
    """Devuelve (municipio_nombre, municipio_logo_url) del municipio, desde configuracion_general."""
    cfg = await leer_configs(db, ["municipio_nombre", "municipio_logo_url"], id_municipio)
    return (
        cfg.get("municipio_nombre") or "Tu municipio",
        cfg.get("municipio_logo_url") or None,
    )


async def asegurar_cuenta_vecino(
    db: AsyncSession,
    *,
    id_ciudadano: int,
    nombre: str,
    apellido: str,
    email: str,
    id_municipio: int,
    id_usuario_alta: int | None,
    background_tasks: BackgroundTasks,
    reabrir: bool = False,
) -> bool:
    """
    Crea (si no existe) la credencial + canal preferido del ciudadano y encola el
    mail de activación. Devuelve True si se encoló un mail (cuenta nueva o token
    regenerado), False si la cuenta ya estaba activada o la ficha es demo (no se hace nada).

    Cuenta dada de baja (mig 152): solo se reabre con `reabrir=True`, que pasan únicamente las dos vías
    donde la persona pide volver («Ya estoy registrado» y el reenvío de activación desde la ficha). Con
    `reabrir=False` (guardar la ficha, alta de cuenta ZARIS) devuelve False sin tocar nada.

    NO commitea — el caller controla la transacción. El mail se encola y corre
    después del commit del caller (BackgroundTasks).
    """
    # Lee el DNI de la DB (no del caller): un PUT que acaba de cargar el DNI real ya
    # hizo flush, así que ese mismo guardado crea la cuenta.
    doc = (await db.execute(
        text("SELECT doc_tipo, doc_nro FROM ciudadanos WHERE id_ciudadano = :id"),
        {"id": id_ciudadano},
    )).fetchone()
    if doc and es_ficha_demo(doc.doc_tipo, doc.doc_nro):
        logger.info("cuenta_vecino: ciudadano %s es ficha demo (DNI de prueba), skip", id_ciudadano)
        return False

    # ¿Ya tiene credencial?
    res = await db.execute(
        text(
            "SELECT id_ciudadano_credencial, activado, activo FROM ciudadano_credencial "
            "WHERE id_ciudadano = :id FOR UPDATE"
        ),
        {"id": id_ciudadano},
    )
    cred = res.fetchone()

    if cred and not cred.activo:
        if not reabrir:
            logger.info("cuenta_vecino: ciudadano %s con la cuenta dada de baja, no se reabre", id_ciudadano)
            return False
        return await _reabrir(db, cred.id_ciudadano_credencial, id_ciudadano=id_ciudadano, nombre=nombre,
                              apellido=apellido, email=email, id_municipio=id_municipio,
                              id_usuario=id_usuario_alta, background_tasks=background_tasks)

    if cred and cred.activado:
        # Ya tiene cuenta activa: no tocar, no reenviar.
        logger.info("cuenta_vecino: ciudadano %s ya tiene cuenta activada, skip", id_ciudadano)
        return False

    if cred and not cred.activado:
        # Existe sin activar: regenerar token y reenviar.
        res = await db.execute(
            text(f"""
                UPDATE ciudadano_credencial
                   SET token_activacion = gen_random_uuid(),
                       token_activacion_expira = NOW() + INTERVAL '{DIAS_ACTIVACION} days',
                       fecha_ultimo_email_activacion = NOW(),
                       fecha_modificacion = NOW()
                 WHERE id_ciudadano_credencial = :id
                 RETURNING token_activacion
            """),
            {"id": cred.id_ciudadano_credencial},
        )
        token = str(res.fetchone().token_activacion)
    else:
        # No existe: crear credencial + canal preferido.
        res = await db.execute(
            text(f"""
                INSERT INTO ciudadano_credencial
                    (id_ciudadano, password_hash, token_activacion, token_activacion_expira,
                     activado, fecha_ultimo_email_activacion,
                     activo, id_municipio, fecha_alta, fecha_modificacion, id_usuario_alta)
                VALUES
                    (:id, NULL, gen_random_uuid(), NOW() + INTERVAL '{DIAS_ACTIVACION} days',
                     FALSE, NOW(),
                     TRUE, :mun, NOW(), NOW(), :ua)
                RETURNING token_activacion
            """),
            {"id": id_ciudadano, "mun": id_municipio, "ua": id_usuario_alta},
        )
        token = str(res.fetchone().token_activacion)

        # Canal preferido (idempotente por si existiera huérfano)
        await db.execute(
            text("""
                INSERT INTO ciudadano_canal_preferido
                    (id_ciudadano, canal_email, canal_push, canal_whatsapp, canal_sms,
                     activo, id_municipio, fecha_alta, fecha_modificacion, id_usuario_alta)
                SELECT :id, TRUE, TRUE, FALSE, FALSE, TRUE, :mun, NOW(), NOW(), :ua
                 WHERE NOT EXISTS (
                    SELECT 1 FROM ciudadano_canal_preferido WHERE id_ciudadano = :id
                 )
            """),
            {"id": id_ciudadano, "mun": id_municipio, "ua": id_usuario_alta},
        )

        # Lo da de alta un agente → identidad verificada (espeja POST /publico/auth/registrar).
        # `estado_validacion` es columna de DB pero NO está mapeada en el modelo ORM
        # Ciudadano, por eso se setea con UPDATE directo (no por setattr).
        await db.execute(
            text("""
                UPDATE ciudadanos SET estado_validacion = 'verificado', fecha_modificacion = NOW()
                 WHERE id_ciudadano = :id AND estado_validacion <> 'verificado'
            """),
            {"id": id_ciudadano},
        )

    await _encolar_activacion(db, background_tasks, email=email, nombre=nombre, apellido=apellido, token=token,
                              id_municipio=id_municipio)
    logger.info("cuenta_vecino: activacion encolada para ciudadano %s (%s)", id_ciudadano, email)
    return True


async def _encolar_activacion(db: AsyncSession, background_tasks: BackgroundTasks, *, email: str, nombre: str,
                              apellido: str, token: str, id_municipio: int) -> None:
    municipio_nombre, municipio_logo_url = await _municipio_branding(db, id_municipio)
    background_tasks.add_task(
        enviar_mail_activacion_ciudadano,
        email,
        nombre,
        apellido,
        token,
        municipio_nombre,
        await base_app(db, id_municipio, "vecinos"),
        municipio_logo_url,
        id_municipio=id_municipio,
    )


async def _reabrir(db: AsyncSession, id_credencial: int, *, id_ciudadano: int, nombre: str, apellido: str,
                   email: str, id_municipio: int, id_usuario: int | None,
                   background_tasks: BackgroundTasks) -> bool:
    """Pide la reapertura de una cuenta dada de baja (spec §5.3): token nuevo y correo de activación, pero la
    cuenta SIGUE de baja (activo = FALSE, clave y número guardados) hasta que la persona abre el correo y
    elige la clave en `/publico/auth/activar`, que es donde se reabre y se registra el movimiento. Así nadie
    con solo un DNI le reabre la cuenta a otro. Quién la pidió queda en `id_usuario_modificacion` (NULL = el
    vecino). Si el correo ya es de otra cuenta activa del municipio, no hace nada (devuelve False)."""
    tomado = await db.scalar(
        text("""SELECT 1 FROM ciudadano_credencial k
                  JOIN ciudadanos c ON c.id_ciudadano = k.id_ciudadano
                 WHERE LOWER(c.email) = LOWER(:em) AND k.activo AND c.activo
                   AND c.id_ciudadano <> :id AND c.id_municipio = :mun
                 LIMIT 1"""),
        {"em": email.strip(), "id": id_ciudadano, "mun": id_municipio},
    )
    if tomado:
        logger.warning("cuenta_vecino: no se reabre la cuenta de %s, el correo es de otra cuenta activa",
                       id_ciudadano)
        return False
    token = str((await db.execute(
        text(f"""
            UPDATE ciudadano_credencial
               SET activado = FALSE,
                   token_activacion = gen_random_uuid(),
                   token_activacion_expira = NOW() + INTERVAL '{DIAS_ACTIVACION} days',
                   fecha_ultimo_email_activacion = NOW(),
                   intentos_fallidos = 0, bloqueada_hasta = NULL,
                   fecha_modificacion = NOW(), id_usuario_modificacion = :u
             WHERE id_ciudadano_credencial = :id
         RETURNING token_activacion
        """),
        {"id": id_credencial, "u": id_usuario},
    )).scalar_one())
    await _encolar_activacion(db, background_tasks, email=email, nombre=nombre, apellido=apellido, token=token,
                              id_municipio=id_municipio)
    logger.info("cuenta_vecino: reapertura pedida para %s, activación encolada", id_ciudadano)
    return True
