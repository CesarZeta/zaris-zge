"""
ZARIS API — Confirmación y cancelación de turnos y entradas (spec
planes/superpowers/specs/2026-12-07-confirmacion-turnos-entradas-design.md §4-§6.1, mig 149).

Un solo camino para cancelar, confirmar y desistir: lo usan el backoffice, el portal del vecino, la página
del correo y el proceso automático. «Desistido» no es un estado: es una cancelación con causa
`sin_confirmar`, así todo lo que libera el lugar o cuenta el cupo con «no cancelado» (índices de slot,
reserva vigente por vecino, conteos de cupo) lo libera solo.

Reglas:
- Ninguna función commitea ni avisa: el que llama commitea y, DESPUÉS del commit, avisa (best-effort).
- CAS de estado de la mig 95 en el mismo UPDATE: un cumplir, acreditar o cancelar concurrente no queda
  pisado. Las reservas además toman la fila con FOR UPDATE (se necesita el estado previo para la
  auditoría de Agenda).
- `motivo_cancelacion` es INTERNO (≤ 500): nunca sale en avisos, correos, el portal ni las rutas públicas
  por código. Tampoco va a la auditoría de Agenda.
- Desistir exige, en el mismo UPDATE, que siga reservado, sin confirmar Y con el pedido hecho: una
  reprogramación concurrente pone el pedido en NULL (`campos_al_reprogramar`) y así no se desiste lo
  que se acaba de mover; una cuenta sin activar nunca tiene pedido y nunca se desiste.
- `EstadoInvalido.estado_actual` es el estado de la fila (`cumplido`, `asistio`, …) o uno de estos:
  `inexistente` (no está o está dada de baja), `pasado` (ya empezó; solo al confirmar) y
  `evento_cancelado` / `evento_finalizado` (confirmar una entrada de un evento suspendido o terminado).
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Mapping, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.agenda import lookup_estado_reserva, registrar_audit
from app.services.avisos_turnos import marca_recordatorio
from app.utils.fechas import TZ_MUNICIPIO, ahora_local

# Plazos (spec §4.1 y §4.7), en horas antes del inicio salvo el margen, que se cuenta desde el pedido.
HORAS_PEDIDO = 48
HORAS_SEGUNDO_PEDIDO = 36
HORAS_VENCIMIENTO = 24
HORAS_MARGEN = 12
# El proceso automático solo actúa entre estas horas locales (ni pide ni desiste fuera de la franja).
VENTANA_AVISOS = (8, 22)

CAUSAS = ("vecino", "municipio", "sin_confirmar")
CAUSAS_BACKOFFICE = ("vecino", "municipio")
MOTIVO_MAX = 500

ESTADOS_TURNO_CONFIRMABLES = ("reservado", "llamado")


class EstadoInvalido(Exception):
    """La operación no corresponde al estado actual del turno o la reserva (el que llama responde 409)."""

    def __init__(self, estado_actual: str):
        super().__init__(f"Estado actual: {estado_actual}")
        self.estado_actual = estado_actual


# ─── Plazos ──────────────────────────────────────────────────────────────────

def _con_zona(momento: datetime) -> datetime:
    """Los inicios se arman con fecha + hora local (naive): se les pone la zona del municipio para que
    el valor que se guarda en un TIMESTAMPTZ sea el instante correcto."""
    return momento.replace(tzinfo=TZ_MUNICIPIO) if momento.tzinfo is None else momento


def confirmado_al_reservar(inicio: datetime, ahora: datetime) -> Optional[datetime]:
    """Valor de `confirmado_en` al reservar (spec §4.3): si faltan menos de 48 h, reservar es confirmar
    (`ahora`, con la zona del municipio si vino naive); si no, queda pendiente (None)."""
    ahora_z = _con_zona(ahora)
    if _con_zona(inicio) - ahora_z < timedelta(hours=HORAS_PEDIDO):
        return ahora_z
    return None


def campos_al_reprogramar(inicio: datetime, ahora: datetime) -> dict[str, Any]:
    """Columnas a escribir cuando el municipio cambia el día o la hora (spec §4.3): la confirmación y
    los pedidos vuelven a empezar con el inicio nuevo, y el recordatorio sigue `marca_recordatorio`."""
    return {
        "confirmado_en": confirmado_al_reservar(inicio, ahora),
        "confirmacion_pedida_en": None,
        "confirmacion_reiterada_en": None,
        "recordado_en": marca_recordatorio(inicio.date()),
    }


def vence_confirmacion(inicio: datetime, confirmacion_pedida_en: Optional[datetime],
                       confirmado_en: Optional[datetime], *, vigente: bool = True) -> Optional[datetime]:
    """Hasta cuándo puede confirmar (spec §4.1): inicio − 24 h, solo si se le pidió, no confirmó y sigue
    vigente (reservado o llamado; reservada). Lo cancelado o cerrado ya no vence."""
    if not vigente or confirmacion_pedida_en is None or confirmado_en is not None:
        return None
    return _con_zona(inicio) - timedelta(hours=HORAS_VENCIMIENTO)


def sql_pide_confirmacion(col_ciudadano: str) -> str:
    """Expresión SQL (va en el mismo SELECT, sin N+1): el vecino tiene la cuenta activada, así que se le
    pide confirmación (spec §4.2). Si es FALSE, el turno o la entrada «No requiere» confirmación."""
    return (f"EXISTS (SELECT 1 FROM ciudadano_credencial k WHERE k.id_ciudadano = {col_ciudadano} "
            f"AND k.activado AND k.activo) AS pide_confirmacion")


def datos_confirmacion(fila: Mapping[str, Any], inicio: datetime, *, vigente: bool,
                       backoffice: bool) -> dict[str, Any]:
    """Campos de confirmación de las salidas (backoffice, portal y página del correo), calculados en un
    solo lugar. `backoffice` suma `motivo_cancelacion` (interno, spec §5: NUNCA sale por el portal ni por
    las rutas públicas por código) y `pide_confirmacion` (la fila lo trae de `sql_pide_confirmacion`)."""
    out: dict[str, Any] = {
        "confirmacion_pedida_en": fila.get("confirmacion_pedida_en"),
        "confirmado_en": fila.get("confirmado_en"),
        "vence_confirmacion": vence_confirmacion(inicio, fila.get("confirmacion_pedida_en"),
                                                 fila.get("confirmado_en"), vigente=vigente),
        "causa_cancelacion": fila.get("causa_cancelacion"),
    }
    if backoffice:
        out["motivo_cancelacion"] = fila.get("motivo_cancelacion")
        out["pide_confirmacion"] = bool(fila.get("pide_confirmacion"))
    return out


def confirmacion_turno(fila: Mapping[str, Any], *, backoffice: bool) -> dict[str, Any]:
    """`datos_confirmacion` de un turno: la fila trae `fecha`, `hora_inicio` y `estado`."""
    return datos_confirmacion(fila, datetime.combine(fila["fecha"], fila["hora_inicio"]),
                              vigente=fila["estado"] in ESTADOS_TURNO_CONFIRMABLES, backoffice=backoffice)


def confirmacion_reserva(fila: Mapping[str, Any], fecha_evento, hora_inicio_evento, *,
                         backoffice: bool) -> dict[str, Any]:
    """`datos_confirmacion` de una reserva: la fila trae `estado_codigo` (y, si la consulta lo suma,
    `estado_evento`); el inicio es el del evento. La reserva de un evento suspendido no es vigente:
    no se ofrece confirmarla (confirmar_reserva la rechaza con 409)."""
    vigente = fila.get("estado_codigo") == "reservada" and fila.get("estado_evento") != "cancelado"
    return datos_confirmacion(fila, datetime.combine(fecha_evento, hora_inicio_evento),
                              vigente=vigente, backoffice=backoffice)


# ─── Validaciones ────────────────────────────────────────────────────────────

def _validar_causa(causa: str) -> None:
    if causa not in CAUSAS:
        raise ValueError(f"Causa de cancelación inválida: {causa!r}")


def _motivo(motivo: Optional[str]) -> Optional[str]:
    """Recortado a 500; vacío o solo espacios → NULL."""
    m = (motivo or "").strip()[:MOTIVO_MAX].strip()
    return m or None


async def _ids_reserva(db: AsyncSession, codigos: tuple[str, ...]) -> list[int]:
    ids = []
    for codigo in codigos:
        i = await lookup_estado_reserva(db, codigo)
        if not i:
            raise RuntimeError(f"Falta seed de estado_reserva (codigo='{codigo}')")
        ids.append(int(i))
    return ids


async def _liberar_ocupacion(db: AsyncSession, id_ocupacion: Optional[int], uid: Optional[int]) -> None:
    """Soft-delete de la ocupación espejo del turno: libera la grilla de Agenda."""
    if id_ocupacion:
        await db.execute(text("""
            UPDATE ocupaciones
               SET activo = FALSE, fecha_modificacion = NOW(),
                   id_usuario_modificacion = COALESCE(CAST(:uid AS integer), id_usuario_modificacion)
             WHERE id_ocupacion = :io
        """), {"io": int(id_ocupacion), "uid": uid})


# Filtro de municipio sobre la fila raíz (defensa en profundidad, CLAUDE.md §10): si quien llama pasa
# `id_municipio`, una fila de otro municipio es «inexistente». Sin él, solo cuenta la barrera de la sesión.
_DEL_MUNICIPIO = "(CAST(:mun AS integer) IS NULL OR {t}id_municipio = CAST(:mun AS integer))"


def _del_municipio(alias: str = "") -> str:
    return _DEL_MUNICIPIO.format(t=f"{alias}." if alias else "")


async def _estado_turno(db: AsyncSession, id_turno: int, id_municipio: Optional[int]) -> str:
    estado = await db.scalar(text(
        f"SELECT estado FROM turnos WHERE id_turno = :id AND activo = TRUE AND {_del_municipio()}"
    ), {"id": id_turno, "mun": id_municipio})
    return estado or "inexistente"


# ─── Turnos ──────────────────────────────────────────────────────────────────

async def cancelar_turno(
    db: AsyncSession, id_turno: int, *, causa: str, motivo: Optional[str], uid: Optional[int],
    desde_estados: tuple[str, ...] = ("reservado",), id_municipio: Optional[int] = None,
) -> bool:
    """Cancela el turno y libera su ocupación espejo. True si lo canceló, False si ya estaba cancelado;
    EstadoInvalido si está en un estado que no figura en `desde_estados` (el backoffice pasa
    ("reservado", "llamado"); el portal y la página del correo, el valor por defecto)."""
    _validar_causa(causa)
    desde = [e for e in desde_estados if e != "cancelado"]
    if not desde:
        raise ValueError("desde_estados vacío")
    fila = (await db.execute(text(f"""
        UPDATE turnos
           SET estado = 'cancelado', causa_cancelacion = :causa, motivo_cancelacion = :motivo,
               cancelado_en = NOW(), fecha_modificacion = NOW(),
               id_usuario_modificacion = COALESCE(CAST(:uid AS integer), id_usuario_modificacion)
         WHERE id_turno = :id AND activo = TRUE AND estado = ANY(CAST(:desde AS varchar[]))
           AND {_del_municipio()}
     RETURNING id_ocupacion
    """), {"id": id_turno, "causa": causa, "motivo": _motivo(motivo), "uid": uid, "desde": desde,
           "mun": id_municipio})).first()
    if fila is None:
        estado = await _estado_turno(db, id_turno, id_municipio)
        if estado == "cancelado":
            return False
        raise EstadoInvalido(estado)
    await _liberar_ocupacion(db, fila.id_ocupacion, uid)
    return True


async def confirmar_turno(
    db: AsyncSession, id_turno: int, *, uid: Optional[int], id_municipio: Optional[int] = None,
) -> bool:
    """Marca que el vecino va a ir. True si lo confirmó, False si ya estaba confirmado; EstadoInvalido si
    no está reservado o llamado, o si ya pasó el inicio (`pasado`)."""
    ahora = ahora_local()
    res = await db.execute(text(f"""
        UPDATE turnos
           SET confirmado_en = NOW(), fecha_modificacion = NOW(),
               id_usuario_modificacion = COALESCE(CAST(:uid AS integer), id_usuario_modificacion)
         WHERE id_turno = :id AND activo = TRUE AND estado IN ('reservado', 'llamado')
           AND confirmado_en IS NULL AND (fecha + hora_inicio) > CAST(:ahora AS timestamp)
           AND {_del_municipio()}
    """), {"id": id_turno, "uid": uid, "ahora": ahora, "mun": id_municipio})
    if res.rowcount:
        return True
    fila = (await db.execute(text(f"""
        SELECT estado, confirmado_en FROM turnos WHERE id_turno = :id AND activo = TRUE AND {_del_municipio()}
    """), {"id": id_turno, "mun": id_municipio})).first()
    if fila is None:
        raise EstadoInvalido("inexistente")
    if fila.estado not in ESTADOS_TURNO_CONFIRMABLES:
        raise EstadoInvalido(fila.estado)
    if fila.confirmado_en is not None:
        return False
    raise EstadoInvalido("pasado")


async def desistir_turno(db: AsyncSession, id_turno: int, *, id_municipio: Optional[int] = None) -> bool:
    """Cancela con causa `sin_confirmar` y libera el lugar, SOLO si sigue reservado, sin confirmar y con
    el pedido hecho (todo en el mismo UPDATE). False si algo cambió: se confirmó, se llamó, se cumplió,
    se canceló o se reprogramó un instante antes."""
    fila = (await db.execute(text(f"""
        UPDATE turnos
           SET estado = 'cancelado', causa_cancelacion = 'sin_confirmar', motivo_cancelacion = NULL,
               cancelado_en = NOW(), fecha_modificacion = NOW()
         WHERE id_turno = :id AND activo = TRUE AND estado = 'reservado'
           AND confirmado_en IS NULL AND confirmacion_pedida_en IS NOT NULL AND {_del_municipio()}
     RETURNING id_ocupacion
    """), {"id": id_turno, "mun": id_municipio})).first()
    if fila is None:
        return False
    await _liberar_ocupacion(db, fila.id_ocupacion, None)
    return True


# ─── Reservas de eventos (entradas) ─────────────────────────────────────────

async def cancelar_reserva(
    db: AsyncSession, id_evento_reserva: int, *, causa: str, motivo: Optional[str], uid: Optional[int],
    desde_codigos: tuple[str, ...] = ("reservada",), origen: Optional[str] = None,
    id_municipio: Optional[int] = None,
) -> bool:
    """Cancela la reserva (libera el cupo: se cuenta con «no cancelada») y deja el registro en la
    auditoría de Agenda. True si la canceló, False si ya estaba cancelada; EstadoInvalido si su estado no
    figura en `desde_codigos`. `origen` (`app_vecinos`, `autoservicio_publico`, …) va a la auditoría."""
    _validar_causa(causa)
    desde = tuple(c for c in desde_codigos if c != "cancelada")
    if not desde:
        raise ValueError("desde_codigos vacío")
    id_cancelada, = await _ids_reserva(db, ("cancelada",))
    previa = (await db.execute(text(f"""
        SELECT r.id_estado_reserva, er.codigo, r.id_municipio
          FROM evento_reservas r
          JOIN estado_reserva er ON er.id_estado_reserva = r.id_estado_reserva
         WHERE r.id_evento_reserva = :i AND r.activo = TRUE AND {_del_municipio("r")}
           FOR UPDATE OF r
    """), {"i": id_evento_reserva, "mun": id_municipio})).first()
    if previa is None:
        raise EstadoInvalido("inexistente")
    if previa.codigo == "cancelada":
        return False
    if previa.codigo not in desde:
        raise EstadoInvalido(previa.codigo)
    # CAS de estado (mig 95), aunque la fila ya está tomada: el WHERE repite el estado leído.
    res = await db.execute(text("""
        UPDATE evento_reservas
           SET id_estado_reserva = :canc, causa_cancelacion = :causa, motivo_cancelacion = :motivo,
               cancelado_en = NOW(), fecha_modificacion = NOW(),
               id_usuario_modificacion = COALESCE(CAST(:uid AS integer), id_usuario_modificacion)
         WHERE id_evento_reserva = :i AND id_estado_reserva = :prev
    """), {"i": id_evento_reserva, "canc": id_cancelada, "causa": causa, "motivo": _motivo(motivo),
           "uid": uid, "prev": previa.id_estado_reserva})
    if not res.rowcount:
        raise EstadoInvalido(previa.codigo)
    nuevos: dict[str, Any] = {"estado_codigo": "cancelada", "causa": causa}
    if origen:
        nuevos["origen"] = origen
    await registrar_audit(db, uid, "reserva", id_evento_reserva, "cancelar",
                          {"estado_codigo": previa.codigo}, nuevos, id_municipio=previa.id_municipio)
    return True


async def confirmar_reserva(
    db: AsyncSession, id_evento_reserva: int, *, uid: Optional[int], origen: Optional[str] = None,
    id_municipio: Optional[int] = None,
) -> bool:
    """Marca que el vecino va a ir. True si la confirmó, False si ya estaba confirmada; EstadoInvalido si
    no está `reservada`, si el evento está cancelado o finalizado, o si ya empezó (`pasado`)."""
    previa = (await db.execute(text(f"""
        SELECT er.codigo, r.confirmado_en, r.id_municipio, ee.codigo AS estado_evento,
               (e.fecha + e.hora_inicio) <= CAST(:ahora AS timestamp) AS pasado
          FROM evento_reservas r
          JOIN estado_reserva er ON er.id_estado_reserva = r.id_estado_reserva
          JOIN eventos e ON e.id_evento = r.id_evento
          LEFT JOIN estado_evento ee ON ee.id_estado_evento = e.id_estado_evento
         WHERE r.id_evento_reserva = :i AND r.activo = TRUE AND {_del_municipio("r")}
           FOR UPDATE OF r
    """), {"i": id_evento_reserva, "ahora": ahora_local(), "mun": id_municipio})).first()
    if previa is None:
        raise EstadoInvalido("inexistente")
    if previa.codigo != "reservada":
        raise EstadoInvalido(previa.codigo)
    if previa.estado_evento in ("cancelado", "finalizado"):
        raise EstadoInvalido(f"evento_{previa.estado_evento}")
    if previa.confirmado_en is not None:
        return False
    if previa.pasado:
        raise EstadoInvalido("pasado")
    id_reservada, = await _ids_reserva(db, ("reservada",))
    res = await db.execute(text("""
        UPDATE evento_reservas
           SET confirmado_en = NOW(), fecha_modificacion = NOW(),
               id_usuario_modificacion = COALESCE(CAST(:uid AS integer), id_usuario_modificacion)
         WHERE id_evento_reserva = :i AND id_estado_reserva = :res AND confirmado_en IS NULL
    """), {"i": id_evento_reserva, "uid": uid, "res": id_reservada})
    if not res.rowcount:
        return False
    nuevos: dict[str, Any] = {"confirmada": True}
    if origen:
        nuevos["origen"] = origen
    await registrar_audit(db, uid, "reserva", id_evento_reserva, "modificar",
                          {"confirmada": False}, nuevos, id_municipio=previa.id_municipio)
    return True


async def desistir_reserva(
    db: AsyncSession, id_evento_reserva: int, *, id_municipio: Optional[int] = None,
) -> bool:
    """Cancela con causa `sin_confirmar` (libera el cupo), SOLO si sigue `reservada`, sin confirmar, con
    el pedido hecho y con el evento vigente (todo en el mismo UPDATE). False si algo cambió."""
    id_cancelada, id_reservada = await _ids_reserva(db, ("cancelada", "reservada"))
    # Mismo join a estado_evento que confirmar_reserva: LEFT JOIN, y un evento sin estado cuenta como vigente.
    fila = (await db.execute(text(f"""
        UPDATE evento_reservas r
           SET id_estado_reserva = :canc, causa_cancelacion = 'sin_confirmar', motivo_cancelacion = NULL,
               cancelado_en = NOW(), fecha_modificacion = NOW()
          FROM eventos e
          LEFT JOIN estado_evento ee ON ee.id_estado_evento = e.id_estado_evento
         WHERE r.id_evento_reserva = :i AND r.activo = TRUE AND r.id_estado_reserva = :res
           AND r.confirmado_en IS NULL AND r.confirmacion_pedida_en IS NOT NULL AND {_del_municipio("r")}
           AND e.id_evento = r.id_evento AND e.activo = TRUE
           AND COALESCE(ee.codigo, '') NOT IN ('cancelado', 'finalizado')
     RETURNING r.id_municipio
    """), {"i": id_evento_reserva, "canc": id_cancelada, "res": id_reservada, "mun": id_municipio})).first()
    if fila is None:
        return False
    await registrar_audit(db, None, "reserva", id_evento_reserva, "cancelar",
                          {"estado_codigo": "reservada"},
                          {"estado_codigo": "cancelada", "causa": "sin_confirmar", "origen": "proceso_automatico"},
                          id_municipio=fila.id_municipio)
    return True
