# -*- coding: utf-8 -*-
"""
ZARIS - Logica de negocio del modulo Encuestas (CSAT). Migracion 57.

Encuestas de satisfaccion disparadas al cierre de reclamos (estado 'Resuelto').
Sin endpoints todavia: este modulo concentra la logica que los endpoints (fase 2C+)
y un job dispatcher (cron externo) van a consumir.

Reutiliza el sender de email centralizado: app.services.email.enviar_mail (bool).
NO existe `email_service.enviar_email` — la auditoria 2A confirmo que el servicio real
es `enviar_mail(to, subject, body_html, body_text=None, from_override=None) -> bool`.

Reglas de logging: nunca loguear email completo del ciudadano, texto libre de respuestas
ni token completo. Tokens se truncan a 8 chars con `_tok()`.

Notas sobre el schema (verificado contra zaris_dev / prod 2026-05-22):
  - El estado cerrado que dispara encuesta es 'Resuelto' (NO 'Cancelado': un reclamo
    cancelado no tiene una atencion que valorar).
  - reclamos.id_subarea puede ser NULL en reclamos legacy (§27). La subarea real se
    deriva via id_tipo_reclamo -> tipo_reclamo.id_subarea, con fallback a r.id_subarea.
"""
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.config_municipio import leer_config, leer_configs
from app.services.email import enviar_mail
from app.services.cuenta_vecino import acepta_correos

logger = logging.getLogger("zaris.encuestas")

# ── Constantes de negocio ────────────────────────────────────────────────────
ESTADO_CERRADO_RECLAMO = "Resuelto"
DIAS_EXPIRACION_ENVIO = 15           # vigencia del link de la encuesta
DIAS_ANTIFATIGA = 30                 # no encuestar 2 veces al mismo ciudadano/subarea
HORAS_DELAY_ENVIO = 24               # esperar tras el cierre antes de mandar
MAX_INTENTOS_ENVIO = 3
LARGO_DESCRIPCION_CORTA = 80

# Motivos de no-creacion (segundo elemento del tuple de crear_envio_para_reclamo).
# Los endpoints los mapean a mensajes 422.
MOTIVO_OK = "ok"
MOTIVO_DESACTIVADAS = "Encuestas deshabilitadas"
MOTIVO_NO_RESUELTO = "Reclamo no existe o no está en estado Resuelto"
MOTIVO_YA_EXISTE = "Ya existe envío para este reclamo"
MOTIVO_SIN_EMAIL = "Ciudadano sin email válido"
MOTIVO_RELEVAMIENTO = "Es un relevamiento: no tiene solicitante a quien encuestar"
MOTIVO_ANTIFATIGA = "Anti-fatiga: ya recibió encuesta del área en últimos 30 días"
MOTIVO_SIN_PLANTILLA = "No hay plantilla de encuesta activa para reclamos"
MOTIVO_SIN_PLANTILLA_TURNO = "No hay plantilla de encuesta activa para turnos"
MOTIVO_NO_CUMPLIDO = "Turno no existe o no está cumplido"
MOTIVO_SIN_PLANTILLA_ENTRADA = "No hay plantilla de encuesta activa para entradas"
MOTIVO_NO_ASISTIO = "Reserva no existe o no está acreditada (asistió)"
MOTIVO_SIN_PLANTILLA_TRAMITE = "No hay plantilla de encuesta activa para trámites"
MOTIVO_NO_TERMINADO = "Trámite no existe, no lo inició un ciudadano o no terminó con resultado aprobado/rechazado"
MOTIVO_ERROR = "Error interno al crear el envío"
MOTIVO_CUENTA_DE_BAJA = "Cuenta del portal dada de baja"

ESTADO_CUMPLIDO_TURNO = "cumplido"
ESTADO_ASISTIO_RESERVA = "asistio"


def _tok(token) -> str:
    """Trunca un token para loguear sin exponerlo entero."""
    s = str(token)
    return (s[:8] + "...") if len(s) > 8 else s


def _now() -> datetime:
    return datetime.now(timezone.utc)


# =============================================================================
# Toggle global
# =============================================================================

async def encuestas_estan_activas(db: AsyncSession, *, id_municipio: int) -> bool:
    """Lee encuestas_activas del municipio. False si no existe o != 'true', o si el módulo
    `encuestas` está deshabilitado en el municipio (IT-01 F4). Es la guarda de todos los disparos
    de envíos (reclamo, turno, entrada, trámite)."""
    try:
        from app.services.municipios.modulos import modulo_esta_habilitado
        if not await modulo_esta_habilitado(db, id_municipio, "encuestas"):
            return False
        valor = await leer_config(db, "encuestas_activas", id_municipio)
        return valor is not None and str(valor).strip().lower() == "true"
    except Exception as e:
        logger.error("encuestas_estan_activas fallo: %s", e)
        return False


async def antifatiga_esta_activo(db: AsyncSession, *, id_municipio: int) -> bool:
    """Lee encuestas_antifatiga_activo del municipio.

    Default seguro = TRUE: si la clave no existe o no se puede leer, se mantiene
    la regla anti-fatiga activa (comportamiento histórico). Solo se desactiva si
    la clave existe explícitamente con valor 'false'.
    """
    try:
        valor = await leer_config(db, "encuestas_antifatiga_activo", id_municipio)
        if valor is None:
            return True  # sin clave -> regla activa por defecto
        return str(valor).strip().lower() != "false"
    except Exception as e:
        logger.error("antifatiga_esta_activo fallo: %s", e)
        return True  # fail-safe: ante error, no reenviar de más


# =============================================================================
# Crear envio
# =============================================================================

