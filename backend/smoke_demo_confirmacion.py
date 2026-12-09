# -*- coding: utf-8 -*-
"""Smoke de los datos demo de confirmacion/causas (turnos y entradas, 2026-12-07).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_demo_confirmacion.py

In-process contra la DB LOCAL. 1) Genera 7 dias de atencion demo con semilla fija en una
ventana sin datos demo y verifica el generador (cada causa aparece, ningun `sin_confirmar`
tiene `confirmado_en`, `ciudadano_aviso` no crece). 2) Corre la pasada unica
`modo=completar_confirmacion` en dry-run (no escribe) y aplicada, y verifica que es
idempotente. 3) Un `modo` desconocido da 422 (un deploy viejo no debe correr 'poblar').
"""
from __future__ import annotations

import asyncio
import os
import random
import sys
from datetime import UTC, date, datetime, timedelta

import httpx
from sqlalchemy import text

os.environ.setdefault("ENV_FILE", ".env.local")

from app.core.config import settings  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402
from app.services import demo_atencion, demo_datos  # noqa: E402

OK = FAIL = 0
BASE = "/api/v1/demo/poblar"


def check(nombre: str, cond: bool, detalle: str = "") -> None:
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  PASS  {nombre}")
    else:
        FAIL += 1
        print(f"  FAIL  {nombre}  {detalle}")


async def q(sql: str, **p):
    async with SesionSistema() as db:
        return (await db.execute(text(sql), p)).fetchall()


async def estado(uid: int, mun: int, d0: date | None = None, d1: date | None = None) -> dict:
    ventana = "AND fecha BETWEEN :d0 AND :d1" if d0 else ""
    ventana_e = "AND e.fecha BETWEEN :d0 AND :d1" if d0 else ""
    p = {"u": uid, "m": mun, **({"d0": d0, "d1": d1} if d0 else {})}
    out = {}
    for tabla, sql in (
        ("t", f"""SELECT causa_cancelacion c, COUNT(*) n,
                  COUNT(*) FILTER (WHERE confirmado_en IS NOT NULL) conf,
                  COUNT(*) FILTER (WHERE confirmacion_pedida_en IS NOT NULL) ped,
                  COUNT(*) FILTER (WHERE cancelado_en IS NOT NULL) canc
                  FROM turnos WHERE id_usuario_alta=:u AND id_municipio=:m {ventana} GROUP BY 1"""),
        ("r", f"""SELECT rv.causa_cancelacion c, COUNT(*) n,
                  COUNT(*) FILTER (WHERE rv.confirmado_en IS NOT NULL) conf,
                  COUNT(*) FILTER (WHERE rv.confirmacion_pedida_en IS NOT NULL) ped,
                  COUNT(*) FILTER (WHERE rv.cancelado_en IS NOT NULL) canc
                  FROM evento_reservas rv JOIN eventos e ON e.id_evento=rv.id_evento
                  WHERE rv.id_usuario_alta=:u AND rv.id_municipio=:m {ventana_e} GROUP BY 1"""),
    ):
        out[tabla] = {(f.c or "-"): (f.n, f.conf, f.ped, f.canc) for f in await q(sql, **p)}
    return out


async def correr(c: httpx.AsyncClient, H: dict, body: dict) -> dict:
    r = await c.post(BASE, json=body, headers=H)
    assert r.status_code == 202, (r.status_code, r.text[:200])
    j = (await c.get(f"{BASE}/{r.json()['id_corrida']}", headers=H)).json()
    assert j["estado"] == "ok", j
    return j["resultado"]


