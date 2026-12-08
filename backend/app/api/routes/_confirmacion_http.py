"""
ZARIS API — Traducción a HTTP de los errores de confirmación y cancelación de turnos y entradas.

Vive del lado de las rutas: el servicio (`services/confirmacion_turnos.py`) no importa fastapi porque
también lo llama el proceso automático, fuera de una request. No es un router: main.py no lo registra.
"""
from __future__ import annotations

from fastapi import HTTPException

from app.services.confirmacion_turnos import EstadoInvalido

# Texto para personas de cada `EstadoInvalido` (spec §6.3: «Este turno ya fue cancelado»).
_TEXTOS_ESTADO = {
    "turno": {
        "cancelado": "Este turno ya fue cancelado",
        "cumplido": "Este turno ya fue atendido",
        "ausente": "Este turno quedó registrado como ausente",
        "llamado": "Ya te llamaron para este turno: no se puede cancelar desde acá",
        "pasado": "Este turno ya pasó",
    },
    "entrada": {
        "cancelada": "Esta entrada ya fue cancelada",
        "asistio": "Esta entrada ya fue utilizada",
        "pasado": "Este evento ya empezó",
        "evento_cancelado": "El evento fue suspendido",
        "evento_finalizado": "El evento ya terminó",
    },
}


def error_estado(clase: str, e: EstadoInvalido) -> HTTPException:
    """`EstadoInvalido` → HTTP: 404 si no existe (o es de otro municipio), si no 409 con texto claro."""
    if e.estado_actual == "inexistente":
        return HTTPException(404, "Turno no encontrado" if clase == "turno" else "Reserva no encontrada")
    texto = _TEXTOS_ESTADO.get(clase, {}).get(e.estado_actual)
    if texto is None:
        texto = (f"No se puede hacer esto con el turno en estado «{e.estado_actual}»" if clase == "turno"
                 else f"No se puede hacer esto con la entrada en estado «{e.estado_actual}»")
    return HTTPException(409, texto)
