"""
ZARIS API — Avisos de turnos y entradas al vecino (planes/PLAN_AVISOS_TURNOS_ENTRADAS.md, mig 144; confirmación,
spec planes/superpowers/specs/2026-12-07-confirmacion-turnos-entradas-design.md §7, mig 149).

Momentos: `confirmado` (se reservó; se titula «reservado» para que el vecino no ignore el pedido
posterior), `cambiado` (el municipio cambió fecha, hora, lugar o prestación), `cancelado` (por decisión
del municipio), `cancelado_a_pedido` (el backoffice lo canceló porque lo pidió el vecino; mismo cuerpo que
`cancelado`), `confirmar` y `confirmar_ultimo` (pedido de confirmación 48 h y 36 h antes), `desistido` (no
confirmó a tiempo y el lugar se liberó) y `recordatorio` (el día anterior, solo a lo confirmado). Lo que
cancela el propio vecino desde la app o la página del correo no avisa: la pantalla ya se lo confirma. El
motivo interno del agente no va en ningún aviso.

El proceso automático (`procesar_confirmaciones`, cron cada 30 min) pide, reitera, desiste y recuerda.

Canales: bandeja «Alertas» siempre, notificación si la tiene activada en su teléfono, y correo SOLO a
quien tiene la cuenta activada (correo confirmado). El recordatorio sale entero solo a cuentas
activadas. Es una regla general, sin excepciones por dominio: los vecinos de demostración no la cumplen
y por eso no se les escribe.

Un turno de la gestión Salud no nombra la prestación ni el lugar en la notificación y el correo (dato de
salud a la vista en la pantalla bloqueada): solo la dirección. El detalle está en la app, con sesión.

Best-effort: se llama DESPUÉS del commit, con sesión propia, y nunca levanta excepción. Toda vía nueva
que reserve, cambie o cancele un turno o una entrada tiene que llamar a este servicio.
"""
from __future__ import annotations

import html
import logging
from datetime import date, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.services import email as svc_email
from app.services.avisos import registrar_aviso_ciudadano
from app.services.push import enviar_push_ciudadano
from app.utils.fechas import TZ_MUNICIPIO, ahora_local, hoy_local

logger = logging.getLogger("zaris.avisos_turnos")

_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
          "octubre", "noviembre", "diciembre")

_TITULOS = {
    "turno": {"confirmado": "Turno reservado", "cambiado": "Cambió tu turno",
              "cancelado": "El municipio canceló tu turno",
              "cancelado_a_pedido": "Cancelamos tu turno, como pediste",
              "confirmar": "Confirmá tu turno",
              "confirmar_ultimo": "Último aviso: confirmá tu turno",
              "desistido": "Tu turno quedó sin efecto",
              "recordatorio": "Mañana tenés un turno"},
    "entrada": {"confirmado": "Entrada reservada", "cambiado": "Cambió el evento de tu entrada",
                "cancelado": "El municipio canceló tu entrada",
                "cancelado_a_pedido": "Cancelamos tu entrada, como pediste",
                "confirmar": "Confirmá tu entrada",
                "confirmar_ultimo": "Último aviso: confirmá tu entrada",
                "desistido": "Tu entrada quedó sin efecto",
                "recordatorio": "Mañana es tu evento"},
}
# Momentos de cancelación: mismo cuerpo y misma condición (el turno o la entrada ya no están vigentes).
MOMENTOS_CANCELACION = ("cancelado", "cancelado_a_pedido")
# Momentos en los que el turno o la entrada ya no está vigente (el desistido es una cancelación con causa).
MOMENTOS_BAJA = MOMENTOS_CANCELACION + ("desistido",)
# Pedidos de confirmación: solo valen mientras siga reservado y sin confirmar.
MOMENTOS_PEDIDO = ("confirmar", "confirmar_ultimo")
# Tope por corrida, municipio, paso y circuito: la tarea corre cada 30 min y sigue donde quedó.
TOPE_POR_CORRIDA = 150


def _fecha_hora(momento: datetime) -> str:
    """«jueves 26 de noviembre a las 10:30 h»."""
    return (f"{_DIAS[momento.weekday()]} {momento.day} de {_MESES[momento.month - 1]} "
            f"a las {momento.strftime('%H:%M')} h")