def historias_sin_pedido_pendiente() -> None:
    """La historia de UNA fila no cancelada nunca queda «pedido sin confirmar» (spec §4.2): o se
    confirmó con su pedido, o no se le pidió. Función pura, 5000 filas al azar alrededor de ahora."""
    ahora = datetime(2027, 3, 10, 15, 0, tzinfo=UTC)
    pendientes = futuras_pend = conf = sin_pedido = 0
    for i in range(5000):
        rnd = random.Random(f"smoke-{i}")
        inicio = ahora + timedelta(hours=rnd.uniform(-24 * 30, 24 * 10))
        alta = inicio - timedelta(hours=rnd.uniform(0.5, 24 * 20))
        c = demo_atencion._confirmacion_demo(rnd, inicio, alta, False, None, ahora)
        if c["cp"] is not None and c["ce"] is None:
            pendientes += 1
            futuras_pend += inicio > ahora
        conf += c["cp"] is not None and c["ce"] is not None
        sin_pedido += c["cp"] is None
    check("generador: ninguna fila no cancelada queda con pedido y sin confirmar",
          pendientes == 0, f"pendientes={pendientes} (futuras={futuras_pend})")
    check("generador: hay confirmadas con pedido y filas sin pedido", conf > 0 and sin_pedido > 0,
          f"confirmadas={conf} sin_pedido={sin_pedido}")


