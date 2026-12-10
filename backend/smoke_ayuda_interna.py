# -*- coding: utf-8 -*-
"""
Smoke in-process — ayuda del personal del municipio (base de conocimiento, fase 2, mig 154).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_ayuda_interna.py

SOLO LOCAL. Lo que crea lleva «smoke-ayint» en palabras_clave (o en el código) y se borra al
terminar. Correr con DB_BARRERA=true y false.
Spec: planes/superpowers/specs/2026-12-10-base-conocimiento-design.md
Plan: planes/superpowers/plans/2026-12-10-base-conocimiento-personal.md (Task 2)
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

MUN = 1          # el de direccion_base: lo resuelve el Origin del backoffice
OTRO_MUN = 174   # otro municipio operable de la base local
MARCA = "smoke-ayint"
URL = "/api/v1/ayuda"
URL_INGRESO = "/api/v1/publico/ayuda/ingreso"
RES: list[bool] = []


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


async def sql(q: str, **p) -> list[dict]:
    async with SesionSistema() as db:
        r = await db.execute(text(q), p)
        filas = r.mappings().all() if r.returns_rows else []
        await db.commit()
        return [dict(f) for f in filas]


async def global_(codigo: str, tema: str, pregunta: str, audiencia: str = "interno", pantalla: str | None = None,
                  modulo: str | None = None) -> None:
    await sql(
        "INSERT INTO ayuda_pregunta_global (codigo, audiencia, tema, pantalla, modulo, pregunta, respuesta, "
        "palabras_clave) VALUES (:c, :a, :t, :p, :mo, :pr, 'Respuesta.', :k)",
        c=f"{MARCA}.{codigo}", a=audiencia, t=tema, p=pantalla, mo=modulo, pr=pregunta, k=MARCA)


async def propia(mun: int, tema: str, pregunta: str) -> None:
    await sql("INSERT INTO ayuda_pregunta (id_municipio, audiencia, tema, pregunta, respuesta, palabras_clave) "
              "VALUES (:m, 'interno', :t, :pr, 'Respuesta.', :k)", m=mun, t=tema, pr=pregunta, k=MARCA)


async def limpiar() -> None:
    await sql("DELETE FROM ayuda_pregunta_global WHERE codigo LIKE :c", c=f"{MARCA}%")
    await sql("DELETE FROM ayuda_pregunta WHERE palabras_clave = :k", k=MARCA)
    await sql("DELETE FROM usuario_modulos WHERE motivo = :k", k=MARCA)


async def usuario_nivel(nivel: int) -> int:
    return (await sql("SELECT id_usuario FROM usuarios WHERE activo AND id_municipio = :m AND nivel_acceso = :n "
                      "AND NOT COALESCE(debe_cambiar_password, FALSE) "
                      "AND NOT EXISTS (SELECT 1 FROM usuario_modulos um WHERE um.id_usuario = usuarios.id_usuario) "
                      "ORDER BY id_usuario LIMIT 1", m=MUN, n=nivel))[0]["id_usuario"]


def token(id_usuario: int) -> dict:
    return {"Authorization": "Bearer " + create_access_token({"sub": str(id_usuario), "mun": MUN, "sf": True})}


async def token_super(mun: int) -> dict:
    u = (await sql("SELECT id_usuario FROM usuarios WHERE activo AND nivel_acceso = 0 AND id_municipio IS NULL "
                   "ORDER BY id_usuario LIMIT 1"))[0]
    return {"Authorization": "Bearer " + crear_token_super_admin(u["id_usuario"], segundo_factor=True),
            "X-Municipio": str(mun)}


def preguntas(r) -> list[str]:
    return [p["pregunta"] for p in r.json().get("preguntas", [])] if r.status_code == 200 else []


async def main() -> int:
    from app.services import ayuda as svc
    from app.services.municipios.modulos import invalidar_modulos

    print(f"DB_BARRERA={settings.DB_BARRERA}")
    await limpiar()
    cl = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://smoke.local",
                           headers={"Origin": "https://zge.zaris.com.ar"})
    bi_estaba = None
    try:
        await global_("general", "sistema", "¿Cómo uso el menú lechuza?")
        await global_("vecino", "portal", "¿Cómo uso el portal lechuza?", audiencia="vecino")
        await global_("datos", "datos", "¿Cómo leo el tablero carpincho?", modulo="bi")
        await global_("reclamos", "reclamos", "¿Cómo cargo un reclamo yacare?", modulo="reclamos",
                      pantalla="bo_reclamos")
        await global_("mesa", "turnos", "Pregunta empate tatu", modulo="turnos", pantalla="bo_turnos_mesa")
        await global_("mesa_otra", "turnos", "Pregunta empate tatu", modulo="turnos", pantalla="bo_turnos_lista")
        await global_("ingreso", "ingreso", "No me llega el código ñandú", pantalla="bo_segundo_factor")
        await propia(MUN, "sistema", "Pregunta propia del municipio uno coati")
        await propia(OTRO_MUN, "sistema", "Pregunta propia del otro municipio coati")

        admin, gestion, atencion = await usuario_nivel(1), await usuario_nivel(4), await usuario_nivel(3)

        r = await cl.get(URL)
        check("sin sesión: 401", r.status_code == 401, r.status_code)

        r = await cl.get(URL, headers=token(atencion))
        lista = preguntas(r)
        check("con sesión: 200", r.status_code == 200, f"{r.status_code} {r.text[:200]}")
        check("solo preguntas del personal", "¿Cómo uso el menú lechuza?" in lista
              and "¿Cómo uso el portal lechuza?" not in lista, lista[:5])
        check("temas = los del personal", [t["codigo"] for t in r.json().get("temas", [])]
              == [c for c, _ in svc.TEMAS_INTERNO])
        # Sin caché del navegador: la misma URL cambia con la cuenta y con el municipio que elige el super.
        check("Cache-Control no-store", "no-store" in r.headers.get("cache-control", ""), r.headers.get("cache-control"))
        check("con q tampoco salen las del vecino",
              "¿Cómo uso el portal lechuza?" not in preguntas(await cl.get(URL, params={"q": "lechuza"},
                                                                            headers=token(atencion))))

        # Solo los módulos que la cuenta puede ver.
        check("Datos: la ve el administrador",
              "¿Cómo leo el tablero carpincho?" in preguntas(await cl.get(URL, headers=token(admin))))
        check("Datos: no la ve Gestión",
              "¿Cómo leo el tablero carpincho?" not in preguntas(await cl.get(URL, headers=token(gestion))))
        check("Datos: no la ve Gestión ni buscándola",
              "¿Cómo leo el tablero carpincho?" not in preguntas(
                  await cl.get(URL, params={"q": "carpincho"}, headers=token(gestion))))
        check("Reclamos: la ve Atención",
              "¿Cómo cargo un reclamo yacare?" in preguntas(await cl.get(URL, headers=token(atencion))))
        await sql("INSERT INTO usuario_modulos (id_usuario, modulo_codigo, permitido, motivo, id_municipio) "
                  "VALUES (:u, 'reclamos', FALSE, :k, :m)", u=atencion, k=MARCA, m=MUN)
        check("Reclamos: un permiso que se lo quita la esconde",
              "¿Cómo cargo un reclamo yacare?" not in preguntas(
                  await cl.get(URL, params={"q": "yacare"}, headers=token(atencion))))

        # Municipio: propias y módulos del municipio de la sesión.
        check("propia del municipio: sale en el suyo",
              "Pregunta propia del municipio uno coati" in preguntas(await cl.get(URL, headers=token(admin))))
        check("propia de otro municipio: no sale",
              "Pregunta propia del otro municipio coati" not in preguntas(await cl.get(URL, headers=token(admin))))
        lista_sup1 = preguntas(await cl.get(URL, headers=await token_super(MUN)))
        lista_sup2 = preguntas(await cl.get(URL, headers=await token_super(OTRO_MUN)))
        check("super en el municipio 1: la propia del 1", "Pregunta propia del municipio uno coati" in lista_sup1
              and "Pregunta propia del otro municipio coati" not in lista_sup1)
        check("super en el otro municipio: la propia del otro", "Pregunta propia del otro municipio coati" in lista_sup2
              and "Pregunta propia del municipio uno coati" not in lista_sup2)

        bi_estaba = (await sql("SELECT habilitado FROM municipio_modulo WHERE id_municipio = :m "
                               "AND modulo_codigo = 'bi'", m=MUN))[0]["habilitado"]
        await sql("UPDATE municipio_modulo SET habilitado = FALSE WHERE id_municipio = :m AND modulo_codigo = 'bi'",
                  m=MUN)
        invalidar_modulos(MUN)
        check("módulo deshabilitado en el municipio: el administrador no ve sus preguntas",
              "¿Cómo leo el tablero carpincho?" not in preguntas(await cl.get(URL, headers=token(admin))))
        await sql("UPDATE municipio_modulo SET habilitado = :h WHERE id_municipio = :m AND modulo_codigo = 'bi'",
                  m=MUN, h=bi_estaba)
        invalidar_modulos(MUN)
        bi_estaba = None

        # Parámetros.
        r = await cl.get(URL, params={"pantalla": "turnos"}, headers=token(admin))
        check("pantalla del vecino: 422", r.status_code == 422, r.status_code)
        r = await cl.get(URL, params={"q": "empate tatu", "pantalla": "bo_turnos_lista"}, headers=token(admin))
        pants = [p["pantalla"] for p in r.json().get("preguntas", [])] if r.status_code == 200 else []
        check("a igual relevancia, primero la de la pantalla actual", pants[:1] == ["bo_turnos_lista"], pants)
        r = await cl.get(URL, params={"q": "a" * 101}, headers=token(admin))
        check("q de 101 caracteres: 422", r.status_code == 422, r.status_code)
        r = await cl.get(URL, params={"q": "%%%"}, headers=token(admin))
        check("q solo con signos: lista vacía", r.status_code == 200 and r.json()["preguntas"] == [], r.text[:200])

        # Ingreso, sin sesión.
        r = await cl.get(URL_INGRESO)
        lista = preguntas(r)
        check("ingreso: 200 sin sesión", r.status_code == 200, f"{r.status_code} {r.text[:200]}")
        check("ingreso: solo el tema ingreso", "No me llega el código ñandú" in lista
              and all(p["tema"] == "ingreso" for p in r.json().get("preguntas", [])), lista[:5])
        check("ingreso: ni buscando sale otra",
              "¿Cómo cargo un reclamo yacare?" not in preguntas(await cl.get(URL_INGRESO, params={"q": "yacare"})))
        check("ingreso: las propias del municipio tampoco",
              not preguntas(await cl.get(URL_INGRESO, params={"q": "coati"})))
        r = await cl.get(URL_INGRESO, params={"pantalla": "bo_turnos"})
        check("ingreso: pantalla que no es del ingreso: 422", r.status_code == 422, r.status_code)
        r = await cl.get(URL_INGRESO, params={"pantalla": "bo_segundo_factor", "q": "codigo"})
        check("ingreso: busca sin acentos", "No me llega el código ñandú" in preguntas(r), r.text[:200])

        # El público del vecino sigue sin las del personal.
        r = await cl.get("/api/v1/publico/ayuda", params={"q": "lechuza"}, headers={"Origin": "https://vecinos.zaris.com.ar"})
        check("portal del vecino: no devuelve preguntas del personal",
              "¿Cómo uso el menú lechuza?" not in preguntas(r) and "¿Cómo uso el portal lechuza?" in preguntas(r),
              preguntas(r))
    finally:
        if bi_estaba is not None:
            await sql("UPDATE municipio_modulo SET habilitado = :h WHERE id_municipio = :m AND modulo_codigo = 'bi'",
                      m=MUN, h=bi_estaba)
            invalidar_modulos(MUN)
        await cl.aclose()
        await limpiar()

    print(f"\n== {sum(RES)}/{len(RES)} OK ==")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
