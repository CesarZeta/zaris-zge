"""
ZARIS - Servicio de notificaciones in-app + email.

Patron:
- `notificar_tramite_a_bandeja(db, id_tramite, evento)` se llama desde los handlers
  de POST /tramites, /pase, /transicionar (cuando cambia el destinatario).
- Resuelve destinatarios (usuarios del subarea/equipo destinatario), inserta una fila
  por usuario en `notificacion` y dispara mail async.

Idempotencia: NO chequea duplicados. Cada evento inserta filas nuevas. Si el caller
llama dos veces, hay dos notifs (esperable, son eventos distintos).

Mail: el envio queda en background_tasks (FastAPI) cuando se le pasa, sino se logea
sincronamente (modo MOCK). No bloquea el endpoint.
"""
from __future__ import annotations

import html as _html
import logging
from typing import Literal, Optional

from fastapi import BackgroundTasks
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.urls import base_app
from app.services.email import enviar_mail
from app.utils.log_helpers import mask_email


def citar_texto(texto: Optional[str], maximo: Optional[int] = None) -> str:
    """Texto libre (un pedido al vecino) listo para citarlo dentro de una oración: sin espacios
    ni punto final (la oración pone el suyo) y, con `maximo`, recortado con «…»."""
    t = " ".join((texto or "").split()).rstrip(" .")
    if maximo and len(t) > maximo:
        t = t[: maximo - 1].rstrip(" .,;:") + "…"
    return t

logger = logging.getLogger("zaris.notificaciones")

EventoTramite = Literal["creacion", "pase", "transicion"]


async def _datos_tramite(db: AsyncSession, id_tramite: int) -> dict | None:
    """SELECT bulk de los datos del tramite que comparten todos los notificadores."""
    row = (await db.execute(
        text("""
            SELECT t.id_tramite, t.numero_expediente, t.asunto, t.id_municipio,
                   t.destinatario_actual_tipo,
                   COALESCE(t.id_subarea_actual, t.id_equipo_actual, t.id_agente_actual) AS destinatario_actual_id,
                   t.iniciador_tipo, t.id_subarea_iniciadora, t.id_agente_tomado_por,
                   t.id_ciudadano_iniciador, t.id_empresa_iniciadora,
                   ci.email AS email_ciudadano_ini,
                   (ci.nombre || ' ' || ci.apellido) AS nombre_ciudadano_ini,
                   em.email AS email_empresa_ini, em.nombre AS nombre_empresa_ini,
                   tt.nombre AS tipo_nombre
              FROM tramite t
              JOIN tipo_tramite_version ttv ON ttv.id_tipo_tramite_version = t.id_tipo_tramite_version
              JOIN tipo_tramite tt ON tt.id_tipo_tramite = ttv.id_tipo_tramite
              LEFT JOIN ciudadanos ci ON ci.id_ciudadano = t.id_ciudadano_iniciador
              LEFT JOIN empresas em ON em.id_empresa = t.id_empresa_iniciadora
             WHERE t.id_tramite = :tid AND t.activo = TRUE
        """),
        {"tid": id_tramite},
    )).fetchone()
    return dict(row._mapping) if row else None


async def _usuarios_por_subarea(db: AsyncSession, id_subarea: int) -> list[dict]:
    rows = (await db.execute(text("""
        SELECT DISTINCT u.id_usuario, u.nombre, u.email
          FROM agentes a
          JOIN usuarios u ON u.id_usuario = a.id_usuario AND u.activo = TRUE
         WHERE a.id_subarea = :did AND a.activo = TRUE
           AND u.email IS NOT NULL AND u.email <> ''
    """), {"did": id_subarea})).fetchall()
    return [dict(r._mapping) for r in rows]


async def _usuarios_por_equipo(db: AsyncSession, id_equipo: int) -> list[dict]:
    rows = (await db.execute(text("""
        SELECT DISTINCT u.id_usuario, u.nombre, u.email
          FROM equipo_agentes ea
          JOIN agentes a ON a.id_agente = ea.id_agente AND a.activo = TRUE
          JOIN usuarios u ON u.id_usuario = a.id_usuario AND u.activo = TRUE
         WHERE ea.id_equipo = :did AND ea.activo = TRUE
           AND u.email IS NOT NULL AND u.email <> ''
    """), {"did": id_equipo})).fetchall()
    return [dict(r._mapping) for r in rows]


async def _usuarios_por_agente(db: AsyncSession, id_agente: int) -> list[dict]:
    rows = (await db.execute(text("""
        SELECT u.id_usuario, u.nombre, u.email
          FROM agentes a
          JOIN usuarios u ON u.id_usuario = a.id_usuario AND u.activo = TRUE
         WHERE a.id_agente = :aid AND a.activo = TRUE
           AND u.email IS NOT NULL AND u.email <> ''
    """), {"aid": id_agente})).fetchall()
    return [dict(r._mapping) for r in rows]


async def _emitir_a_usuarios(
    db: AsyncSession,
    usuarios: list[dict],
    *,
    tramite: Optional[dict] = None,
    tipo_notif: str,
    titulo: str,
    mensaje: str,
    url_destino: str,
    background_tasks: Optional[BackgroundTasks],
    excluir_usuario: Optional[int] = None,
    # Modo generico (Fase 3 roles): cuando la notificacion NO es de un tramite,
    # el caller pasa estos campos en vez de `tramite`. Los callers de tramites
    # quedan como estaban (derivamos todo del dict `tramite`).
    recurso_tipo: str = "tramite",
    recurso_id: Optional[int] = None,
    id_municipio: Optional[int] = None,
    url_absoluta: Optional[str] = None,
    cta_label: Optional[str] = None,
) -> int:
    """
    Inserta una fila en `notificacion` por cada usuario (excepto `excluir_usuario`)
    y encola el envio de email. Commitea al final. Devuelve la cantidad creada.

    Para usar despues de armar la lista de destinatarios concreta. Asume que el
    caller ya hizo el SELECT del recurso y armo el contenido del mensaje.
    """
    if not usuarios:
        return 0

    if tramite is not None:
        recurso_id = tramite["id_tramite"]
        id_municipio = tramite.get("id_municipio")
        url_absoluta = await _url_absoluta_tramite(db, id_municipio, tramite["numero_expediente"])
        cta_label = f"Abrir tramite {tramite['numero_expediente']}"
    if recurso_id is None or url_absoluta is None:
        logger.error("_emitir_a_usuarios sin recurso_id/url_absoluta (tipo=%s)", tipo_notif)
        return 0
    html_body, text_body = _mail_body(titulo, mensaje, cta_label or "Abrir en ZARIS", url_absoluta)

    creadas = 0
    envios_pendientes: list[tuple[int, str]] = []
    for u in usuarios:
        if excluir_usuario is not None and u["id_usuario"] == excluir_usuario:
            continue
        row_n = (await db.execute(
            text("""
                INSERT INTO notificacion (
                    id_usuario, tipo, titulo, mensaje, url_destino,
                    recurso_tipo, recurso_id, id_municipio
                ) VALUES (
                    :uid, :tipo, :tit, :msg, :url,
                    :rtipo, :rid, :mun
                )
                RETURNING id_notificacion
            """),
            {
                "uid": u["id_usuario"],
                "tipo": tipo_notif,
                "tit": titulo,
                "msg": mensaje,
                "url": url_destino,
                "rtipo": recurso_tipo,
                "rid": recurso_id,
                "mun": id_municipio,
            },
        )).fetchone()
        creadas += 1
        envios_pendientes.append((row_n.id_notificacion, u["email"]))

    await db.commit()

    for id_notif, to in envios_pendientes:
        if background_tasks is not None:
            background_tasks.add_task(
                _enviar_mail_y_marcar, id_notif, to, titulo, html_body, text_body,
            )
        else:
            await _enviar_mail_y_marcar(id_notif, to, titulo, html_body, text_body)
    return creadas


