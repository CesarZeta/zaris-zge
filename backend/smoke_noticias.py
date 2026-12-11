# -*- coding: utf-8 -*-
"""
Smoke in-process — noticias del municipio (mig 156): API del backoffice y API pública.

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_noticias.py

SOLO LOCAL. Lo que crea lleva «smoke-noticias» en el título y se borra al terminar. Storage está
simulado (no sube ni borra nada en Supabase). Correr con DB_BARRERA=true y false.
Spec: planes/superpowers/specs/2026-12-11-noticias-portal-design.md
Plan: planes/superpowers/plans/2026-12-11-noticias-portal.md (Tasks 3 y 4)
"""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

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

from app.core import storage  # noqa: E402
from app.core.auth import create_access_token, crear_token_super_admin  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402
from app.services.municipios.modulos import invalidar_modulos  # noqa: E402

MUN = 1          # el de direccion_base: lo resuelven el Origin del backoffice y el del portal
MARCA = "smoke-noticias"
URL = "/api/v1/noticias"
PUB = "/api/v1/publico/noticias"
ORIGEN_BO = {"Origin": "https://zge.zaris.com.ar"}
ORIGEN_VEC = {"Origin": "https://vecinos.zaris.com.ar"}
RES: list[bool] = []
SUBIDAS: list[str] = []
BORRADAS: list[str] = []


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


async def sql(q: str, **p) -> list[dict]:
    async with SesionSistema() as db:
        r = await db.execute(text(q), p)
        filas = r.mappings().all() if r.returns_rows else []
        await db.commit()
        return [dict(f) for f in filas]


async def limpiar() -> None:
    await sql("DELETE FROM noticia WHERE titulo LIKE :m", m=f"{MARCA}%")


async def fecha_publicacion(id_noticia: int):
    filas = await sql("SELECT fecha_publicacion FROM noticia WHERE id_noticia = :i", i=id_noticia)
    return filas[0]["fecha_publicacion"] if filas else None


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


def nota(titulo: str, **extra) -> dict:
    base = {"titulo": f"{MARCA} {titulo}", "resumen": "Resumen de prueba.", "cuerpo": "Texto de prueba.",
            "publicacion": "borrador"}
    base.update(extra)
    return base


def ruta_foto(mun: int) -> str:
    return f"m{mun}/noticias/{uuid.uuid4()}.jpg"


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


async def _subida_falsa(path: str, bucket: str | None = None) -> dict:
    SUBIDAS.append(path)
    return {"upload_url": f"https://storage.falso/{path}", "token": "t", "path": path, "bucket": bucket}


async def _borrado_falso(path: str, bucket: str | None = None) -> None:
    BORRADAS.append(path)


