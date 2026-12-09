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

from app.api.routes.bi import _parse_meses, alcance_bi
from app.api.routes.bi_atencion import (
    _ESPERA_MIN, _JOIN_EVENTOS, _JOIN_TURNOS, TOLERANCIA_MIN, _where_eventos, _where_turnos,
)
from app.api.routes.bi_ejecutivo import _agregado as agregado_rec, _encuestas as encuestas_rec, _where_ej
from app.api.routes.bi_tramites import USAR_FILTROS, _agregado as agregado_tr, base_tr, sla_por_defecto
from app.core.auth import require_modulo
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