async def _enviar_mail_y_marcar(
    id_notificacion: int,
    to: str,
    subject: str,
    body_html: str,
    body_text: str,
) -> None:
    """Envia el mail y marca la notificacion como enviada_mail=TRUE si tuvo exito.

    Pensado para correr como background task de FastAPI (que ejecuta async tasks
    en el event loop). Abre su propia sesion SQL porque la sesion del request
    original ya esta cerrada cuando esto corre.

    Fail-safe: cualquier error se logea pero no levanta — el mail puede haberse
    enviado y solo fallar el UPDATE; preferimos perder el flag a romper el flow.
    """
    try:
        ok = await enviar_mail(to, subject, body_html, body_text)
        if not ok:
            return
        async with AsyncSessionLocal() as session:
            await session.execute(
                text(
                    """
                    UPDATE notificacion
                       SET enviada_mail = TRUE,
                           enviada_mail_en = NOW(),
                           fecha_modificacion = NOW()
                     WHERE id_notificacion = :nid
                       AND activo = TRUE
                       AND enviada_mail = FALSE
                    """
                ),
                {"nid": id_notificacion},
            )
            await session.commit()
    except Exception as e:
        logger.error(
            "enviar_mail_y_marcar fallo (notif=%s, to=%s): %s",
            id_notificacion, to, e, exc_info=True,
        )


async def _resolver_destinatarios_usuarios(
    db: AsyncSession,
    destinatario_tipo: str,
    destinatario_id: int,
) -> list[dict]:
    """
    Devuelve la lista de usuarios (id_usuario, nombre, email) a notificar segun el destinatario.

    - 'subarea': todos los agentes activos de esa subarea que esten vinculados a un usuario activo.
    - 'equipo': todos los agentes activos del equipo (via equipo_agentes) vinculados a usuario activo.

    Si no hay match (subarea sin agentes, equipo sin miembros, agentes sin usuario), devuelve [].
    Fail-open en caso de error de query: log + lista vacia.
    """
    try:
        if destinatario_tipo == "subarea":
            sql = """
                SELECT DISTINCT u.id_usuario, u.nombre, u.email
                FROM agentes a
                JOIN usuarios u ON u.id_usuario = a.id_usuario AND u.activo = TRUE
                WHERE a.id_subarea = :did
                  AND a.activo = TRUE
                  AND u.email IS NOT NULL AND u.email <> ''
            """
        elif destinatario_tipo == "equipo":
            sql = """
                SELECT DISTINCT u.id_usuario, u.nombre, u.email
                FROM equipo_agentes ea
                JOIN agentes a ON a.id_agente = ea.id_agente AND a.activo = TRUE
                JOIN usuarios u ON u.id_usuario = a.id_usuario AND u.activo = TRUE
                WHERE ea.id_equipo = :did
                  AND ea.activo = TRUE
                  AND u.email IS NOT NULL AND u.email <> ''
            """
        elif destinatario_tipo == "agente":
            sql = """
                SELECT u.id_usuario, u.nombre, u.email
                FROM agentes a
                JOIN usuarios u ON u.id_usuario = a.id_usuario AND u.activo = TRUE
                WHERE a.id_agente = :did
                  AND a.activo = TRUE
                  AND u.email IS NOT NULL AND u.email <> ''
            """
        else:
            logger.warning("destinatario_tipo desconocido: %s", destinatario_tipo)
            return []

        rows = (await db.execute(text(sql), {"did": destinatario_id})).fetchall()
        return [dict(r._mapping) for r in rows]
    except Exception as e:
        logger.error("error resolviendo destinatarios %s/%s: %s", destinatario_tipo, destinatario_id, e)
        return []


def _url_destino_tramite(numero_expediente: str) -> str:
    """URL relativa para in-app + URL absoluta para mail."""
    return f"#/tramites/{numero_expediente}"


async def _url_absoluta_tramite(db: AsyncSession, id_municipio: Optional[int], numero_expediente: str) -> str:
    base = await base_app(db, id_municipio, "zge")
    return f"{base}/#/tramites/{numero_expediente}" if base else ""


def _titulo_y_mensaje(evento: EventoTramite, tramite: dict) -> tuple[str, str]:
    numero = tramite["numero_expediente"]
    asunto = tramite.get("asunto") or "(sin asunto)"
    tipo_nombre = tramite.get("tipo_nombre") or "Tramite"

    if evento == "creacion":
        titulo = f"Nuevo tramite en tu bandeja: {numero}"
        mensaje = f"Se creo el tramite {numero} ({tipo_nombre}): {asunto}."
    elif evento == "pase":
        titulo = f"Tramite recibido por pase: {numero}"
        mensaje = f"El tramite {numero} ({tipo_nombre}) llego a tu bandeja por pase: {asunto}."
    elif evento == "transicion":
        titulo = f"Tramite recibido por transicion: {numero}"
        mensaje = f"El tramite {numero} ({tipo_nombre}) llego a tu bandeja por cambio de estado: {asunto}."
    else:
        titulo = f"Tramite {numero}"
        mensaje = asunto
    return titulo, mensaje


