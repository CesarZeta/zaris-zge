# -*- coding: utf-8 -*-
"""
Smoke — KPI de gestión (planes/PLAN_KPI_GESTION_DISENO.md).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_kpi_gestion.py

SOLO LOCAL. Correr con DB_BARRERA=true y con false.
  A. Fórmulas puras (services/kpi_gestion.py), sin base.
"""
import asyncio
import os
import sys

os.environ.setdefault("ENV_FILE", ".env.local")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")

from app.services.kpi_gestion import (  # noqa: E402
    MUESTRA_MINIMA, PESOS_ENTRADAS, PESOS_EVENTUALES, PESOS_TURNOS, combinar, kpi_fuente,
)

RES: list[bool] = []


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)[:500]) if not ok else ''}")


def parte_a() -> None:
    print("A. Fórmulas")
    check("pesos de la spec", PESOS_EVENTUALES == {"satisfaccion": 45, "cierre": 35, "plazo": 20}
          and PESOS_TURNOS == {"satisfaccion": 45, "cumplimiento": 35, "puntualidad": 20}
          and PESOS_ENTRADAS == {"satisfaccion": 45, "cumplimiento": 35} and MUESTRA_MINIMA == 20)

    k = kpi_fuente({"satisfaccion": (70, 100), "cierre": (80, 100), "plazo": (50, 100)}, PESOS_EVENTUALES, 100)
    check("eventuales 70/80/50 → 69.5", k["kpi"] == 69.5, k)
    check("componente con su valor, peso y conteos",
          k["componentes"]["cierre"] == {"valor": 80.0, "peso": 35.0, "num": 80, "den": 100}, k["componentes"])
    check("completo: no parcial ni muestra chica", not k["parcial"] and not k["muestra_chica"], k)

    k = kpi_fuente({"satisfaccion": (8, 10), "cumplimiento": (96, 100)}, PESOS_ENTRADAS, 100)
    check("entradas: pesos 56.25 y 43.75", k["componentes"]["satisfaccion"]["peso"] == 56.25
          and k["componentes"]["cumplimiento"]["peso"] == 43.75, k["componentes"])
    check("entradas 80/96 → 87.0", k["kpi"] == 87.0, k)

    k = kpi_fuente({"satisfaccion": (0, 0), "cierre": (80, 100), "plazo": (50, 100)}, PESOS_EVENTUALES, 100)
    check("sin respuestas: pesos repartidos 63.64 / 36.36", k["componentes"]["cierre"]["peso"] == 63.64
          and k["componentes"]["plazo"]["peso"] == 36.36 and k["componentes"]["satisfaccion"]["peso"] == 0, k["componentes"])
    check("sin respuestas: KPI 69.1 y parcial", k["kpi"] == 69.1 and k["parcial"] is True, k)
    check("sin respuestas: el componente queda sin valor", k["componentes"]["satisfaccion"]["valor"] is None)

    k = kpi_fuente({"satisfaccion": (0, 0), "cierre": (0, 0), "plazo": (0, 0)}, PESOS_EVENTUALES, 0)
    check("sin nada: KPI None, no parcial", k["kpi"] is None and k["parcial"] is False and k["volumen"] == 0, k)

    k = kpi_fuente({"satisfaccion": (1, 2), "cumplimiento": (12, 12), "puntualidad": (5, 10)}, PESOS_TURNOS, 12)
    check("12 casos: muestra chica", k["muestra_chica"] is True, k)

    fr = kpi_fuente({"satisfaccion": (80, 100), "cierre": (80, 100), "plazo": (80, 100)}, PESOS_EVENTUALES, 300)
    ft = kpi_fuente({"satisfaccion": (60, 100), "cierre": (60, 100), "plazo": (60, 100)}, PESOS_EVENTUALES, 100)
    c = combinar({"reclamos": fr, "tramites": ft})
    check("combinar 80 (300) y 60 (100) → 75.0, volumen 400", c["kpi"] == 75.0 and c["volumen"] == 400, c)
    check("combinar conserva las fuentes", c["fuentes"]["reclamos"] is fr)
    vacio = kpi_fuente({"satisfaccion": (0, 0), "cierre": (0, 0), "plazo": (0, 0)}, PESOS_EVENTUALES, 0)
    c = combinar({"reclamos": fr, "tramites": vacio})
    check("fuente con volumen 0 no pesa", c["kpi"] == 80.0 and c["volumen"] == 300 and not c["parcial"], c)
    c = combinar({"reclamos": vacio, "tramites": vacio})
    check("familia vacía: KPI None", c["kpi"] is None and c["volumen"] == 0, c)
    chica = kpi_fuente({"satisfaccion": (1, 1), "cierre": (5, 6), "plazo": (3, 5)}, PESOS_EVENTUALES, 6)
    c = combinar({"reclamos": chica, "tramites": vacio})
    check("familia con 6 casos: muestra chica", c["muestra_chica"] is True, c)
    parcial = kpi_fuente({"satisfaccion": (0, 0), "cierre": (80, 100), "plazo": (50, 100)}, PESOS_EVENTUALES, 100)
    check("familia con una fuente parcial: parcial", combinar({"reclamos": fr, "tramites": parcial})["parcial"] is True)


async def main() -> None:
    parte_a()
    print(f"\n{sum(RES)}/{len(RES)} OK")
    sys.exit(0 if all(RES) else 1)


if __name__ == "__main__":
    asyncio.run(main())
