# -*- coding: utf-8 -*-
"""
Smoke in-process — redes sociales del municipio (Configuración → Identidad y portal del vecino).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_redes_municipio.py

SOLO LOCAL. Guarda las redes del municipio 1 al empezar y las restablece al terminar. Correr con
DB_BARRERA=true y false.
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

from app.core.auth import create_access_token  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402
from app.services.redes import CLAVES_REDES  # noqa: E402

MUN = 1  # el de direccion_base: lo resuelven el Origin del backoffice y el del portal
URL = "/api/v1/config/identidad"
PUB = "/api/v1/publico/identidad-municipio"
ORIGEN_BO = {"Origin": "https://zge.zaris.com.ar"}
ORIGEN_VEC = {"Origin": "https://vecinos.zaris.com.ar"}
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


async def usuario_nivel(nivel: int) -> int:
    return (await sql("SELECT id_usuario FROM usuarios WHERE activo AND id_municipio = :m AND nivel_acceso = :n "
                      "AND NOT COALESCE(debe_cambiar_password, FALSE) ORDER BY id_usuario LIMIT 1",
                      m=MUN, n=nivel))[0]["id_usuario"]


def token(id_usuario: int) -> dict:
    return {"Authorization": "Bearer " + create_access_token({"sub": str(id_usuario), "mun": MUN, "sf": True})}


async def main() -> int:
    print(f"DB_BARRERA={settings.DB_BARRERA}")
    antes = await sql("SELECT id_municipio, clave, valor FROM configuracion_general WHERE clave = ANY(:c)",
                      c=list(CLAVES_REDES))
    cl = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://smoke.local", headers=ORIGEN_BO)
    try:
        admin = token(await usuario_nivel(1))
        supervisor = token(await usuario_nivel(2))

        r = await cl.put(URL, json={"redes": {"instagram": "https://www.instagram.com/x"}}, headers=supervisor)
        check("supervisor no edita: 403", r.status_code == 403, r.status_code)

        for nombre, redes, texto in (
            ("http en vez de https", {"instagram": "http://www.instagram.com/x"}, "https://"),
            ("dominio de otra red", {"instagram": "https://www.facebook.com/x"}, "instagram.com"),
            ("dominio que solo termina parecido", {"facebook": "https://notfacebook.com/x"}, "facebook.com"),
            ("con espacios", {"web": "https://www.muni.gob.ar/a b"}, "espacios"),
            ("red desconocida", {"myspace": "https://myspace.com/x"}, "desconocida"),
        ):
            r = await cl.put(URL, json={"redes": redes}, headers=admin)
            check(f"{nombre}: 422 con mensaje", r.status_code == 422 and texto in r.json().get("detail", ""),
                  f"{r.status_code} {r.text[:150]}")

        cargadas = {"instagram": "https://www.instagram.com/smoke.redes", "youtube": "https://youtu.be/abc",
                    "whatsapp": "https://wa.me/5491100000000", "web": "https://www.smoke-redes.gob.ar",
                    "facebook": "", "x": "", "tiktok": "", "linkedin": ""}
        r = await cl.put(URL, json={"redes": cargadas}, headers=admin)
        check("guardar redes: 200", r.status_code == 200 and r.json()["redes"]["instagram"] == cargadas["instagram"],
              r.text[:200])
        r = await cl.get(f"{URL}/actual", headers=admin)
        check("la identidad del backoffice trae todas las redes",
              r.status_code == 200 and set(r.json()["redes"]) == set(cargadas) and r.json()["redes"]["x"] == "",
              r.text[:200])

        r = await cl.put(URL, json={"municipio_descripcion": r.json()["municipio_descripcion"]}, headers=admin)
        check("guardar otra clave no toca las redes", r.status_code == 200
              and r.json()["redes"]["youtube"] == cargadas["youtube"], r.text[:200])

        r = await cl.get(PUB, headers=ORIGEN_VEC)
        redes = r.json().get("redes") if r.status_code == 200 else None
        check("portal: solo las cargadas, en el orden de la tarjeta",
              [x["red"] for x in redes or []] == ["instagram", "youtube", "whatsapp", "web"], redes)
        check("portal: con etiqueta y dirección", redes and redes[0] == {
            "red": "instagram", "etiqueta": "Instagram", "url": cargadas["instagram"]}, redes)

        await sql("UPDATE configuracion_general SET valor = 'javascript:alert(1)' "
                  "WHERE id_municipio = :m AND clave = 'municipio_red_web'", m=MUN)
        r = await cl.get(PUB, headers=ORIGEN_VEC)
        check("una dirección inválida cargada a mano no se publica",
              "web" not in [x["red"] for x in r.json().get("redes", [])], r.text[:200])

        r = await cl.put(URL, json={"redes": {"youtube": ""}}, headers=admin)
        r = await cl.get(PUB, headers=ORIGEN_VEC)
        check("vaciar una red la quita del portal",
              "youtube" not in [x["red"] for x in r.json().get("redes", [])], r.text[:200])

        otro = (await sql("SELECT subdominio FROM municipios WHERE id_municipio <> :m AND subdominio IS NOT NULL "
                          "AND estado IN ('puesta_en_marcha','produccion','demo') ORDER BY id_municipio LIMIT 1",
                          m=MUN))
        if otro:
            r = await cl.get(PUB, headers={"Origin": f"https://{otro[0]['subdominio']}.vecinos.zaris.com.ar"})
            check("otro municipio no ve estas redes", r.status_code == 200 and not any(
                x["url"] == cargadas["instagram"] for x in r.json().get("redes", [])), r.text[:200])
    finally:
        await cl.aclose()
        await sql("DELETE FROM configuracion_general WHERE clave = ANY(:c)", c=list(CLAVES_REDES))
        for f in antes:
            # Un parámetro por columna: :c en clave y descripcion (tipos distintos) daba AmbiguousParameterError,
            # y como el DELETE ya había corrido, la prueba borraba las redes que había (2026-12-11).
            await sql("INSERT INTO configuracion_general (clave, valor, tipo, descripcion, activo, id_municipio) "
                      "VALUES (:c, :v, 'string', :d, TRUE, :m)", c=f["clave"], v=f["valor"], d=f["clave"],
                      m=f["id_municipio"])

    print(f"\n== {sum(RES)}/{len(RES)} OK ==")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