def cuando(fecha: date, hora) -> str:
    """«el jueves 26 de noviembre a las 10:30 h»."""
    return f"el {_fecha_hora(datetime.combine(fecha, hora))}"


def marca_recordatorio(fecha: date) -> Optional[datetime]:
    """Valor de `recordado_en` al cambiar la fecha: si es para hoy o mañana, el aviso del cambio alcanza
    (ya dado por recordado); si es para después, vuelve a quedar pendiente."""
    return None if fecha > hoy_local() + timedelta(days=1) else datetime.now().astimezone()


async def _enviar(*, clase: str, momento: str, fila: Any, que: str, que_reservado: Optional[str],
                  lugar: Optional[str], lugar_reservado: Optional[str], url: str, recurso_id: int,
                  con_push: bool, token: Optional[str] = None) -> Optional[bool]:
    """Manda un aviso por sus canales. Devuelve False si un correo que correspondía no salió."""
    activada = bool(fila["activada"])
    if momento in ("recordatorio",) + MOMENTOS_PEDIDO and not activada:
        return None
    titulo = _TITULOS[clase][momento]
    texto_cuando = cuando(fila["fecha"], fila["hora_inicio"])
    inicio = datetime.combine(fila["fecha"], fila["hora_inicio"])

    # Concordancia: el turno → «lo»; la entrada → «la».
    pron = "lo" if clase == "turno" else "la"

    def frase(nombre: Optional[str], sitio: Optional[str]) -> str:
        sujeto = f"{nombre}, " if nombre else ""
        en_sitio = f", en {sitio}" if sitio else ""
        if momento in MOMENTOS_CANCELACION:
            final = ("Si todavía lo necesitás, podés reservar de nuevo." if clase == "turno"
                     else "La entrada ya no es válida.")
            cuerpo = f"{sujeto}{texto_cuando}. {final}"
        elif momento == "desistido":
            cuerpo = (f"{sujeto}{texto_cuando}. No {pron} confirmaste a tiempo y el lugar se liberó. "
                      f"Si todavía {pron} necesitás, podés reservar de nuevo.")
        elif momento in MOMENTOS_PEDIDO:
            from app.services.confirmacion_turnos import HORAS_VENCIMIENTO
            vence = _fecha_hora(inicio - timedelta(hours=HORAS_VENCIMIENTO))
            libera = "el turno se libera" if clase == "turno" else "la entrada se libera"
            cuerpo = (f"{sujeto}{texto_cuando}{en_sitio}. Confirma{pron} antes del {vence}: "
                      f"si no, {libera} para otro vecino.")
        else:
            cuerpo = f"{sujeto}{texto_cuando}{en_sitio}."
            if (momento == "confirmado" and activada and fila.get("confirmado_en") is None
                    and fila.get("confirmacion_pedida_en") is None):
                cuerpo += f" 48 h antes te vamos a pedir que {pron} confirmes."
        return cuerpo[0].upper() + cuerpo[1:]

    await registrar_aviso_ciudadano(
        int(fila["id_ciudadano"]), clase, titulo, frase(que, lugar)[:1000], url,
        recurso_tipo=clase, recurso_id=recurso_id)
    publica = frase(que_reservado, lugar_reservado)
    if con_push:
        await enviar_push_ciudadano(int(fila["id_ciudadano"]), titulo=titulo, cuerpo=publica[:180], url=url)

    correo = (fila["email"] or "").strip()
    if not (activada and "@" in correo):
        return None
    from app.core.urls import url_portal_vecino
    from app.services.cuenta_vecino import _municipio_branding, acepta_correos
    async with AsyncSessionLocal() as db:
        if not await acepta_correos(db, int(fila["id_ciudadano"])):  # cuenta dada de baja (mig 152)
            return None
        portal = await url_portal_vecino(db, fila["id_municipio"])
        if not portal:
            return None
        nombre_mun, logo = await _municipio_branding(db, fila["id_municipio"])
    extra = "Podés ver el detalle y cancelarlo desde el Portal del Ciudadano."
    cta_texto = "Ver mis turnos" if clase == "turno" else "Ver mis entradas"
    cta_url = f"{portal}{url}"
    if momento in MOMENTOS_BAJA:
        extra = "Podés ver tus reservas en el Portal del Ciudadano."
    elif momento in MOMENTOS_PEDIDO:
        if token:
            # La página del correo (pública, por código) muestra el detalle y confirma o cancela con un
            # botón: el link nunca confirma ni cancela solo (los antivirus de correo abren los links).
            extra = "Con el botón vas a ver el detalle y podés confirmar que vas o avisar que no vas a ir."
            cta_texto = "Confirmar o cancelar"
            cta_url = f"{portal}/confirmar/{clase}/{token}"
        else:
            # No debería pasar (el turno nace con código y el paso de pedidos se lo genera a la reserva):
            # el correo lleva a «Mis turnos» / «Mis entradas», donde también se confirma o se cancela.
            logger.warning("Pedido de confirmación sin código (%s %s): link a la lista", clase, recurso_id)
            extra = (f"Podés confirmar{pron} o cancelar{pron} desde "
                     f"{'«Mis turnos»' if clase == 'turno' else '«Mis entradas»'} del Portal del Ciudadano.")
    elif clase == "entrada":
        extra = "Para ingresar mostrá el código QR que está en «Mis entradas»."
    return await svc_email.enviar_mail_aviso_vecino(
        to=correo, nombre=fila["nombre"] or "", titulo=titulo, parrafo=html.escape(publica),
        parrafo_extra=extra, cta_texto=cta_texto, cta_url=cta_url, municipio_nombre=nombre_mun,
        municipio_logo_url=logo, id_municipio=fila["id_municipio"])