def _mail_body(titulo: str, mensaje: str, cta_label: str, url_abs: str) -> tuple[str, str]:
    """Devuelve (html, text). `cta_label` es el texto del boton (ej. "Abrir
    tramite EXP-...", "Ver reclamo REC-...")."""
    html = f"""\
<!DOCTYPE html>
<html><body style="font-family:Arial,sans-serif;color:#26251e;line-height:1.5;max-width:560px;margin:auto;padding:24px">
  <h2 style="color:#26251e;font-size:18px;margin:0 0 12px">{titulo}</h2>
  <p style="margin:0 0 16px">{mensaje}</p>
  <p style="margin:0 0 24px">
    <a href="{url_abs}"
       style="background:#f54e00;color:#fff;text-decoration:none;padding:10px 20px;border-radius:8px;display:inline-block;font-weight:500">
       {cta_label}
    </a>
  </p>
  <p style="margin:24px 0 0;font-size:12px;color:#999">
    Recibis este mail por tu rol en ZARIS sobre este movimiento.
  </p>
</body></html>"""
    text_body = f"{titulo}\n\n{mensaje}\n\nAbrir: {url_abs}\n"
    return html, text_body


async def notificar_tramite_a_bandeja(
    db: AsyncSession,
    id_tramite: int,
    evento: EventoTramite,
    background_tasks: Optional[BackgroundTasks] = None,
) -> int:
    """
    Notifica al destinatario actual del tramite que tiene algo nuevo en su bandeja.

    Fail-safe: cualquier error se logea pero NO levanta.
    """
    try:
        tramite = await _datos_tramite(db, id_tramite)
        if not tramite:
            logger.warning("notificar_tramite: tramite %s no encontrado", id_tramite)
            return 0

        dest_tipo = tramite.get("destinatario_actual_tipo")
        dest_id = tramite.get("destinatario_actual_id")
        if not dest_tipo or not dest_id:
            logger.info(
                "notificar_tramite %s: sin destinatario actual, no se notifica",
                tramite["numero_expediente"],
            )
            return 0

        usuarios = await _resolver_destinatarios_usuarios(db, dest_tipo, dest_id)
        if not usuarios:
            logger.info(
                "notificar_tramite %s: destinatario %s/%s sin usuarios activos con email",
                tramite["numero_expediente"], dest_tipo, dest_id,
            )
            return 0

        titulo, mensaje = _titulo_y_mensaje(evento, tramite)
        creadas = await _emitir_a_usuarios(
            db, usuarios,
            tramite=tramite,
            tipo_notif=f"tramite_bandeja_{evento}",
            titulo=titulo,
            mensaje=mensaje,
            url_destino=_url_destino_tramite(tramite["numero_expediente"]),
            background_tasks=background_tasks,
        )
        logger.info(
            "notificar_tramite %s [%s]: %d notificaciones a %s/%s",
            tramite["numero_expediente"], evento, creadas, dest_tipo, dest_id,
        )
        return creadas
    except Exception as e:
        logger.error(
            "notificar_tramite_a_bandeja FALLO para tramite %s: %s",
            id_tramite, e, exc_info=True,
        )
        return 0


async def notificar_documento_vecino(
    db: AsyncSession,
    id_tramite: int,
    background_tasks: Optional[BackgroundTasks] = None,
) -> int:
    """
    El vecino subio documentos que le pedia el paso actual: avisa al destinatario actual del
    tramite (in-app + mail, mismo armado que `notificar_tramite_a_bandeja`).

    Fail-safe: cualquier error se logea pero NO levanta.
    """
    try:
        tramite = await _datos_tramite(db, id_tramite)
        if not tramite:
            return 0
        dest_tipo = tramite.get("destinatario_actual_tipo")
        dest_id = tramite.get("destinatario_actual_id")
        if not dest_tipo or not dest_id:
            return 0
        usuarios = await _resolver_destinatarios_usuarios(db, dest_tipo, dest_id)
        if not usuarios:
            return 0
        numero = tramite["numero_expediente"]
        titulo = f"El vecino aporto documentacion: {numero}"
        mensaje = (f"El vecino subio documentos al tramite {numero} "
                   f"({tramite.get('tipo_nombre') or 'tramite'}) que esta en tu bandeja.")
        return await _emitir_a_usuarios(
            db, usuarios,
            tramite=tramite,
            tipo_notif="tramite_documento_vecino",
            titulo=titulo,
            mensaje=mensaje,
            url_destino=_url_destino_tramite(numero),
            background_tasks=background_tasks,
        )
    except Exception as e:
        logger.error("notificar_documento_vecino FALLO para tramite %s: %s", id_tramite, e, exc_info=True)
        return 0


async def notificar_respuesta_vecino(
    db: AsyncSession,
    id_tramite: int,
    background_tasks: Optional[BackgroundTasks] = None,
) -> int:
    """
    El vecino respondio un pedido del municipio: avisa (in-app + mail, mismo armado que
    `notificar_tramite_a_bandeja`) al agente que tomo el tramite, si hay, y al colectivo
    destinatario actual. Un usuario que esta en los dos recibe una sola notificacion.

    Fail-safe: cualquier error se logea pero NO levanta.
    """
    try:
        tramite = await _datos_tramite(db, id_tramite)
        if not tramite:
            return 0
        usuarios: list[dict] = []
        if tramite.get("id_agente_tomado_por"):
            usuarios += await _usuarios_por_agente(db, tramite["id_agente_tomado_por"])
        dest_tipo = tramite.get("destinatario_actual_tipo")
        dest_id = tramite.get("destinatario_actual_id")
        if dest_tipo and dest_id:
            usuarios += await _resolver_destinatarios_usuarios(db, dest_tipo, dest_id)
        vistos: set[int] = set()
        unicos = [u for u in usuarios if not (u["id_usuario"] in vistos or vistos.add(u["id_usuario"]))]
        if not unicos:
            return 0
        numero = tramite["numero_expediente"]
        titulo = f"El vecino respondio un pedido: {numero}"
        mensaje = (f"El vecino respondio el pedido que se le hizo en el tramite {numero} "
                   f"({tramite.get('tipo_nombre') or 'tramite'}).")
        return await _emitir_a_usuarios(
            db, unicos,
            tramite=tramite,
            tipo_notif="tramite_respuesta_vecino",
            titulo=titulo,
            mensaje=mensaje,
            url_destino=_url_destino_tramite(numero),
            background_tasks=background_tasks,
        )
    except Exception as e:
        logger.error("notificar_respuesta_vecino FALLO para tramite %s: %s", id_tramite, e, exc_info=True)
        return 0


