# -*- coding: utf-8 -*-
"""
Smoke in-process — Vecino 360, fase 2: interacciones de una persona o empresa (servicio + endpoints).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_interacciones.py

SOLO LOCAL. Correr con DB_BARRERA=true y con false. Lo que crea o cambia para probar, lo repone al final.
Plan: docs/superpowers/plans/2026-12-05-vecino-360-fase-2.md · Spec: docs/superpowers/specs/2026-11-24-vecino-360-design.md
"""
import asyncio
import os
import sys

import httpx

os.environ.setdefault("ENV_FILE", ".env.local")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import logging  # noqa: E402

logging.disable(logging.WARNING)

from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")
settings.RESEND_API_KEY = ""

from app.core.auth import create_access_token, crear_token_ciudadano, crear_token_super_admin  # noqa: E402
from app.core.database import sesion_municipio  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402
from app.services.interacciones import TIPOS, resolver_alcance  # noqa: E402

MUN = 1
RES: list[bool] = []


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


async def sql(q: str, **p):
    async with SesionSistema() as db:
        r = await db.execute(text(q), p)
        filas = r.mappings().all() if r.returns_rows else []
        await db.commit()
        return [dict(f) for f in filas]


async def usuario_de(uid: int) -> dict:
    """Lo mismo que devuelve get_current_user (app/core/auth.py) para esa cuenta."""
    f = (await sql("SELECT id_usuario, id_municipio, nivel_acceso FROM usuarios WHERE id_usuario = :u", u=uid))[0]
    if f["nivel_acceso"] == 0:
        return {**f, "nivel_acceso": 1, "nivel_real": 0, "es_super_admin": True}
    return {**f, "nivel_real": f["nivel_acceso"], "es_super_admin": False}


async def alcance_de(uid: int):
    async with sesion_municipio(MUN) as db:
        return await resolver_alcance(db, await usuario_de(uid), MUN)


def h(uid: int) -> dict:
    return {"Authorization": "Bearer " + create_access_token({"sub": str(uid), "mun": MUN, "sf": True})}


def h_super(uid: int) -> dict:
    return {"Authorization": "Bearer " + crear_token_super_admin(uid, segundo_factor=True), "X-Municipio": str(MUN)}


async def cuentas() -> dict:
    """Una cuenta por perfil del municipio 1, sin excepciones de módulos ni clave temporal."""
    base = """
        SELECT u.id_usuario, a.id_agente, a.id_subarea FROM usuarios u
          LEFT JOIN agentes a ON a.id_usuario = u.id_usuario AND a.activo
         WHERE u.id_municipio = :m AND u.activo AND NOT COALESCE(u.debe_cambiar_password, FALSE)
           AND u.nivel_acceso = :n
           AND NOT EXISTS (SELECT 1 FROM usuario_modulos x WHERE x.id_usuario = u.id_usuario AND x.activo)
    """
    c = {}
    c["admin"] = (await sql(base + " ORDER BY u.id_usuario LIMIT 1", m=MUN, n=1))[0]
    c["gestion"] = (await sql(base + " AND a.id_subarea IS NOT NULL ORDER BY u.id_usuario LIMIT 1", m=MUN, n=4))[0]
    c["gestion2"] = (await sql(base + " AND a.id_subarea IS NOT NULL AND a.id_subarea <> :s ORDER BY u.id_usuario LIMIT 1",
                               m=MUN, n=4, s=c["gestion"]["id_subarea"]))[0]
    c["atencion"] = (await sql(base + " ORDER BY u.id_usuario LIMIT 1", m=MUN, n=3))[0]
    c["consultor"] = (await sql(base + " ORDER BY u.id_usuario LIMIT 1", m=MUN, n=5))[0]
    c["super"] = (await sql("SELECT id_usuario FROM usuarios WHERE nivel_acceso = 0 AND id_municipio IS NULL "
                            "AND activo ORDER BY id_usuario LIMIT 1"))[0]
    return c


async def seccion_alcance(c: dict) -> None:
    print("1. Alcance")
    a = await alcance_de(c["admin"]["id_usuario"])
    check("admin: los cinco tipos", a.tipos == TIPOS, a.tipos)
    check("admin: sin recortes", (a.subarea_reclamos, a.scope_turnos, a.subarea_emergencias) == (None, None, None),
          (a.subarea_reclamos, a.scope_turnos, a.subarea_emergencias))
    check("admin: ve Salud", a.ve_salud is True)

    g = c["gestion"]
    a = await alcance_de(g["id_usuario"])
    check("nivel 4: reclamos de su subárea", a.subarea_reclamos == g["id_subarea"], a.subarea_reclamos)
    check("nivel 4: turnos con su agente", (a.scope_turnos or {}).get("id_agente") == g["id_agente"], a.scope_turnos)
    check("nivel 4: sin emergencias", "emergencia" not in a.tipos, a.tipos)

    # Nivel 4 sin subárea: se le quita a su agente y se le repone.
    await sql("UPDATE agentes SET id_subarea = NULL WHERE id_agente = :a", a=g["id_agente"])
    try:
        a = await alcance_de(g["id_usuario"])
        check("alcance: nivel 4 sin subárea no ve reclamos", "reclamo" not in a.tipos, a.tipos)
        check("nivel 4 sin subárea: sigue viendo turnos", "turno" in a.tipos, a.tipos)
    finally:
        await sql("UPDATE agentes SET id_subarea = :s WHERE id_agente = :a", s=g["id_subarea"], a=g["id_agente"])

    a = await alcance_de(c["atencion"]["id_usuario"])
    check("nivel 3: ve emergencias", "emergencia" in a.tipos, a.tipos)

    a = await alcance_de(c["consultor"]["id_usuario"])
    check("nivel 5: sin emergencias ni Salud", "emergencia" not in a.tipos and a.ve_salud is False, (a.tipos, a.ve_salud))

    adm = c["admin"]["id_usuario"]
    await sql("INSERT INTO usuario_modulos (id_usuario, modulo_codigo, permitido, activo, id_municipio) "
              "VALUES (:u, 'tramites', FALSE, TRUE, :m)", u=adm, m=MUN)
    try:
        a = await alcance_de(adm)
        check("excepción por usuario: admin sin trámites", "tramite" not in a.tipos, a.tipos)
    finally:
        await sql("DELETE FROM usuario_modulos WHERE id_usuario = :u AND modulo_codigo = 'tramites' AND id_municipio = :m",
                  u=adm, m=MUN)

    a = await alcance_de(c["super"]["id_usuario"])
    check("super: como nivel 1 pero sin Salud", a.tipos == TIPOS and a.ve_salud is False, (a.tipos, a.ve_salud))


async def main() -> None:
    c = await cuentas()
    await seccion_alcance(c)


asyncio.run(main())
print(f"\n{sum(RES)}/{len(RES)} OK (barrera={settings.DB_BARRERA})")
sys.exit(0 if RES and all(RES) else 1)