async def avisar_turno(id_turno: int, momento: str, *, con_push: bool = True) -> Optional[bool]:
    """Avisa al vecino de un turno. `con_push=False` cuando lo acaba de sacar desde la app."""
    try:
        from app.services.historia_clinica import gestion_es_salud
        from app.services.municipios.modulos import modulo_esta_habilitado
        async with AsyncSessionLocal() as db:
            f = (await db.execute(text("""
                SELECT t.id_turno, t.id_ciudadano, t.id_municipio, t.fecha, t.hora_inicio, t.estado,
                       t.token_turno, t.confirmado_en, t.confirmacion_pedida_en,
                       t.id_espacio_ubicacion, tp.nombre AS prestacion, tp.id_subarea,
                       e.nombre AS lugar, e.direccion, c.nombre, c.email,
                       COALESCE(k.activado AND k.activo, FALSE) AS activada
                  FROM turnos t
                  JOIN ciudadanos c ON c.id_ciudadano = t.id_ciudadano AND c.activo
                  LEFT JOIN ciudadano_credencial k ON k.id_ciudadano = t.id_ciudadano
                  LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
                  LEFT JOIN espacios_agenda e ON e.id_espacio = COALESCE(t.id_espacio_ubicacion, t.id_espacio)
                 WHERE t.id_turno = :i AND t.activo
            """), {"i": id_turno})).mappings().first()
            if not f or datetime.combine(f["fecha"], f["hora_inicio"]) <= ahora_local():
                return None
            # El estado puede haber cambiado entre la acción y este aviso (y un pedido de confirmación
            # no sale si el vecino confirmó en el medio).
            if f["estado"] != ("cancelado" if momento in MOMENTOS_BAJA else "reservado"):
                return None
            if momento in MOMENTOS_PEDIDO and f["confirmado_en"] is not None:
                return None
            if not await modulo_esta_habilitado(db, f["id_municipio"], "turnos"):
                return None
            salud = await gestion_es_salud(db, f["id_subarea"], f["id_espacio_ubicacion"],
                                           id_municipio=f["id_municipio"])
        lugar = ", ".join(x for x in (f["lugar"], f["direccion"]) if x) or None
        return await _enviar(
            clase="turno", momento=momento, fila=f, que=f["prestacion"],
            que_reservado=None if salud else f["prestacion"], lugar=lugar,
            lugar_reservado=(f["direccion"] or None) if salud else lugar,
            url="/turnos", recurso_id=id_turno, con_push=con_push,
            token=str(f["token_turno"]) if f["token_turno"] else None)
    except Exception as e:  # noqa: BLE001 — best-effort SIEMPRE
        logger.warning("avisar_turno(%s, %s) falló: %s", id_turno, momento, e)
        return False