async def main() -> None:
    print("== historia de confirmación (función pura) ==")
    historias_sin_pedido_pendiente()
    H = {"X-Dispatcher-Token": settings.DISPATCHER_TOKEN}
    async with SesionSistema() as db:
        mun = await demo_datos.municipio_demo(db)
        uid = await demo_datos._usuario_generador(db, crear=False)
    avisos0 = (await q("SELECT COUNT(*) n FROM ciudadano_aviso"))[0].n
    hoy = date.today()
    d0, d1 = hoy - timedelta(days=8), hoy - timedelta(days=2)
    previos = (await q("SELECT COUNT(*) n FROM turnos WHERE id_usuario_alta=:u AND fecha BETWEEN :a AND :b",
                       u=uid, a=d0, b=d1 + timedelta(days=7)))[0].n

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        print("== 422 con modo desconocido ==")
        r = await c.post(BASE, json={"modo": "modo_inexistente"}, headers=H)
        check("modo desconocido -> 422", r.status_code == 422, str(r.status_code))
        spec = app.openapi()
        enum = spec["components"]["schemas"]["PoblarIn"]["properties"]["modo"]["enum"]
        check("OpenAPI: modo incluye completar_confirmacion", "completar_confirmacion" in enum, str(enum))

        print("== generador (7 dias, semilla fija) ==")
        if previos:
            print(f"  SKIP  generador: la ventana ya tiene {previos} turnos demo (re-corrida); borrar o cambiar la ventana")
        if not previos:
            res = await correr(c, H, {"modulos": ["atencion"], "desde": str(d0), "hasta": str(d1),
                                      "semilla": 7, "avanzar": False, "dias_futuro": 7})
            gen = res.get("generado_atencion", {})
            check("generó turnos", gen.get("turnos", {}).get("turnos", 0) > 50, str(gen.get("turnos")))
            e = await estado(uid, mun, d0, d1 + timedelta(days=7))
            t, rv = e["t"], e["r"]
            print("   turnos  (n, confirmados, pedidos, cancelado_en):", t)
            print("   reservas(n, confirmados, pedidos, cancelado_en):", rv)
            for tabla, d in (("turnos", t), ("reservas", rv)):
                if tabla == "turnos":  # las reservas de 7 dias son pocas: sus causas se miran tras la pasada
                    for causa in ("vecino", "municipio", "sin_confirmar"):
                        check(f"{tabla}: aparece la causa {causa}", d.get(causa, (0,))[0] > 0, str(d))
                check(f"{tabla}: ningun sin_confirmar tiene confirmado_en", d.get("sin_confirmar", (0, 0))[1] == 0, str(d))
                check(f"{tabla}: toda cancelada tiene cancelado_en", all(v[3] == v[0] for k, v in d.items() if k != "-"), str(d))
                vig = d.get("-", (0, 0, 0, 0))
                check(f"{tabla}: hay confirmados y pedidos", vig[1] > 0 and vig[2] > 0, str(vig))
            bad = (await q("""SELECT COUNT(*) n FROM turnos WHERE id_usuario_alta=:u AND causa_cancelacion='sin_confirmar'
                              AND (cancelado_en IS DISTINCT FROM (fecha + hora_inicio) AT TIME ZONE 'America/Argentina/Buenos_Aires' - INTERVAL '24 hours'
                                   OR confirmacion_pedida_en IS DISTINCT FROM (fecha + hora_inicio) AT TIME ZONE 'America/Argentina/Buenos_Aires' - INTERVAL '48 hours')""",
                           u=uid))[0].n
            check("turnos sin_confirmar: pedido = inicio-48 h y cancelado_en = inicio-24 h", bad == 0, f"bad={bad}")
            pend = (await q("""SELECT COUNT(*) n FROM turnos WHERE id_usuario_alta=:u AND id_municipio=:m
                                  AND fecha BETWEEN :a AND :b AND estado <> 'cancelado'
                                  AND confirmacion_pedida_en IS NOT NULL AND confirmado_en IS NULL""",
                            u=uid, m=mun, a=d0, b=d1 + timedelta(days=7)))[0].n
            check("turnos no cancelados: ninguno con pedido y sin confirmar", pend == 0, f"pendientes={pend}")
            check("ciudadano_aviso no crece con el generador",
                  (await q("SELECT COUNT(*) n FROM ciudadano_aviso"))[0].n == avisos0)

        print("== pasada unica (dry-run y aplicada) ==")
        antes = await estado(uid, mun)
        dry = (await correr(c, H, {"modo": "completar_confirmacion", "semilla": 7}))["confirmacion"]
        print("   dry-run:", dry)
        # (puede haber 0 filas a completar si la pasada ya se aplicó antes: no se exige que haya)
        check("dry-run: aplicado=false", dry["aplicado"] is False, str(dry))
        check("dry-run no escribe", await estado(uid, mun) == antes)
        ap = (await correr(c, H, {"modo": "completar_confirmacion", "semilla": 7, "aplicar": True}))["confirmacion"]
        print("   aplicada:", ap)
        despues = await estado(uid, mun)
        print("   despues  turnos:", despues["t"], "\n            reservas:", despues["r"])
        check("aplicada: aplicado=true y mismos conteos que el dry-run", ap["aplicado"] is True and ap["turnos"] == dry["turnos"] and ap["reservas"] == dry["reservas"])
        for tabla, d in (("turnos", despues["t"]), ("reservas", despues["r"])):
            check(f"{tabla}: sin_confirmar sin confirmado_en", d.get("sin_confirmar", (0, 0))[1] == 0, str(d))
            for causa in ("vecino", "municipio", "sin_confirmar"):
                check(f"{tabla}: tras la pasada aparece la causa {causa}", d.get(causa, (0,))[0] > 0, str(d))
            check(f"{tabla}: lo no cancelado no tiene cancelado_en", d.get("-", (0, 0, 0, 0))[3] == 0,
                  str(d.get("-")))
        huerf = (await q("""SELECT COUNT(*) n FROM turnos WHERE id_usuario_alta=:u AND estado='cancelado' AND causa_cancelacion IS NULL""", u=uid))[0].n
        check("turnos demo cancelados sin causa = 0", huerf == 0, f"huerfanos={huerf}")
        ap2 = (await correr(c, H, {"modo": "completar_confirmacion", "semilla": 7, "aplicar": True}))["confirmacion"]
        check("idempotente: segunda pasada no cambia nada", ap2["turnos"]["a_completar"] == 0 and ap2["reservas"]["a_completar"] == 0, str(ap2))
        check("ciudadano_aviso no crece con la pasada",
              (await q("SELECT COUNT(*) n FROM ciudadano_aviso"))[0].n == avisos0)
        nodemo = (await q("""SELECT COUNT(*) n FROM turnos WHERE (id_usuario_alta IS DISTINCT FROM :u) AND causa_cancelacion IS NULL AND estado='cancelado'""", u=uid))[0].n
        print(f"   (cancelados no demo sin causa, intactos: {nodemo})")

    print(f"\n{OK} OK / {FAIL} FAIL")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    asyncio.run(main())