async def crear_envio_para_reclamo(db: AsyncSession, id_reclamo: int):
    """
    Crea un encuesta_envio en estado 'pendiente' para un reclamo cerrado.

    Devuelve tuple (fila_mapping | None, motivo). El motivo es una de las constantes
    MOTIVO_* (string legible) que los endpoints mapean a mensajes 422. En exito,
    motivo == MOTIVO_OK.

    Idempotente: si ya hay un envio para el reclamo, devuelve (None, MOTIVO_YA_EXISTE).
    """
    try:
        # 2. Reclamo existe + cerrado. Subarea derivada via tipo_reclamo (§27).
        rec = (await db.execute(text("""
            SELECT r.id_reclamo, r.nro_reclamo, r.estado, r.id_ciudadano,
                   r.id_municipio, r.id_reclamo_origen_auditoria, r.es_relevamiento,
                   COALESCE(tr.id_subarea, r.id_subarea) AS id_subarea,
                   c.email AS email_ciudadano
              FROM reclamos r
              LEFT JOIN ciudadanos c ON c.id_ciudadano = r.id_ciudadano
              LEFT JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo
             WHERE r.id_reclamo = :id
             LIMIT 1
        """), {"id": id_reclamo})).fetchone()

        if rec is None:
            logger.info("crear_envio: reclamo=%s no existe", id_reclamo)
            return None, MOTIVO_NO_RESUELTO
        rec = rec._mapping
        # Un relevamiento (mig 141) no tiene solicitante a quien encuestar.
        if rec["es_relevamiento"]:
            logger.info("crear_envio: reclamo=%s es un relevamiento, sin encuesta", id_reclamo)
            return None, MOTIVO_RELEVAMIENTO
        if rec["id_ciudadano"] is None:  # sin vecino no hay a quién encuestar (como antes del LEFT JOIN)
            logger.info("crear_envio: reclamo=%s sin ciudadano", id_reclamo)
            return None, MOTIVO_NO_RESUELTO
        if not await encuestas_estan_activas(db, id_municipio=rec["id_municipio"]):
            logger.info("crear_envio: encuestas desactivadas, skip reclamo=%s", id_reclamo)
            return None, MOTIVO_DESACTIVADAS
        # Retrabajo de una auditoria observada (planes/PLAN_AUDITORIA_RECLAMOS.md F4): el
        # vecino lo ve y al resolverlo se lo encuesta SIEMPRE, sin anti-fatiga (la
        # auditoria ocurre dias despues del cierre original, que ya fue encuestado,
        # y la regla de 30 dias la bloquearia casi siempre — decision de Cesar).
        es_retrabajo = rec["id_reclamo_origen_auditoria"] is not None
        if rec["estado"] != ESTADO_CERRADO_RECLAMO:
            logger.info("crear_envio: reclamo=%s no esta cerrado (estado=%s)",
                        id_reclamo, rec["estado"])
            return None, MOTIVO_NO_RESUELTO

        # 3. Idempotencia: no duplicar envio por reclamo (activo)
        ya = (await db.execute(text("""
            SELECT 1 FROM encuesta_envio
             WHERE id_reclamo = :id AND activo = TRUE LIMIT 1
        """), {"id": id_reclamo})).fetchone()
        if ya:
            logger.info("crear_envio: reclamo=%s ya tiene envio, skip", id_reclamo)
            return None, MOTIVO_YA_EXISTE

        # 4. Email valido
        email = (rec["email_ciudadano"] or "").strip()
        if not email or "@" not in email:
            logger.info("crear_envio: ciudadano del reclamo=%s sin email valido", id_reclamo)
            return None, MOTIVO_SIN_EMAIL

        # 5. Anti-fatiga: mismo ciudadano + misma subarea en los ultimos 30 dias.
        #    Se puede desactivar desde configuracion_general.encuestas_antifatiga_activo.
        id_subarea = rec["id_subarea"]
        if id_subarea is not None and not es_retrabajo and await antifatiga_esta_activo(db, id_municipio=rec["id_municipio"]):
            reciente = (await db.execute(text("""
                SELECT 1
                  FROM encuesta_envio ee
                 WHERE ee.id_ciudadano = :cid
                   AND ee.id_subarea = :sub
                   AND ee.activo = TRUE
                   AND ee.fecha_alta > NOW() - make_interval(days => :dias)
                 LIMIT 1
            """), {"cid": rec["id_ciudadano"], "sub": id_subarea,
                   "dias": DIAS_ANTIFATIGA})).fetchone()
            if reciente:
                logger.info("crear_envio: anti-fatiga, ciudadano=%s ya encuestado en subarea=%s (<%sd)",
                            rec["id_ciudadano"], id_subarea, DIAS_ANTIFATIGA)
                return None, MOTIVO_ANTIFATIGA

        # plantilla activa tipo='reclamos'
        plantilla = (await db.execute(text("""
            SELECT id_encuesta_plantilla FROM encuesta_plantilla
             WHERE tipo = 'reclamos' AND activo = TRUE AND id_municipio = :mun
             ORDER BY id_encuesta_plantilla LIMIT 1
        """), {"mun": rec["id_municipio"]})).fetchone()
        if plantilla is None:
            logger.warning("crear_envio: no hay plantilla activa tipo='reclamos'")
            return None, MOTIVO_SIN_PLANTILLA
        if not await acepta_correos(db, int(rec["id_ciudadano"])):
            return None, MOTIVO_CUENTA_DE_BAJA

        token = uuid.uuid4()
        fecha_exp = _now() + timedelta(days=DIAS_EXPIRACION_ENVIO)

        nuevo = (await db.execute(text("""
            INSERT INTO encuesta_envio (
                id_plantilla, id_ciudadano, id_reclamo, token_unico,
                email_destino_snapshot, fecha_expiracion, estado,
                id_municipio, id_subarea
            ) VALUES (
                :pid, :cid, :rid, :token,
                :email, :fexp, 'pendiente',
                :mun, :sub
            )
            RETURNING id_encuesta_envio, token_unico, estado, id_reclamo
        """), {
            "pid": plantilla[0], "cid": rec["id_ciudadano"], "rid": id_reclamo,
            "token": str(token), "email": email, "fexp": fecha_exp,
            "mun": rec["id_municipio"], "sub": id_subarea,
        })).fetchone()
        await db.commit()

        logger.info("crear_envio: OK reclamo=%s envio=%s token=%s",
                    id_reclamo, nuevo[0], _tok(nuevo[1]))
        return nuevo._mapping, MOTIVO_OK
    except Exception as e:
        await db.rollback()
        logger.error("crear_envio_para_reclamo fallo (reclamo=%s): %s", id_reclamo, e)
        return None, MOTIVO_ERROR


async def crear_envio_para_turno(db: AsyncSession, id_turno: int):
    """
    Crea un encuesta_envio 'pendiente' para un turno cumplido. Espeja a
    crear_envio_para_reclamo pero usando la plantilla tipo='turnos' y la FK
    id_turno (mig 72). Devuelve tuple (fila_mapping | None, motivo).

    La subarea para el anti-fatiga sale del propio turno (t.id_subarea) o, en su
    defecto, de la prestacion (tp.id_subarea).
    Idempotente: si ya hay envio para el turno, devuelve (None, MOTIVO_YA_EXISTE).
    """
    try:
        t = (await db.execute(text("""
            SELECT t.id_turno, t.estado, t.id_ciudadano, t.id_municipio,
                   COALESCE(t.id_subarea, tp.id_subarea) AS id_subarea,
                   c.email AS email_ciudadano
              FROM turnos t
              JOIN ciudadanos c ON c.id_ciudadano = t.id_ciudadano
              LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
             WHERE t.id_turno = :id AND t.activo = TRUE
             LIMIT 1
        """), {"id": id_turno})).fetchone()

        if t is None:
            logger.info("crear_envio_turno: turno=%s no existe", id_turno)
            return None, MOTIVO_NO_CUMPLIDO
        t = t._mapping
        if not await encuestas_estan_activas(db, id_municipio=t["id_municipio"]):
            logger.info("crear_envio_turno: encuestas desactivadas, skip turno=%s", id_turno)
            return None, MOTIVO_DESACTIVADAS
        if t["estado"] != ESTADO_CUMPLIDO_TURNO:
            logger.info("crear_envio_turno: turno=%s no esta cumplido (estado=%s)", id_turno, t["estado"])
            return None, MOTIVO_NO_CUMPLIDO

        ya = (await db.execute(text("""
            SELECT 1 FROM encuesta_envio
             WHERE id_turno = :id AND activo = TRUE LIMIT 1
        """), {"id": id_turno})).fetchone()
        if ya:
            logger.info("crear_envio_turno: turno=%s ya tiene envio, skip", id_turno)
            return None, MOTIVO_YA_EXISTE

        email = (t["email_ciudadano"] or "").strip()
        if not email or "@" not in email:
            logger.info("crear_envio_turno: ciudadano del turno=%s sin email valido", id_turno)
            return None, MOTIVO_SIN_EMAIL

        id_subarea = t["id_subarea"]
        if id_subarea is not None and await antifatiga_esta_activo(db, id_municipio=t["id_municipio"]):
            reciente = (await db.execute(text("""
                SELECT 1 FROM encuesta_envio ee
                 WHERE ee.id_ciudadano = :cid AND ee.id_subarea = :sub AND ee.activo = TRUE
                   AND ee.fecha_alta > NOW() - make_interval(days => :dias)
                 LIMIT 1
            """), {"cid": t["id_ciudadano"], "sub": id_subarea, "dias": DIAS_ANTIFATIGA})).fetchone()
            if reciente:
                logger.info("crear_envio_turno: anti-fatiga ciudadano=%s subarea=%s", t["id_ciudadano"], id_subarea)
                return None, MOTIVO_ANTIFATIGA

        plantilla = (await db.execute(text("""
            SELECT id_encuesta_plantilla FROM encuesta_plantilla
             WHERE tipo = 'turnos' AND activo = TRUE AND id_municipio = :mun
             ORDER BY id_encuesta_plantilla LIMIT 1
        """), {"mun": t["id_municipio"]})).fetchone()
        if plantilla is None:
            logger.warning("crear_envio_turno: no hay plantilla activa tipo='turnos'")
            return None, MOTIVO_SIN_PLANTILLA_TURNO
        if not await acepta_correos(db, int(t["id_ciudadano"])):
            return None, MOTIVO_CUENTA_DE_BAJA

        token = uuid.uuid4()
        fecha_exp = _now() + timedelta(days=DIAS_EXPIRACION_ENVIO)

        nuevo = (await db.execute(text("""
            INSERT INTO encuesta_envio (
                id_plantilla, id_ciudadano, id_turno, token_unico,
                email_destino_snapshot, fecha_expiracion, estado,
                id_municipio, id_subarea
            ) VALUES (
                :pid, :cid, :tid, :token, :email, :fexp, 'pendiente', :mun, :sub
            )
            RETURNING id_encuesta_envio, token_unico, estado, id_turno
        """), {
            "pid": plantilla[0], "cid": t["id_ciudadano"], "tid": id_turno,
            "token": str(token), "email": email, "fexp": fecha_exp,
            "mun": t["id_municipio"], "sub": id_subarea,
        })).fetchone()
        await db.commit()

        logger.info("crear_envio_turno: OK turno=%s envio=%s token=%s", id_turno, nuevo[0], _tok(nuevo[1]))
        return nuevo._mapping, MOTIVO_OK
    except Exception as e:
        await db.rollback()
        logger.error("crear_envio_para_turno fallo (turno=%s): %s", id_turno, e)
        return None, MOTIVO_ERROR


