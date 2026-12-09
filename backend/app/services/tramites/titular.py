"""
Titular de los trámites del portal (trámites de empresa, spec 2026-12-09 §5.1).

Cada ruta de `/publico/tramites` resuelve primero a nombre de quién actúa el vecino del token:
él mismo (sin `empresa`) o una empresa que representa (`empresa=<id>`). Una empresa que no
representa (sin vinculación activa, empresa dada de baja o de otro municipio) responde 404, igual
que lo inexistente. El rol sale de `tipo_representacion.puede_actuar` de sus vinculaciones ACTIVAS:
una vieja inactiva no cuenta, ni su validación.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

MSG_EMPRESA_NO_ENCONTRADA = "Empresa no encontrada"
MSG_SOLO_LECTURA = "Tu representación no te permite actuar en nombre de esta empresa."
MSG_REPRESENTACION_PORTAL = (
    "Para iniciar este trámite a nombre de la empresa, tu representación tiene que estar validada en el "
    "municipio. Acercate con el estatuto o el poder."
)


@dataclass(frozen=True)
class Titular:
    tipo: Literal["ciudadano", "empresa"]
    id: int                        # id_ciudadano o id_empresa
    id_ciudadano: int              # siempre el del token
    actua: bool                    # ciudadano: True; empresa: alguna vinculación activa con puede_actuar
    representacion_validada: bool  # empresa: alguna vinculación activa que actúa y está validada


async def resolver_titular(db: AsyncSession, *, id_ciudadano: int, id_municipio: int,
                           empresa: Optional[int]) -> Titular:
    if empresa is None:
        return Titular("ciudadano", id_ciudadano, id_ciudadano, True, False)
    filas = (await db.execute(
        text("""
            SELECT tr.puede_actuar,
                   EXISTS (SELECT 1 FROM ciudadano_empresa_validacion v
                            WHERE v.id_ciudadano_empresa = ce.id AND v.activo) AS validada
              FROM ciudadano_empresa ce
              JOIN empresas e ON e.id_empresa = ce.id_empresa AND e.activo AND e.id_municipio = :m
              JOIN tipo_representacion tr ON tr.id = ce.id_tipo_representacion
             WHERE ce.id_ciudadano = :c AND ce.id_empresa = :e AND ce.activo AND ce.id_municipio = :m
        """),
        {"c": id_ciudadano, "e": empresa, "m": id_municipio},
    )).mappings().all()
    if not filas:
        raise HTTPException(404, MSG_EMPRESA_NO_ENCONTRADA)
    actua = any(f["puede_actuar"] for f in filas)
    validada = any(f["puede_actuar"] and f["validada"] for f in filas)
    return Titular("empresa", empresa, id_ciudadano, actua, validada)


def exigir_actuar(t: Titular) -> None:
    if not t.actua:
        raise HTTPException(403, MSG_SOLO_LECTURA)


def motivo_no_puede_representar(tipo: dict, t: Titular) -> Optional[str]:
    """Por qué este titular no puede actuar en un trámite de este tipo (o None)."""
    if t.tipo != "empresa":
        return None
    if not t.actua:
        return MSG_SOLO_LECTURA
    if tipo.get("exige_representacion_validada") and not t.representacion_validada:
        return MSG_REPRESENTACION_PORTAL
    return None


def exigir_representacion_para_tipo(tipo: dict, t: Titular) -> None:
    motivo = motivo_no_puede_representar(tipo, t)
    if motivo == MSG_SOLO_LECTURA:
        raise HTTPException(403, motivo)
    if motivo:
        raise HTTPException(422, motivo)