async def parte_backoffice(cl: httpx.AsyncClient, otro: int) -> None:
    print("\n-- Backoffice --")
    admin = token(await usuario_nivel(1))
    gestion = token(await usuario_nivel(4))

    r = await cl.get(URL, headers=gestion)
    check("nivel 4 sin permiso: 403", r.status_code == 403, r.status_code)
    r = await cl.get(URL, headers=admin)
    check("administrador: 200", r.status_code == 200, r.text[:200])

    habilitado = (await sql("SELECT habilitado FROM municipio_modulo WHERE id_municipio = :m "
                            "AND modulo_codigo = 'noticias'", m=MUN))[0]["habilitado"]
    try:
        await sql("UPDATE municipio_modulo SET habilitado = FALSE WHERE id_municipio = :m "
                  "AND modulo_codigo = 'noticias'", m=MUN)
        invalidar_modulos(MUN)
        r = await cl.get(URL, headers=admin)
        check("módulo apagado en el municipio: 404", r.status_code == 404, r.status_code)
    finally:
        await sql("UPDATE municipio_modulo SET habilitado = :h WHERE id_municipio = :m "
                  "AND modulo_codigo = 'noticias'", m=MUN, h=habilitado)
        invalidar_modulos(MUN)

    r = await cl.post(URL, json=nota("borrador"), headers=admin)
    check("alta en borrador: 201", r.status_code == 201, r.text[:300])
    borrador = r.json() if r.status_code == 201 else {}
    check("borrador: estado y sin fecha", borrador.get("estado") == "borrador"
          and borrador.get("fecha_publicacion") is None, borrador)

    r = await cl.post(URL, json=nota("ahora", publicacion="ahora"), headers=admin)
    ahora = r.json() if r.status_code == 201 else {}
    check("alta publicada ahora", ahora.get("estado") == "publicada", r.text[:300])
    await sql("UPDATE noticia SET fecha_publicacion = now() - interval '1 hour' WHERE id_noticia = :i",
              i=ahora.get("id_noticia", 0))
    original = await fecha_publicacion(ahora.get("id_noticia", 0))
    r = await cl.put(f"{URL}/{ahora.get('id_noticia')}", json=nota("ahora editada", publicacion="ahora"),
                     headers=admin)
    editada = await fecha_publicacion(ahora.get("id_noticia", 0))
    check("editar publicada conserva la fecha", r.status_code == 200 and original and editada == original,
          f"{r.status_code} {original} → {editada}")

    pasado = datetime.now(timezone.utc) - timedelta(hours=1)
    futuro = datetime.now(timezone.utc) + timedelta(days=1)
    r = await cl.post(URL, json=nota("pasada", publicacion="programada", fecha_publicacion=iso(pasado)),
                      headers=admin)
    check("programada en el pasado: 422", r.status_code == 422, r.status_code)
    r = await cl.post(URL, json=nota("sin fecha", publicacion="programada"), headers=admin)
    check("programada sin fecha: 422", r.status_code == 422, r.status_code)
    r = await cl.post(URL, json=nota("programada", publicacion="programada", fecha_publicacion=iso(futuro)),
                      headers=admin)
    programada = r.json() if r.status_code == 201 else {}
    check("programada a mañana", programada.get("estado") == "programada", r.text[:300])

    r = await cl.post(URL, json=nota("hasta antes", publicacion="programada", fecha_publicacion=iso(futuro),
                                     visible_hasta=iso(futuro - timedelta(hours=1))), headers=admin)
    check("visible hasta anterior a la publicación: 422", r.status_code == 422, r.status_code)
    r = await cl.post(URL, json=nota("vencida", publicacion="ahora"), headers=admin)
    vencida = r.json() if r.status_code == 201 else {}
    await sql("UPDATE noticia SET fecha_publicacion = now() - interval '2 days', "
              "visible_hasta = now() - interval '1 day' WHERE id_noticia = :i", i=vencida.get("id_noticia", 0))
    r = await cl.get(f"{URL}/{vencida.get('id_noticia')}", headers=admin)
    check("visible hasta vencido: estado vencida", r.status_code == 200 and r.json().get("estado") == "vencida",
          r.text[:200])

    r = await cl.post(URL, json=nota("http", cuerpo="Ver [x](http://a.com)"), headers=admin)
    check("enlace http en el texto: 422", r.status_code == 422, r.status_code)
    r = await cl.post(URL, json=nota("https", cuerpo="Ver [x](https://a.com) y **más**"), headers=admin)
    check("enlace https en el texto: 201", r.status_code == 201, r.text[:300])
    r = await cl.post(URL, json=nota("vacío", cuerpo="Ver [texto del enlace](https://)"), headers=admin)
    check("enlace del texto sin dirección (lo que deja el botón sin completar): 422", r.status_code == 422,
          r.status_code)
    r = await cl.post(URL, json=nota("espacio", cuerpo="Ver [x](https://a.com con espacio)"), headers=admin)
    check("enlace del texto con espacios en la dirección: 422", r.status_code == 422, r.status_code)
    r = await cl.post(URL, json=nota("enlace", enlace="http://a.com"), headers=admin)
    check("enlace de la nota http: 422", r.status_code == 422, r.status_code)
    r = await cl.post(URL, json=nota("x" * 121), headers=admin)
    check("título de más de 120: 422", r.status_code == 422, r.status_code)
    r = await cl.post(URL, json=nota("vacía", cuerpo="   "), headers=admin)
    check("texto vacío: 422", r.status_code == 422, r.status_code)

    r = await cl.post(URL, json=nota("foto ajena", imagen_path=ruta_foto(otro)), headers=admin)
    check("foto de otro municipio: 422", r.status_code == 422, r.status_code)
    r = await cl.post(URL, json=nota("foto ..", imagen_path=f"m{MUN}/noticias/../x.jpg"), headers=admin)
    check("foto con «..»: 422", r.status_code == 422, r.status_code)
    foto1 = ruta_foto(MUN)
    r = await cl.post(URL, json=nota("con foto", imagen_path=foto1, imagen_alt="Una plaza"), headers=admin)
    con_foto = r.json() if r.status_code == 201 else {}
    check("foto propia: 201 y URL pública", str(con_foto.get("imagen_url", "")).endswith(foto1), r.text[:300])

    foto2 = ruta_foto(MUN)
    BORRADAS.clear()
    r = await cl.put(f"{URL}/{con_foto.get('id_noticia')}", json=nota("con foto", imagen_path=foto2), headers=admin)
    check("cambiar la foto borra la anterior", r.status_code == 200 and BORRADAS == [foto1], f"{r.status_code} {BORRADAS}")
    BORRADAS.clear()
    r = await cl.put(f"{URL}/{con_foto.get('id_noticia')}/estado", params={"activo": "false"}, headers=admin)
    check("baja lógica: estado baja y no borra la foto",
          r.status_code == 200 and r.json().get("estado") == "baja" and BORRADAS == [], f"{r.status_code} {BORRADAS}")

    r = await cl.get(f"{URL}/{borrador.get('id_noticia')}", headers=await token_super(otro))
    check("nota de otro municipio (super con X-Municipio): 404", r.status_code == 404, r.status_code)
    r = await cl.get(f"{URL}/999999999", headers=admin)
    check("id inexistente: 404", r.status_code == 404, r.status_code)

    r = await cl.get(URL, params={"estado": "programada", "q": MARCA}, headers=admin)
    estados = {n["estado"] for n in r.json()} if r.status_code == 200 else set()
    check("listado por estado programada", estados == {"programada"}, estados)
    r = await cl.get(URL, params={"q": MARCA}, headers=admin)
    filas = r.json() if r.status_code == 200 else []
    check("sin estado no trae bajas", filas and all(n["estado"] != "baja" for n in filas), [n["estado"] for n in filas])
    check("listado sin cuerpo y con X-Total-Count",
          filas and "cuerpo" not in filas[0] and r.headers.get("x-total-count") == str(len(filas)),
          r.headers.get("x-total-count"))
    r = await cl.get(URL, params={"q": MARCA, "orden": "titulo", "dir": "asc"}, headers=admin)
    titulos = [n["titulo"] for n in r.json()] if r.status_code == 200 else []
    check("orden por título", titulos == sorted(titulos), titulos)
    r = await cl.get(URL, params={"orden": "foo"}, headers=admin)
    check("orden inválido: 422", r.status_code == 422, r.status_code)

    r = await cl.post(f"{URL}/imagen-upload-url", json={"mime_type": "image/svg+xml", "tamano_bytes": 100}, headers=admin)
    check("foto SVG: 422", r.status_code == 422, r.status_code)
    r = await cl.post(f"{URL}/imagen-upload-url", json={"mime_type": "image/jpeg", "tamano_bytes": 2_097_153},
                      headers=admin)
    check("foto de más de 2 MB: 422", r.status_code == 422, r.status_code)
    r = await cl.post(f"{URL}/imagen-upload-url", json={"mime_type": "image/jpeg", "tamano_bytes": 1000},
                      headers=admin)
    path = r.json().get("path", "") if r.status_code == 200 else ""
    check("foto JPG: ruta en la carpeta del municipio",
          path.startswith(f"m{MUN}/noticias/") and path.endswith(".jpg") and SUBIDAS[-1:] == [path], r.text[:200])

    # Fotos subidas y no guardadas: se borran solo las propias que ninguna nota usa.
    BORRADAS.clear()
    libre, ajena = ruta_foto(MUN), ruta_foto(otro)
    r = await cl.post(f"{URL}/imagenes/descartar", json={"rutas": [libre, foto2, ajena, "../x.jpg"]}, headers=admin)
    check("descartar: borra solo la propia sin uso", r.status_code == 200 and BORRADAS == [libre],
          f"{r.status_code} {BORRADAS}")
    r = await cl.post(f"{URL}/imagenes/descartar", json={"rutas": [ruta_foto(MUN)] * 21}, headers=admin)
    check("descartar más de 20: 422", r.status_code == 422, r.status_code)
    r = await cl.post(f"{URL}/imagenes/descartar", json={"rutas": [libre]}, headers=gestion)
    check("descartar sin permiso: 403", r.status_code == 403, r.status_code)

    # Orden por estado: el ciclo de la nota (borrador, programada, publicada, vencida), no alfabético.
    rango = {"borrador": 1, "programada": 2, "publicada": 3, "vencida": 4, "baja": 5}
    r = await cl.get(URL, params={"q": MARCA, "orden": "estado", "dir": "asc"}, headers=admin)
    valores = [rango[n["estado"]] for n in r.json()] if r.status_code == 200 else []
    check("orden por estado", r.status_code == 200 and len(set(valores)) > 2 and valores == sorted(valores), valores)

    # Programada abierta antes de su hora y guardada después, sin tocar la fecha.
    fecha_prog = await fecha_publicacion(programada.get("id_noticia", 0))
    await sql("UPDATE noticia SET fecha_publicacion = now() - interval '5 minutes' WHERE id_noticia = :i",
              i=programada.get("id_noticia", 0))
    llegada = await fecha_publicacion(programada.get("id_noticia", 0))
    r = await cl.put(f"{URL}/{programada.get('id_noticia')}",
                     json=nota("programada", publicacion="programada", fecha_publicacion=iso(llegada)), headers=admin)
    check("programada que llegó mientras se editaba: se guarda y queda publicada",
          r.status_code == 200 and r.json().get("estado") == "publicada", r.text[:200])
    r = await cl.put(f"{URL}/{programada.get('id_noticia')}",
                     json=nota("programada", publicacion="programada",
                               fecha_publicacion=iso(llegada - timedelta(hours=1))), headers=admin)
    check("programada cambiada a otra fecha pasada: 422", r.status_code == 422, r.status_code)
    check("(la fecha original de la programada era futura)", fecha_prog is not None, fecha_prog)

    r = await cl.post(URL, json=nota("paréntesis", cuerpo="Ver [x](https://es.wikipedia.org/wiki/Foo_(bar)) hoy"),
                      headers=admin)
    check("enlace con paréntesis (Wikipedia): 201", r.status_code == 201, r.text[:300])
    r = await cl.post(URL, json=nota("paréntesis abierto", cuerpo="Ver [x](https://a.com/(b)"), headers=admin)
    # Sin el paréntesis de cierre no hay enlace: el portal lo dibuja como texto (test_marca_noticia.mjs).
    check("enlace con un paréntesis sin cerrar: no es enlace, se guarda como texto", r.status_code == 201,
          r.status_code)