async def notificar_firma_pendiente(
    db: AsyncSession,
    id_tramite: int,
    id_tramite_firma: int,
    background_tasks: Optional[BackgroundTasks] = None,
) -> int:
    """
    Notifica al firmante asignado de una solicitud de firma pendiente.

    El firmante es polimorfico (agente / subarea / equipo). Se le envia notif
    a los usuarios correspondientes. Llamar despues de INSERT en `tramite_firma`
    o de `crear_firmas_pendientes()`.

    Fail-safe: cualquier error se logea pero NO levanta.
    """
    try:
        firma = (await db.execute(text("""
            SELECT id_tramite_firma, rol_intervencion,
                   id_agente_asignado, id_subarea_asignada, id_equipo_asignado
              FROM tramite_firma
             WHERE id_tramite_firma = :fid AND activo = TRUE AND estado = 'pendiente'
        """), {"fid": id_tramite_firma})).fetchone()
        if not firma:
            logger.info("notificar_firma_pendiente: firma %s no encontrada/no pendiente", id_tramite_firma)
            return 0

        tramite = await _datos_tramite(db, id_tramite)
        if not tramite:
            return 0

        if firma.id_agente_asignado:
            usuarios = await _usuarios_por_agente(db, firma.id_agente_asignado)
            scope = f"agente/{firma.id_agente_asignado}"
        elif firma.id_subarea_asignada:
            usuarios = await _usuarios_por_subarea(db, firma.id_subarea_asignada)
            scope = f"subarea/{firma.id_subarea_asignada}"
        elif firma.id_equipo_asignado:
            usuarios = await _usuarios_por_equipo(db, firma.id_equipo_asignado)
            scope = f"equipo/{firma.id_equipo_asignado}"
        else:
            logger.warning(
                "notificar_firma_pendiente %s: firma sin asignado polimorfico",
                id_tramite_firma,
            )
            return 0

        if not usuarios:
            logger.info(
                "notificar_firma_pendiente %s: %s sin usuarios con email",
                tramite["numero_expediente"], scope,
            )
            return 0

        rol = firma.rol_intervencion or "firma"
        numero = tramite["numero_expediente"]
        titulo = f"Te solicitan {rol}: {numero}"
        mensaje = (
            f"Se solicito tu {rol} para el tramite {numero} "
            f"({tramite.get('tipo_nombre') or 'tramite'})."
        )

        creadas = await _emitir_a_usuarios(
            db, usuarios,
            tramite=tramite,
            tipo_notif=f"tramite_firma_pendiente",
            titulo=titulo,
            mensaje=mensaje,
            url_destino=_url_destino_tramite(numero),
            background_tasks=background_tasks,
        )
        logger.info(
            "notificar_firma_pendiente %s [firma=%s, rol=%s]: %d notif a %s",
            numero, id_tramite_firma, rol, creadas, scope,
        )
        return creadas
    except Exception as e:
        logger.error(
            "notificar_firma_pendiente FALLO (tramite=%s, firma=%s): %s",
            id_tramite, id_tramite_firma, e, exc_info=True,
        )
        return 0


async def notificar_comentario_a_tomador(
    db: AsyncSession,
    id_tramite: int,
    id_usuario_que_comento: int,
    comentario: str,
    background_tasks: Optional[BackgroundTasks] = None,
) -> int:
    """
    Si el tramite esta tomado por un agente, notifica al usuario de ese agente
    cuando alguien que NO sea el (otro agente, supervisor) comenta.

    No notifica si:
    - el tramite no esta tomado.
    - el agente tomador no esta vinculado a un usuario activo con email.
    - el que comento es el mismo usuario que tomo el tramite.

    Fail-safe: cualquier error se logea pero NO levanta.
    """
    try:
        tramite = await _datos_tramite(db, id_tramite)
        if not tramite:
            return 0
        id_agente_tomador = tramite.get("id_agente_tomado_por")
        if not id_agente_tomador:
            return 0
        usuarios = await _usuarios_por_agente(db, id_agente_tomador)
        if not usuarios:
            return 0

        numero = tramite["numero_expediente"]
        snippet = (comentario or "").strip()
        if len(snippet) > 180:
            snippet = snippet[:177] + "..."
        titulo = f"Nuevo comentario en {numero}"
        mensaje = (
            f"Hay un comentario nuevo en el tramite que tomaste ({numero}). "
            f"\"{snippet}\""
        )

        creadas = await _emitir_a_usuarios(
            db, usuarios,
            tramite=tramite,
            tipo_notif="tramite_comentario",
            titulo=titulo,
            mensaje=mensaje,
            url_destino=_url_destino_tramite(numero),
            background_tasks=background_tasks,
            excluir_usuario=id_usuario_que_comento,
        )
        logger.info(
            "notificar_comentario_a_tomador %s: %d notif (agente=%s, autor=%s)",
            numero, creadas, id_agente_tomador, id_usuario_que_comento,
        )
        return creadas
    except Exception as e:
        logger.error(
            "notificar_comentario_a_tomador FALLO (tramite=%s): %s",
            id_tramite, e, exc_info=True,
        )
        return 0


def _sin_repetidos(destinos: list[tuple[Optional[str], Optional[str]]]) -> list[tuple[str, Optional[str]]]:
    """Descarta los vacíos y deja un solo envío por correo (sin distinguir mayúsculas): la casilla de una
    empresa puede ser también la de uno de sus representantes. Conserva el primero."""
    vistos: set[str] = set()
    out: list[tuple[str, Optional[str]]] = []
    for e, n in destinos:
        e = (e or "").strip()
        if not e or e.lower() in vistos:
            continue
        vistos.add(e.lower())
        out.append((e, n))
    return out


async def _vinculados_de(db: AsyncSession, id_empresa: Optional[int]) -> list[tuple[str, str]]:
    """(email, nombre) de los vinculados de la empresa con cuenta del portal (trámites de empresa)."""
    if not id_empresa:
        return []
    # Aislado: si falla, el mail a la casilla de la empresa sale igual, como siempre.
    try:
        from app.services.tramites import destinatarios as svc_dest
        return [(v.get("email"), v.get("nombre") or "") for v in await svc_dest.vinculados_con_cuenta(db, int(id_empresa))]
    except Exception as e:  # noqa: BLE001 — best-effort
        logger.warning("notificaciones: vinculados de la empresa %s fallo: %s", id_empresa, e)
        return []