async def crear_envio_para_entrada(db: AsyncSession, id_evento_reserva: int):
    """
    Crea un encuesta_envio 'pendiente' para una entrada acreditada (reserva de
    evento en estado 'asistio'). Espeja a crear_envio_para_turno pero usando la
    plantilla tipo='entradas' y la FK id_evento_reserva (mig 98). Devuelve
    tuple (fila_mapping | None, motivo).

    La subarea para el anti-fatiga sale del evento (eventos.id_subarea).
    Idempotente: si ya hay envio para la reserva, devuelve (None, MOTIVO_YA_EXISTE).
    """
    try:
        # Reserva activa + estado 'asistio' (via catalogo estado_reserva).
        r = (await db.execute(text("""
            SELECT r.id_evento_reserva, er.codigo AS estado_codigo,
                   r.id_ciudadano, r.id_municipio,
                   ev.id_subarea, c.email AS email_ciudadano
              FROM evento_reservas r
              JOIN ciudadanos c ON c.id_ciudadano = r.id_ciudadano
              JOIN eventos ev ON ev.id_evento = r.id_evento
              LEFT JOIN estado_reserva er ON er.id_estado_reserva = r.id_estado_reserva
             WHERE r.id_evento_reserva = :id AND r.activo = TRUE
             LIMIT 1
        """), {"id": id_evento_reserva})).fetchone()

        if r is None:
            logger.info("crear_envio_entrada: reserva=%s no existe", id_evento_reserva)
            return None, MOTIVO_NO_ASISTIO
        r = r._mapping
        if not await encuestas_estan_activas(db, id_municipio=r["id_municipio"]):
            logger.info("crear_envio_entrada: encuestas desactivadas, skip reserva=%s",
                        id_evento_reserva)
            return None, MOTIVO_DESACTIVADAS
        if r["estado_codigo"] != ESTADO_ASISTIO_RESERVA:
            logger.info("crear_envio_entrada: reserva=%s no esta acreditada (estado=%s)",
                        id_evento_reserva, r["estado_codigo"])
            return None, MOTIVO_NO_ASISTIO

        ya = (await db.execute(text("""
            SELECT 1 FROM encuesta_envio
             WHERE id_evento_reserva = :id AND activo = TRUE LIMIT 1
        """), {"id": id_evento_reserva})).fetchone()
        if ya:
            logger.info("crear_envio_entrada: reserva=%s ya tiene envio, skip", id_evento_reserva)
            return None, MOTIVO_YA_EXISTE

        email = (r["email_ciudadano"] or "").strip()
        if not email or "@" not in email:
            logger.info("crear_envio_entrada: ciudadano de la reserva=%s sin email valido",
                        id_evento_reserva)
            return None, MOTIVO_SIN_EMAIL

        id_subarea = r["id_subarea"]
        if id_subarea is not None and await antifatiga_esta_activo(db, id_municipio=r["id_municipio"]):
            reciente = (await db.execute(text("""
                SELECT 1 FROM encuesta_envio ee
                 WHERE ee.id_ciudadano = :cid AND ee.id_subarea = :sub AND ee.activo = TRUE
                   AND ee.fecha_alta > NOW() - make_interval(days => :dias)
                 LIMIT 1
            """), {"cid": r["id_ciudadano"], "sub": id_subarea, "dias": DIAS_ANTIFATIGA})).fetchone()
            if reciente:
                logger.info("crear_envio_entrada: anti-fatiga ciudadano=%s subarea=%s",
                            r["id_ciudadano"], id_subarea)
                return None, MOTIVO_ANTIFATIGA

        plantilla = (await db.execute(text("""
            SELECT id_encuesta_plantilla FROM encuesta_plantilla
             WHERE tipo = 'entradas' AND activo = TRUE AND id_municipio = :mun
             ORDER BY id_encuesta_plantilla LIMIT 1
        """), {"mun": r["id_municipio"]})).fetchone()
        if plantilla is None:
            logger.warning("crear_envio_entrada: no hay plantilla activa tipo='entradas'")
            return None, MOTIVO_SIN_PLANTILLA_ENTRADA
        if not await acepta_correos(db, int(r["id_ciudadano"])):
            return None, MOTIVO_CUENTA_DE_BAJA

        token = uuid.uuid4()
        fecha_exp = _now() + timedelta(days=DIAS_EXPIRACION_ENVIO)

        nuevo = (await db.execute(text("""
            INSERT INTO encuesta_envio (
                id_plantilla, id_ciudadano, id_evento_reserva, token_unico,
                email_destino_snapshot, fecha_expiracion, estado,
                id_municipio, id_subarea
            ) VALUES (
                :pid, :cid, :rid, :token, :email, :fexp, 'pendiente', :mun, :sub
            )
            RETURNING id_encuesta_envio, token_unico, estado, id_evento_reserva
        """), {
            "pid": plantilla[0], "cid": r["id_ciudadano"], "rid": id_evento_reserva,
            "token": str(token), "email": email, "fexp": fecha_exp,
            "mun": r["id_municipio"], "sub": id_subarea,
        })).fetchone()
        await db.commit()

        logger.info("crear_envio_entrada: OK reserva=%s envio=%s token=%s",
                    id_evento_reserva, nuevo[0], _tok(nuevo[1]))
        return nuevo._mapping, MOTIVO_OK
    except Exception as e:
        await db.rollback()
        logger.error("crear_envio_para_entrada fallo (reserva=%s): %s", id_evento_reserva, e)
        return None, MOTIVO_ERROR


