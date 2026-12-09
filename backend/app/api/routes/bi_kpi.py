# -*- coding: utf-8 -*-
"""
ZARIS API — KPI de gestión en Datos (planes/PLAN_KPI_GESTION_DISENO.md).
Prefijo: /api/v1/bi/kpi/*

Cuenta en SQL, por fuente, lo que necesitan las fórmulas de `services/kpi_gestion.py`, reusando
los armados de consultas de cada tablero (nunca una definición copiada):
  - reclamos: `_where_ej` + `_agregado` + `_encuestas` del Ejecutivo (sin relevamientos: este
    router no lleva `clase_bi`, así que `cond_clase` queda en «reclamos»);
  - trámites: `base_tr` + su `_agregado` (Trámites — Ejecutivo);
  - turnos: `_JOIN_TURNOS` + `_where_turnos` de Atención;
  - entradas: `_JOIN_EVENTOS` + `_where_eventos` de Atención, una fila por reserva.

Programados: solo lo ya ocurrido (fecha anterior a hoy, hora local). Lo comprometido no incluye
lo que canceló el vecino, lo desistido, las cancelaciones sin causa ni los turnos pasados sin
desenlace; la falla del municipio es lo que canceló él (o, en entradas, la reserva vigente de un
evento que canceló: cancelar un evento no cancela sus reservas). Las ausencias no cuentan en contra.
Solo lectura.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.bi import _parse_meses, alcance_bi, alcance_subarea
from app.api.routes.bi_atencion import (
    _ESPERA_MIN, _JOIN_EVENTOS, _JOIN_TURNOS, TOLERANCIA_MIN, _where_eventos, _where_turnos,
)
from app.api.routes.bi_ejecutivo import (
    _agregado as agregado_rec, _encuestas as encuestas_rec, _rango_anterior, _where_ej,
)
from app.api.routes.bi_tramites import USAR_FILTROS, _agregado as agregado_tr, base_tr, sla_por_defecto
from app.core.auth import require_modulo
from app.core.database import get_db
from app.core.municipio import municipio_actual
from app.services.kpi_gestion import FAMILIAS, FUENTES, combinar, kpi_fuente, promediar_gestiones
from app.utils.fechas import hoy_local

router = APIRouter(
    prefix="/api/v1/bi/kpi",
    tags=["BI KPI de gestión"],
    # El módulo, también en el servidor (§30); alcance: todo el municipio o la gestión de quien mira.
    dependencies=[Depends(require_modulo("bi")), Depends(alcance_bi)],
)


async def filtros_kpi(
    desde: Optional[date] = Query(None), hasta: Optional[date] = Query(None),
    anio: Optional[int] = Query(None, ge=2000, le=2100), meses: Optional[str] = Query(None),
    id_area: Optional[int] = Query(None, le=2_147_483_647),
    id_subarea: Optional[int] = Query(None, le=2_147_483_647),
) -> dict:
    return {"desde": desde, "hasta": hasta, "anio": anio, "meses": _parse_meses(meses),
            "id_area": id_area, "id_subarea": id_subarea}


# Agrupaciones admitidas y su expresión en cada fuente.
GRP_GESTION = "gestion"
GRP_MES = "mes"
_CLAVE = {GRP_GESTION: "id_gestion", GRP_MES: "mes"}
_GRP = {
    "reclamos": {GRP_GESTION: "s.id_subarea AS id_gestion",
                 GRP_MES: "to_char(date_trunc('month', r.fecha_alta), 'YYYY-MM') AS mes"},
    "tramites": {GRP_GESTION: "id_gestion", GRP_MES: "to_char(date_trunc('month', dia_alta), 'YYYY-MM') AS mes"},
    "turnos": {GRP_GESTION: "s.id_subarea AS id_gestion", GRP_MES: "to_char(date_trunc('month', t.fecha), 'YYYY-MM') AS mes"},
    "entradas": {GRP_GESTION: "s.id_subarea AS id_gestion", GRP_MES: "to_char(date_trunc('month', ev.fecha), 'YYYY-MM') AS mes"},
}


def _periodo(f: dict, per: Optional[dict]) -> dict:
    """Período a contar: el de los filtros o `per` (anterior / ventana de 12 meses)."""
    src = f if per is None else per
    return {k: src.get(k) for k in ("desde", "hasta", "anio", "meses", "pares")}


def _fila(m: dict, por: tuple[str, ...], volumen: int, partes: dict) -> dict:
    out = {_CLAVE[p]: m[_CLAVE[p]] for p in por}
    out.update({"volumen": int(volumen or 0), "partes": {k: (int(a or 0), int(b or 0)) for k, (a, b) in partes.items()}})
    return out


async def _reclamos(db: AsyncSession, f: dict, mun: int, por: tuple[str, ...], p: dict) -> list[dict]:
    cond, params = _where_ej(p["desde"], p["hasta"], f["id_area"], None, None, mun,
                             anio=p["anio"], meses=p["meses"], id_subarea=f["id_subarea"], pares=p["pares"])
    grp = ", ".join(_GRP["reclamos"][x] for x in por)
    base = await agregado_rec(db, grp, len(por), cond, params)
    enc = await encuestas_rec(db, grp, len(por), cond, params)
    out = []
    for b in base:
        e = enc.get(tuple(b[_CLAVE[x]] for x in por)) or {}
        out.append(_fila(b, por, b["total"], {
            "satisfaccion": (e.get("satisfechos"), e.get("respuestas")),
            "cierre": (b["resueltos"], b["total"]),
            "plazo": (b["dentro_sla"], b["con_sla"]),
        }))
    return out


async def _tramites(db: AsyncSession, f: dict, mun: int, por: tuple[str, ...], per: Optional[dict]) -> list[dict]:
    f_tr = {**f, "id_tipo_tramite": None, "iniciador": None, "canal": None, "situacion": None}
    base, params = base_tr(f_tr, mun, await sla_por_defecto(db, mun),
                           per=USAR_FILTROS if per is None else _periodo(f, per))
    filas = await agregado_tr(db, base, params, [_GRP["tramites"][x] for x in por])
    return [_fila(b, por, b["total"], {
        "satisfaccion": (b["satisfechos"], b["respuestas"]),
        "cierre": (b["terminados"], b["total"]),
        "plazo": (b["dentro_sla"], b["con_sla"]),
    }) for b in filas]


async def _turnos(db: AsyncSession, f: dict, mun: int, por: tuple[str, ...], p: dict) -> list[dict]:
    cond, params = _where_turnos(p["desde"], p["hasta"], p["anio"], p["meses"], f["id_area"], None, None, mun,
                                 pares=p["pares"])
    cond.append("t.fecha < :kpi_hoy")
    params["kpi_hoy"] = hoy_local()
    if f["id_subarea"]:
        cond.append("s.id_subarea = :kpi_sub")
        params["kpi_sub"] = f["id_subarea"]
    grp = ", ".join(_GRP["turnos"][x] for x in por)
    r = await db.execute(text(f"""
        SELECT {grp},
               COUNT(*) FILTER (WHERE t.estado IN ('cumplido', 'ausente')
                                   OR (t.estado = 'cancelado' AND t.causa_cancelacion = 'municipio')) AS comprometido,
               COUNT(*) FILTER (WHERE t.estado = 'cancelado' AND t.causa_cancelacion = 'municipio') AS falla,
               COUNT(ll.primer_llamado) AS llamados,
               COUNT(*) FILTER (WHERE ll.primer_llamado IS NOT NULL AND {_ESPERA_MIN} <= {TOLERANCIA_MIN}) AS a_tiempo,
               COUNT(enc.clasificacion_inicial) AS respuestas,
               COUNT(*) FILTER (WHERE enc.clasificacion_inicial >= 4) AS satisfechos
          FROM turnos t {_JOIN_TURNOS}
         WHERE {' AND '.join(cond)}
         GROUP BY {', '.join(str(i + 1) for i in range(len(por)))}
    """), params)
    out = []
    for row in r.fetchall():
        m = dict(row._mapping)
        out.append(_fila(m, por, m["comprometido"], {
            "satisfaccion": (m["satisfechos"], m["respuestas"]),
            "cumplimiento": (m["comprometido"] - m["falla"], m["comprometido"]),
            "puntualidad": (m["a_tiempo"], m["llamados"]),
        }))
    return out


_VIGENTE = "er.codigo IN ('asistio', 'reservada')"
_CANC_MUNICIPIO = "(er.codigo = 'cancelada' AND rv.causa_cancelacion = 'municipio')"


async def _entradas(db: AsyncSession, f: dict, mun: int, por: tuple[str, ...], p: dict) -> list[dict]:
    cond, params = _where_eventos(p["desde"], p["hasta"], p["anio"], p["meses"], f["id_area"], None, None, mun,
                                  pares=p["pares"])
    cond += ["rv.activo = TRUE", "ev.fecha < :kpi_hoy"]
    params["kpi_hoy"] = hoy_local()
    if f["id_subarea"]:
        cond.append("s.id_subarea = :kpi_sub")
        params["kpi_sub"] = f["id_subarea"]
    grp = ", ".join(_GRP["entradas"][x] for x in por)
    r = await db.execute(text(f"""
        SELECT {grp},
               COUNT(*) FILTER (WHERE {_VIGENTE} OR {_CANC_MUNICIPIO}) AS comprometido,
               COUNT(*) FILTER (WHERE {_CANC_MUNICIPIO} OR ({_VIGENTE} AND ee.codigo = 'cancelado')) AS falla,
               COUNT(enc.clasificacion_inicial) AS respuestas,
               COUNT(*) FILTER (WHERE enc.clasificacion_inicial >= 4) AS satisfechos
          FROM evento_reservas rv
          JOIN eventos ev ON ev.id_evento = rv.id_evento
          {_JOIN_EVENTOS}
          LEFT JOIN estado_reserva er ON er.id_estado_reserva = rv.id_estado_reserva
          LEFT JOIN LATERAL (
              SELECT rp.clasificacion_inicial
                FROM encuesta_envio e LEFT JOIN encuesta_respuesta rp ON rp.id_envio = e.id_encuesta_envio
               WHERE e.id_evento_reserva = rv.id_evento_reserva AND e.activo
               ORDER BY e.id_encuesta_envio DESC LIMIT 1) enc ON TRUE
         WHERE {' AND '.join(cond)}
         GROUP BY {', '.join(str(i + 1) for i in range(len(por)))}
    """), params)
    out = []
    for row in r.fetchall():
        m = dict(row._mapping)
        out.append(_fila(m, por, m["comprometido"], {
            "satisfaccion": (m["satisfechos"], m["respuestas"]),
            "cumplimiento": (m["comprometido"] - m["falla"], m["comprometido"]),
        }))
    return out


async def conteos(db: AsyncSession, f: dict, mun: int, por: tuple[str, ...],
                  per: Optional[dict] = None) -> dict[str, list[dict]]:
    """Conteos de las cuatro fuentes agrupados por `por` (`gestion` y/o `mes`). Cada fila:
    las claves de `por` (`id_gestion`, `mes` 'YYYY-MM'), `volumen` y `partes` = {componente:
    (numerador, denominador)} con los nombres de `kpi_gestion.FUENTES`. `per` cambia el período
    (anterior o ventana de 12 meses); área y gestión salen siempre de `f`."""
    p = _periodo(f, per)
    return {
        "reclamos": await _reclamos(db, f, mun, por, p),
        "tramites": await _tramites(db, f, mun, por, per),
        "turnos": await _turnos(db, f, mun, por, p),
        "entradas": await _entradas(db, f, mun, por, p),
    }


# ── Rutas ────────────────────────────────────────────────────────────────────────────────────────

def _sumar(filas: list[dict]) -> tuple[int, dict]:
    """Suma volumen y partes de varias filas de una fuente (el total del municipio o del filtro)."""
    volumen = sum(x["volumen"] for x in filas)
    partes: dict[str, tuple[int, int]] = {}
    for x in filas:
        for k, (a, b) in x["partes"].items():
            pa, pb = partes.get(k, (0, 0))
            partes[k] = (pa + a, pb + b)
    return volumen, partes


def _familias(cn: dict[str, list[dict]], filtro=lambda fila: True) -> dict[str, dict]:
    """KPI de las dos familias sobre las filas de `cn` que pasan `filtro` (filas por gestión).
    Cada fuente: el KPI de cada gestión con sus conteos y, si hay varias (un área o el
    municipio), su promedio ponderado por volumen (César, 2026-12-09); los componentes que se
    muestran son los totales. Con una sola gestión, es exactamente su fila de /gestiones."""
    out = {}
    for fam in FAMILIAS:
        fuentes = {}
        for fuente, (familia, pesos) in FUENTES.items():
            if familia != fam:
                continue
            filas = [x for x in cn[fuente] if filtro(x)]
            volumen, partes = _sumar(filas)
            total = kpi_fuente(partes, pesos, volumen)
            gestiones = {x["id_gestion"] for x in filas}
            if len(gestiones) > 1:
                por_gestion = []
                for g in gestiones:
                    vol_g, partes_g = _sumar([x for x in filas if x["id_gestion"] == g])
                    por_gestion.append(kpi_fuente(partes_g, pesos, vol_g))
                total = promediar_gestiones(por_gestion, total)
            fuentes[fuente] = total
        out[fam] = combinar(fuentes)
    return out



def _anterior(f: dict) -> Optional[dict]:
    ant = _rango_anterior(f["desde"], f["hasta"], f["anio"], f["meses"])
    if not ant:
        return None
    # Año anterior completo: los meses elegidos eran los 12 (o ninguno).
    return {"desde": ant.get("desde"), "hasta": ant.get("hasta"), "anio": ant.get("anio"),
            "meses": None, "pares": ant.get("pares")}


@router.get("/resumen", responses={422: {"description": "Parámetros de período inválidos"}})  # marcador OpenAPI §9
async def kpi_resumen(f: dict = Depends(filtros_kpi), mun: int = Depends(municipio_actual),
                      db: AsyncSession = Depends(get_db)):
    """KPI de eventuales y de programados del filtro, con sus fuentes y componentes, y el KPI del
    período inmediatamente anterior (`anterior`, None sin filtro temporal)."""
    actual = _familias(await conteos(db, f, mun, (GRP_GESTION,)))
    anterior = None
    if (per := _anterior(f)) is not None:
        prev = _familias(await conteos(db, f, mun, (GRP_GESTION,), per))
        anterior = {fam: prev[fam]["kpi"] for fam in FAMILIAS}
    return {**actual, "anterior": anterior}


def _primero_hace_11_meses(hoy: date) -> date:
    m = hoy.year * 12 + hoy.month - 1 - 11
    return date(m // 12, m % 12 + 1, 1)


@router.get("/evolucion")
async def kpi_evolucion(f: dict = Depends(filtros_kpi), mun: int = Depends(municipio_actual),
                        db: AsyncSession = Depends(get_db)):
    """KPI por mes de los últimos 12 meses (ignora el período; respeta área y gestión). Solo los
    meses con algún dato."""
    hoy = hoy_local()
    per = {"desde": _primero_hace_11_meses(hoy), "hasta": hoy}
    cn = await conteos(db, f, mun, (GRP_GESTION, GRP_MES), per)
    meses = sorted({x["mes"] for filas in cn.values() for x in filas if x["volumen"]})
    out = []
    for mes in meses:
        fam = _familias(cn, lambda x, m=mes: x["mes"] == m)
        out.append({"mes": mes, "eventuales": fam["eventuales"]["kpi"], "programados": fam["programados"]["kpi"],
                    "fuentes": {fu: fam[FUENTES[fu][0]]["fuentes"][fu]["kpi"] for fu in FUENTES}})
    return out


async def _nombres(db: AsyncSession, mun: int, ids: set) -> dict:
    ids_ok = [int(i) for i in ids if i is not None]
    if not ids_ok:
        return {}
    r = await db.execute(text("""
        SELECT s.id_subarea, s.nombre AS subarea, a.id_area, a.nombre AS area
          FROM subarea s LEFT JOIN area a ON a.id_area = s.id_area
         WHERE s.id_municipio = :mun AND s.id_subarea = ANY(:ids)
    """), {"mun": mun, "ids": ids_ok})
    return {x.id_subarea: x for x in r.fetchall()}


@router.get("/gestiones")
async def kpi_gestiones(f: dict = Depends(filtros_kpi), mun: int = Depends(municipio_actual),
                        db: AsyncSession = Depends(get_db)):
    """Una fila por gestión con volumen en alguna familia: el KPI de cada familia con sus fuentes
    y el KPI del período anterior (`ant`). Orden: nombre de la gestión."""
    cn = await conteos(db, f, mun, (GRP_GESTION,))
    per = _anterior(f)
    cn_ant = await conteos(db, f, mun, (GRP_GESTION,), per) if per is not None else None
    ids = {x["id_gestion"] for filas in cn.values() for x in filas if x["volumen"]}
    nombres = await _nombres(db, mun, ids)
    out = []
    for g in ids:
        fam = _familias(cn, lambda x, g=g: x["id_gestion"] == g)
        ant = _familias(cn_ant, lambda x, g=g: x["id_gestion"] == g) if cn_ant is not None else None
        n = nombres.get(g)
        fila = {"id_gestion": g, "gestion": n.subarea if n else "Sin gestión",
                "id_area": n.id_area if n else None, "area": n.area if n else None}
        for nombre in FAMILIAS:
            fila[nombre] = {**fam[nombre], "ant": ant[nombre]["kpi"] if ant else None}
        out.append(fila)
    return sorted(out, key=lambda x: (x["gestion"] or "").lower())


@router.get("/catalogo/gestiones")
async def kpi_catalogo_gestiones(mun: int = Depends(municipio_actual), db: AsyncSession = Depends(get_db)):
    """Gestiones con alguna fuente del KPI, dentro del alcance. Mismo shape que el de Trámites.
    Activas: con tipo de reclamo, tipo o expediente de trámite, prestación, espacio o evento.
    Dadas de baja: solo si tienen datos (reclamos, trámites, turnos o eventos), para que se puedan
    elegir las que aparecen en la tabla de gestiones (en Datos nada desaparece)."""
    alcance = "" if (sub := alcance_subarea()) is None else f" AND s.id_subarea = {int(sub)}"
    filas = (await db.execute(text(f"""
        SELECT s.id_subarea, s.nombre AS subarea, a.id_area, a.nombre AS area
          FROM subarea s LEFT JOIN area a ON a.id_area = s.id_area
         WHERE s.id_municipio = :mun{alcance}
           AND ((s.activo AND (
                    EXISTS (SELECT 1 FROM tipo_reclamo x WHERE x.id_subarea = s.id_subarea AND x.activo)
                 OR EXISTS (SELECT 1 FROM tipo_tramite x WHERE x.id_subarea = s.id_subarea AND x.activo)
                 OR EXISTS (SELECT 1 FROM tipo_prestacion x WHERE x.id_subarea = s.id_subarea AND x.activo)
                 OR EXISTS (SELECT 1 FROM espacios_agenda x WHERE x.id_subarea = s.id_subarea AND x.activo)
                 OR EXISTS (SELECT 1 FROM eventos x WHERE x.id_subarea = s.id_subarea AND x.activo)))
             OR EXISTS (SELECT 1 FROM reclamos r JOIN tipo_reclamo x ON x.id_tipo_reclamo = r.id_tipo_reclamo
                         WHERE x.id_subarea = s.id_subarea AND r.activo AND r.id_municipio = :mun)
             OR EXISTS (SELECT 1 FROM tramite x WHERE x.id_subarea_actual = s.id_subarea AND x.activo)
             OR EXISTS (SELECT 1 FROM turnos t JOIN tipo_prestacion x ON x.id_tipo_prestacion = t.id_tipo_prestacion
                         WHERE x.id_subarea = s.id_subarea AND t.activo AND t.id_municipio = :mun)
             OR EXISTS (SELECT 1 FROM eventos x WHERE x.id_subarea = s.id_subarea AND x.activo))
         ORDER BY a.nombre NULLS LAST, s.nombre
    """), {"mun": mun})).mappings().all()
    return [dict(x) for x in filas]
