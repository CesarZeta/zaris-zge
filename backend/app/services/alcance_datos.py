# -*- coding: utf-8 -*-
"""
Quién ve Datos y Encuestas, y de qué alcance (César, 2026-12-05; Vecino 360, fase 4a; spec §8.1b).

| Quién                                              | Datos              | Encuestas          |
|----------------------------------------------------|--------------------|--------------------|
| Administrador (nivel 1) y super                    | todo el municipio  | todo el municipio  |
| Jerárquico: nivel 2 con `usuarios.es_jerarquico`   | todo el municipio  | todo el municipio  |
| Supervisor (nivel 2) sin el tilde                  | solo su gestión    | no                 |
| Atención, Gestión y Consultor (3, 4, 5)            | no                 | no                 |

- La gestión es la de la ficha de AGENTE (`agentes.id_subarea`), la misma que usan Reclamos y OT
  (CLAUDE.md §3), nunca `usuarios.id_subarea`.
- Cualquier otra cuenta que llegue a Datos (un permiso individual del módulo) también queda
  recortada a su gestión: el recorte es la regla, ver todo es la excepción.
- Sin gestión en su ficha, una cuenta recortada no ve Datos (403 con un texto accionable).
- El tilde solo vale para el nivel 2 (`es_jerarquico_efectivo`).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

NIVEL_SUPERVISOR = 2
# Módulos que el tilde «Jerárquico» le suma a un supervisor (además de su nivel).
MODULOS_JERARQUICO = ("bi", "encuestas")

SIN_GESTION = ("Tu cuenta no tiene una gestión asignada en su ficha de agente, así que no hay datos "
               "para mostrarte. Pedile a un administrador que la configure desde Maestros → Agentes.")
SOLO_JERARQUICOS = "Encuestas es solo para administradores y supervisores jerárquicos."
SOLO_SUPERVISOR = "Solo una cuenta de supervisor puede ser jerárquica."


def es_jerarquico_efectivo(nivel_real: int, marca: Optional[bool]) -> bool:
    return nivel_real == NIVEL_SUPERVISOR and bool(marca)


async def jerarquicos(db: AsyncSession, ids: list[int]) -> set[int]:
    """De un lote de cuentas, las que tienen el tilde (sin mirar el nivel)."""
    if not ids:
        return set()
    filas = (await db.execute(text(
        "SELECT id_usuario FROM usuarios WHERE es_jerarquico AND id_usuario = ANY(:ids)"),
        {"ids": ids})).fetchall()
    return {f.id_usuario for f in filas}


async def ve_todo_el_municipio(db: AsyncSession, user: dict) -> bool:
    """Administrador (nivel efectivo 1, incluye al super) o supervisor jerárquico."""
    if user.get("nivel_acceso") == 1:
        return True
    if user.get("nivel_real") != NIVEL_SUPERVISOR:
        return False
    return user["id_usuario"] in await jerarquicos(db, [user["id_usuario"]])


@dataclass
class AlcanceDatos:
    todo_municipio: bool
    id_subarea: Optional[int] = None
    subarea: Optional[str] = None
    id_area: Optional[int] = None
    area: Optional[str] = None

    def dict(self) -> dict:
        return asdict(self)


async def alcance_datos(db: AsyncSession, user: dict, id_municipio: int) -> AlcanceDatos:
    """Alcance de Datos para la cuenta. Recortada sin gestión → 403 (fail-closed)."""
    if await ve_todo_el_municipio(db, user):
        return AlcanceDatos(todo_municipio=True)
    fila = (await db.execute(text("""
        SELECT s.id_subarea, s.nombre AS subarea, a.id_area, a.nombre AS area
          FROM agentes ag
          JOIN subarea s ON s.id_subarea = ag.id_subarea
          LEFT JOIN area a ON a.id_area = s.id_area
         WHERE ag.id_usuario = :uid AND ag.activo = TRUE AND ag.id_municipio = :m
         ORDER BY ag.id_agente LIMIT 1
    """), {"uid": user["id_usuario"], "m": id_municipio})).mappings().first()
    if not fila:
        raise HTTPException(status_code=403, detail=SIN_GESTION)
    return AlcanceDatos(todo_municipio=False, **dict(fila))


async def exigir_encuestas(db: AsyncSession, user: dict) -> None:
    """Encuestas: administrador o jerárquico (además del módulo, que lo mira el router)."""
    if not await ve_todo_el_municipio(db, user):
        raise HTTPException(status_code=403, detail=SOLO_JERARQUICOS)