_SQL_ENTRADA = """
    SELECT r.id_evento_reserva, r.id_ciudadano, r.id_municipio, r.token_reserva, r.confirmado_en,
           r.confirmacion_pedida_en, ev.nombre AS evento, ev.fecha,
           ev.hora_inicio, ev.activo AS evento_activo, er.codigo AS estado, ee.codigo AS estado_evento,
           e.nombre AS lugar, e.direccion, c.nombre, c.email,
           COALESCE(k.activado AND k.activo, FALSE) AS activada
      FROM evento_reservas r
      JOIN eventos ev ON ev.id_evento = r.id_evento
      JOIN ciudadanos c ON c.id_ciudadano = r.id_ciudadano AND c.activo
      LEFT JOIN ciudadano_credencial k ON k.id_ciudadano = r.id_ciudadano
      LEFT JOIN estado_reserva er ON er.id_estado_reserva = r.id_estado_reserva
      LEFT JOIN estado_evento ee ON ee.id_estado_evento = ev.id_estado_evento
      LEFT JOIN espacios_agenda e ON e.id_espacio = ev.id_espacio
     WHERE r.id_evento_reserva = :i AND r.activo
"""


async def avisar_entrada(id_evento_reserva: int, momento: str, *, con_push: bool = True) -> Optional[bool]:
    """Avisa al vecino de una entrada. En `cancelado` (y `cancelado_a_pedido`) vale la reserva cancelada o
    el evento suspendido."""
    try:
        from app.services.municipios.modulos import modulo_esta_habilitado
        async with AsyncSessionLocal() as db:
            f = (await db.execute(text(_SQL_ENTRADA), {"i": id_evento_reserva})).mappings().first()
            if not f or datetime.combine(f["fecha"], f["hora_inicio"]) <= ahora_local():
                return None
            evento_vigente = f["evento_activo"] and f["estado_evento"] != "cancelado"
            vigente = f["estado"] == "reservada" and evento_vigente
            if vigente == (momento in MOMENTOS_BAJA):
                return None
            if momento in MOMENTOS_PEDIDO and f["confirmado_en"] is not None:
                return None
            if not await modulo_esta_habilitado(db, f["id_municipio"], "entradas"):
                return None
        lugar = ", ".join(x for x in (f["lugar"], f["direccion"]) if x) or None
        return await _enviar(
            clase="entrada", momento=momento, fila=f, que=f["evento"], que_reservado=f["evento"],
            lugar=lugar, lugar_reservado=lugar, url="/entradas", recurso_id=id_evento_reserva,
            con_push=con_push, token=str(f["token_reserva"]) if f["token_reserva"] else None)
    except Exception as e:  # noqa: BLE001 — best-effort SIEMPRE
        logger.warning("avisar_entrada(%s, %s) falló: %s", id_evento_reserva, momento, e)
        return False


async def avisar_evento(id_evento: int, momento: str) -> None:
    """Avisa a todos los que tienen una entrada reservada (evento cambiado, cancelado o eliminado)."""
    try:
        async with AsyncSessionLocal() as db:
            ids = (await db.execute(text("""
                SELECT r.id_evento_reserva FROM evento_reservas r
                  JOIN estado_reserva er ON er.id_estado_reserva = r.id_estado_reserva
                 WHERE r.id_evento = :e AND r.activo AND er.codigo = 'reservada'
                 ORDER BY r.id_evento_reserva
            """), {"e": id_evento})).scalars().all()
    except Exception as e:  # noqa: BLE001
        logger.warning("avisar_evento(%s, %s) falló: %s", id_evento, momento, e)
        return
    for i in ids:
        await avisar_entrada(int(i), momento)


