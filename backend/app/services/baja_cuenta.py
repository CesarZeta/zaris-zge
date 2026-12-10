"""
Baja de la cuenta del portal del vecino (Ley 25.326, mig 152).

Spec: planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md

La baja es LÓGICA: nada se borra. La credencial queda `activo = FALSE` con `baja_en`, la ficha del padrón
no se toca (de ella cuelgan las transacciones y, si es funcionario, su cuenta ZARIS). Lo hace el vecino
desde su perfil o un administrador desde la ficha, con el mismo efecto:

- turnos y entradas futuros (reservados) se cancelan con causa `vecino`, para liberar el lugar;
- reclamos, trámites y empresas siguen como están;
- canales de correo y push apagados y suscripciones push dadas de baja: después de esto no le escribe nadie
  (`cuenta_vecino.acepta_correos`), salvo el correo que confirma la baja;
- una fila `baja` en `ciudadano_cuenta_movimiento` (append-only) con lo que se canceló.

La reapertura vive en `cuenta_vecino.asegurar_cuenta_vecino(..., reabrir=True)`.
"""
import logging
from typing import Literal, Optional

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.urls import url_portal_vecino
from app.services import confirmacion_turnos as conf
from app.services.cuenta_vecino import MSG_YA_DE_BAJA, _municipio_branding
from app.services.email import enviar_mail_baja_cuenta
from app.utils.fechas import hoy_local

logger = logging.getLogger("zaris.baja_cuenta")

MOTIVO_CANCELACION = "Baja de la cuenta del portal"
ESTADOS_FINALES_RECLAMO = ("Resuelto", "Cancelado", "Auditado", "En auditoría")


async def abierto_del_vecino(db: AsyncSession, id_ciudadano: int, id_municipio: int) -> dict:
    """Lo que el vecino tiene en curso y qué le pasa con la baja (lo muestran el portal y la ficha antes de
    confirmar). Turnos y entradas se cancelan; reclamos, trámites y empresas siguen."""
    p = {"c": id_ciudadano, "m": id_municipio, "hoy": hoy_local()}

    async def filas(q: str) -> list[dict]:
        return [dict(f) for f in (await db.execute(text(q), p)).mappings().all()]

    turnos = await filas("""
        SELECT t.id_turno, t.fecha, t.hora_inicio, tp.nombre AS prestacion
          FROM turnos t LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
         WHERE t.id_ciudadano = :c AND t.id_municipio = :m AND t.estado = 'reservado' AND t.fecha >= :hoy
         ORDER BY t.fecha, t.hora_inicio""")
    entradas = await filas("""
        SELECT r.id_evento_reserva, e.fecha, e.hora_inicio, e.nombre AS evento
          FROM evento_reservas r
          JOIN eventos e ON e.id_evento = r.id_evento
          JOIN estado_reserva er ON er.id_estado_reserva = r.id_estado_reserva
         WHERE r.id_ciudadano = :c AND r.id_municipio = :m AND r.activo AND er.codigo = 'reservada'
           AND e.fecha >= :hoy
         ORDER BY e.fecha, e.hora_inicio""")
    reclamos = await filas(f"""
        SELECT r.id_reclamo, r.nro_reclamo, r.estado
          FROM reclamos r
         WHERE r.id_ciudadano = :c AND r.id_municipio = :m AND r.activo
           AND r.estado NOT IN ({", ".join(f"'{e}'" for e in ESTADOS_FINALES_RECLAMO)})
         ORDER BY r.id_reclamo""")
    tramites = await filas("""
        SELECT t.id_tramite, t.numero_expediente, est.etiqueta AS estado
          FROM tramite t
          LEFT JOIN tipo_tramite_estado est ON est.id_tipo_tramite_estado = t.id_tipo_tramite_estado_actual
         WHERE t.id_ciudadano_iniciador = :c AND t.id_municipio = :m AND t.activo
           AND t.fecha_archivado IS NULL AND NOT COALESCE(est.es_final, FALSE)
         ORDER BY t.id_tramite""")
    empresas = await filas("""
        SELECT DISTINCT e.id_empresa, e.nombre
          FROM ciudadano_empresa ce JOIN empresas e ON e.id_empresa = ce.id_empresa
         WHERE ce.id_ciudadano = :c AND ce.id_municipio = :m AND ce.activo AND e.activo
         ORDER BY e.nombre""")
    return {"turnos": turnos, "entradas": entradas, "reclamos": reclamos, "tramites": tramites,
            "empresas": empresas}