async def crear_envio_para_tramite(db: AsyncSession, id_tramite: int):
    """
    Crea un encuesta_envio 'pendiente' para un tramite TERMINADO con resultado
    aprobado/rechazado, iniciado por un ciudadano (mig 101, cuarta rama del
    polimorfismo: FK id_tramite). Lo dispara services/tramites/ciclo_vida.al_terminar
    post-commit. Devuelve tuple (fila_mapping | None, motivo).

    La subarea para el anti-fatiga: subarea destinataria actual o, si el
    destinatario es un agente, la de ese agente. Idempotente por tramite.
    """
    try:
        r = (await db.execute(text("""
            SELECT t.id_tramite, t.resultado, t.iniciador_tipo,
                   CASE WHEN t.iniciador_tipo = 'empresa' THEN t.id_ciudadano_representante
                        ELSE t.id_ciudadano_iniciador END AS id_ciudadano, t.id_municipio,
                   COALESCE(t.id_subarea_actual, ag.id_subarea) AS id_subarea,
                   c.email AS email_ciudadano
              FROM tramite t
              LEFT JOIN ciudadanos c ON c.id_ciudadano = CASE WHEN t.iniciador_tipo = 'empresa'
                                                             THEN t.id_ciudadano_representante
                                                             ELSE t.id_ciudadano_iniciador END
              LEFT JOIN agentes ag ON ag.id_agente = t.id_agente_actual
             WHERE t.id_tramite = :id AND t.activo = TRUE
             LIMIT 1
        """), {"id": id_tramite})).fetchone()
        if r is None:
            return None, MOTIVO_NO_TERMINADO
        r = r._mapping
        if not await encuestas_estan_activas(db, id_municipio=r["id_municipio"]):
            logger.info("crear_envio_tramite: encuestas desactivadas, skip tramite=%s", id_tramite)
            return None, MOTIVO_DESACTIVADAS
        # Trámite de empresa (2026-12-09): la encuesta va al representante que figura en el trámite.
        if r["iniciador_tipo"] not in ("ciudadano", "empresa") or not r["id_ciudadano"] \
                or r["resultado"] not in ("aprobado", "rechazado"):
            logger.info("crear_envio_tramite: tramite=%s no aplica (iniciador=%s resultado=%s)",
                        id_tramite, r["iniciador_tipo"], r["resultado"])
            return None, MOTIVO_NO_TERMINADO

        ya = (await db.execute(text(
            "SELECT 1 FROM encuesta_envio WHERE id_tramite = :id AND activo = TRUE LIMIT 1"
        ), {"id": id_tramite})).fetchone()
        if ya:
            return None, MOTIVO_YA_EXISTE

        email = (r["email_ciudadano"] or "").strip()
        if not email or "@" not in email:
            return None, MOTIVO_SIN_EMAIL

        id_subarea = r["id_subarea"]
        if id_subarea is not None and await antifatiga_esta_activo(db, id_municipio=r["id_municipio"]):
            reciente = (await db.execute(text("""
                SELECT 1 FROM encuesta_envio ee
                 WHERE ee.id_ciudadano = :cid AND ee.id_subarea = :sub AND ee.activo = TRUE
                   AND ee.fecha_alta > NOW() - make_interval(days => :dias)
                 LIMIT 1
            """), {"cid": r["id_ciudadano"], "sub": id_subarea, "dias": DIAS_ANTIFATIGA})).fetchone()
            if reciente:
                return None, MOTIVO_ANTIFATIGA

        plantilla = (await db.execute(text("""
            SELECT id_encuesta_plantilla FROM encuesta_plantilla
             WHERE tipo = 'tramites' AND activo = TRUE AND id_municipio = :mun
             ORDER BY id_encuesta_plantilla LIMIT 1
        """), {"mun": r["id_municipio"]})).fetchone()
        if plantilla is None:
            logger.warning("crear_envio_tramite: no hay plantilla activa tipo='tramites'")
            return None, MOTIVO_SIN_PLANTILLA_TRAMITE
        if not await acepta_correos(db, int(r["id_ciudadano"])):
            return None, MOTIVO_CUENTA_DE_BAJA

        token = uuid.uuid4()
        fecha_exp = _now() + timedelta(days=DIAS_EXPIRACION_ENVIO)
        nuevo = (await db.execute(text("""
            INSERT INTO encuesta_envio (
                id_plantilla, id_ciudadano, id_tramite, token_unico,
                email_destino_snapshot, fecha_expiracion, estado,
                id_municipio, id_subarea
            ) VALUES (
                :pid, :cid, :tid, :token, :email, :fexp, 'pendiente', :mun, :sub
            )
            RETURNING id_encuesta_envio, token_unico, estado, id_tramite
        """), {
            "pid": plantilla[0], "cid": r["id_ciudadano"], "tid": id_tramite,
            "token": str(token), "email": email, "fexp": fecha_exp,
            "mun": r["id_municipio"], "sub": id_subarea,
        })).fetchone()
        await db.commit()
        logger.info("crear_envio_tramite: OK tramite=%s envio=%s token=%s",
                    id_tramite, nuevo[0], _tok(nuevo[1]))
        return nuevo._mapping, MOTIVO_OK
    except Exception as e:
        await db.rollback()
        logger.error("crear_envio_para_tramite fallo (tramite=%s): %s", id_tramite, e)
        return None, MOTIVO_ERROR


# =============================================================================
# Branding del municipio (header del email)
# =============================================================================

async def _branding(db: AsyncSession, id_municipio: int) -> dict:
    """Nombre y logo del municipio del envío (R8): sus claves de configuración y,
    si no las tiene, el nombre de la tabla municipios."""
    cfg = await leer_configs(db, ["municipio_nombre", "municipio_logo_url"], id_municipio)
    nombre = (cfg.get("municipio_nombre") or "").strip() or (await db.scalar(text(
        "SELECT nombre FROM municipios WHERE id_municipio = :m"), {"m": id_municipio}) or "").strip()
    return {
        "nombre": nombre or "Municipio",
        "logo_url": (cfg.get("municipio_logo_url") or "").strip(),
    }


def _absolutizar_url(u: str, base: str) -> str:
    """Devuelve una URL absoluta para usar en un email. Si `u` ya es absoluta
    (http/https) la devuelve tal cual; si es relativa la prefija con `base` (el shell
    del municipio, core/urls.base_app). Vacío → vacío (el template oculta el <img>)."""
    u = (u or "").strip()
    if not u:
        return ""
    if u.startswith(("http://", "https://")):
        return u
    return f"{base}/{u.lstrip('/')}" if base else ""


def _fmt_fecha(dt: Optional[datetime]) -> str:
    if dt is None:
        return ""
    return dt.strftime("%d/%m/%Y")


def _render_email_encuesta(
    *, nombre_ciudadano: str, nro_reclamo: str, descripcion: str,
    fecha_cierre: Optional[datetime], fecha_expiracion: Optional[datetime],
    url: str, municipio_nombre: str, municipio_logo_url: str,
) -> tuple[str, str, str]:
    """Devuelve (asunto, html, texto_plano)."""
    # Asunto transaccional y concreto (sin «nos importa»): Gmail mandaba la encuesta a
    # «Promociones» (prueba de cierre de F4+F5, hallazgo 7).
    asunto = f"Encuesta sobre tu reclamo {nro_reclamo}"

    desc = (descripcion or "").strip()
    if len(desc) > LARGO_DESCRIPCION_CORTA:
        desc = desc[:LARGO_DESCRIPCION_CORTA].rstrip() + "…"
    desc_esc = _esc(desc)
    nombre_esc = _esc(nombre_ciudadano or "")
    muni_esc = _esc(municipio_nombre)
    f_cierre = _fmt_fecha(fecha_cierre)
    f_exp = _fmt_fecha(fecha_expiracion)

    logo_html = (
        f'<img src="{_esc(municipio_logo_url)}" alt="{muni_esc}" '
        f'style="max-height:48px;margin-bottom:8px;">'
        if municipio_logo_url else ""
    )

    html = f"""\
<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"></head>
<body style="margin:0;background:#f2f1ed;font-family:Arial,Helvetica,sans-serif;color:#26251e;">
  <div style="max-width:560px;margin:0 auto;padding:24px;">
    <div style="text-align:center;padding-bottom:16px;border-bottom:1px solid rgba(38,37,30,.1);">
      {logo_html}
      <div style="font-size:14px;font-weight:bold;letter-spacing:.04em;text-transform:uppercase;color:#26251e;">{muni_esc}</div>
    </div>
    <div style="background:#f7f7f4;border-radius:12px;padding:24px;margin-top:16px;">
      <p style="font-size:16px;margin:0 0 12px;">Hola {nombre_esc},</p>
      <p style="font-size:15px;line-height:1.5;margin:0 0 12px;">
        Tu reclamo &ldquo;{desc_esc}&rdquo; fue cerrado el {f_cierre}.
        Nos gustaría saber qué te pareció la atención que recibiste.
        La encuesta toma menos de 1 minuto.
      </p>
      <div style="text-align:center;margin:24px 0;">
        <a href="{_esc(url)}" style="display:inline-block;background:#f54e00;color:#fff;
           text-decoration:none;padding:10px 20px;border-radius:6px;font-weight:bold;
           font-size:15px;">Responder la encuesta</a>
      </div>
      <p style="font-size:13px;color:rgba(38,37,30,.55);margin:0;">
        Este link expira el {f_exp}. Gracias por ayudarnos a mejorar.
      </p>
    </div>
    <p style="text-align:center;font-size:13px;color:rgba(38,37,30,.55);margin-top:16px;">{muni_esc}</p>
  </div>
</body></html>"""

    texto = (
        f"Hola {nombre_ciudadano or ''},\n\n"
        f"Tu reclamo \"{desc}\" fue cerrado el {f_cierre}.\n"
        f"Nos gustaría saber qué te pareció la atención que recibiste. "
        f"La encuesta toma menos de 1 minuto.\n\n"
        f"Responder encuesta:\n{url}\n\n"
        f"Este link expira el {f_exp}. Gracias por ayudarnos a mejorar.\n\n"
        f"{municipio_nombre}\n"
    )
    return asunto, html, texto