# Proceso automático de confirmación (spec §6.4). Expresiones SQL compartidas por los pasos.
_ACTIVADA = """EXISTS (SELECT 1 FROM ciudadano_credencial k
                       WHERE k.id_ciudadano = x.id_ciudadano AND k.activado AND k.activo)"""
_INICIO_TURNO = "(x.fecha + x.hora_inicio)"
_INICIO_EVENTO = "(ev.fecha + ev.hora_inicio)"
# Reservas vigentes de un evento vigente (mismo criterio que desistir_reserva y confirmar_reserva).
_RESERVA_VIGENTE = """
      FROM evento_reservas x
      JOIN eventos ev ON ev.id_evento = x.id_evento AND ev.activo
      JOIN estado_reserva er ON er.id_estado_reserva = x.id_estado_reserva AND er.codigo = 'reservada'
      LEFT JOIN estado_evento ee ON ee.id_estado_evento = ev.id_estado_evento
     WHERE x.id_municipio = :m AND x.activo AND COALESCE(ee.codigo, '') NOT IN ('cancelado', 'finalizado')"""
_TURNO_VIGENTE = """
      FROM turnos x
     WHERE x.id_municipio = :m AND x.activo AND x.estado = 'reservado'"""
# El segundo pedido es para quien recibió el primero ANTES de las 36 h: a un pedido tardío (cuenta
# activada a último momento, corrida demorada) no le sigue un «Último aviso» en la pasada siguiente.
_PEDIDO_ANTES_DEL_SEGUNDO = ("x.confirmacion_pedida_en <= ({inicio} - INTERVAL '{h} hours') "
                             "AT TIME ZONE 'America/Argentina/Buenos_Aires'")