async def _acepta(db: AsyncSession, id_ciudadano) -> bool:
    """¿Se le puede escribir al ciudadano iniciador? No, si dio de baja su cuenta del portal (mig 152)."""
    if not id_ciudadano:
        return True
    from app.services.cuenta_vecino import acepta_correos
    return await acepta_correos(db, int(id_ciudadano))


async def notificar_inicio_a_iniciador(
    db: AsyncSession,
    id_tramite: int,
    background_tasks: Optional[BackgroundTasks] = None,
) -> int:
    """
    Al crearse un trámite de iniciador ciudadano o empresa: mail con el número de expediente
    (decisión de César, 2026-11-19: como reclamos, se avisa al iniciar y al terminar, no en los
    pasos intermedios). Sin email del iniciador o sin dirección del Portal del Ciudadano no sale.
    Iniciador interno: nada (su área ya lo ve en el sistema). Fail-safe: no levanta.
    """
    try:
        tramite = await _datos_tramite(db, id_tramite)
        if not tramite or tramite.get("iniciador_tipo") not in ("ciudadano", "empresa"):
            return 0
        if tramite["iniciador_tipo"] == "ciudadano":
            destinos = [(tramite.get("email_ciudadano_ini"), (tramite.get("nombre_ciudadano_ini") or "").split(" ")[0])]
            if not await _acepta(db, tramite.get("id_ciudadano_iniciador")):
                destinos = []
        else:
            # Empresa: su casilla, como siempre, y cada vinculado con cuenta del portal (2026-12-09).
            destinos = [(tramite.get("email_empresa_ini"), tramite.get("nombre_empresa_ini") or "")]
            destinos += await _vinculados_de(db, tramite.get("id_empresa_iniciadora"))
        destinos = _sin_repetidos(destinos)
        numero = tramite["numero_expediente"]
        if not destinos:
            logger.info("notificar_inicio %s: iniciador sin email, no se envia", numero)
            return 0
        id_mun = tramite["id_municipio"]
        from app.core.urls import url_portal_vecino
        from app.services.cuenta_zaris import branding_municipio
        from app.services.email import enviar_mail_inicio_tramite
        portal = await url_portal_vecino(db, id_mun)
        if not portal:
            logger.info("notificar_inicio %s: municipio sin Portal del Ciudadano, no se envia", numero)
            return 0
        brand = await branding_municipio(db, id_mun)
        muni_nombre = brand.get("municipio_nombre") or (await db.execute(text(
            "SELECT nombre FROM municipios WHERE id_municipio = :m"), {"m": id_mun})).scalar() or ""
        for destinatario, nombre in destinos:
            kwargs = dict(to=destinatario, nombre=nombre, numero_expediente=numero,
                          tipo_nombre=tramite.get("tipo_nombre") or "trámite", municipio_nombre=muni_nombre,
                          portal_url=portal, municipio_logo_url=brand.get("municipio_logo_url"),
                          id_municipio=id_mun)
            if background_tasks is not None:
                background_tasks.add_task(enviar_mail_inicio_tramite, **kwargs)
            else:
                await enviar_mail_inicio_tramite(**kwargs)
            logger.info("notificar_inicio %s: email a %s (%s)", numero, tramite["iniciador_tipo"],
                        mask_email(destinatario))
        return len(destinos)
    except Exception as e:
        logger.error("notificar_inicio_a_iniciador FALLO (tramite=%s): %s", id_tramite, e, exc_info=True)
        return 0


async def notificar_estado_final_a_iniciador(
    db: AsyncSession,
    id_tramite: int,
    estado_etiqueta: str,
    background_tasks: Optional[BackgroundTasks] = None,
    mensaje_custom: Optional[str] = None,
) -> int:
    """
    Cuando un tramite llega a un estado final (es_final=TRUE), notifica al
    iniciador.

    - Iniciador 'area_interna': notificacion in-app + email a los usuarios de la
      subarea iniciadora.
    - Iniciador 'ciudadano' / 'empresa': email al iniciador (no tiene cuenta
      in-app). Es el caso del vecino — BUG-05.

    `mensaje_custom` es el texto que el admin configuro en la transicion
    (tipo_tramite_transicion.mensaje_iniciador). Si viene, reemplaza el mensaje
    generico ("Tu tramite fue aprobado/rechazado" en vez de "llego al estado X").

    Fail-safe: cualquier error se logea pero NO levanta.
    """
    try:
        tramite = await _datos_tramite(db, id_tramite)
        if not tramite:
            return 0

        numero = tramite["numero_expediente"]
        tipo_nombre = tramite.get("tipo_nombre") or "tramite"
        mensaje = (mensaje_custom or "").strip() or (
            f"El tramite {numero} que iniciaste llego al estado final "
            f"'{estado_etiqueta}'."
        )

        iniciador = tramite.get("iniciador_tipo")

        # --- Iniciador interno: in-app + email a la subarea ---
        if iniciador == "area_interna":
            id_subarea_ini = tramite.get("id_subarea_iniciadora")
            if not id_subarea_ini:
                return 0
            usuarios = await _usuarios_por_subarea(db, id_subarea_ini)
            if not usuarios:
                return 0
            titulo = f"Tramite {numero} cerrado: {estado_etiqueta}"
            creadas = await _emitir_a_usuarios(
                db, usuarios,
                tramite=tramite,
                tipo_notif="tramite_estado_final",
                titulo=titulo,
                mensaje=mensaje,
                url_destino=_url_destino_tramite(numero),
                background_tasks=background_tasks,
            )
            logger.info(
                "notificar_estado_final %s [%s]: %d notif a subarea/%s",
                numero, estado_etiqueta, creadas, id_subarea_ini,
            )
            return creadas

        # --- Iniciador vecino (ciudadano/empresa): solo email ---
        if iniciador in ("ciudadano", "empresa"):
            if iniciador == "ciudadano":
                destinos = [(tramite.get("email_ciudadano_ini"), tramite.get("nombre_ciudadano_ini"))]
                if not await _acepta(db, tramite.get("id_ciudadano_iniciador")):
                    destinos = []
            else:
                # Empresa: su casilla, como siempre, y cada vinculado con cuenta del portal (2026-12-09).
                destinos = [(tramite.get("email_empresa_ini"), tramite.get("nombre_empresa_ini"))]
                destinos += await _vinculados_de(db, tramite.get("id_empresa_iniciadora"))
            destinos = _sin_repetidos(destinos)
            if not destinos:
                logger.info(
                    "notificar_estado_final %s: iniciador %s sin email, no se envia",
                    numero, iniciador,
                )
                return 0

            for destinatario, nombre_dest in destinos:
                asunto = f"Tu tramite {numero} — {estado_etiqueta}"
                # Todo lo que viene de la base va escapado: el nombre de una persona o empresa, el
                # mensaje que cargó un administrador en la transición, el tipo y el estado.
                cuerpo_html = (
                    f"<p>Hola {_html.escape(nombre_dest or '')},</p>"
                    f"<p>{_html.escape(mensaje or '')}</p>"
                    f"<p>Numero de expediente: <strong>{_html.escape(numero or '')}</strong><br>"
                    f"Tipo: {_html.escape(tipo_nombre or '')}<br>Estado: {_html.escape(estado_etiqueta or '')}</p>"
                )
                cuerpo_text = f"{mensaje}\n\nExpediente: {numero}\nEstado: {estado_etiqueta}"

                # Argumentos explícitos: una clausura en el bucle mandaría todo al último destinatario.
                if background_tasks is not None:
                    background_tasks.add_task(enviar_mail, destinatario, asunto, cuerpo_html, cuerpo_text)
                else:
                    await enviar_mail(destinatario, asunto, cuerpo_html, cuerpo_text)
                logger.info(
                    "notificar_estado_final %s [%s]: email a %s (%s)",
                    numero, estado_etiqueta, iniciador, mask_email(destinatario),
                )
            return len(destinos)

        return 0
    except Exception as e:
        logger.error(
            "notificar_estado_final_a_iniciador FALLO (tramite=%s): %s",
            id_tramite, e, exc_info=True,
        )
        return 0


