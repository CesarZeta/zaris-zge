# -*- coding: utf-8 -*-
"""
Smoke in-process — aviso de privacidad del municipio (Ley 25.326 art. 6, mig 152).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_privacidad.py

SOLO LOCAL. Las versiones que crea las borra al terminar (la tabla es append-only para el código, no para
la limpieza del smoke). Ningún correo sale (MOCK + captura). Correr con DB_BARRERA=true y false.
Spec: planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md §5.4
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
settings.RESEND_API_KEY = ""

from app.core.auth import create_access_token  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402
from app.services import email as svc_email  # noqa: E402

MUN = 1
RES: list[bool] = []
CREADAS: list[int] = []
MAILS: list[dict] = []


async def _mail(to, subject, body_html, body_text=None, from_override=None):
    MAILS.append({"to": to, "html": body_html or "", "text": body_text or ""})
    return True


svc_email.enviar_mail = _mail


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


async def sql(q: str, **p) -> list[dict]:
    async with SesionSistema() as db:
        r = await db.execute(text(q), p)
        filas = r.mappings().all() if r.returns_rows else []
        await db.commit()
        return [dict(f) for f in filas]


async def token_nivel(nivel: int) -> dict:
    u = (await sql("SELECT id_usuario FROM usuarios WHERE activo AND id_municipio = :m AND nivel_acceso = :n "
                   "AND NOT COALESCE(debe_cambiar_password, FALSE) ORDER BY id_usuario LIMIT 1", m=MUN, n=nivel))[0]
    return {"Authorization": "Bearer " + create_access_token({"sub": str(u["id_usuario"]), "mun": MUN, "sf": True})}


async def main() -> int:
    from app.services import privacidad as svc

    print(f"DB_BARRERA={settings.DB_BARRERA}")
    nombre = (await sql("SELECT valor FROM configuracion_general WHERE clave = 'municipio_nombre' AND id_municipio = :m",
                        m=MUN))[0]["valor"]
    ha, h2 = await token_nivel(1), await token_nivel(2)
    cl = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://smoke.local",
                           headers={"Origin": "https://vecinos.zaris.com.ar"})
    try:
        r = await cl.get("/api/v1/publico/privacidad")
        b = r.json() if r.status_code == 200 else {}
        check("publica_vigente", r.status_code == 200 and nombre in b.get("resumen", "")
              and "{municipio}" not in b.get("texto", "") and b.get("vigente_desde"), (r.status_code, r.text[:200]))

        # Municipio sin ninguna versión → el texto modelo (en una transacción que se descarta).
        async with SesionSistema() as db:
            otro = (await db.execute(text("SELECT id_municipio FROM municipios WHERE estado <> 'baja' AND id_municipio <> :m "
                                          "ORDER BY id_municipio LIMIT 1"), {"m": MUN})).scalar_one()
            await db.execute(text("DELETE FROM municipio_privacidad_version WHERE id_municipio = :o"), {"o": otro})
            v = await svc.privacidad_vigente(db, otro)
            check("publica_sin_version_usa_modelo", v["vigente_desde"] is None and v["id_version"] is None
                  and "Ley 25.326" in v["texto"] and "{municipio}" not in v["resumen"], v)

            # Copia del alta: la vigente del modelo, una sola fila.
            modelo = (await db.execute(text("SELECT id_municipio FROM municipios WHERE estado = 'modelo' LIMIT 1"))).scalar_one()
            await svc.copiar_privacidad_del_modelo(db, id_municipio=otro, id_modelo=modelo, id_usuario=None)
            copia = (await db.execute(text("SELECT resumen, texto FROM municipio_privacidad_version WHERE id_municipio = :o"),
                                      {"o": otro})).mappings().all()
            del_modelo = (await db.execute(text("""SELECT resumen, texto FROM municipio_privacidad_version
                                                    WHERE id_municipio = :m AND activo
                                                    ORDER BY id_municipio_privacidad_version DESC LIMIT 1"""),
                                           {"m": modelo})).mappings().first()
            check("alta_copia_vigente", len(copia) == 1 and dict(copia[0]) == dict(del_modelo), (copia, del_modelo))
            await db.rollback()

        r2 = await cl.post("/api/v1/config/privacidad", headers=h2, json={"resumen": "x" * 30, "texto": "y" * 120})
        check("config_nivel2_403", r2.status_code == 403, (r2.status_code, r2.text[:150]))
        rc = await cl.post("/api/v1/config/privacidad", headers=ha, json={"resumen": "corto", "texto": "y" * 120})
        check("config_valida_largos_422", rc.status_code == 422, (rc.status_code, rc.text[:150]))

        antes = (await cl.get("/api/v1/config/privacidad", headers=ha)).json()
        nuevo_resumen = "{municipio} cuida tus datos. Resumen de prueba del smoke de privacidad."
        rn = await cl.post("/api/v1/config/privacidad", headers=ha,
                           json={"resumen": nuevo_resumen, "texto": "Texto completo de prueba del smoke. " * 5})
        check("config_nivel1_crea_version", rn.status_code == 201, (rn.status_code, rn.text[:200]))
        if rn.status_code == 201:
            CREADAS.append(rn.json()["vigente"]["id_version"])
        despues = (await cl.get("/api/v1/config/privacidad", headers=ha)).json()
        check("config: la vigente es la nueva y la anterior sigue",
              despues["vigente"]["resumen"] == nuevo_resumen
              and len(despues["versiones"]) == len(antes["versiones"]) + 1
              and antes["vigente"]["id_version"] in [x["id_version"] for x in despues["versiones"]], despues)
        rp = await cl.get("/api/v1/publico/privacidad")
        check("publica_devuelve_la_nueva", rp.json().get("resumen") == nuevo_resumen.replace("{municipio}", nombre),
              rp.json())
        rv = await cl.get(f"/api/v1/config/privacidad/{antes['vigente']['id_version']}", headers=ha)
        check("config: ver una versión anterior", rv.status_code == 200 and rv.json()["texto"] == antes["vigente"]["texto"],
              (rv.status_code, rv.text[:150]))
        ajena = (await sql("SELECT id_municipio_privacidad_version AS i FROM municipio_privacidad_version "
                           "WHERE id_municipio <> :m LIMIT 1", m=MUN))[0]["i"]
        ra = await cl.get(f"/api/v1/config/privacidad/{ajena}", headers=ha)
        check("versiones_otro_municipio_404", ra.status_code == 404, (ra.status_code, ra.text[:150]))

        # Correos: resumen y enlace en la activación; enlace en el de la baja.
        MAILS.clear()
        await svc_email.enviar_mail_activacion_ciudadano("a@b.test", "Ana", "Prueba", "tok", nombre,
                                                         "https://vecinos.zaris.com.ar", None, id_municipio=MUN)
        html = MAILS[-1]["html"] if MAILS else ""
        check("correo_activacion_trae_resumen_y_enlace", "cuida tus datos" in html
              and "https://vecinos.zaris.com.ar/privacidad" in html, html[-600:])
        MAILS.clear()
        await svc_email.enviar_mail_baja_cuenta("a@b.test", "Ana", {"turnos": [1], "entradas": []}, nombre,
                                                "https://vecinos.zaris.com.ar", None, id_municipio=MUN)
        html = MAILS[-1]["html"] if MAILS else ""
        check("correo_baja_trae_enlace", "Ya estoy registrado" in html
              and "https://vecinos.zaris.com.ar/privacidad" in html, html[-600:])
    finally:
        await cl.aclose()
        if CREADAS:
            await sql("DELETE FROM municipio_privacidad_version WHERE id_municipio_privacidad_version = ANY(:i)", i=CREADAS)
    ok = sum(RES)
    print(f"\n== {ok} OK · {len(RES) - ok} FAIL ==")
    return 0 if RES and all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
