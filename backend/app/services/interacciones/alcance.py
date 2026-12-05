"""Alcance de un usuario del backoffice sobre las interacciones (Vecino 360, spec §5).

Regla: cada uno ve lo mismo que en el módulo de cada tipo, y lo demás no se nombra ni se cuenta.
Los recortes se toman de los helpers de cada módulo (no se copian): si un módulo cambia su
alcance, la línea de tiempo lo sigue sola.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

# Orden de desempate en la línea de tiempo y de los filtros en pantalla.
TIPOS: tuple[str, ...] = ("reclamo", "turno", "entrada", "tramite", "emergencia")

# Módulo que habilita cada tipo (municipio_modulo.modulo_codigo).
CODIGO_MODULO: dict[str, str] = {"reclamo": "reclamos", "turno": "turnos", "entrada": "entradas",
                                 "tramite": "tramites", "emergencia": "emergencias"}


@dataclass(frozen=True)
class Alcance:
    tipos: tuple[str, ...]                 # visibles, en el orden de TIPOS
    subarea_reclamos: Optional[int]        # None = todos
    scope_turnos: Optional[dict]           # None = todos; {"id_agente": int, "id_subarea": Optional[int]}
    subarea_emergencias: Optional[int]     # None = todas
    ve_salud: bool                         # pasa permiso_historia_clinica
    id_area_salud: Optional[int]           # área Salud del municipio, o None si no está configurada
    # "vecino": estados como los ve el vecino en la app (fase 3, spec §7.1); "backoffice": los reales.
    vista: Literal["backoffice", "vecino"] = "backoffice"


async def resolver_alcance(db: AsyncSession, user: dict, id_municipio: int) -> Alcance:
    # Imports adentro: los módulos de rutas importan servicios, y al revés armaría un ciclo.
    from app.api.routes.emergencias import _filtro_scope_subarea
    from app.api.routes.reclamos import _subarea_scope_listado
    from app.api.routes.turnos import _scope_turnos_para_usuario
    from app.core.auth import modulos_permitidos
    from app.services.historia_clinica import area_salud, permiso_historia_clinica

    modulos = set(await modulos_permitidos(db, user["id_usuario"], user["nivel_real"], id_municipio))
    visibles: set[str] = set()

    subarea_reclamos: Optional[int] = None
    if "reclamos" in modulos:
        try:
            subarea_reclamos = await _subarea_scope_listado(db, user)
            visibles.add("reclamo")
        except HTTPException as e:
            # Supervisor o Gestión sin subárea: el listado le da 403; acá el tipo no aparece.
            if e.status_code != 403:
                raise

    scope_turnos: Optional[dict] = None
    if "turnos" in modulos:
        scope_turnos = await _scope_turnos_para_usuario(db, user)
        visibles.add("turno")

    if "entradas" in modulos:
        visibles.add("entrada")
    if "tramites" in modulos:
        visibles.add("tramite")

    subarea_emergencias: Optional[int] = None
    if "emergencias" in modulos and int(user.get("nivel_acceso", 99)) <= 3:
        subarea_emergencias = await _filtro_scope_subarea(db, user)
        visibles.add("emergencia")

    # Sin motivo declarado: el super administrador queda enmascarado, como en Turnos.
    ve_salud = bool((await permiso_historia_clinica(db, user, id_municipio=id_municipio))["puede"])
    salud = await area_salud(db, id_municipio=id_municipio)

    return Alcance(
        tipos=tuple(t for t in TIPOS if t in visibles),
        subarea_reclamos=subarea_reclamos,
        scope_turnos=scope_turnos,
        subarea_emergencias=subarea_emergencias,
        ve_salud=ve_salud,
        id_area_salud=int(salud["id_area"]) if salud else None,
    )


async def alcance_vecino(db: AsyncSession, id_municipio: int) -> Alcance:
    """Alcance del vecino sobre lo suyo (portal, spec §7): todos los tipos de los módulos que el
    municipio tiene habilitados, sin recortes, con sus turnos de Salud completos."""
    from app.services.municipios.modulos import modulos_habilitados

    habilitados = await modulos_habilitados(db, id_municipio)
    return Alcance(
        tipos=tuple(t for t in TIPOS if CODIGO_MODULO[t] in habilitados),
        subarea_reclamos=None,
        scope_turnos=None,
        subarea_emergencias=None,
        ve_salud=True,
        id_area_salud=None,
        vista="vecino",
    )