async def notificar_tramite_pendiente_vecino(
    db: AsyncSession,
    id_tramite: int,
    nivel: int,
    dias: int,
    background_tasks: Optional[BackgroundTasks] = None,
    texto_pedido: Optional[str] = None,
) -> int:
    """
    Con `texto_pedido` el aviso es por un pedido al vecino sin respuesta (mig 139) y lo cita.

    Aviso INTERNO (in-app + email) al colectivo destinatario actual: el tramite
    lleva `dias` dias esperando al iniciador y se le acaba de mandar el aviso
    `nivel` del timer de desistimiento (mig 101). Recomienda contactarlo para
    reactivar el expediente antes de que se de por desistido.

    Fail-safe: cualquier error se logea pero NO levanta.
    """
    try:
        tramite = await _datos_tramite(db, id_tramite)
        if not tramite:
            return 0
        dest_tipo = tramite.get("destinatario_actual_tipo")
        dest_id = tramite.get("destinatario_actual_id")
        if not dest_tipo or not dest_id:
            return 0
        usuarios = await _resolver_destinatarios_usuarios(db, dest_tipo, dest_id)
        if not usuarios:
            return 0

        numero = tramite["numero_expediente"]
        etiqueta = {1: "1er aviso", 2: "2do aviso"}.get(nivel, "último aviso")
        titulo = f"Trámite {numero} pendiente del vecino ({etiqueta})"
        if texto_pedido:
            mensaje = (
                f"El vecino no respondió el pedido «{citar_texto(texto_pedido, 120)}» del trámite {numero} "
                f"({dias} días desde el pedido); se le envió el {etiqueta} de desistimiento. "
                "Si corresponde, contactalo o cancelá el pedido antes de que el trámite se dé por desistido."
            )
        else:
            mensaje = (
                f"El trámite {numero} lleva {dias} días esperando una respuesta del iniciador; "
                f"se le envió el {etiqueta} de desistimiento. Si corresponde, contactalo para "
                "reactivar el expediente antes de que se dé por desistido automáticamente."
            )
        creadas = await _emitir_a_usuarios(
            db, usuarios,
            tramite=tramite,
            tipo_notif="tramite_pendiente_vecino",
            titulo=titulo,
            mensaje=mensaje,
            url_destino=_url_destino_tramite(numero),
            background_tasks=background_tasks,
        )
        logger.info("notificar_tramite_pendiente_vecino %s nivel=%s: %d notif a %s/%s",
                    numero, nivel, creadas, dest_tipo, dest_id)
        return creadas
    except Exception as e:
        logger.error("notificar_tramite_pendiente_vecino FALLO (tramite=%s): %s",
                     id_tramite, e, exc_info=True)
        return 0


