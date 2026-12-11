# -*- coding: utf-8 -*-
"""
Smoke in-process — base de conocimiento de ayudas (mig 153).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_ayuda.py

SOLO LOCAL. Lo que crea lleva «smoke-ayuda» en palabras_clave y se borra al terminar. Correr con
DB_BARRERA=true y false.
Spec: planes/superpowers/specs/2026-12-10-base-conocimiento-design.md
Plan: planes/superpowers/plans/2026-12-10-base-conocimiento-vecino.md (Tasks 2 y 3)
"""
import asyncio
import os
import re
import subprocess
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

MUN = 1          # el de direccion_base: lo resuelve el Origin del portal
OTRO_MUN = 174   # otro municipio operable de la base local
MARCA = "smoke-ayuda"
URL = "/api/v1/publico/ayuda"
JS_AYUDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "js", "ayuda.js")
HTML_MAESTROS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "admin_tablas.html")
# Listas de pantallas de las apps, en sus repos hermanos (si no están al lado, el chequeo se saltea).
_HERMANOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
TS_VECINOS = os.path.join(_HERMANOS, "zaris-vecinos", "src", "lib", "ayuda.ts")
TS_AGENTES = os.path.join(_HERMANOS, "zaris-agentes", "src", "lib", "ayuda.ts")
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


async def global_(codigo: str, tema: str, pregunta: str, respuesta: str, palabras: str = "",
                  pantalla: str | None = None, modulo: str | None = None, activo: bool = True) -> int:
    return (await sql(
        "INSERT INTO ayuda_pregunta_global (codigo, tema, pantalla, modulo, pregunta, respuesta, palabras_clave, activo) "
        "VALUES (:c, :t, :p, :mo, :pr, :r, :k, :a) RETURNING id_ayuda_pregunta_global AS id",
        c=f"{MARCA}.{codigo}", t=tema, p=pantalla, mo=modulo, pr=pregunta, r=respuesta,
        k=f"{palabras}, {MARCA}", a=activo))[0]["id"]


async def propia(mun: int, tema: str, pregunta: str, respuesta: str, pantalla: str | None = None) -> int:
    return (await sql(
        "INSERT INTO ayuda_pregunta (id_municipio, tema, pantalla, pregunta, respuesta, palabras_clave) "
        "VALUES (:m, :t, :p, :pr, :r, :k) RETURNING id_ayuda_pregunta AS id",
        m=mun, t=tema, p=pantalla, pr=pregunta, r=respuesta, k=MARCA))[0]["id"]


async def limpiar() -> None:
    await sql("DELETE FROM ayuda_pregunta_global WHERE palabras_clave LIKE :k OR codigo LIKE :c",
              k=f"%{MARCA}%", c=f"{MARCA}%")
    await sql("DELETE FROM ayuda_pregunta WHERE palabras_clave LIKE :k", k=f"%{MARCA}%")


def valores_check(defn: str) -> dict[str, list[str]]:
    """Listas de un CHECK por audiencia (mig 154): {"vecino": [...], "interno": [...]}."""
    partes = re.findall(r"audiencia\)::text = '([a-z]+)'::text\)(.*?)(?=audiencia\)::text =|$)", defn, re.S)
    return {aud: re.findall(r"'([a-z0-9_]+)'::", resto) for aud, resto in partes}


def opciones_html(constante: str) -> list[str]:
    """Valores (sin el vacío) de una lista de Maestros: PANTALLAS_AYUDA, TEMAS_AYUDA o MODULOS_AYUDA."""
    html = open(HTML_MAESTROS, encoding="utf-8").read()
    m = re.search(r"const " + constante + r" = \[(.*?)\];", html, re.S)
    return re.findall(r"v: '([a-z0-9_]+)'", m.group(1)) if m else []


def codigos_ts(ruta: str) -> list[str] | None:
    """Códigos de pantalla (`codigo: '…'`) de src/lib/ayuda.ts de una app, o None si el repo no está."""
    if not os.path.exists(ruta):
        return None
    return re.findall(r"codigo: '([a-z0-9_]+)'", open(ruta, encoding="utf-8").read())