async def parte_publica(cl: httpx.AsyncClient, otro: dict) -> None:
    print("\n-- Público --")
    admin = token(await usuario_nivel(1))
    origen_otro = {"Origin": f"https://{otro['subdominio']}.vecinos.zaris.com.ar"}

    async def alta(titulo: str, **extra) -> int:
        r = await cl.post(URL, json=nota(titulo, **extra), headers=admin)
        return r.json().get("id_noticia", 0) if r.status_code == 201 else 0

    publicada = await alta("pub publicada", publicacion="ahora", cuerpo="Texto **completo**.",
                           enlace="https://x.gob.ar", enlace_texto="Ver más")
    borrador = await alta("pub borrador")
    programada = await alta("pub programada", publicacion="programada",
                            fecha_publicacion=iso(datetime.now(timezone.utc) + timedelta(days=1)))
    vencida = await alta("pub vencida", publicacion="ahora")
    await sql("UPDATE noticia SET fecha_publicacion = now() - interval '2 days', "
              "visible_hasta = now() - interval '1 day' WHERE id_noticia = :i", i=vencida)
    baja = await alta("pub baja", publicacion="ahora")
    await cl.put(f"{URL}/{baja}/estado", params={"activo": "false"}, headers=admin)

    r = await cl.get(PUB, params={"limit": 50}, headers=ORIGEN_VEC)
    ids = [n["id_noticia"] for n in r.json()] if r.status_code == 200 else []
    check("listado público trae la publicada", publicada in ids, r.text[:200])
    check("listado público no trae borrador, programada, vencida ni baja",
          not {borrador, programada, vencida, baja} & set(ids), ids)
    check("listado público sin cuerpo y con X-Total-Count",
          r.status_code == 200 and "cuerpo" not in r.json()[0] and r.headers.get("x-total-count") is not None
          and "X-Total-Count" in r.headers.get("access-control-expose-headers", ""), dict(r.headers))
    check("listado público con Vary: Origin", "origin" in r.headers.get("vary", "").lower(), r.headers.get("vary"))
    for nombre, i in (("borrador", borrador), ("programada", programada), ("vencida", vencida), ("baja", baja)):
        r = await cl.get(f"{PUB}/{i}", headers=ORIGEN_VEC)
        check(f"{nombre} por id: 404", r.status_code == 404, r.status_code)
    r = await cl.get(f"{PUB}/{publicada}", headers=ORIGEN_VEC)
    d = r.json() if r.status_code == 200 else {}
    check("detalle público con cuerpo y enlace",
          d.get("cuerpo") == "Texto **completo**." and d.get("enlace") == "https://x.gob.ar"
          and d.get("enlace_texto") == "Ver más", r.text[:300])

    cercana = await alta("pub cercana", publicacion="ahora")
    await sql("UPDATE noticia SET fecha_publicacion = now() + interval '2 seconds' WHERE id_noticia = :i", i=cercana)
    r = await cl.get(f"{PUB}/{cercana}", headers=ORIGEN_VEC)
    check("programada en el pasado cercano: antes de su hora, 404", r.status_code == 404, r.status_code)
    await asyncio.sleep(3)
    r = await cl.get(f"{PUB}/{cercana}", headers=ORIGEN_VEC)
    r2 = await cl.get(PUB, params={"limit": 50}, headers=ORIGEN_VEC)
    check("programada en el pasado cercano se ve",
          r.status_code == 200 and cercana in [n["id_noticia"] for n in r2.json()], r.status_code)

    r = await cl.get(f"{PUB}/{publicada}", headers=origen_otro)
    check("nota de otro municipio por id: 404", r.status_code == 404, r.status_code)
    r = await cl.get(PUB, params={"limit": 50}, headers=origen_otro)
    check("nota de otro municipio: fuera del listado",
          r.status_code == 200 and publicada not in [n["id_noticia"] for n in r.json()], r.status_code)

    for basura in ("abc", "1e3", "99999999999", "-1", "0"):
        r = await cl.get(f"{PUB}/{basura}", headers=ORIGEN_VEC)
        check(f"id basura «{basura}»: 404", r.status_code == 404, r.status_code)

    habilitado = (await sql("SELECT habilitado FROM municipio_modulo WHERE id_municipio = :m "
                            "AND modulo_codigo = 'noticias'", m=MUN))[0]["habilitado"]
    try:
        await sql("UPDATE municipio_modulo SET habilitado = FALSE WHERE id_municipio = :m "
                  "AND modulo_codigo = 'noticias'", m=MUN)
        invalidar_modulos(MUN)
        r = await cl.get(PUB, headers=ORIGEN_VEC)
        r2 = await cl.get(f"{PUB}/{publicada}", headers=ORIGEN_VEC)
        check("módulo apagado: 404 en las dos rutas públicas", r.status_code == 404 and r2.status_code == 404,
              f"{r.status_code} {r2.status_code}")
    finally:
        await sql("UPDATE municipio_modulo SET habilitado = :h WHERE id_municipio = :m "
                  "AND modulo_codigo = 'noticias'", m=MUN, h=habilitado)
        invalidar_modulos(MUN)


async def main() -> int:
    print(f"DB_BARRERA={settings.DB_BARRERA}")
    storage.crear_signed_upload_url = _subida_falsa
    storage.borrar_objeto = _borrado_falso
    otro = (await sql("SELECT id_municipio, subdominio FROM municipios WHERE id_municipio <> :m "
                      "AND estado IN ('puesta_en_marcha','produccion','demo') AND subdominio IS NOT NULL "
                      "ORDER BY id_municipio LIMIT 1", m=MUN))[0]
    await limpiar()
    cl = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://smoke.local", headers=ORIGEN_BO)
    try:
        await parte_backoffice(cl, otro["id_municipio"])
        await parte_publica(cl, otro)
    finally:
        await cl.aclose()
        await limpiar()

    print(f"\n== {sum(RES)}/{len(RES)} OK ==")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
