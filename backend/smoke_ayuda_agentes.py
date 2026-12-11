# -*- coding: utf-8 -*-
"""
Smoke in-process — ayuda de la app de agentes (base de conocimiento, fase 3, mig 155).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_ayuda_agentes.py

SOLO LOCAL. Lo que crea lleva «smoke-ayag» en palabras_clave (o en el código) y se borra al terminar;
los cambios de municipio_modulo y de usuarios se restauran. Correr con DB_BARRERA=true y false.
Spec: planes/superpowers/specs/2026-12-11-base-conocimiento-agentes-design.md
Plan: planes/superpowers/plans/2026-12-11-base-conocimiento-agentes.md (Task 2)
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

from app.core.auth import create_access_token, crear_token_super_admin  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402

MUN = 1          # el de direccion_base: lo resuelve el Origin de la app sin prefijo
OTRO_MUN = 174   # otro municipio operable de la base local
MARCA = "smoke-ayag"
URL = "/api/v1/ayuda/agentes"
URL_INGRESO = "/api/v1/publico/ayuda/agentes/ingreso"
RES: list[bool] = []

P_APP = "¿Cómo instalo la app hornero?"
P_OT = "¿Cómo termino una OT hornero?"
P_REL = "¿Cómo cargo un relevamiento hornero?"
P_ENT = "¿Cómo escaneo una entrada hornero?"
P_ING = "No me llega el código hornero"
P_INT = "Pregunta del backoffice hornero"
P_VEC = "Pregunta del portal hornero"
P_ING_INT = "Ingreso del backoffice hornero"
P_PROPIA = "Pregunta propia del municipio uno hornero"
P_OTRA = "Pregunta propia del otro municipio hornero"


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


async def sql(q: str, **p) -> list[dict]:
    async with SesionSistema() as db:
        r = await db.execute(text(q), p)
        filas = r.mappings().all() if r.returns_rows else []
        await db.commit()
        return [dict(f) for f in filas]


async def global_(codigo: str, audiencia: str, tema: str, pregunta: str, pantalla: str | None = None,
                  modulo: str | None = None) -> None:
    await sql(
        "INSERT INTO ayuda_pregunta_global (codigo, audiencia, tema, pantalla, modulo, pregunta, respuesta, "
        "palabras_clave) VALUES (:c, :a, :t, :p, :mo, :pr, 'Respuesta.', :k)",
        c=f"{MARCA}.{codigo}", a=audiencia, t=tema, p=pantalla, mo=modulo, pr=pregunta, k=MARCA)


async def propia(mun: int, pregunta: str) -> None:
    await sql("INSERT INTO ayuda_pregunta (id_municipio, audiencia, tema, pregunta, respuesta, palabras_clave) "
              "VALUES (:m, 'agentes', 'app', :pr, 'Respuesta.', :k)", m=mun, pr=pregunta, k=MARCA)


async def limpiar() -> None:
    await sql("DELETE FROM ayuda_pregunta_global WHERE codigo LIKE :c", c=f"{MARCA}%")
    await sql("DELETE FROM ayuda_pregunta WHERE palabras_clave = :k", k=MARCA)


async def usuarios_nivel(nivel: int, cuantos: int = 1) -> list[int]:
    filas = await sql("SELECT id_usuario FROM usuarios WHERE activo AND id_municipio = :m AND nivel_acceso = :n "
                      "AND NOT COALESCE(debe_cambiar_password, FALSE) ORDER BY id_usuario LIMIT :c",
                      m=MUN, n=nivel, c=cuantos)
    return [f["id_usuario"] for f in filas]


def token(id_usuario: int) -> dict:
    return {"Authorization": "Bearer " + create_access_token({"sub": str(id_usuario), "mun": MUN, "sf": True})}


def preguntas(r) -> list[str]:
    return [p["pregunta"] for p in r.json().get("preguntas", [])] if r.status_code == 200 else []


async def main() -> int:
    from app.services import ayuda as svc
    from app.services.municipios.modulos import invalidar_modulos

    print(f"DB_BARRERA={settings.DB_BARRERA}")
    await limpiar()
    cl = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://smoke.local",
                           headers={"Origin": "https://agentes.zaris.com.ar"})
    modulos_estaban: dict[str, bool] = {}
    clave_temporal = None
    try:
        await global_("app", "agentes", "app", P_APP)
        await global_("ot", "agentes", "ot", P_OT, pantalla="ag_ot", modulo="ot_agente")
        await global_("rel", "agentes", "relevamientos", P_REL, modulo="reclamos")
        await global_("ent", "agentes", "entradas", P_ENT, pantalla="ag_escanear", modulo="entradas")
        await global_("ing", "agentes", "ingreso", P_ING, pantalla="ag_codigo")
        await global_("empate1", "agentes", "app", "Pregunta empate tero", pantalla="ag_inicio")
        await global_("empate2", "agentes", "app", "Pregunta empate tero", pantalla="ag_cuenta")
        await global_("int", "interno", "sistema", P_INT)
        await global_("vec", "vecino", "portal", P_VEC)
        await global_("ing_int", "interno", "ingreso", P_ING_INT)
        await propia(MUN, P_PROPIA)
        await propia(OTRO_MUN, P_OTRA)

        gestion, gestion2 = await usuarios_nivel(4, 2)
        consultor = (await usuarios_nivel(5))[0]

        r = await cl.get(URL)
        check("sin sesión: 401", r.status_code == 401, r.status_code)

        r = await cl.get(URL, headers=token(gestion))
        lista = preguntas(r)
        check("Gestión: 200", r.status_code == 200, f"{r.status_code} {r.text[:200]}")
        check("Gestión: ve las de la app", all(p in lista for p in (P_APP, P_OT, P_REL, P_ENT, P_ING)), lista)
        check("Gestión: ninguna del backoffice ni del portal",
              not any(p in lista for p in (P_INT, P_VEC, P_ING_INT)), lista)
        lista_q = preguntas(await cl.get(URL, params={"q": "hornero"}, headers=token(gestion)))
        check("Gestión: con q tampoco salen las otras audiencias",
              lista_q and not any(p in lista_q for p in (P_INT, P_VEC, P_ING_INT)), lista_q)
        check("temas = los de la app", [t["codigo"] for t in r.json().get("temas", [])]
              == [c for c, _ in svc.TEMAS_AGENTES])
        check("Cache-Control no-store", "no-store" in r.headers.get("cache-control", ""), r.headers.get("cache-control"))

        # Apartados: el Consultor no ve Relevamientos ni Entradas (igual que la barra de la app).
        lista = preguntas(await cl.get(URL, headers=token(consultor)))
        check("Consultor: ve la de OT", P_OT in lista, lista)
        check("Consultor: no ve relevamientos ni entradas", P_REL not in lista and P_ENT not in lista, lista)
        lista = preguntas(await cl.get(URL, params={"q": "hornero"}, headers=token(consultor)))
        check("Consultor: ni buscándolas", P_REL not in lista and P_ENT not in lista, lista)

        # Un municipio sin el módulo: la pregunta no sale, ni buscándola (las otras sí).
        for modulo, pregunta, nombre in (("entradas", P_ENT, "Entradas"), ("ot_agente", P_OT, "OT"),
                                         ("reclamos", P_REL, "Reclamos")):
            modulos_estaban[modulo] = (await sql("SELECT habilitado FROM municipio_modulo WHERE id_municipio = :m "
                                                 "AND modulo_codigo = :c", m=MUN, c=modulo))[0]["habilitado"]
            await sql("UPDATE municipio_modulo SET habilitado = FALSE WHERE id_municipio = :m AND modulo_codigo = :c",
                      m=MUN, c=modulo)
            invalidar_modulos(MUN)
            lista = preguntas(await cl.get(URL, params={"q": "hornero"}, headers=token(gestion)))
            check(f"municipio sin {nombre}: Gestión no ve su pregunta y sí las demás",
                  pregunta not in lista and P_APP in lista, lista)
            await sql("UPDATE municipio_modulo SET habilitado = :h WHERE id_municipio = :m AND modulo_codigo = :c",
                      m=MUN, c=modulo, h=modulos_estaban.pop(modulo))
            invalidar_modulos(MUN)

        lista = preguntas(await cl.get(URL, headers=token(gestion)))
        check("propia del municipio: sale", P_PROPIA in lista, lista)
        check("propia de otro municipio: no sale", P_OTRA not in lista, lista)

        # Parámetros.
        r = await cl.get(URL, params={"pantalla": "bo_inicio"}, headers=token(gestion))
        check("pantalla del backoffice: 422", r.status_code == 422, r.status_code)
        r = await cl.get(URL, params={"q": "empate tero", "pantalla": "ag_cuenta"}, headers=token(gestion))
        pants = [p["pantalla"] for p in r.json().get("preguntas", [])] if r.status_code == 200 else []
        check("a igual relevancia, primero la de la pantalla actual", pants[:1] == ["ag_cuenta"], pants)
        r = await cl.get(URL, params={"q": "a" * 101}, headers=token(gestion))
        check("q de 101 caracteres: 422", r.status_code == 422, r.status_code)
        r = await cl.get(URL, params={"q": "%%%"}, headers=token(gestion))
        check("q solo con signos: lista vacía", r.status_code == 200 and r.json()["preguntas"] == [], r.text[:200])

        # Clave temporal: la sesión no sirve para la ayuda (por eso la app usa la del ingreso).
        clave_temporal = gestion2
        await sql("UPDATE usuarios SET debe_cambiar_password = TRUE WHERE id_usuario = :u", u=gestion2)
        r = await cl.get(URL, headers=token(gestion2))
        check("clave temporal: 403", r.status_code == 403, f"{r.status_code} {r.text[:200]}")
        await sql("UPDATE usuarios SET debe_cambiar_password = FALSE WHERE id_usuario = :u", u=gestion2)
        clave_temporal = None

        # Super administrador sin municipio elegido (la app no manda X-Municipio): 400.
        u = (await sql("SELECT id_usuario FROM usuarios WHERE activo AND nivel_acceso = 0 AND id_municipio IS NULL "
                       "ORDER BY id_usuario LIMIT 1"))[0]["id_usuario"]
        r = await cl.get(URL, headers={"Authorization": "Bearer " + crear_token_super_admin(u, segundo_factor=True)})
        check("super sin X-Municipio: 400", r.status_code == 400, f"{r.status_code} {r.text[:200]}")

        # Ingreso, sin sesión.
        r = await cl.get(URL_INGRESO)
        lista = preguntas(r)
        check("ingreso: 200 sin sesión", r.status_code == 200, f"{r.status_code} {r.text[:200]}")
        check("ingreso: solo el tema ingreso de la app", P_ING in lista and P_ING_INT not in lista
              and all(p["tema"] == "ingreso" for p in r.json().get("preguntas", [])), lista)
        check("ingreso: temas = solo ingreso", [t["codigo"] for t in r.json().get("temas", [])] == ["ingreso"])
        check("ingreso: Cache-Control max-age=60", "max-age=60" in r.headers.get("cache-control", ""),
              r.headers.get("cache-control"))
        lista_q = preguntas(await cl.get(URL_INGRESO, params={"q": "hornero"}))
        check("ingreso: ni buscando sale otra", lista_q == [P_ING], lista_q)
        r = await cl.get(URL_INGRESO, params={"pantalla": "ag_ot"})
        check("ingreso: pantalla con sesión: 422", r.status_code == 422, r.status_code)
        r = await cl.get(URL_INGRESO, params={"pantalla": "bo_ingreso"})
        check("ingreso: pantalla del backoffice: 422", r.status_code == 422, r.status_code)
        r = await cl.get(URL_INGRESO, params={"pantalla": "ag_codigo", "q": "codigo"})
        check("ingreso: busca sin acentos", P_ING in preguntas(r), r.text[:200])

        # Las otras superficies siguen sin las de la app.
        r = await cl.get("/api/v1/publico/ayuda/ingreso", params={"q": "hornero"},
                         headers={"Origin": "https://zge.zaris.com.ar"})
        check("ingreso del backoffice: sin las de la app", P_ING not in preguntas(r), preguntas(r))
        r = await cl.get("/api/v1/ayuda", params={"q": "hornero"}, headers=token(gestion))
        check("ayuda del backoffice: sin las de la app",
              not any(p in preguntas(r) for p in (P_APP, P_OT, P_REL)), preguntas(r))
    finally:
        for modulo, estaba in modulos_estaban.items():
            await sql("UPDATE municipio_modulo SET habilitado = :h WHERE id_municipio = :m AND modulo_codigo = :c",
                      m=MUN, c=modulo, h=estaba)
            invalidar_modulos(MUN)
        if clave_temporal is not None:
            await sql("UPDATE usuarios SET debe_cambiar_password = FALSE WHERE id_usuario = :u", u=clave_temporal)
        await cl.aclose()
        await limpiar()

    print(f"\n== {sum(RES)}/{len(RES)} OK ==")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