async def procesar_confirmaciones(db: AsyncSession, id_municipio: int,
                                  ahora: Optional[datetime] = None) -> dict:
    """Una pasada del proceso automático (spec §4 y §6.4) para un municipio, en este orden:

    1. Desistir: con pedido hecho hace 12 h o más, sin confirmar, cuenta activada, que empieza en las
       próximas 24 h (y todavía no empezó) → cancelado con causa `sin_confirmar` y aviso «desistido».
    2. Pedir: sin pedido ni confirmación, cuenta activada, inicio entre 24 h y 48 h → aviso «confirmar».
       A una reserva sin código se le genera (el correo lleva a la página por código).
    3. Reiterar: con pedido, sin confirmar ni segundo pedido, cuenta activada, inicio entre 24 h y 36 h
       → «último aviso».
    4. Recordar: confirmados, para mañana, reservados antes de hoy → «recordatorio».

    Cada paso marca primero (FOR UPDATE SKIP LOCKED, tope por corrida), commitea y avisa después,
    best-effort: un correo que no sale no deshace la marca, se cuenta en `fallidos` (igual que una fila
    que no se pudo desistir, que se aísla en su savepoint). Fuera de la
    franja `VENTANA_AVISOS` no hace nada. `ahora` (hora local, naive) se inyecta en las pruebas.
    """
    # Import local: confirmacion_turnos importa `marca_recordatorio` de este módulo.
    from app.services import confirmacion_turnos as conf
    from app.services.municipios.modulos import modulo_esta_habilitado

    ahora = ahora or ahora_local()
    if ahora.tzinfo is not None:
        ahora = ahora.astimezone(TZ_MUNICIPIO).replace(tzinfo=None)
    salida: dict[str, Any] = {"pedidos": 0, "segundos": 0, "recordatorios": 0, "desistidos": 0, "fallidos": 0}
    desde, hasta = conf.VENTANA_AVISOS
    if not desde <= ahora.hour < hasta:
        return {**salida, "fuera_de_horario": True}

    con_turnos = await modulo_esta_habilitado(db, id_municipio, "turnos")
    con_entradas = await modulo_esta_habilitado(db, id_municipio, "entradas")
    ahora_z = ahora.replace(tzinfo=TZ_MUNICIPIO)
    p = {"m": id_municipio, "tope": TOPE_POR_CORRIDA, "ahora": ahora, "ahora_z": ahora_z,
         "vence": ahora + timedelta(hours=conf.HORAS_VENCIMIENTO),
         "segundo": ahora + timedelta(hours=conf.HORAS_SEGUNDO_PEDIDO),
         "pedido": ahora + timedelta(hours=conf.HORAS_PEDIDO),
         "margen": ahora_z - timedelta(hours=conf.HORAS_MARGEN),
         "manana": ahora.date() + timedelta(days=1), "hoy": ahora.date()}

    def entre(inicio: str, desde_: str, hasta_: str) -> str:
        return f"{inicio} > CAST(:{desde_} AS timestamp) AND {inicio} <= CAST(:{hasta_} AS timestamp)"

    async def ids(sql: str) -> list[int]:
        return [int(i) for i in (await db.execute(text(sql), p)).scalars().all()]

    async def avisar(turnos: list[int], entradas: list[int], momento: str) -> None:
        for i in turnos:
            salida["fallidos"] += (await avisar_turno(i, momento)) is False
        for i in entradas:
            salida["fallidos"] += (await avisar_entrada(i, momento)) is False

    async def desistir(fn, i: int) -> bool:
        """Una fila por vez, en su savepoint: si una falla, se revierte solo lo suyo, cuenta en
        `fallidos` y el paso (y los siguientes) siguen. Sin esto, una fila rota trabaría al municipio
        entero en cada corrida."""
        try:
            async with db.begin_nested():
                return await fn(db, i, id_municipio=id_municipio)
        except Exception:  # noqa: BLE001 — una fila no frena el proceso
            logger.exception("procesar_confirmaciones: no se pudo desistir %s(%s)", fn.__name__, i)
            salida["fallidos"] += 1
            return False

    # 1. Desistir. Se toman las filas y el servicio repite las condiciones en su UPDATE (CAS).
    turnos: list[int] = []
    entradas: list[int] = []
    # Con la cuenta activada, como el pedido: una cuenta sin activar nunca se desiste (spec §4.2), aunque
    # tenga un pedido marcado (los datos demo, o una cuenta que se desactivó después del pedido).
    sin_confirmar = ("x.confirmado_en IS NULL AND x.confirmacion_pedida_en IS NOT NULL "
                     "AND x.confirmacion_pedida_en <= CAST(:margen AS timestamptz) AND " + _ACTIVADA)
    if con_turnos:
        for i in await ids(f"""
                SELECT x.id_turno {_TURNO_VIGENTE} AND {sin_confirmar} AND {entre(_INICIO_TURNO, 'ahora', 'vence')}
                 ORDER BY x.fecha, x.hora_inicio, x.id_turno LIMIT :tope FOR UPDATE OF x SKIP LOCKED"""):
            if await desistir(conf.desistir_turno, i):
                turnos.append(i)
    if con_entradas:
        for i in await ids(f"""
                SELECT x.id_evento_reserva {_RESERVA_VIGENTE} AND {sin_confirmar}
                   AND {entre(_INICIO_EVENTO, 'ahora', 'vence')}
                 ORDER BY ev.fecha, ev.hora_inicio, x.id_evento_reserva LIMIT :tope FOR UPDATE OF x SKIP LOCKED"""):
            if await desistir(conf.desistir_reserva, i):
                entradas.append(i)
    await db.commit()
    salida["desistidos"] = len(turnos) + len(entradas)
    await avisar(turnos, entradas, "desistido")

    # 2. Pedir confirmación.
    sin_pedido = f"x.confirmado_en IS NULL AND x.confirmacion_pedida_en IS NULL AND {_ACTIVADA}"
    turnos = await ids(f"""
        UPDATE turnos SET confirmacion_pedida_en = CAST(:ahora_z AS timestamptz) WHERE id_turno IN (
            SELECT x.id_turno {_TURNO_VIGENTE} AND {sin_pedido} AND {entre(_INICIO_TURNO, 'vence', 'pedido')}
             ORDER BY x.fecha, x.hora_inicio, x.id_turno LIMIT :tope FOR UPDATE OF x SKIP LOCKED)
        RETURNING id_turno""") if con_turnos else []
    entradas = await ids(f"""
        UPDATE evento_reservas SET confirmacion_pedida_en = CAST(:ahora_z AS timestamptz),
                                   token_reserva = COALESCE(token_reserva, gen_random_uuid())
         WHERE id_evento_reserva IN (
            SELECT x.id_evento_reserva {_RESERVA_VIGENTE} AND {sin_pedido}
               AND {entre(_INICIO_EVENTO, 'vence', 'pedido')}
             ORDER BY ev.fecha, ev.hora_inicio, x.id_evento_reserva LIMIT :tope FOR UPDATE OF x SKIP LOCKED)
        RETURNING id_evento_reserva""") if con_entradas else []
    await db.commit()
    salida["pedidos"] = len(turnos) + len(entradas)
    await avisar(turnos, entradas, "confirmar")

    # 3. Último aviso, una sola vez.
    def reiterable(inicio: str) -> str:
        return ("x.confirmado_en IS NULL AND x.confirmacion_pedida_en IS NOT NULL "
                "AND x.confirmacion_reiterada_en IS NULL AND " + _ACTIVADA + " AND "
                + _PEDIDO_ANTES_DEL_SEGUNDO.format(inicio=inicio, h=conf.HORAS_SEGUNDO_PEDIDO))
    turnos = await ids(f"""
        UPDATE turnos SET confirmacion_reiterada_en = CAST(:ahora_z AS timestamptz) WHERE id_turno IN (
            SELECT x.id_turno {_TURNO_VIGENTE} AND {reiterable(_INICIO_TURNO)}
               AND {entre(_INICIO_TURNO, 'vence', 'segundo')}
             ORDER BY x.fecha, x.hora_inicio, x.id_turno LIMIT :tope FOR UPDATE OF x SKIP LOCKED)
        RETURNING id_turno""") if con_turnos else []
    entradas = await ids(f"""
        UPDATE evento_reservas SET confirmacion_reiterada_en = CAST(:ahora_z AS timestamptz)
         WHERE id_evento_reserva IN (
            SELECT x.id_evento_reserva {_RESERVA_VIGENTE} AND {reiterable(_INICIO_EVENTO)}
               AND {entre(_INICIO_EVENTO, 'vence', 'segundo')}
             ORDER BY ev.fecha, ev.hora_inicio, x.id_evento_reserva LIMIT :tope FOR UPDATE OF x SKIP LOCKED)
        RETURNING id_evento_reserva""") if con_entradas else []
    await db.commit()
    salida["segundos"] = len(turnos) + len(entradas)
    await avisar(turnos, entradas, "confirmar_ultimo")

    # 4. Recordatorio del día anterior, solo a lo confirmado. Lo reservado hoy no se recuerda (recién
    #    recibió el aviso de la reserva).
    recordable = ("x.confirmado_en IS NOT NULL AND x.recordado_en IS NULL AND "
                  "CAST(x.fecha_alta AT TIME ZONE 'America/Argentina/Buenos_Aires' AS date) < :hoy AND " + _ACTIVADA)
    turnos = await ids(f"""
        UPDATE turnos SET recordado_en = CAST(:ahora_z AS timestamptz) WHERE id_turno IN (
            SELECT x.id_turno {_TURNO_VIGENTE} AND x.fecha = :manana AND {recordable}
             ORDER BY x.hora_inicio, x.id_turno LIMIT :tope FOR UPDATE OF x SKIP LOCKED)
        RETURNING id_turno""") if con_turnos else []
    entradas = await ids(f"""
        UPDATE evento_reservas SET recordado_en = CAST(:ahora_z AS timestamptz) WHERE id_evento_reserva IN (
            SELECT x.id_evento_reserva {_RESERVA_VIGENTE} AND ev.fecha = :manana AND {recordable}
             ORDER BY ev.hora_inicio, x.id_evento_reserva LIMIT :tope FOR UPDATE OF x SKIP LOCKED)
        RETURNING id_evento_reserva""") if con_entradas else []
    await db.commit()
    salida["recordatorios"] = len(turnos) + len(entradas)
    await avisar(turnos, entradas, "recordatorio")

    if salida["fallidos"]:
        salida["error"] = f"{salida['fallidos']} aviso(s) sin enviar o desistimiento(s) sin hacer"
    return salida