def _render_email_turno(
    *, nombre_ciudadano: str, prestacion_nombre: str,
    fecha_turno: Optional[datetime], fecha_expiracion: Optional[datetime],
    url: str, municipio_nombre: str, municipio_logo_url: str,
) -> tuple[str, str, str]:
    """Devuelve (asunto, html, texto_plano) para la encuesta de un turno."""
    asunto = f"Encuesta sobre tu turno: {prestacion_nombre}" if prestacion_nombre else "Encuesta sobre tu turno"

    prest_esc = _esc(prestacion_nombre or "tu atención")
    nombre_esc = _esc(nombre_ciudadano or "")
    muni_esc = _esc(municipio_nombre)
    f_turno = _fmt_fecha(fecha_turno)
    f_exp = _fmt_fecha(fecha_expiracion)

    logo_html = (
        f'<img src="{_esc(municipio_logo_url)}" alt="{muni_esc}" '
        f'style="max-height:48px;margin-bottom:8px;">'
        if municipio_logo_url else ""
    )
    fue_atendido = f" del {f_turno}" if f_turno else ""

    html = f"""\
<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"></head>
<body style="margin:0;background:#f2f1ed;font-family:Arial,Helvetica,sans-serif;color:#26251e;">
  <div style="max-width:560px;margin:0 auto;padding:24px;">
    <div style="text-align:center;padding-bottom:16px;border-bottom:1px solid rgba(38,37,30,.1);">
      {logo_html}
      <div style="font-size:14px;font-weight:bold;letter-spacing:.04em;text-transform:uppercase;color:#26251e;">{muni_esc}</div>
    </div>
    <div style="background:#f7f7f4;border-radius:12px;padding:24px;margin-top:16px;">
      <p style="font-size:16px;margin:0 0 12px;">Hola {nombre_esc},</p>
      <p style="font-size:15px;line-height:1.5;margin:0 0 12px;">
        Gracias por acercarte a &ldquo;{prest_esc}&rdquo;{fue_atendido}.
        Nos gustaría saber qué te pareció la atención que recibiste.
        La encuesta toma menos de 1 minuto.
      </p>
      <div style="text-align:center;margin:24px 0;">
        <a href="{_esc(url)}" style="display:inline-block;background:#f54e00;color:#fff;
           text-decoration:none;padding:10px 20px;border-radius:6px;font-weight:bold;
           font-size:15px;">Responder la encuesta</a>
      </div>
      <p style="font-size:13px;color:rgba(38,37,30,.55);margin:0;">
        Este link expira el {f_exp}. Gracias por ayudarnos a mejorar.
      </p>
    </div>
    <p style="text-align:center;font-size:13px;color:rgba(38,37,30,.55);margin-top:16px;">{muni_esc}</p>
  </div>
</body></html>"""

    texto = (
        f"Hola {nombre_ciudadano or ''},\n\n"
        f"Gracias por acercarte a \"{prestacion_nombre or 'tu atención'}\"{fue_atendido}.\n"
        f"Nos gustaría saber qué te pareció la atención que recibiste. "
        f"La encuesta toma menos de 1 minuto.\n\n"
        f"Responder encuesta:\n{url}\n\n"
        f"Este link expira el {f_exp}. Gracias por ayudarnos a mejorar.\n\n"
        f"{municipio_nombre}\n"
    )
    return asunto, html, texto


def _render_email_entrada(
    *, nombre_ciudadano: str, evento_nombre: str,
    fecha_evento, fecha_expiracion: Optional[datetime],
    url: str, municipio_nombre: str, municipio_logo_url: str,
) -> tuple[str, str, str]:
    """Devuelve (asunto, html, texto_plano) para la encuesta de una entrada
    (asistencia acreditada a un evento). `fecha_evento` es DATE (eventos.fecha)."""
    asunto = f"Encuesta sobre el evento {evento_nombre}" if evento_nombre else "Encuesta sobre el evento"

    evento_esc = _esc(evento_nombre or "el evento")
    nombre_esc = _esc(nombre_ciudadano or "")
    muni_esc = _esc(municipio_nombre)
    f_evento = _fmt_fecha(fecha_evento)
    f_exp = _fmt_fecha(fecha_expiracion)

    logo_html = (
        f'<img src="{_esc(municipio_logo_url)}" alt="{muni_esc}" '
        f'style="max-height:48px;margin-bottom:8px;">'
        if municipio_logo_url else ""
    )
    del_dia = f" del {f_evento}" if f_evento else ""

    html = f"""\
<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"></head>
<body style="margin:0;background:#f2f1ed;font-family:Arial,Helvetica,sans-serif;color:#26251e;">
  <div style="max-width:560px;margin:0 auto;padding:24px;">
    <div style="text-align:center;padding-bottom:16px;border-bottom:1px solid rgba(38,37,30,.1);">
      {logo_html}
      <div style="font-size:14px;font-weight:bold;letter-spacing:.04em;text-transform:uppercase;color:#26251e;">{muni_esc}</div>
    </div>
    <div style="background:#f7f7f4;border-radius:12px;padding:24px;margin-top:16px;">
      <p style="font-size:16px;margin:0 0 12px;">Hola {nombre_esc},</p>
      <p style="font-size:15px;line-height:1.5;margin:0 0 12px;">
        Gracias por asistir a &ldquo;{evento_esc}&rdquo;{del_dia}.
        Nos gustaría saber qué te pareció el evento.
        La encuesta toma menos de 1 minuto.
      </p>
      <div style="text-align:center;margin:24px 0;">
        <a href="{_esc(url)}" style="display:inline-block;background:#f54e00;color:#fff;
           text-decoration:none;padding:10px 20px;border-radius:6px;font-weight:bold;
           font-size:15px;">Responder la encuesta</a>
      </div>
      <p style="font-size:13px;color:rgba(38,37,30,.55);margin:0;">
        Este link expira el {f_exp}. Gracias por ayudarnos a mejorar.
      </p>
    </div>
    <p style="text-align:center;font-size:13px;color:rgba(38,37,30,.55);margin-top:16px;">{muni_esc}</p>
  </div>
</body></html>"""

    texto = (
        f"Hola {nombre_ciudadano or ''},\n\n"
        f"Gracias por asistir a \"{evento_nombre or 'el evento'}\"{del_dia}.\n"
        f"Nos gustaría saber qué te pareció el evento. "
        f"La encuesta toma menos de 1 minuto.\n\n"
        f"Responder encuesta:\n{url}\n\n"
        f"Este link expira el {f_exp}. Gracias por ayudarnos a mejorar.\n\n"
        f"{municipio_nombre}\n"
    )
    return asunto, html, texto


