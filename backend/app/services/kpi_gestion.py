# -*- coding: utf-8 -*-
"""
KPI de gestión (planes/PLAN_KPI_GESTION_DISENO.md §2). Funciones puras sobre conteos: el router
`bi_kpi.py` cuenta en SQL y acá se aplican las fórmulas.

Dos KPI (César, 2026-12-07 y 2026-12-09):
  - Eventuales (reclamos y trámites): 45 % satisfacción + 35 % tasa de cierre + 20 % cumplimiento
    del plazo. Mismas cuentas que los tableros Ejecutivos.
  - Programados (turnos y entradas): 45 % satisfacción + 35 % cumplimiento del municipio + 20 %
    puntualidad. Las entradas no tienen puntualidad: su peso se reparte entre los otros dos en la
    misma proporción (56,25 % y 43,75 %).

Cada fuente calcula su KPI con su fórmula; el de la familia es el promedio de sus fuentes
ponderado por volumen (eventuales: lo ingresado; programados: lo comprometido). Un componente sin
datos (p. ej. ninguna encuesta respondida) reparte su peso entre los demás y deja la fuente
`parcial`. Menos de MUESTRA_MINIMA casos = `muestra_chica` (se muestra, en gris).
"""
from __future__ import annotations

from typing import Optional

PESOS_EVENTUALES = {"satisfaccion": 45, "cierre": 35, "plazo": 20}
PESOS_TURNOS = {"satisfaccion": 45, "cumplimiento": 35, "puntualidad": 20}
PESOS_ENTRADAS = {"satisfaccion": 45, "cumplimiento": 35}
MUESTRA_MINIMA = 20

# fuente -> (familia, pesos)
FUENTES = {
    "reclamos": ("eventuales", PESOS_EVENTUALES),
    "tramites": ("eventuales", PESOS_EVENTUALES),
    "turnos": ("programados", PESOS_TURNOS),
    "entradas": ("programados", PESOS_ENTRADAS),
}
FAMILIAS = ("eventuales", "programados")


def _chica(volumen: int) -> bool:
    return 0 < volumen < MUESTRA_MINIMA


def kpi_fuente(partes: dict[str, tuple[int, int]], pesos: dict[str, int], volumen: int) -> dict:
    """KPI de UNA fuente. `partes[componente] = (numerador, denominador)`; un componente con
    denominador 0 no tiene valor y su peso se reparte entre los que sí tienen."""
    valores: dict[str, Optional[float]] = {}
    for nombre in pesos:
        num, den = partes.get(nombre, (0, 0))
        valores[nombre] = num / den * 100 if den else None
    con_valor = {n: p for n, p in pesos.items() if valores[n] is not None}
    suma = sum(con_valor.values())
    componentes = {}
    for nombre, peso in pesos.items():
        num, den = partes.get(nombre, (0, 0))
        v = valores[nombre]
        componentes[nombre] = {
            "valor": round(v, 1) if v is not None else None,
            "peso": round(peso / suma * 100, 2) if (v is not None and suma) else 0,
            "num": int(num), "den": int(den),
        }
    # Sin volumen no hay KPI aunque algún componente tenga conteos (p. ej. turnos llamados que
    # quedaron sin desenlace: no hay nada comprometido que medir).
    kpi = round(sum(valores[n] * p for n, p in con_valor.items()) / suma, 1) if (suma and volumen) else None
    return {
        "kpi": kpi,
        "volumen": int(volumen),
        "parcial": bool(volumen) and len(con_valor) < len(pesos),
        "muestra_chica": _chica(volumen),
        "componentes": componentes,
    }


def combinar(fuentes: dict[str, dict]) -> dict:
    """KPI de una familia: promedio de los KPI de sus fuentes ponderado por volumen."""
    validas = [f for f in fuentes.values() if f["kpi"] is not None and f["volumen"] > 0]
    peso = sum(f["volumen"] for f in validas)
    volumen = sum(f["volumen"] for f in fuentes.values())
    return {
        "kpi": round(sum(f["kpi"] * f["volumen"] for f in validas) / peso, 1) if peso else None,
        "volumen": volumen,
        "parcial": any(f["parcial"] or (f["volumen"] > 0 and f["kpi"] is None) for f in fuentes.values()),
        "muestra_chica": _chica(volumen),
        "fuentes": fuentes,
    }


def promediar_gestiones(por_gestion: list[dict], total: dict) -> dict:
    """KPI de UNA fuente para varias gestiones (un área o el municipio): el promedio de los KPI de
    cada gestión ponderado por su volumen (César, 2026-12-09: así una gestión con pocos casos no
    arrastra al área con una sola encuesta). `total` es `kpi_fuente` sobre los conteos sumados:
    aporta el volumen y los componentes que se muestran, que son los totales del área."""
    validas = [g for g in por_gestion if g["kpi"] is not None and g["volumen"] > 0]
    peso = sum(g["volumen"] for g in validas)
    return {
        **total,
        "kpi": round(sum(g["kpi"] * g["volumen"] for g in validas) / peso, 1) if peso else None,
        "parcial": total["parcial"] or any(g["parcial"] or (g["volumen"] > 0 and g["kpi"] is None) for g in por_gestion),
    }