async def dar_baja_cuenta(
    db: AsyncSession,
    *,
    id_ciudadano: int,
    id_municipio: int,
    origen: Literal["vecino", "municipio"],
    id_usuario: Optional[int],
    motivo: Optional[str],
    background_tasks: BackgroundTasks,
) -> dict:
    """Da de baja la cuenta del portal. 404 si no tiene credencial, 409 si ya está de baja. No commitea."""
    cred = (await db.execute(
        text("""SELECT k.id_ciudadano_credencial, k.activo, c.email, c.nombre
                  FROM ciudadano_credencial k JOIN ciudadanos c ON c.id_ciudadano = k.id_ciudadano
                 WHERE k.id_ciudadano = :c AND c.id_municipio = :m
                   FOR UPDATE OF k"""),
        {"c": id_ciudadano, "m": id_municipio},
    )).fetchone()
    if cred is None:
        raise HTTPException(404, "El vecino no tiene cuenta del portal.")
    if not cred.activo:
        raise HTTPException(409, MSG_YA_DE_BAJA)

    abierto = await abierto_del_vecino(db, id_ciudadano, id_municipio)
    cancelados: dict[str, list[int]] = {"turnos": [], "entradas": []}
    for t in abierto["turnos"]:
        try:
            if await conf.cancelar_turno(db, t["id_turno"], causa="vecino", motivo=MOTIVO_CANCELACION,
                                         uid=id_usuario, id_municipio=id_municipio):
                cancelados["turnos"].append(t["id_turno"])
        except conf.EstadoInvalido:
            pass  # cambió de estado entre la lista y el lock (lo están atendiendo): queda como está
    for e in abierto["entradas"]:
        try:
            if await conf.cancelar_reserva(db, e["id_evento_reserva"], causa="vecino", motivo=MOTIVO_CANCELACION,
                                           uid=id_usuario, origen="baja_cuenta", id_municipio=id_municipio):
                cancelados["entradas"].append(e["id_evento_reserva"])
        except conf.EstadoInvalido:
            pass

    await db.execute(
        text("""UPDATE ciudadano_credencial
                   SET activo = FALSE, baja_en = NOW(), fecha_modificacion = NOW(), id_usuario_modificacion = :u
                 WHERE id_ciudadano_credencial = :k"""),
        {"k": cred.id_ciudadano_credencial, "u": id_usuario},
    )
    await db.execute(
        text("""UPDATE ciudadano_canal_preferido SET canal_email = FALSE, canal_push = FALSE, fecha_modificacion = NOW()
                 WHERE id_ciudadano = :c"""),
        {"c": id_ciudadano},
    )
    await db.execute(
        text("""UPDATE ciudadano_push_subscription SET activo = FALSE, fecha_modificacion = NOW()
                 WHERE id_ciudadano = :c AND activo"""),
        {"c": id_ciudadano},
    )
    await db.execute(
        text("""INSERT INTO ciudadano_cuenta_movimiento (id_ciudadano, tipo, origen, id_usuario, motivo,
                                                         detalle_jsonb, id_municipio, id_usuario_alta)
                VALUES (:c, 'baja', :o, :u, :mot, CAST(:det AS jsonb), :m, :u)"""),
        {"c": id_ciudadano, "o": origen, "u": id_usuario, "mot": (motivo or "").strip() or None,
         "det": _json(cancelados), "m": id_municipio},
    )

    email = (cred.email or "").strip()
    if email and "@" in email:
        municipio_nombre, logo = await _municipio_branding(db, id_municipio)
        background_tasks.add_task(enviar_mail_baja_cuenta, email, cred.nombre or "", cancelados, municipio_nombre,
                                  await url_portal_vecino(db, id_municipio), logo, id_municipio=id_municipio)
    logger.info("baja_cuenta: cuenta de %s dada de baja (origen %s, usuario %s, cancelados %s)",
                id_ciudadano, origen, id_usuario, cancelados)
    return {"cancelados": cancelados}


def _json(d: dict) -> str:
    import json
    return json.dumps(d)