def _render_email_tramite(
    *, nombre_ciudadano: str, numero_expediente: str, tipo_nombre: str,
    resultado: str, fecha_expiracion: Optional[datetime],
    url: str, municipio_nombre: str, municipio_logo_url: str,
) -> tuple[str, str, str]:
    """(asunto, html, texto_plano) para la encuesta de un tramite terminado
    (mig 101). Sin datos del expediente mas alla del numero, tipo y resultado."""
    asunto = f"Encuesta sobre tu trámite {numero_expediente}" if numero_expediente else "Encuesta sobre tu trámite"

    nombre_esc = _esc(nombre_ciudadano or "")
    muni_esc = _esc(municipio_nombre)
    num_esc = _esc(numero_expediente or "")
    tipo_esc = _esc(tipo_nombre or "tu trámite")
    res_txt = {"aprobado": "aprobado", "rechazado": "rechazado"}.get(resultado or "", "finalizado")
    f_exp = _fmt_fecha(fecha_expiracion)

    logo_html = (
        f'<img src="{_esc(municipio_logo_url)}" alt="{muni_esc}" '
        f'style="max-height:48px;margin-bottom:8px;">'
        if municipio_logo_url else ""
    )
    html = f"""\
<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"></head>
<body style="margin:0;background:#f2f1ed;font-family:Arial,Helvetica,sans-serif;color:#26251e;">
  <div style="max-width:560px;margin:0 auto;padding:24px;">
    <div style="text-align:center;padding-bottom:16px;border-bottom:1px solid rgba(38,37,30,.1);">
      {logo_html}
      <div style="font-size:14px;font-weight:bold;letter-spacing:.04em;text-transform:uppercase;color:#26251e;">{muni_esc}</div>
    </div>
    <div style="background:#f7f7f4;border-radius:12px;padding:24px;margin-top:16px;">
      <p style="font-size:16px;margin:0 0 12px;">Hola {nombre_esc},</p>
      <p style="font-size:15px;line-height:1.5;margin:0 0 12px;">
        Tu trámite <strong>{num_esc}</strong> ({tipo_esc}) terminó y fue {res_txt}.
        Nos gustaría saber cómo fue la gestión. La encuesta toma menos de 1 minuto.
      </p>
      <div style="text-align:center;margin:24px 0;">
        <a href="{_esc(url)}" style="display:inline-block;background:#f54e00;color:#fff;
           text-decoration:none;padding:10px 20px;border-radius:6px;font-weight:bold;
           font-size:15px;">Responder la encuesta</a>
      </div>
      <p style="font-size:13px;color:rgba(38,37,30,.55);margin:0;">
        Este link expira el {f_exp}. Gracias por ayudarnos a mejorar.
      </p>
    </div>
    <p style="text-align:center;font-size:13px;color:rgba(38,37,30,.55);margin-top:16px;">{muni_esc}</p>
  </div>
</body></html>"""

    texto = (
        f"Hola {nombre_ciudadano or ''},\n\n"
        f"Tu trámite {numero_expediente} ({tipo_nombre or 'trámite'}) terminó y fue {res_txt}.\n"
        f"Nos gustaría saber cómo fue la gestión. La encuesta toma menos de 1 minuto.\n\n"
        f"Responder encuesta:\n{url}\n\n"
        f"Este link expira el {f_exp}. Gracias por ayudarnos a mejorar.\n\n"
        f"{municipio_nombre}\n"
    )
    return asunto, html, texto