async def notificar_aviso_reclamo_a_supervision(
    db: AsyncSession,
    id_reclamo: int,
    id_usuario_operador: int,
    accion_sugerida: str,
    comentario: str,
    background_tasks: Optional[BackgroundTasks] = None,
) -> int:
    """
    Fase 3 roles — "Avisar al supervisor" desde Reclamos: el operador (nivel 3)
    no cambia estados; genera un aviso con la accion que pide. Destinatarios:
    los SUPERVISORES (nivel 2) con agente activo en la subarea del reclamo
    (derivada del tipo, §27/mig 27). Si la subarea no tiene ningun supervisor,
    FALLBACK: se notifica a los ADMINS (nivel 1) para que el pedido nunca se
    pierda (decision del usuario 2026-07-02).

    Fail-safe: cualquier error se logea pero NO levanta (el aviso ya quedo en
    reclamo_historial; perder el mail no debe romper el endpoint).
    """
    try:
        reclamo = (await db.execute(text("""
            SELECT r.id_reclamo, r.nro_reclamo, r.id_municipio,
                   tr.id_subarea, s.nombre AS subarea_nombre,
                   u.nombre AS operador_nombre
              FROM reclamos r
              LEFT JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo
              LEFT JOIN subarea s ON s.id_subarea = tr.id_subarea
              LEFT JOIN usuarios u ON u.id_usuario = :uid
             WHERE r.id_reclamo = :rid AND r.activo = TRUE
        """), {"rid": id_reclamo, "uid": id_usuario_operador})).fetchone()
        if not reclamo:
            logger.warning("notificar_aviso_reclamo: reclamo %s no encontrado", id_reclamo)
            return 0

        usuarios: list[dict] = []
        destino = "sin destinatarios"
        if reclamo.id_subarea:
            rows = (await db.execute(text("""
                SELECT DISTINCT u.id_usuario, u.nombre, u.email
                  FROM agentes a
                  JOIN usuarios u ON u.id_usuario = a.id_usuario AND u.activo = TRUE
                 WHERE a.id_subarea = :did AND a.activo = TRUE
                   AND u.nivel_acceso = 2
                   AND u.email IS NOT NULL AND u.email <> ''
            """), {"did": reclamo.id_subarea})).fetchall()
            usuarios = [dict(r._mapping) for r in rows]
            destino = f"supervisores subarea/{reclamo.id_subarea}"
        if not usuarios:
            rows = (await db.execute(text("""
                SELECT u.id_usuario, u.nombre, u.email
                  FROM usuarios u
                 WHERE u.activo = TRUE AND u.nivel_acceso = 1 AND u.id_municipio = :mun
                   AND u.email IS NOT NULL AND u.email <> ''
            """), {"mun": reclamo.id_municipio})).fetchall()
            usuarios = [dict(r._mapping) for r in rows]
            destino = "admins (fallback: subarea sin supervisor)"
        if not usuarios:
            logger.warning(
                "notificar_aviso_reclamo %s: sin supervisores NI admins con email",
                reclamo.nro_reclamo,
            )
            return 0

        nro = reclamo.nro_reclamo or f"#{id_reclamo}"
        operador = reclamo.operador_nombre or "Un operador"
        titulo = f"Aviso del operador — {nro}"
        mensaje = f"{operador} pide \"{accion_sugerida}\" para el reclamo {nro}"
        if reclamo.subarea_nombre:
            mensaje += f" ({reclamo.subarea_nombre})"
        mensaje += "."
        comentario = (comentario or "").strip()
        if comentario:
            mensaje += f" Comentario: \"{comentario}\""

        base = await base_app(db, reclamo.id_municipio, "zge")
        creadas = await _emitir_a_usuarios(
            db, usuarios,
            tipo_notif="reclamo_aviso_supervisor",
            titulo=titulo,
            mensaje=mensaje,
            url_destino=f"#/reclamos/{id_reclamo}",
            background_tasks=background_tasks,
            excluir_usuario=id_usuario_operador,
            recurso_tipo="reclamo",
            recurso_id=id_reclamo,
            id_municipio=reclamo.id_municipio,
            url_absoluta=f"{base}/#/reclamos/{id_reclamo}",
            cta_label=f"Ver reclamo {nro}",
        )
        logger.info(
            "notificar_aviso_reclamo %s: %d notif a %s (accion=%s)",
            nro, creadas, destino, accion_sugerida,
        )
        return creadas
    except Exception as e:
        logger.error(
            "notificar_aviso_reclamo_a_supervision FALLO (reclamo=%s): %s",
            id_reclamo, e, exc_info=True,
        )
        return 0


async def notificar_alerta_panico(
    id_evento: int,
    background_tasks: Optional[BackgroundTasks] = None,
) -> int:
    """
    ALERTA DE PANICO (boton "Seguridad" de la App Vecinos, mig 97): avisa al
    COM apenas queda creado el evento de emergencias marcado es_panico.

    Se llama POST-COMMIT desde publico_emergencias.py, por eso NO recibe la
    sesion del request: abre la SUYA con AsyncSessionLocal (la del request ya
    cerro su transaccion — feedback_background_tasks_sesion_nueva; mismo
    criterio que _enviar_mail_y_marcar y push.notificar_estado_emergencia).

    Destinatarios: usuarios activos nivel_acceso <= 3 cuyo AGENTE activo
    pertenece a la subarea del evento (agentes.id_usuario / agentes.id_subarea,
    regla 1:1 §39 — NO usuarios.id_subarea). Si la subarea no tiene ninguno,
    FALLBACK a los admins (nivel 1) para que la alerta nunca se pierda (mismo
    criterio que notificar_aviso_reclamo_a_supervision).

    In-app SIEMPRE (una alerta de panico no se descarta porque el usuario no
    tenga email cargado); email best-effort solo a los que tienen.
    Fail-safe: cualquier error se logea pero NO levanta.
    """
    try:
        envios_pendientes: list[tuple[int, str]] = []
        async with AsyncSessionLocal() as db:
            evento = (await db.execute(text("""
                SELECT e.id_emergencia_evento, e.numero_operativo, e.id_subarea,
                       e.id_municipio, e.direccion_evento, e.referencia_ubicacion,
                       s.nombre AS subarea_nombre,
                       CASE
                         WHEN e.denunciante_anonimo THEN NULL
                         WHEN e.id_ciudadano_buc IS NOT NULL THEN c.apellido || ', ' || c.nombre
                         WHEN e.id_contacto_eventual IS NOT NULL THEN ce.nombre_apellido
                       END AS denunciante_nombre
                  FROM emergencia_evento e
                  JOIN subarea s ON s.id_subarea = e.id_subarea
                  LEFT JOIN ciudadanos c ON c.id_ciudadano = e.id_ciudadano_buc
                  LEFT JOIN emergencia_contacto_eventual ce
                       ON ce.id_emergencia_contacto_eventual = e.id_contacto_eventual
                 WHERE e.id_emergencia_evento = :id AND e.activo = TRUE
            """), {"id": id_evento})).fetchone()
            if not evento:
                logger.warning("notificar_alerta_panico: evento %s no encontrado", id_evento)
                return 0

            rows = (await db.execute(text("""
                SELECT DISTINCT u.id_usuario, u.nombre, u.email
                  FROM agentes a
                  JOIN usuarios u ON u.id_usuario = a.id_usuario AND u.activo = TRUE
                 WHERE a.id_subarea = :sub AND a.activo = TRUE
                   AND u.nivel_acceso <= 3
            """), {"sub": evento.id_subarea})).fetchall()
            usuarios = [dict(r._mapping) for r in rows]
            destino = f"operadores subarea/{evento.id_subarea}"
            if not usuarios:
                rows = (await db.execute(text("""
                    SELECT u.id_usuario, u.nombre, u.email
                      FROM usuarios u
                     WHERE u.activo = TRUE AND u.nivel_acceso = 1 AND u.id_municipio = :mun
                """), {"mun": evento.id_municipio})).fetchall()
                usuarios = [dict(r._mapping) for r in rows]
                destino = "admins (fallback: subarea sin operadores)"
            if not usuarios:
                logger.warning(
                    "notificar_alerta_panico %s: sin operadores NI admins activos",
                    evento.numero_operativo,
                )
                return 0

            numero = evento.numero_operativo or f"#{id_evento}"
            titulo = f"ALERTA DE PÁNICO — {numero}"
            mensaje = f"Alerta de pánico en {evento.direccion_evento}"
            if evento.referencia_ubicacion:
                mensaje += f" ({evento.referencia_ubicacion})"
            mensaje += "."
            if evento.denunciante_nombre:
                mensaje += f" Denunciante: {evento.denunciante_nombre}."
            mensaje += f" Subárea: {evento.subarea_nombre}."

            base = await base_app(db, evento.id_municipio, "zge")
            url_abs = f"{base}/#/emergencias/evento/{id_evento}"
            html_body, text_body = _mail_body(titulo, mensaje, f"Ver evento {numero}", url_abs)

            creadas = 0
            for u in usuarios:
                row_n = (await db.execute(text("""
                    INSERT INTO notificacion (
                        id_usuario, tipo, titulo, mensaje, url_destino,
                        recurso_tipo, recurso_id, id_municipio
                    ) VALUES (
                        :uid, 'emergencia_alerta_panico', :tit, :msg, :url,
                        'emergencia_evento', :rid, :mun
                    )
                    RETURNING id_notificacion
                """), {
                    "uid": u["id_usuario"], "tit": titulo, "msg": mensaje,
                    "url": f"#/emergencias/evento/{id_evento}",
                    "rid": id_evento, "mun": evento.id_municipio,
                })).fetchone()
                creadas += 1
                if u.get("email"):
                    envios_pendientes.append((row_n.id_notificacion, u["email"]))
            await db.commit()

        # Emails fuera de la sesion: _enviar_mail_y_marcar es fail-safe y abre
        # su propia sesion para marcar enviada_mail.
        for id_notif, to in envios_pendientes:
            if background_tasks is not None:
                background_tasks.add_task(
                    _enviar_mail_y_marcar, id_notif, to, titulo, html_body, text_body,
                )
            else:
                await _enviar_mail_y_marcar(id_notif, to, titulo, html_body, text_body)
        logger.info(
            "notificar_alerta_panico %s: %d notificaciones a %s (%d con email)",
            numero, creadas, destino, len(envios_pendientes),
        )
        return creadas
    except Exception as e:
        logger.error(
            "notificar_alerta_panico FALLO (evento=%s): %s",
            id_evento, e, exc_info=True,
        )
        return 0