def pantallas_shell() -> list[tuple[str, str | None]]:
    """(código, enlace) de PANTALLAS_SHELL en frontend/js/ayuda.js, en orden."""
    js = open(JS_AYUDA, encoding="utf-8").read() if os.path.exists(JS_AYUDA) else ""
    m = re.search(r"PANTALLAS_SHELL = \[(.*?)\n\s*\];", js, re.S)
    filas = re.findall(r"codigo: '([a-z0-9_]+)'.*?enlace: (null|'[^']*')", m.group(1)) if m else []
    return [(c, None if e == "null" else e.strip("'")) for c, e in filas]


async def token_nivel(nivel: int) -> dict:
    u = (await sql("SELECT id_usuario FROM usuarios WHERE activo AND id_municipio = :m AND nivel_acceso = :n "
                   "AND NOT COALESCE(debe_cambiar_password, FALSE) ORDER BY id_usuario LIMIT 1", m=MUN, n=nivel))[0]
    return {"Authorization": "Bearer " + create_access_token({"sub": str(u["id_usuario"]), "mun": MUN, "sf": True})}


async def token_super() -> dict:
    u = (await sql("SELECT id_usuario FROM usuarios WHERE activo AND nivel_acceso = 0 AND id_municipio IS NULL "
                   "ORDER BY id_usuario LIMIT 1"))[0]
    return {"Authorization": "Bearer " + crear_token_super_admin(u["id_usuario"], segundo_factor=True),
            "X-Municipio": str(MUN)}


def preguntas(r) -> list[str]:
    return [p["pregunta"] for p in r.json().get("preguntas", [])] if r.status_code == 200 else []