def _esc(s: str) -> str:
    return (
        (s or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# =============================================================================
# Enviar email de la encuesta
# =============================================================================

async def enviar_email_encuesta(db: AsyncSession, id_encuesta_envio: int) -> Optional[bool]:
    """Toma un envio 'pendiente', arma y manda el email. Actualiza estado/intentos.

    Soporta envios de reclamo (id_reclamo), de turno (id_turno, mig 72) y de
    entrada (id_evento_reserva, mig 98): los JOIN a las entidades origen son
    LEFT y el render se ramifica segun el origen."""
    try:
        env = (await db.execute(text("""
            SELECT ee.id_encuesta_envio, ee.token_unico, ee.estado, ee.id_municipio, ee.id_ciudadano,
                   ee.email_destino_snapshot, ee.fecha_expiracion, ee.intentos_envio,
                   ee.id_reclamo, ee.id_turno, ee.id_evento_reserva, ee.id_tramite,
                   r.nro_reclamo, r.descripcion, r.fecha_cierre,
                   t.fecha AS turno_fecha, tp.nombre AS prestacion_nombre,
                   ev.nombre AS evento_nombre, ev.fecha AS evento_fecha,
                   trm.numero_expediente AS tramite_numero, trm.resultado AS tramite_resultado,
                   ttx.nombre AS tramite_tipo,
                   c.nombre AS nombre_ciudadano
              FROM encuesta_envio ee
              JOIN ciudadanos c ON c.id_ciudadano = ee.id_ciudadano
              LEFT JOIN reclamos r        ON r.id_reclamo = ee.id_reclamo
              LEFT JOIN turnos t          ON t.id_turno = ee.id_turno
              LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
              LEFT JOIN evento_reservas evr ON evr.id_evento_reserva = ee.id_evento_reserva
              LEFT JOIN eventos ev        ON ev.id_evento = evr.id_evento
              LEFT JOIN tramite trm       ON trm.id_tramite = ee.id_tramite
              LEFT JOIN tipo_tramite_version tv ON tv.id_tipo_tramite_version = trm.id_tipo_tramite_version
              LEFT JOIN tipo_tramite ttx  ON ttx.id_tipo_tramite = tv.id_tipo_tramite
             WHERE ee.id_encuesta_envio = :id AND ee.activo = TRUE
             LIMIT 1
        """), {"id": id_encuesta_envio})).fetchone()

        if env is None:
            logger.info("enviar_email: envio=%s no existe", id_encuesta_envio)
            return False
        env = env._mapping
        if env["estado"] != "pendiente":
            logger.info("enviar_email: envio=%s no esta pendiente (estado=%s), skip",
                        id_encuesta_envio, env["estado"])
            return False
        if not await acepta_correos(db, int(env["id_ciudadano"])):
            # La persona dio de baja su cuenta del portal (mig 152): no se le escribe. No es un error.
            await db.execute(text("""
                UPDATE encuesta_envio SET estado = 'expirada', ultimo_error_envio = :m, fecha_modificacion = NOW()
                 WHERE id_encuesta_envio = :id
            """), {"id": id_encuesta_envio, "m": MOTIVO_CUENTA_DE_BAJA})
            await db.commit()
            logger.info("enviar_email: envio=%s, cuenta del portal dada de baja: expirada", id_encuesta_envio)
            return None  # omitida: no es una falla

        from app.core.urls import base_app
        shell = await base_app(db, env["id_municipio"], "zge")
        if not shell:
            logger.warning("enviar_email: envio=%s sin dirección del municipio, skip", id_encuesta_envio)
            return False
        url = f"{shell}/frontend/encuesta.html?token={env['token_unico']}"
        brand = await _branding(db, env["id_municipio"])
        # El logo del municipio puede estar guardado como ruta relativa
        # (ej. '/design-system/assets/...'). En un cliente de email NO hay origen,
        # así que hay que entregar una URL absoluta o el <img> queda roto.
        logo_url = _absolutizar_url(brand["logo_url"], shell)
        if env["id_tramite"] is not None:
            asunto, html, texto = _render_email_tramite(
                nombre_ciudadano=env["nombre_ciudadano"],
                numero_expediente=env["tramite_numero"] or str(env["id_tramite"]),
                tipo_nombre=env["tramite_tipo"] or "trámite",
                resultado=env["tramite_resultado"] or "",
                fecha_expiracion=env["fecha_expiracion"],
                url=url,
                municipio_nombre=brand["nombre"],
                municipio_logo_url=logo_url,
            )
        elif env["id_evento_reserva"] is not None:
            asunto, html, texto = _render_email_entrada(
                nombre_ciudadano=env["nombre_ciudadano"],
                evento_nombre=env["evento_nombre"] or "el evento",
                fecha_evento=env["evento_fecha"],
                fecha_expiracion=env["fecha_expiracion"],
                url=url,
                municipio_nombre=brand["nombre"],
                municipio_logo_url=logo_url,
            )
        elif env["id_turno"] is not None:
            asunto, html, texto = _render_email_turno(
                nombre_ciudadano=env["nombre_ciudadano"],
                prestacion_nombre=env["prestacion_nombre"] or "tu atención",
                fecha_turno=env["turno_fecha"],
                fecha_expiracion=env["fecha_expiracion"],
                url=url,
                municipio_nombre=brand["nombre"],
                municipio_logo_url=logo_url,
            )
        else:
            asunto, html, texto = _render_email_encuesta(
                nombre_ciudadano=env["nombre_ciudadano"],
                nro_reclamo=env["nro_reclamo"] or str(id_encuesta_envio),
                descripcion=env["descripcion"],
                fecha_cierre=env["fecha_cierre"],
                fecha_expiracion=env["fecha_expiracion"],
                url=url,
                municipio_nombre=brand["nombre"],
                municipio_logo_url=logo_url,
            )

        ok = await enviar_mail(env["email_destino_snapshot"], asunto, html, texto,
                               from_override=_from_municipio(brand["nombre"]))

        if ok:
            await db.execute(text("""
                UPDATE encuesta_envio
                   SET estado = 'enviada', fecha_envio = NOW(),
                       intentos_envio = intentos_envio + 1, fecha_modificacion = NOW()
                 WHERE id_encuesta_envio = :id
            """), {"id": id_encuesta_envio})
            await db.commit()
            logger.info("enviar_email: OK envio=%s token=%s",
                        id_encuesta_envio, _tok(env["token_unico"]))
            return True

        # fallo
        intentos = (env["intentos_envio"] or 0) + 1
        nuevo_estado = "error_envio" if intentos >= MAX_INTENTOS_ENVIO else "pendiente"
        await db.execute(text("""
            UPDATE encuesta_envio
               SET intentos_envio = :int, estado = :est,
                   ultimo_error_envio = :err, fecha_modificacion = NOW()
             WHERE id_encuesta_envio = :id
        """), {"int": intentos, "est": nuevo_estado,
               "err": "enviar_mail devolvio False"[:500], "id": id_encuesta_envio})
        await db.commit()
        logger.warning("enviar_email: fallo envio=%s intentos=%s estado=%s",
                       id_encuesta_envio, intentos, nuevo_estado)
        return False
    except Exception as e:
        await db.rollback()
        logger.error("enviar_email_encuesta fallo (envio=%s): %s", id_encuesta_envio, e)
        try:
            await db.execute(text("""
                UPDATE encuesta_envio
                   SET intentos_envio = intentos_envio + 1,
                       ultimo_error_envio = :err,
                       estado = CASE WHEN intentos_envio + 1 >= :max THEN 'error_envio' ELSE estado END,
                       fecha_modificacion = NOW()
                 WHERE id_encuesta_envio = :id AND estado = 'pendiente'
            """), {"err": str(e)[:500], "max": MAX_INTENTOS_ENVIO, "id": id_encuesta_envio})
            await db.commit()
        except Exception:
            await db.rollback()
        return False


def _from_municipio(nombre: str) -> Optional[str]:
    """Display name del municipio sobre el address RESEND_FROM (§38). None si no hay FROM."""
    base = settings.RESEND_FROM
    if not base:
        return None
    # extraer el address de RESEND_FROM ("ZARIS <no-reply@x>" o "no-reply@x")
    addr = base.split("<")[-1].rstrip(">").strip() if "<" in base else base.strip()
    return f"{nombre} <{addr}>"


# =============================================================================
# Registrar apertura del link
# =============================================================================

async def registrar_apertura(db: AsyncSession, token: str):
    """Marca el envio como 'abierta' la primera vez que se abre el link. Devuelve el envio o None."""
    try:
        env = (await db.execute(text("""
            SELECT id_encuesta_envio, estado, fecha_apertura, fecha_expiracion
              FROM encuesta_envio
             WHERE token_unico = CAST(:t AS uuid) AND activo = TRUE
             LIMIT 1
        """), {"t": token})).fetchone()
        if env is None:
            logger.info("registrar_apertura: token=%s invalido", _tok(token))
            return None
        env = env._mapping

        if env["estado"] in ("completada", "expirada", "error_envio"):
            logger.info("registrar_apertura: token=%s estado=%s, no apto",
                        _tok(token), env["estado"])
            return None
        if env["fecha_expiracion"] and env["fecha_expiracion"] < _now():
            logger.info("registrar_apertura: token=%s expirado", _tok(token))
            return None

        if env["fecha_apertura"] is None:
            await db.execute(text("""
                UPDATE encuesta_envio
                   SET fecha_apertura = NOW(), estado = 'abierta', fecha_modificacion = NOW()
                 WHERE id_encuesta_envio = :id AND fecha_apertura IS NULL
            """), {"id": env["id_encuesta_envio"]})
            await db.commit()

        return (await db.execute(text("""
            SELECT * FROM encuesta_envio WHERE id_encuesta_envio = :id
        """), {"id": env["id_encuesta_envio"]})).fetchone()._mapping
    except Exception as e:
        await db.rollback()
        logger.error("registrar_apertura fallo (token=%s): %s", _tok(token), e)
        return None


# =============================================================================
# Registrar respuesta del formulario publico
# =============================================================================

def _rama_desde_clasificacion(clasificacion: int) -> str:
    if clasificacion <= 2:
        return "insatisfechos"
    if clasificacion == 3:
        return "neutrales"
    return "satisfechos"


async def registrar_respuesta(
    db: AsyncSession,
    token: str,
    clasificacion_inicial: int,
    respuestas: list[dict],
    tiempo_completado_seg: Optional[int],
    ip_origen: Optional[str],
) -> dict:
    """
    Procesa una respuesta del formulario publico. Calcula rama_seguida SERVER-SIDE.
    respuestas: [{id_pregunta, valor_numerico?, valor_texto?, id_opcion_seleccionada?}]
    Devuelve {"ok": bool, "mensaje"|"error": str}.
    """
    try:
        # 1. Validar clasificacion
        if not isinstance(clasificacion_inicial, int) or not (1 <= clasificacion_inicial <= 5):
            return {"ok": False, "error": "clasificacion_inicial debe estar entre 1 y 5"}

        # 2. Token apto
        env = (await db.execute(text("""
            SELECT ee.id_encuesta_envio, ee.id_plantilla, ee.estado, ee.fecha_expiracion,
                   ee.id_reclamo, ee.id_turno, ee.id_evento_reserva, ee.id_tramite,
                   ee.id_ciudadano, ee.id_municipio, ee.id_subarea,
                   r.nro_reclamo, ev.nombre AS evento_nombre,
                   trm.numero_expediente AS tramite_numero,
                   COALESCE(ee.id_subarea, tr.id_subarea, r.id_subarea) AS subarea_origen,
                   tr.id_subarea AS subarea_tipo_reclamo
              FROM encuesta_envio ee
              LEFT JOIN reclamos r ON r.id_reclamo = ee.id_reclamo
              LEFT JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo
              LEFT JOIN evento_reservas evr ON evr.id_evento_reserva = ee.id_evento_reserva
              LEFT JOIN eventos ev ON ev.id_evento = evr.id_evento
              LEFT JOIN tramite trm ON trm.id_tramite = ee.id_tramite
             WHERE ee.token_unico = CAST(:t AS uuid) AND ee.activo = TRUE
             LIMIT 1
        """), {"t": token})).fetchone()
        if env is None:
            return {"ok": False, "error": "Token inválido"}
        env = env._mapping
        if env["estado"] not in ("enviada", "abierta"):
            return {"ok": False, "error": f"La encuesta no está disponible (estado: {env['estado']})"}
        if env["fecha_expiracion"] and env["fecha_expiracion"] < _now():
            return {"ok": False, "error": "El link de la encuesta expiró"}

        rama = _rama_desde_clasificacion(clasificacion_inicial)

        # 3. Cargar preguntas de la plantilla (validacion de pertenencia + obligatorias)
        preguntas = (await db.execute(text("""
            SELECT id_encuesta_pregunta, tipo, rama, obligatoria
              FROM encuesta_pregunta
             WHERE id_plantilla = :pid AND activo = TRUE
        """), {"pid": env["id_plantilla"]})).fetchall()
        preguntas = {p[0]: {"tipo": p[1], "rama": p[2], "obligatoria": p[3]} for p in preguntas}

        ids_respondidas = set()
        for r in respuestas:
            qid = r.get("id_pregunta")
            if qid not in preguntas:
                return {"ok": False, "error": f"Pregunta {qid} no pertenece a esta encuesta"}
            ids_respondidas.add(qid)

        # obligatorias de la rama (o 'todos') deben estar todas
        faltantes = [
            qid for qid, p in preguntas.items()
            if p["obligatoria"] and p["rama"] in ("todos", rama) and qid not in ids_respondidas
        ]
        if faltantes:
            return {"ok": False, "error": f"Faltan respuestas obligatorias: {faltantes}"}

        # solicita_contacto: SI en la pregunta si_no de la rama insatisfechos (P7)
        solicita_contacto = False
        if rama == "insatisfechos":
            for r in respuestas:
                p = preguntas.get(r.get("id_pregunta"))
                if p and p["tipo"] == "si_no" and p["rama"] == "insatisfechos":
                    if (r.get("valor_numerico") in (1, "1")) or (str(r.get("valor_texto", "")).lower() in ("si", "sí", "true")):
                        solicita_contacto = True

        # 4. Inserts en transaccion
        resp = (await db.execute(text("""
            INSERT INTO encuesta_respuesta (
                id_envio, clasificacion_inicial, rama_seguida,
                tiempo_completado_seg, solicita_contacto, ip_origen,
                id_municipio, id_subarea
            ) VALUES (
                :env, :clf, :rama, :tiempo, :sc, :ip, :mun, :sub
            )
            RETURNING id_encuesta_respuesta
        """), {
            "env": env["id_encuesta_envio"], "clf": clasificacion_inicial, "rama": rama,
            "tiempo": tiempo_completado_seg, "sc": solicita_contacto, "ip": ip_origen,
            "mun": env["id_municipio"], "sub": env["id_subarea"],
        })).fetchone()
        id_respuesta = resp[0]

        for r in respuestas:
            await db.execute(text("""
                INSERT INTO encuesta_respuesta_detalle (
                    id_respuesta, id_pregunta, valor_numerico, valor_texto,
                    id_opcion_seleccionada, id_municipio, id_subarea
                ) VALUES (
                    :rid, :qid, :vn, :vt, :op, :mun, :sub
                )
            """), {
                "rid": id_respuesta, "qid": r["id_pregunta"],
                "vn": r.get("valor_numerico"), "vt": r.get("valor_texto"),
                "op": r.get("id_opcion_seleccionada"),
                "mun": env["id_municipio"], "sub": env["id_subarea"],
            })

        await db.execute(text("""
            UPDATE encuesta_envio
               SET estado = 'completada', fecha_completada = NOW(), fecha_modificacion = NOW()
             WHERE id_encuesta_envio = :id
        """), {"id": env["id_encuesta_envio"]})
        await db.commit()

        logger.info("registrar_respuesta: OK envio=%s rama=%s contacto=%s",
                    env["id_encuesta_envio"], rama, solicita_contacto)

        # 5. Notificar al area si solicita contacto (best-effort, no rompe la respuesta)
        if solicita_contacto:
            if env["id_reclamo"] is not None:
                referencia = f"Reclamo #{env['nro_reclamo']}"
            elif env["id_turno"] is not None:
                referencia = f"Turno #{env['id_turno']}"
            elif env["id_tramite"] is not None:
                referencia = f"Trámite {env['tramite_numero'] or '#' + str(env['id_tramite'])}"
            else:
                # entrada (mig 98): referencia legible con el nombre del evento
                referencia = (
                    f"Evento {env['evento_nombre']} (reserva #{env['id_evento_reserva']})"
                    if env["evento_nombre"]
                    else f"Reserva de evento #{env['id_evento_reserva']}"
                )
            await _notificar_solicitud_contacto(
                db, id_municipio=env["id_municipio"], referencia=referencia,
                # Solo un reclamo llega a los supervisores de su gestión (la de su tipo).
                id_subarea_reclamo=env["subarea_tipo_reclamo"] if env["id_reclamo"] is not None else None,
            )

        return {"ok": True, "mensaje": "¡Gracias por tu respuesta!"}
    except Exception as e:
        await db.rollback()
        logger.error("registrar_respuesta fallo (token=%s): %s", _tok(token), e)
        return {"ok": False, "error": "No se pudo registrar la respuesta"}


async def _notificar_solicitud_contacto(db, *, id_municipio: int, referencia: str,
                                       id_subarea_reclamo=None):
    """Manda un email cuando un vecino pide contacto, a quienes ven ese pedido en Encuestas
    (César 2026-12-05, spec Vecino 360 §8.1b): los supervisores JERÁRQUICOS del municipio, y si
    es un reclamo, también los supervisores de la gestión de su tipo. Si no hay ninguno, los
    administradores, para que el pedido no quede sin aviso. `referencia` es legible
    (ej. 'Reclamo #123' o 'Turno #45')."""
    try:
        usuarios = (await db.execute(text("""
            SELECT DISTINCT u.email
              FROM usuarios u
             WHERE u.id_municipio = :mun AND u.activo = TRUE AND u.nivel_acceso = 2
               AND u.email IS NOT NULL AND u.email <> ''
               AND (u.es_jerarquico
                    OR (CAST(:sub AS int) IS NOT NULL AND EXISTS (
                        SELECT 1 FROM agentes a WHERE a.id_usuario = u.id_usuario AND a.activo = TRUE
                           AND a.id_subarea = CAST(:sub AS int))))
        """), {"mun": id_municipio, "sub": id_subarea_reclamo})).fetchall()
        if not usuarios:
            usuarios = (await db.execute(text("""
                SELECT DISTINCT u.email FROM usuarios u
                 WHERE u.id_municipio = :mun AND u.activo = TRUE AND u.nivel_acceso = 1
                   AND u.email IS NOT NULL AND u.email <> ''
            """), {"mun": id_municipio})).fetchall()
        if not usuarios:
            logger.info("solicita_contacto: %s sin destinatarios con email", referencia)
            return
        ref_esc = _esc(referencia)
        asunto = f"[ZARIS] Vecino solicita contacto - {referencia}"
        html = (
            f"<p>Un vecino respondió la encuesta de satisfacción "
            f"(<strong>{ref_esc}</strong>) y <strong>solicitó ser contactado</strong>.</p>"
            f"<p>Revisalo en ZARIS y comunicate con el vecino.</p>"
        )
        texto = (f"Un vecino solicitó contacto tras la encuesta ({referencia}). "
                 f"Revisalo en ZARIS.")
        for u in usuarios:
            await enviar_mail(u[0], asunto, html, texto)
    except Exception as e:
        logger.error("_notificar_solicitud_contacto fallo (%s): %s", referencia, e)


# =============================================================================
# Jobs (dispatcher externo)
# =============================================================================

async def expirar_envios_vencidos(db: AsyncSession, *, id_municipio: int) -> int:
    """Marca 'expirada' los envios vencidos del municipio en estado 'enviada'/'abierta'.
    Devuelve cantidad."""
    try:
        res = await db.execute(text("""
            UPDATE encuesta_envio
               SET estado = 'expirada', fecha_modificacion = NOW()
             WHERE activo = TRUE AND id_municipio = :mun
               AND estado IN ('enviada', 'abierta')
               AND fecha_expiracion < NOW()
        """), {"mun": id_municipio})
        await db.commit()
        n = res.rowcount or 0
        logger.info("expirar_envios_vencidos: %s envios marcados expirados", n)
        return n
    except Exception as e:
        await db.rollback()
        logger.error("expirar_envios_vencidos fallo: %s", e)
        return 0


async def procesar_envios_pendientes(db: AsyncSession, *, id_municipio: int, limite: int = 50) -> dict:
    """
    Procesa los envios 'pendiente' del municipio con fecha_alta < NOW() - 24h (delay para
    dar tiempo a verificar que la solucion persista). Llama a enviar_email_encuesta() por
    cada uno.
    """
    resultado = {"procesados": 0, "exitosos": 0, "fallidos": 0}
    try:
        rows = (await db.execute(text("""
            SELECT id_encuesta_envio FROM encuesta_envio
             WHERE activo = TRUE AND estado = 'pendiente' AND id_municipio = :mun
               AND fecha_alta < NOW() - make_interval(hours => :horas)
             ORDER BY fecha_alta
             LIMIT :lim
        """), {"horas": HORAS_DELAY_ENVIO, "lim": limite, "mun": id_municipio})).fetchall()

        for row in rows:
            resultado["procesados"] += 1
            ok = await enviar_email_encuesta(db, row[0])
            if ok is None:  # la persona dio de baja su cuenta del portal (mig 152): no es una falla
                resultado["omitidos"] = resultado.get("omitidos", 0) + 1
            elif ok:
                resultado["exitosos"] += 1
            else:
                resultado["fallidos"] += 1

        logger.info("procesar_envios_pendientes: %s", resultado)
        return resultado
    except Exception as e:
        logger.error("procesar_envios_pendientes fallo: %s", e)
        return resultado