async def notificar_agente_nuevo(
    id_usuario: int,
    background_tasks: Optional[BackgroundTasks] = None,
) -> int:
    """
    Nace un agente (alta de cuenta ZARIS desde la ficha o desde Maestros → Usuarios):
    los SUPERVISORES de su gestión tienen que completar cargo, horario y equipo en
    Maestros → Agentes (César 2026-10-20). Destinatarios: nivel 2 con agente activo
    en la subárea del agente nuevo (sin contarlo a él); si la gestión no tiene
    supervisor, FALLBACK a los admins (mismo criterio que el aviso de reclamos).
    Campana + mail + push a la app de agentes. Sesión propia (post-commit),
    best-effort: un fallo se logea y no rompe el alta.
    """
    try:
        from urllib.parse import quote

        from app.services.push import enviar_push_usuario

        async with AsyncSessionLocal() as db:
            ag = (await db.execute(text("""
                SELECT a.id_agente, a.apellido, a.nombre, a.id_subarea, a.id_municipio,
                       s.nombre AS subarea_nombre
                  FROM agentes a
                  LEFT JOIN subarea s ON s.id_subarea = a.id_subarea
                 WHERE a.id_usuario = :u AND a.activo = TRUE
                 LIMIT 1
            """), {"u": id_usuario})).fetchone()
            if not ag:
                return 0  # usuario externo: no tiene agente
            usuarios: list[dict] = []
            if ag.id_subarea:
                rows = (await db.execute(text("""
                    SELECT DISTINCT u.id_usuario, u.nombre, u.email
                      FROM agentes a
                      JOIN usuarios u ON u.id_usuario = a.id_usuario AND u.activo = TRUE
                     WHERE a.id_subarea = :s AND a.activo = TRUE AND u.nivel_acceso = 2
                       AND u.id_usuario <> :nuevo
                       AND u.email IS NOT NULL AND u.email <> ''
                """), {"s": ag.id_subarea, "nuevo": id_usuario})).fetchall()
                usuarios = [dict(r._mapping) for r in rows]
            if not usuarios:
                rows = (await db.execute(text("""
                    SELECT u.id_usuario, u.nombre, u.email FROM usuarios u
                     WHERE u.activo = TRUE AND u.nivel_acceso = 1 AND u.id_usuario <> :nuevo
                       AND u.id_municipio = :mun AND u.email IS NOT NULL AND u.email <> ''
                """), {"nuevo": id_usuario, "mun": ag.id_municipio})).fetchall()
                usuarios = [dict(r._mapping) for r in rows]
            if not usuarios:
                logger.warning("notificar_agente_nuevo(%s): sin supervisores ni admins", id_usuario)
                return 0

            nombre = f"{ag.apellido or ''}, {ag.nombre or ''}".strip(", ")
            gestion = ag.subarea_nombre or "sin gestión asignada"
            titulo = f"Nuevo agente en tu gestión: {nombre}"
            mensaje = (f"{nombre} se sumó a {gestion}. Completá su cargo, su horario y su "
                       "equipo en Maestros → Agentes para que pueda recibir órdenes de trabajo.")
            url_destino = f"frontend/admin_tablas.html?tabla=agentes&editar={ag.id_agente}"
            base = await base_app(db, ag.id_municipio, "zge")
            creadas = await _emitir_a_usuarios(
                db, usuarios,
                tipo_notif="agente_nuevo",
                titulo=titulo,
                mensaje=mensaje,
                url_destino=url_destino,
                background_tasks=background_tasks,
                recurso_tipo="agente",
                recurso_id=ag.id_agente,
                id_municipio=ag.id_municipio,
                url_absoluta=f"{base}/index.html?modulo={quote(url_destino, safe='')}",
                cta_label=f"Completar el perfil de {nombre}",
            )
        for u in usuarios:
            await enviar_push_usuario(int(u["id_usuario"]), titulo=titulo, cuerpo=mensaje, url="/avisos")
        logger.info("notificar_agente_nuevo: agente %s → %d avisos", ag.id_agente, creadas)
        return creadas
    except Exception as e:  # noqa: BLE001 — best-effort
        logger.error("notificar_agente_nuevo FALLO (usuario=%s): %s", id_usuario, e, exc_info=True)
        return 0
