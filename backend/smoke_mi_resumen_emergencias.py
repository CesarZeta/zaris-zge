# -*- coding: utf-8 -*-
"""
Smoke in-process — emergencias en «Mi resumen» del portal (GET /api/v1/publico/portal/mi-resumen).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_mi_resumen_emergencias.py

SOLO LOCAL y solo lectura. Compara los conteos del resumen con la base y con el listado del vecino
(GET /publico/emergencias/eventos), en el vecino con más emergencias (para pasar el tope de 50 del
listado) y en uno sin ninguna. Correr con DB_BARRERA=true y false.
"""
import asyncio
import os
import sys

os.environ.setdefault("ENV_FILE", ".env.local")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")

from app.core.auth import crear_token_ciudadano  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402

MUN = 1
ORIGEN_VEC = {"Origin": "https://vecinos.zaris.com.ar"}
RES: list[bool] = []


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


async def sql(q: str, **p) -> list[dict]:
    async with SesionSistema() as db:
        return [dict(f) for f in (await db.execute(text(q), p)).mappings().all()]


async def esperado(id_c: int) -> dict:
    f = (await sql("""
        SELECT count(*) FILTER (WHERE NOT est.es_terminal) AS vigentes, count(*) AS total
          FROM emergencia_evento e JOIN emergencia_estado est ON est.id_emergencia_estado = e.id_estado
         WHERE e.activo AND e.id_ciudadano_buc = :c AND e.id_municipio = :m""", c=id_c, m=MUN))[0]
    return {"vigentes": f["vigentes"], "total": f["total"]}


async def listado(cl: httpx.AsyncClient, h: dict) -> list[dict]:
    filas, offset = [], 0
    while True:
        r = await cl.get("/api/v1/publico/emergencias/eventos", params={"limit": 100, "offset": offset}, headers=h)
        r.raise_for_status()
        pagina = r.json()
        filas += pagina
        if len(pagina) < 100:
            return filas
        offset += 100


async def main() -> int:
    print(f"DB_BARRERA={settings.DB_BARRERA}")
    con = (await sql("""
        SELECT e.id_ciudadano_buc AS c, count(*) n FROM emergencia_evento e
          JOIN ciudadano_credencial cc ON cc.id_ciudadano = e.id_ciudadano_buc AND cc.activo AND cc.activado AND cc.baja_en IS NULL
         WHERE e.activo AND e.id_municipio = :m AND e.id_ciudadano_buc IS NOT NULL
         GROUP BY 1 ORDER BY 2 DESC LIMIT 1""", m=MUN))
    sin = (await sql("""
        SELECT c.id_ciudadano AS c FROM ciudadanos c
          JOIN ciudadano_credencial cc ON cc.id_ciudadano = c.id_ciudadano AND cc.activo AND cc.activado AND cc.baja_en IS NULL
         WHERE c.activo AND c.id_municipio = :m
           AND NOT EXISTS (SELECT 1 FROM emergencia_evento e WHERE e.id_ciudadano_buc = c.id_ciudadano)
         ORDER BY c.id_ciudadano LIMIT 1""", m=MUN))
    cl = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://smoke.local", headers=ORIGEN_VEC)
    try:
        r = await cl.get("/api/v1/publico/portal/mi-resumen")
        check("sin sesión: 401", r.status_code == 401, r.status_code)
        for nombre, filas in (("vecino con emergencias", con), ("vecino sin emergencias", sin)):
            if not filas:
                check(f"{nombre}: hay uno en la base local", False, "no se encontró")
                continue
            id_c = filas[0]["c"]
            h = {"Authorization": f"Bearer {crear_token_ciudadano(id_c, MUN)}"}
            r = await cl.get("/api/v1/publico/portal/mi-resumen", headers=h)
            resumen = r.json().get("emergencias") if r.status_code == 200 else None
            esp = await esperado(id_c)
            check(f"{nombre}: el resumen trae emergencias igual que la base", resumen == esp, f"{resumen} vs {esp}")
            evs = await listado(cl, h)
            vig = sum(1 for e in evs if not e["es_terminal"])
            check(f"{nombre}: coincide con su listado completo ({len(evs)})",
                  resumen == {"vigentes": vig, "total": len(evs)}, f"{resumen} vs {vig}/{len(evs)}")
            check(f"{nombre}: los demás conteos siguen", r.status_code == 200 and all(
                k in r.json() for k in ("reclamos", "turnos", "entradas", "tramites", "avisos")), r.text[:200])
    finally:
        await cl.aclose()

    print(f"\n== {sum(RES)}/{len(RES)} OK ==")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
