"""Línea de tiempo y resumen de una persona o empresa (spec §4).

El alcance entra ya resuelto: el backoffice lo arma con `resolver_alcance` y el portal del vecino
(fase 3) con el suyo. Dos consultas por pedido: el resumen por tipo (de donde sale también el
total con filtros) y la página.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Sequence

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.interacciones.alcance import TIPOS, Alcance
from app.services.interacciones.fuentes import COLUMNAS, FUENTES, Sujeto
from app.utils.fechas import hoy_local


def _union(alcance: Alcance, sujeto: Sujeto, tipos: Sequence[str]) -> tuple[Optional[str], dict]:
    partes, params = [], {}
    for t in TIPOS:
        if t not in tipos or t not in alcance.tipos:
            continue
        fuente = FUENTES[t](alcance, sujeto)
        if fuente is None:
            continue
        sql, p = fuente
        partes.append(f"({sql})")
        params.update(p)
    if not partes:
        return None, params
    return " UNION ALL ".join(partes), params


def _iso(v):
    return v.isoformat() if isinstance(v, datetime) else v


def _item(fila: dict, sujeto: Sujeto) -> dict:
    item = {k: _iso(fila[k]) for k in ("tipo", "id", "numero", "titulo", "estado", "color", "abierto",
                                       "sin_registrar", "enmascarado", "fecha", "fecha_alta", "fecha_cierre",
                                       "gestion", "canal", "calificacion")}
    # La empresa solo se nombra en la ficha de una persona («por Empresa X»).
    item["empresa"] = ({"id": fila["id_empresa"], "nombre": fila["empresa_nombre"]}
                       if sujeto[0] == "ciudadano" and fila["id_empresa"] is not None else None)
    item["detalle"] = ({"lugar": fila["lugar"], "atiende": fila["atiende"]}
                       if fila["tipo"] in ("turno", "entrada") and not fila["enmascarado"] else None)
    return item


async def listar_interacciones(db: AsyncSession, alcance: Alcance, sujeto: Sujeto, *, id_municipio: int,
                               tipos: Optional[Sequence[str]] = None, solo_abiertos: bool = False,
                               limit: int = 20, offset: int = 0) -> dict:
    base = {"suj": sujeto[1], "mun": id_municipio, "hoy": hoy_local()}
    # Visibles para ESTE sujeto: una empresa solo tiene reclamos y trámites (spec §4).
    visibles = [t for t in alcance.tipos if FUENTES[t](alcance, sujeto) is not None]
    resumen = {"abiertos": {t: 0 for t in visibles}, "total": 0,
               "ultimo_contacto": None, "calificacion_promedio": None}
    vacio = {"resumen": resumen, "tipos_visibles": visibles, "total": 0, "items": []}

    union_todo, p_todo = _union(alcance, sujeto, alcance.tipos)
    if union_todo is None:
        return vacio

    por_tipo = (await db.execute(text(f"""
        SELECT tipo, count(*) AS total, count(*) FILTER (WHERE abierto) AS abiertos,
               max(fecha_alta) AS ultimo, sum(calificacion) AS suma_cal, count(calificacion) AS n_cal
          FROM ({union_todo}) x GROUP BY tipo
    """), {**base, **p_todo})).mappings().all()
    suma_cal = n_cal = 0
    for f in por_tipo:
        resumen["abiertos"][f["tipo"]] = int(f["abiertos"])
        resumen["total"] += int(f["total"])
        if f["ultimo"] is not None and (resumen["ultimo_contacto"] is None or f["ultimo"] > resumen["ultimo_contacto"]):
            resumen["ultimo_contacto"] = f["ultimo"]
        suma_cal += int(f["suma_cal"] or 0)
        n_cal += int(f["n_cal"] or 0)
    resumen["ultimo_contacto"] = _iso(resumen["ultimo_contacto"])
    resumen["calificacion_promedio"] = round(suma_cal / n_cal, 1) if n_cal else None

    pedidos = [t for t in (tipos or visibles) if t in visibles]
    total = sum(int(f["abiertos"] if solo_abiertos else f["total"]) for f in por_tipo if f["tipo"] in pedidos)

    union, p = _union(alcance, sujeto, pedidos)
    items: list[dict] = []
    if union is not None and offset < total:
        donde = "WHERE abierto" if solo_abiertos else ""
        filas = (await db.execute(text(f"""
            SELECT {", ".join(COLUMNAS)} FROM ({union}) x {donde}
             ORDER BY fecha DESC NULLS LAST, tipo ASC, id DESC
             LIMIT :limit OFFSET :offset
        """), {**base, **p, "limit": limit, "offset": offset})).mappings().all()
        items = [_item(dict(f), sujeto) for f in filas]
    return {"resumen": resumen, "tipos_visibles": visibles, "total": total, "items": items}