async def main() -> int:
    from app.services import ayuda as svc
    from app.services.municipios.modulos import invalidar_modulos

    print(f"DB_BARRERA={settings.DB_BARRERA}")
    await limpiar()
    cl = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://smoke.local",
                           headers={"Origin": "https://vecinos.zaris.com.ar"})
    turnos_estaba = None
    try:
        # Las tres listas cerradas coinciden (base, servicio, Maestros).
        cks = {r["conname"]: valores_check(r["d"]) for r in await sql(
            "SELECT conname, pg_get_constraintdef(oid) AS d FROM pg_constraint WHERE conname ~ "
            "'^ck_ayuda_pregunta(_global)?_(tema|pantalla|enlace)$'")}
        temas_py = [c for c, _ in svc.TEMAS_VECINO]
        esperado = {
            "tema": {"vecino": temas_py, "interno": [c for c, _ in svc.TEMAS_INTERNO],
                     "agentes": [c for c, _ in svc.TEMAS_AGENTES]},
            "pantalla": {"vecino": list(svc.PANTALLAS_VECINO), "interno": list(svc.PANTALLAS_INTERNO),
                         "agentes": list(svc.PANTALLAS_AGENTES)},
        }
        esperado["enlace"] = esperado["pantalla"]
        for tabla in ("ayuda_pregunta_global", "ayuda_pregunta"):
            for col, listas in esperado.items():
                ck = cks.get(f"ck_{tabla}_{col}")
                check(f"listas: {col} de {tabla} en la base = servicio, por audiencia", ck == listas, ck)
        for tabla in ("ayuda_pregunta_global", "ayuda_pregunta"):
            d = (await sql("SELECT pg_get_constraintdef(oid) AS d FROM pg_constraint WHERE conname = :c",
                           c=f"ck_{tabla}_audiencia"))
            auds = re.findall(r"'([a-z]+)'::", d[0]["d"]) if d else []
            check(f"listas: audiencias de {tabla} en la base = servicio", sorted(auds) == sorted(svc.AUDIENCIAS), auds)
        check("listas: ninguna pantalla del vecino empieza con bo_ ni ag_",
              not any(p.startswith(("bo_", "ag_")) for p in svc.PANTALLAS_VECINO))
        check("listas: todas las del personal empiezan con bo_",
              all(p.startswith("bo_") for p in svc.PANTALLAS_INTERNO))
        check("listas: todas las de agentes empiezan con ag_",
              all(p.startswith("ag_") for p in svc.PANTALLAS_AGENTES))
        check("listas: las del ingreso de agentes están entre las de agentes",
              set(svc.PANTALLAS_INGRESO_AGENTES) <= set(svc.PANTALLAS_AGENTES))
        for aud, pant in (("interno", "turnos"), ("vecino", "bo_turnos"), ("agentes", "bo_inicio"),
                          ("interno", "ag_inicio")):
            try:
                await sql("INSERT INTO ayuda_pregunta_global (codigo, audiencia, tema, pantalla, pregunta, respuesta, "
                          "palabras_clave) VALUES (:c, :a, 'turnos', :p, 'x', 'x', :k)",
                          c=f"{MARCA}.cruce.{aud}", a=aud, p=pant, k=MARCA)
                check(f"base: {aud} con pantalla {pant} rechazada", False, "se guardó")
            except Exception as e:
                check(f"base: {aud} con pantalla {pant} rechazada", "check" in str(e).lower(), str(e)[:120])
        temas_todos = temas_py + [c for c, _ in svc.TEMAS_INTERNO if c not in temas_py]
        temas_todos += [c for c, _ in svc.TEMAS_AGENTES if c not in temas_todos]
        check("listas: temas de Maestros = servicio (las tres audiencias)",
              opciones_html("TEMAS_AYUDA") == temas_todos, opciones_html("TEMAS_AYUDA"))
        check("listas: pantallas de Maestros = servicio (las tres audiencias)",
              opciones_html("PANTALLAS_AYUDA")
              == list(svc.PANTALLAS_VECINO) + list(svc.PANTALLAS_INTERNO) + list(svc.PANTALLAS_AGENTES),
              opciones_html("PANTALLAS_AYUDA"))
        check("listas: audiencias de Maestros = servicio (las dos tablas)",
              re.findall(r"field: 'audiencia'.*?options: \[(.*?)\]", open(HTML_MAESTROS, encoding="utf-8").read(), re.S)
              and all(re.findall(r"v: '([a-z]+)'", o) == list(svc.AUDIENCIAS) for o in re.findall(
                  r"field: 'audiencia'.*?options: \[(.*?)\]", open(HTML_MAESTROS, encoding="utf-8").read(), re.S)))
        for nombre, ruta, lista in (("zaris-vecinos", TS_VECINOS, list(svc.PANTALLAS_VECINO)),
                                    ("zaris-agentes", TS_AGENTES, list(svc.PANTALLAS_AGENTES))):
            cods = codigos_ts(ruta)
            if cods is None:
                print(f"  SKIP listas: pantallas de {nombre} (no está el archivo: repo hermano ausente o sin la lupa)")
                continue
            cods = [c for c in cods if c != "sin_lupa"]
            check(f"listas: pantallas de {nombre} (src/lib/ayuda.ts) = servicio", cods == lista, cods)
        html_m = open(HTML_MAESTROS, encoding="utf-8").read()
        check("Maestros avisa que las preguntas del ingreso se ven sin sesión",
              html_m.count("se ven sin iniciar sesión") == 2)
        check("Maestros no promete teléfonos tocables al personal",
              "Los teléfonos se pueden tocar para llamar." not in html_m)
        # Etiquetas de los temas: un tema de una sola audiencia lleva su prefijo («Portal · », «Personal · »,
        # «Agentes · »); uno compartido, ninguno (si no, quien carga una pregunta de la app duda si vale).
        m_t = re.search(r"const TEMAS_AYUDA = \[(.*?)\];", html_m, re.S)
        etiquetas = dict(re.findall(r"v: '([a-z0-9_]+)', l: '([^']*)'", m_t.group(1))) if m_t else {}
        prefijos = {"vecino": "Portal · ", "interno": "Personal · ", "agentes": "Agentes · "}
        listas_t = {"vecino": {c for c, _ in svc.TEMAS_VECINO}, "interno": {c for c, _ in svc.TEMAS_INTERNO},
                    "agentes": {c for c, _ in svc.TEMAS_AGENTES}}
        mal_et = []
        for cod, et in etiquetas.items():
            auds = [a for a, cs in listas_t.items() if cod in cs]
            con_prefijo = [a for a, pre in prefijos.items() if et.startswith(pre)]
            if (len(auds) > 1 and con_prefijo) or (len(auds) == 1 and con_prefijo != auds):
                mal_et.append(f"{cod}: {et}")
        check("Maestros: prefijo de audiencia solo en los temas de una sola audiencia", etiquetas and not mal_et, mal_et)
        check("Maestros: el aviso del ingreso nombra a la app de agentes",
              html_m.count("se ven sin iniciar sesión") == 2
              and all("app de agentes" in h for h in re.findall(r"hint: '([^']*se ven sin iniciar sesión[^']*)'", html_m)))
        m_e = re.search(r"audiencia: \{([^}]*)\}", html_m[html_m.find("const ENUM_LABELS"):])
        check("Maestros: el listado traduce las tres audiencias",
              bool(m_e) and set(re.findall(r"([a-z]+): '", m_e.group(1))) == set(svc.AUDIENCIAS),
              m_e.group(1) if m_e else None)
        # El reconocimiento de pantallas del panel (también con las URL de Cloudflare Pages, sin .html).
        raiz = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        prueba = subprocess.run(["node", os.path.join(raiz, "tools", "prueba_ayuda_pantallas.js"), JS_AYUDA],
                                capture_output=True, text=True, encoding="utf-8")
        check("ayuda.js: reconoce las pantallas por su URL (node)", prueba.returncode == 0,
              (prueba.stdout + prueba.stderr)[-400:])
        shell = [c for c, _ in pantallas_shell()]
        check("listas: pantallas del shell (ayuda.js) = servicio sin las del ingreso",
              shell == [p for p in svc.PANTALLAS_INTERNO if p not in svc.PANTALLAS_INGRESO], shell)
        mods_base = sorted(r["modulo_codigo"] for r in await sql("SELECT modulo_codigo FROM modulos WHERE activo"))
        check("listas: módulos de Maestros = catálogo de módulos", sorted(opciones_html("MODULOS_AYUDA")) == mods_base,
              opciones_html("MODULOS_AYUDA"))

        await global_("inscripcion", "tramites", "¿Cómo hago la inscripción profesional?", "Desde Trámites.")
        await global_("turnos", "turnos", "¿Cómo pido turnos cardenal?", "Desde Turnos.", pantalla="turnos", modulo="turnos")
        await global_("pozo", "reclamos", "¿Cómo aviso de un problema en la calle?", "Con un reclamo.",
                      palabras="pozo, bache")
        await global_("correo", "cuenta", "No me llegó el correo de activación", "Revisá el correo no deseado.",
                      pantalla="activar")
        await global_("turnos_otra", "turnos", "¿Qué pasa si falto a un turno cardenal?", "Se libera el turno.",
                      pantalla="inicio")
        await global_("baja", "cuenta", "Pregunta dada de baja", "No se ve.", activo=False)
        await propia(MUN, "portal", "¿Dónde queda la Municipalidad?", "En la plaza.")
        await propia(OTRO_MUN, "portal", "Pregunta de otro municipio", "No se ve desde el 1.")

        r = await cl.get(URL)
        b = r.json() if r.status_code == 200 else {}
        origenes = {p["pregunta"]: p["origen"] for p in b.get("preguntas", [])}
        check("sin q: 200", r.status_code == 200, r.status_code)
        check("sin q: trae la de ZARIS", origenes.get("¿Cómo pido turnos cardenal?") == "zaris", origenes)
        check("sin q: trae la del municipio", origenes.get("¿Dónde queda la Municipalidad?") == "municipio")
        check("sin q: trae los temas", [t["codigo"] for t in b.get("temas", [])] == temas_py)
        check("aislamiento: la de otro municipio no aparece", "Pregunta de otro municipio" not in origenes)
        check("inactiva: no aparece", "Pregunta dada de baja" not in origenes)
        campos = set(b["preguntas"][0]) if b.get("preguntas") else set()
        check("forma de cada pregunta", campos == {"id", "origen", "tema", "pantalla", "pregunta", "respuesta",
                                                     "enlace", "enlace_texto"}, campos)

        check("sin acentos: «inscripcion» encuentra «inscripción»",
              "¿Cómo hago la inscripción profesional?" in preguntas(await cl.get(URL, params={"q": "inscripcion"})))
        check("prefijo: «turn» encuentra «turnos»",
              "¿Cómo pido turnos cardenal?" in preguntas(await cl.get(URL, params={"q": "turn"})))
        check("sinónimo: «pozo» encuentra por palabras asociadas",
              "¿Cómo aviso de un problema en la calle?" in preguntas(await cl.get(URL, params={"q": "pozo"})))
        check("si no hay todas las palabras, alcanza con alguna",
              "No me llegó el correo de activación" in preguntas(await cl.get(URL, params={"q": "correo xyzzy"})))
        check("aislamiento con q",
              "Pregunta de otro municipio" not in preguntas(await cl.get(URL, params={"q": "municipio"})))

        r = await cl.get(URL, params={"q": "turno & | ! :* ()"})
        check("texto hostil: 200", r.status_code == 200, r.text[:200])
        r = await cl.get(URL, params={"q": "de la el"})
        check("solo palabras vacías: lista vacía", r.status_code == 200 and r.json()["preguntas"] == [], r.text[:200])
        r = await cl.get(URL, params={"q": "a" * 500})
        check("q larguísimo: 422", r.status_code == 422, r.status_code)
        r = await cl.get(URL, params={"pantalla": "nada"})
        check("pantalla inexistente: 422", r.status_code == 422, r.status_code)
        await global_("empate_a", "turnos", "Pregunta empate gorrion", "Igual.", pantalla="turnos")
        await global_("empate_b", "turnos", "Pregunta empate gorrion", "Igual.", pantalla="inicio")
        r = await cl.get(URL, params={"q": "empate gorrion", "pantalla": "inicio"})
        pants = [p["pantalla"] for p in r.json().get("preguntas", [])] if r.status_code == 200 else []
        check("a igual relevancia, primero la de la pantalla actual", pants[:1] == ["inicio"], pants)

        # La pregunta que coincide gana a una respuesta que solo repite las palabras (caso real con
        # «no me llegó el correo»): con varias palabras y un prefijo («corre…») que coincide con más de una
        # palabra de la fila («correo», «corregirlo»), ts_rank le da 0. «chingolo» identifica las filas de prueba.
        await global_("rango_resp", "cuenta", "El municipio ya me cargó chingolo. ¿Cómo genero mi usuario?",
                      "En el registro tocá «Ya estoy registrado en el municipio», ingresá tu documento y tocá «Enviarme el correo».\n\nTe llega un correo a la casilla que tiene registrada el municipio: abrí el enlace, elegí una contraseña y tocá «Generar mi usuario».\n\nSi el correo no te llega porque esa casilla ya no la usás, acercate a una oficina de atención del municipio para actualizarla.", palabras="generar usuario, ya estoy registrado, me cargaron, cuenta existente")
        await global_("rango_preg", "cuenta", "No me llegó el correo chingolo para confirmar el registro.",
                      "Puede tardar unos minutos. Revisá la carpeta de correo no deseado (spam) y la de promociones.\n\nSi no aparece, pedí otro desde el registro con «Ya estoy registrado en el municipio»: podés pedir uno nuevo cada 5 minutos.\n\nSi te registraste con un correo equivocado, acercate a una oficina de atención del municipio para corregirlo.",
                      palabras="mail, email, correo, no llega, activacion, confirmar registro, spam")
        lista = preguntas(await cl.get(URL, params={"q": "no me llegó el correo"}))
        pos = {t: (lista.index(t) if t in lista else 99) for t in
               ("No me llegó el correo chingolo para confirmar el registro.",
                "El municipio ya me cargó chingolo. ¿Cómo genero mi usuario?")}
        check("la pregunta que coincide va antes que la respuesta que repite las palabras",
              pos["No me llegó el correo chingolo para confirmar el registro."]
              < pos["El municipio ya me cargó chingolo. ¿Cómo genero mi usuario?"], pos)

        # Contenido de ZARIS para el personal (mig 154b): códigos, listas, enlaces y el tema del ingreso.
        enlazables = {c for c, e in pantallas_shell() if e}
        internas = await sql("SELECT codigo, tema, pantalla, modulo, enlace FROM ayuda_pregunta_global "
                             "WHERE activo AND audiencia = 'interno' AND codigo NOT LIKE :c", c=f"{MARCA}%")
        temas_int = {c for c, _ in svc.TEMAS_INTERNO}
        mal = [f["codigo"] for f in internas if not f["codigo"].startswith("interno.")
               or f["tema"] not in temas_int
               or (f["pantalla"] is not None and f["pantalla"] not in svc.PANTALLAS_INTERNO)
               or (f["enlace"] is not None and f["enlace"] not in enlazables)
               or (f["tema"] == "ingreso" and (f["modulo"] is not None
                                               or f["pantalla"] not in (None, *svc.PANTALLAS_INGRESO)))]
        check("contenido del personal cargado", len(internas) >= 150, len(internas))
        check("contenido del personal: códigos, temas, pantallas, enlaces e ingreso coherentes", not mal, mal)

        # Contenido de ZARIS para la app de agentes (mig 155b). Enlazables: las pantallas de lista o de alta
        # (las que tienen ruta de «Ir a…» en zaris-agentes/src/lib/ayuda.ts).
        enlazables_ag = {"ag_inicio", "ag_ot", "ag_relevamientos", "ag_relevamiento_nuevo", "ag_entradas",
                         "ag_escanear", "ag_avisos", "ag_cuenta", "ag_acerca"}
        de_agentes = await sql("SELECT codigo, tema, pantalla, modulo, enlace, enlace_texto, respuesta "
                               "FROM ayuda_pregunta_global WHERE activo AND audiencia = 'agentes' AND codigo NOT LIKE :c",
                               c=f"{MARCA}%")
        temas_ag = {c for c, _ in svc.TEMAS_AGENTES}
        mal = [f["codigo"] for f in de_agentes if not f["codigo"].startswith("agentes.")
               or f["tema"] not in temas_ag
               or (f["pantalla"] is not None and f["pantalla"] not in svc.PANTALLAS_AGENTES)
               or (f["enlace"] is not None and (f["enlace"] not in enlazables_ag or not f["enlace_texto"]))
               or f["modulo"] not in (None, "ot_agente", "reclamos", "entradas")
               or (f["tema"] == "ingreso" and (f["modulo"] is not None
                                               or f["pantalla"] not in (None, *svc.PANTALLAS_INGRESO_AGENTES)))]
        check("contenido de la app de agentes cargado", len(de_agentes) >= 30, len(de_agentes))
        check("contenido de la app de agentes: códigos, temas, pantallas, módulos y enlaces coherentes", not mal, mal)
        numeros = [f"{f['codigo']}: {d}" for f in de_agentes for d in re.findall(r"\d(?:[\d -]*\d)?", f["respuesta"])
                   if len(re.sub(r"\D", "", d)) >= 7]
        check("las respuestas de la app de agentes no tienen números de teléfono", not numeros, numeros)
        # Desde la mig 112 terminar la OT deja el reclamo «Resuelto» (la auditoría es posterior y manual) y los
        # relevamientos pasan por la asignación automática: ninguna respuesta puede prometer otra cosa.
        viejas = [f["codigo"] for f in de_agentes if "pasa a auditoría" in f["respuesta"]
                  or "queda «Sin asignar»" in f["respuesta"]]
        check("las respuestas de la app de agentes no describen el cierre de antes de la mig 112", not viejas, viejas)

        # Ningún número de las respuestas de ZARIS se vuelve un link de teléfono en el portal, salvo el 911
        # (misma regla que zaris-vecinos/src/lib/telefonos.ts). Un ejemplo de teléfono o «100 × 100 píxeles»
        # llamaba a un particular o a los bomberos.
        cortos = {"100", "101", "102", "103", "105", "106", "107", "108", "112", "134", "135", "137", "141",
                  "144", "145", "147", "911"}
        links = []
        for f in await sql("SELECT codigo, respuesta FROM ayuda_pregunta_global WHERE activo AND audiencia = 'vecino' "
                           "AND codigo NOT LIKE :c", c=f"{MARCA}%"):
            for i, trozo in enumerate(re.split(r"(\d(?:[\d -]*\d)?)", f["respuesta"])):
                dig = re.sub(r"\D", "", trozo)
                if i % 2 == 1 and (dig in cortos or re.match(r"^0(800|810)\d{6,}$", dig) or len(dig) >= 8) \
                        and dig != "911":
                    links.append(f"{f['codigo']}: {dig}")
        check("las respuestas de ZARIS no tienen números que se vuelvan teléfonos (salvo el 911)", not links, links)

        # Módulo deshabilitado: sus preguntas no salen.
        turnos_estaba = (await sql("SELECT habilitado FROM municipio_modulo WHERE id_municipio = :m "
                                   "AND modulo_codigo = 'turnos'", m=MUN))[0]["habilitado"]
        await sql("UPDATE municipio_modulo SET habilitado = FALSE WHERE id_municipio = :m AND modulo_codigo = 'turnos'",
                  m=MUN)
        invalidar_modulos(MUN)
        check("módulo deshabilitado: sin q no aparece", "¿Cómo pido turnos cardenal?" not in preguntas(await cl.get(URL)))
        check("módulo deshabilitado: con q no aparece",
              "¿Cómo pido turnos cardenal?" not in preguntas(await cl.get(URL, params={"q": "turnos"})))
        await sql("UPDATE municipio_modulo SET habilitado = :h WHERE id_municipio = :m AND modulo_codigo = 'turnos'",
                  m=MUN, h=turnos_estaba)
        invalidar_modulos(MUN)
        turnos_estaba = None

        # Noticias (mig 156c): con el módulo, el vecino ve sus preguntas; sin el módulo, no.
        nota = "¿Dónde veo las noticias del municipio?"
        check("noticias: con el módulo, la pregunta del vecino aparece", nota in preguntas(await cl.get(URL)))
        noticias_estaba = (await sql("SELECT habilitado FROM municipio_modulo WHERE id_municipio = :m "
                                     "AND modulo_codigo = 'noticias'", m=MUN))[0]["habilitado"]
        try:
            await sql("UPDATE municipio_modulo SET habilitado = FALSE WHERE id_municipio = :m "
                      "AND modulo_codigo = 'noticias'", m=MUN)
            invalidar_modulos(MUN)
            check("noticias: sin el módulo, la pregunta del vecino no aparece",
                  nota not in preguntas(await cl.get(URL, params={"q": "noticias"})))
        finally:
            await sql("UPDATE municipio_modulo SET habilitado = :h WHERE id_municipio = :m "
                      "AND modulo_codigo = 'noticias'", m=MUN, h=noticias_estaba)
            invalidar_modulos(MUN)

        # Maestros.
        admin, sup = await token_nivel(1), await token_super()
        cuerpo = {"codigo": f"{MARCA}.maestros", "audiencia": "vecino", "tema": "portal",
                  "pregunta": "Pregunta desde Maestros", "respuesta": "Respuesta.", "palabras_clave": MARCA}
        r = await cl.post("/api/v1/admin/ayuda_pregunta_global", json=cuerpo, headers=admin)
        check("Maestros: el administrador no escribe las de ZARIS (403)", r.status_code == 403, r.status_code)
        antes = (await sql("SELECT count(*) AS n FROM super_admin_acceso WHERE detalle LIKE '%ayuda_pregunta_global%'"))[0]["n"]
        r = await cl.post("/api/v1/admin/ayuda_pregunta_global", json=cuerpo, headers=sup)
        despues = (await sql("SELECT count(*) AS n FROM super_admin_acceso WHERE detalle LIKE '%ayuda_pregunta_global%'"))[0]["n"]
        check("Maestros: el super escribe las de ZARIS", r.status_code in (200, 201), f"{r.status_code} {r.text[:200]}")
        check("Maestros: queda registrado", despues == antes + 1, f"{antes} → {despues}")
        propia_body = {k: v for k, v in cuerpo.items() if k != "codigo"}
        r = await cl.post("/api/v1/admin/ayuda_pregunta", json=propia_body, headers=admin)
        fila = await sql("SELECT id_municipio FROM ayuda_pregunta WHERE pregunta = 'Pregunta desde Maestros'")
        check("Maestros: el administrador carga una propia en su municipio",
              r.status_code in (200, 201) and fila and fila[0]["id_municipio"] == MUN, f"{r.status_code} {r.text[:200]}")
        r = await cl.post("/api/v1/admin/ayuda_pregunta", json={**propia_body, "tema": "nada"}, headers=admin)
        check("Maestros: tema fuera de la lista da 422", r.status_code == 422, f"{r.status_code} {r.text[:200]}")
    finally:
        if turnos_estaba is not None:
            await sql("UPDATE municipio_modulo SET habilitado = :h WHERE id_municipio = :m "
                      "AND modulo_codigo = 'turnos'", m=MUN, h=turnos_estaba)
            invalidar_modulos(MUN)
        await cl.aclose()
        await limpiar()

    print(f"\n== {sum(RES)}/{len(RES)} OK ==")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
