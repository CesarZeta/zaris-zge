# -*- coding: utf-8 -*-
"""
Smoke in-process — trámites de empresa desde el portal (spec
planes/superpowers/specs/2026-12-09-tramites-empresa-portal-design.md; plan Tasks 5 a 7).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_tramites_empresa.py
    (repetir con $env:DB_BARRERA="true")

SOLO LOCAL. App FastAPI real con httpx.ASGITransport; los datos los prepara el dueño de la base
(SesionSistema). Storage y mails simulados. Cada corrida borra lo que crea.
"""
import asyncio
import json
import os
import sys
import uuid
from typing import Optional

import httpx

os.environ.setdefault("ENV_FILE", ".env.local")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")
settings.RESEND_API_KEY = ""

from app.core import storage as _storage  # noqa: E402
from app.core.auth import create_access_token, crear_token_ciudadano  # noqa: E402
from app.core.sistema import SesionSistema as AsyncSessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.services import email as svc_email  # noqa: E402
from app.services.identidad import MSG_IDENTIDAD_PORTAL  # noqa: E402
from app.services.tramites import ciclo_vida as _ciclo_vida  # noqa: E402
from app.services.tramites import documentos as _svc_docs  # noqa: E402

MSG_SOLO_LECTURA = "Tu representación no te permite actuar en nombre de esta empresa."
MSG_REPRESENTACION_PORTAL = ("Para iniciar este trámite a nombre de la empresa, tu representación tiene que estar "
                             "validada en el municipio. Acercate con el estatuto o el poder.")

SUBIDOS: list[str] = []
MAILS: list[dict] = []


async def _subir_falso(path, contenido, content_type, bucket=None, **kw):
    SUBIDOS.append(path)


async def _borrar_falso(path, bucket=None):
    pass


async def _descargar_falso(path, *a, **kw):
    return b"%PDF-1.4 smoke"


async def _capturar(to, subject, body_html, body_text=None, from_override=None):
    MAILS.append({"to": to, "subject": subject, "html": body_html})
    return True


_storage.subir_objeto = _subir_falso
_storage.borrar_objeto = _borrar_falso
_svc_docs.descargar_bytes = _descargar_falso
svc_email.enviar_mail = _capturar
_ciclo_vida.enviar_mail = _capturar

OK = FAIL = 0


def check(cond: bool, nombre: str, detalle: str = "") -> None:
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK   {nombre}")
    else:
        FAIL += 1
        print(f"  FAIL {nombre} {detalle}")


async def q1(sql: str, **p) -> Optional[dict]:
    async with AsyncSessionLocal() as s:
        row = (await s.execute(text(sql), p)).mappings().first()
        return dict(row) if row else None


async def qn(sql: str, **p) -> list[dict]:
    async with AsyncSessionLocal() as s:
        return [dict(r) for r in (await s.execute(text(sql), p)).mappings().all()]


async def ejecutar(sql: str, **p) -> Optional[dict]:
    async with AsyncSessionLocal() as s:
        res = await s.execute(text(sql), p)
        row = res.mappings().first() if res.returns_rows else None
        await s.commit()
        return dict(row) if row else None


class Ctx:
    mun: int
    emp: int            # empresa de prueba
    emp_ajena: int      # empresa sin vinculación con nadie de la prueba
    rl: int             # Representante Legal (actúa)
    ca: int             # Contacto Autorizado (solo ve), con una vinculación vieja de Representante Legal inactiva
    ajeno: int          # vecino sin vinculación
    v_rl: int           # id de la vinculación del Representante Legal
    tipos: dict[str, int]
    tipo_emp: dict      # inspeccion-bromatologica (solo empresa, sin documentos del alta)
    tipo_mixto: int     # recurso-administrativo (ciudadano y empresa)
    h: dict[str, dict]  # headers por persona
    ha: dict            # admin del backoffice
    tramites: list[int]
    agente: int


def _datos_inspeccion(x: Ctx) -> dict:
    return {"motivo": "Smoke de trámites de empresa", "rubro_solicitud": x.tipo_emp["opcion"]}


async def preparar() -> Ctx:
    x = Ctx()
    x.tramites = []
    x.mun = (await q1("SELECT id_municipio FROM municipios WHERE direccion_base LIMIT 1"))["id_municipio"]
    x.tipos = {r["tipo"]: r["id"] for r in await qn("SELECT id, tipo FROM tipo_representacion")}
    personas = await qn(
        "SELECT c.id_ciudadano FROM ciudadanos c WHERE c.activo AND c.id_municipio = :m "
        "AND EXISTS (SELECT 1 FROM ciudadano_credencial cc WHERE cc.id_ciudadano = c.id_ciudadano AND cc.activo "
        "            AND cc.activado_en IS NOT NULL) "
        "AND NOT EXISTS (SELECT 1 FROM ciudadano_empresa ce WHERE ce.id_ciudadano = c.id_ciudadano) "
        "ORDER BY c.id_ciudadano LIMIT 3", m=x.mun)
    assert len(personas) == 3, "faltan vecinos con cuenta activada y sin empresas"
    x.rl, x.ca, x.ajeno = (p["id_ciudadano"] for p in personas)
    act = (await q1("SELECT id FROM actividades ORDER BY id LIMIT 1"))["id"]

    async def _empresa(nombre: str) -> int:
        return (await ejecutar(
            "INSERT INTO empresas (cuit, nombre, id_actividad, telefono, email, email_chk, activo, id_municipio) "
            "VALUES (:c, :n, :a, '1100000000', 'empresa-smoke@example.com', FALSE, TRUE, :m) RETURNING id_empresa",
            c="30" + str(uuid.uuid4().int)[:8] + "9", n=nombre, a=act, m=x.mun))["id_empresa"]

    x.emp = await _empresa("Empresa smoke trámites")
    x.emp_ajena = await _empresa("Empresa smoke ajena")

    async def _vinc(c: int, tipo: str, activo: bool = True) -> int:
        return (await ejecutar(
            "INSERT INTO ciudadano_empresa (id_ciudadano, id_empresa, id_tipo_representacion, activo, id_municipio) "
            "VALUES (:c, :e, :t, :a, :m) RETURNING id", c=c, e=x.emp, t=x.tipos[tipo], a=activo, m=x.mun))["id"]

    x.v_rl = await _vinc(x.rl, "Representante Legal")
    await _vinc(x.ca, "Representante Legal", activo=False)   # Review Focus 2: vieja inactiva que actuaba
    await _vinc(x.ca, "Contacto Autorizado")
    t = await q1("SELECT id_tipo_tramite, id_version_publicada FROM tipo_tramite WHERE id_municipio = :m "
                 "AND codigo = 'inspeccion-bromatologica' AND activo", m=x.mun)
    op = await q1("SELECT opciones_jsonb AS o FROM tipo_tramite_campo WHERE id_tipo_tramite_version = :v "
                  "AND nombre_interno = 'rubro_solicitud'", v=t["id_version_publicada"])
    t["opcion"] = op["o"][0]["valor"]
    x.tipo_emp = t
    x.tipo_mixto = (await q1("SELECT id_tipo_tramite FROM tipo_tramite WHERE id_municipio = :m "
                             "AND codigo = 'recurso-administrativo' AND activo", m=x.mun))["id_tipo_tramite"]
    x.h = {k: {"Authorization": "Bearer " + crear_token_ciudadano(v, x.mun)}
           for k, v in (("rl", x.rl), ("ca", x.ca), ("ajeno", x.ajeno))}
    admin = (await q1("SELECT id_usuario FROM usuarios WHERE email = 'ciudadanovl@municipio.gob.ar'"))["id_usuario"]
    x.ha = {"Authorization": "Bearer " + create_access_token({"sub": str(admin), "mun": x.mun, "sf": True})}
    x.agente = (await q1("SELECT id_agente FROM agentes WHERE activo AND id_municipio = :m ORDER BY id_agente LIMIT 1",
                         m=x.mun))["id_agente"]
    return x


async def limpiar(x: Ctx) -> None:
    await ejecutar("UPDATE tipo_tramite SET exige_identidad_validada = FALSE, exige_representacion_validada = FALSE "
                   "WHERE id_tipo_tramite = :t", t=x.tipo_emp["id_tipo_tramite"])
    await ejecutar("DELETE FROM ciudadano_identidad_validacion WHERE id_ciudadano = :c AND observacion = 'smoke-empresa'",
                   c=x.rl)
    ids = [r["id_tramite"] for r in await qn("SELECT id_tramite FROM tramite WHERE id_empresa_iniciadora IN (:a, :b)",
                                              a=x.emp, b=x.emp_ajena)]
    for idt in ids:
        for tabla in ("tramite_documento", "tramite_pedido_iniciador", "tramite_aprobacion", "tramite_movimiento"):
            await ejecutar(f"DELETE FROM {tabla} WHERE id_tramite = :t", t=idt)
        await ejecutar("DELETE FROM encuesta_envio WHERE id_tramite = :t", t=idt)
        await ejecutar("DELETE FROM ciudadano_aviso WHERE recurso_tipo = 'tramite' AND recurso_id = :t", t=idt)
        await ejecutar("DELETE FROM tramite WHERE id_tramite = :t", t=idt)
    for e in (x.emp, x.emp_ajena):
        await ejecutar("DELETE FROM ciudadano_empresa_validacion WHERE id_ciudadano_empresa IN "
                       "(SELECT id FROM ciudadano_empresa WHERE id_empresa = :e)", e=e)
        await ejecutar("DELETE FROM ciudadano_empresa WHERE id_empresa = :e", e=e)
        await ejecutar("DELETE FROM empresas WHERE id_empresa = :e", e=e)


async def _tramite_ventanilla(x: Ctx, emp: int) -> dict:
    """Trámite de empresa cargado en la ventanilla, sin representante, con un documento del agente."""
    v = await q1("SELECT v.id_tipo_tramite_version AS ver, e.id_tipo_tramite_estado AS est FROM tipo_tramite_version v "
                 "JOIN tipo_tramite_estado e ON e.id_tipo_tramite_version = v.id_tipo_tramite_version AND e.es_inicial "
                 "WHERE v.id_tipo_tramite_version = :v", v=x.tipo_emp["id_version_publicada"])
    numero = "SMK-EMP-" + uuid.uuid4().hex[:8]
    t = await ejecutar(
        "INSERT INTO tramite (numero_expediente, id_tipo_tramite_version, asunto, iniciador_tipo, id_empresa_iniciadora, "
        "id_agente_iniciador, id_tipo_tramite_estado_actual, id_municipio) "
        "VALUES (:n, :v, 'Smoke ventanilla', 'empresa', :e, :ag, :est, :m) RETURNING id_tramite",
        n=numero, v=v["ver"], e=emp, ag=x.agente, est=v["est"], m=x.mun)
    x.tramites.append(t["id_tramite"])
    await ejecutar("INSERT INTO tramite_movimiento (id_tramite, orden_secuencial, tipo, id_agente, id_estado_destino, "
                   "id_municipio) VALUES (:t, 1, 'creacion', :ag, :est, :m)",
                   t=t["id_tramite"], ag=x.agente, est=v["est"], m=x.mun)
    doc_ag = await ejecutar(
        "INSERT INTO tramite_documento (id_tramite, nombre, nombre_archivo_original, storage_path, mime_type, "
        "tamano_bytes, hash_sha256, posicion_orden, id_agente_subio, id_municipio) "
        "VALUES (:t, 'interno.pdf', 'interno.pdf', 'smoke/interno.pdf', 'application/pdf', 10, 'x', 1, :ag, :m) "
        "RETURNING id_tramite_documento", t=t["id_tramite"], ag=x.agente, m=x.mun)
    doc_rep = await ejecutar(
        "INSERT INTO tramite_documento (id_tramite, nombre, nombre_archivo_original, storage_path, mime_type, "
        "tamano_bytes, hash_sha256, posicion_orden, id_ciudadano_subio, id_municipio) "
        "VALUES (:t, 'del-rep.pdf', 'del-rep.pdf', 'smoke/rep.pdf', 'application/pdf', 10, 'x', 2, :c, :m) "
        "RETURNING id_tramite_documento", t=t["id_tramite"], c=x.rl, m=x.mun)
    return {"id": t["id_tramite"], "numero": numero, "doc_agente": doc_ag["id_tramite_documento"],
            "doc_rep": doc_rep["id_tramite_documento"]}


async def _iniciar(c, x: Ctx, quien: str, emp: Optional[int] = None, tipo: Optional[int] = None):
    data = {"id_tipo_tramite": str(tipo or x.tipo_emp["id_tipo_tramite"]),
            "datos": json.dumps(_datos_inspeccion(x)), "documentos": "[]"}
    if emp is not None:
        data["empresa"] = str(emp)
    return await c.post("/api/v1/publico/tramites", headers=x.h[quien], data=data)


async def _cuantos_de(emp: int) -> int:
    return (await q1("SELECT count(*) AS n FROM tramite WHERE id_empresa_iniciadora = :e", e=emp))["n"]


# ── Task 5 ──────────────────────────────────────────────────────────────────

async def test_ajena_404_en_todas(c, x: Ctx) -> None:
    print("[1] Empresa ajena: 404 en las 8 rutas")
    tv = await _tramite_ventanilla(x, x.emp_ajena)
    e = {"empresa": str(x.emp_ajena)}
    base = "/api/v1/publico/tramites"
    pedido = await ejecutar("INSERT INTO tramite_pedido_iniciador (id_tramite, texto, id_agente_pide, id_municipio) "
                            "VALUES (:t, 'smoke', :ag, :m) RETURNING id_tramite_pedido",
                            t=tv["id"], ag=x.agente, m=x.mun)
    rutas = [
        ("GET tipos", c.get(f"{base}/tipos", headers=x.h["rl"], params=e)),
        ("GET tipo", c.get(f"{base}/tipos/{x.tipo_emp['id_tipo_tramite']}", headers=x.h["rl"], params=e)),
        ("GET lista", c.get(base, headers=x.h["rl"], params=e)),
        ("GET detalle", c.get(f"{base}/{tv['id']}", headers=x.h["rl"], params=e)),
        ("GET contenido", c.get(f"{base}/{tv['id']}/documentos/{tv['doc_rep']}/contenido", headers=x.h["rl"], params=e)),
        ("POST alta", _iniciar(c, x, "rl", emp=x.emp_ajena)),
        ("POST documentos", c.post(f"{base}/{tv['id']}/documentos", headers=x.h["rl"],
                                   data={"documentos": "[]", **e}, files=[("archivos", ("a.pdf", b"%PDF-1.4", "application/pdf"))])),
        ("POST responder", c.post(f"{base}/{tv['id']}/pedidos/{pedido['id_tramite_pedido']}/responder",
                                  headers=x.h["rl"], data={"texto": "respuesta smoke", **e})),
    ]
    for nombre, coro in rutas:
        r = await coro
        check(r.status_code == 404, f"{nombre} 404", f"{r.status_code} {r.text[:150]}")


async def test_iniciar_representante_legal(c, x: Ctx) -> None:
    print("[2] El Representante Legal inicia un tipo solo de empresa")
    r = await c.get("/api/v1/publico/tramites/tipos", headers=x.h["rl"])
    ids = {t["id_tipo_tramite"] for t in r.json()} if r.status_code == 200 else set()
    check(x.tipo_emp["id_tipo_tramite"] not in ids and x.tipo_mixto in ids,
          "a nombre propio: sin el de empresa, con el mixto", str(ids))
    r = await c.get("/api/v1/publico/tramites/tipos", headers=x.h["rl"], params={"empresa": x.emp})
    ids = {t["id_tipo_tramite"]: t for t in r.json()} if r.status_code == 200 else {}
    check(x.tipo_emp["id_tipo_tramite"] in ids and x.tipo_mixto in ids, "a nombre de la empresa: los dos", str(list(ids)))
    r = await _iniciar(c, x, "rl", emp=x.emp)
    check(r.status_code == 201, "alta 201", f"{r.status_code} {r.text[:200]}")
    if r.status_code != 201:
        return
    t = await q1("SELECT iniciador_tipo, id_empresa_iniciadora, id_ciudadano_iniciador, id_ciudadano_representante, "
                 "id_agente_iniciador FROM tramite WHERE id_tramite = :t", t=r.json()["id_tramite"])
    check(t["iniciador_tipo"] == "empresa" and t["id_empresa_iniciadora"] == x.emp, "iniciador empresa", str(t))
    check(t["id_ciudadano_representante"] == x.rl and t["id_ciudadano_iniciador"] is None
          and t["id_agente_iniciador"] is None, "representante = el del token", str(t))
    m = await q1("SELECT id_ciudadano_actor FROM tramite_movimiento WHERE id_tramite = :t AND tipo = 'creacion'",
                 t=r.json()["id_tramite"])
    check(m and m["id_ciudadano_actor"] == x.rl, "movimiento de creación con el representante", str(m))


async def test_contacto_autorizado(c, x: Ctx) -> None:
    print("[3] Contacto Autorizado (con una vieja de Representante Legal inactiva): ve y no actúa")
    tv = await _tramite_ventanilla(x, x.emp)
    e = {"empresa": str(x.emp)}
    base = "/api/v1/publico/tramites"
    r = await c.get(base, headers=x.h["ca"], params=e)
    check(r.status_code == 200 and any(t["id_tramite"] == tv["id"] for t in r.json()), "lista 200 con el trámite",
          f"{r.status_code} {r.text[:150]}")
    r = await c.get(f"{base}/{tv['id']}", headers=x.h["ca"], params=e)
    check(r.status_code == 200, "detalle 200", f"{r.status_code} {r.text[:150]}")
    r = await c.get(f"{base}/tipos", headers=x.h["ca"], params=e)
    tipos = r.json() if r.status_code == 200 else []
    check(bool(tipos) and all(t["puede_iniciar"] is False and t["motivo_no_puede"] == MSG_SOLO_LECTURA for t in tipos),
          "tipos: no puede iniciar, con el motivo", str(tipos[:1]))
    antes = await _cuantos_de(x.emp)
    r = await _iniciar(c, x, "ca", emp=x.emp)
    check(r.status_code == 403 and r.json().get("detail") == MSG_SOLO_LECTURA, "alta 403", f"{r.status_code} {r.text[:150]}")
    check(await _cuantos_de(x.emp) == antes, "no se creó nada")
    r = await c.post(f"{base}/{tv['id']}/documentos", headers=x.h["ca"], data={"documentos": "[]", **e},
                     files=[("archivos", ("a.pdf", b"%PDF-1.4", "application/pdf"))])
    check(r.status_code == 403, "subir documentos 403", f"{r.status_code} {r.text[:150]}")
    pedido = await ejecutar("INSERT INTO tramite_pedido_iniciador (id_tramite, texto, id_agente_pide, id_municipio) "
                            "VALUES (:t, 'smoke', :ag, :m) RETURNING id_tramite_pedido", t=tv["id"], ag=x.agente, m=x.mun)
    r = await c.post(f"{base}/{tv['id']}/pedidos/{pedido['id_tramite_pedido']}/responder", headers=x.h["ca"],
                     data={"texto": "respuesta smoke", **e})
    check(r.status_code == 403, "responder 403", f"{r.status_code} {r.text[:150]}")
    p = await q1("SELECT estado FROM tramite_pedido_iniciador WHERE id_tramite_pedido = :p", p=pedido["id_tramite_pedido"])
    check(p["estado"] == "abierto", "el pedido sigue abierto", str(p))


async def test_representacion_e_identidad(c, x: Ctx) -> None:
    print("[4] Tipo que exige representación validada (y después también identidad)")
    tid = x.tipo_emp["id_tipo_tramite"]
    await ejecutar("UPDATE tipo_tramite SET exige_representacion_validada = TRUE WHERE id_tipo_tramite = :t", t=tid)
    r = await c.get("/api/v1/publico/tramites/tipos", headers=x.h["rl"], params={"empresa": x.emp})
    t = next((t for t in r.json() if t["id_tipo_tramite"] == tid), {}) if r.status_code == 200 else {}
    check(t.get("puede_iniciar") is False and t.get("motivo_no_puede") == MSG_REPRESENTACION_PORTAL,
          "listado: no puede iniciar sin validar", str(t))
    antes = await _cuantos_de(x.emp)
    r = await _iniciar(c, x, "rl", emp=x.emp)
    check(r.status_code == 422 and r.json().get("detail") == MSG_REPRESENTACION_PORTAL, "alta 422 sin validar",
          f"{r.status_code} {r.text[:150]}")
    check(await _cuantos_de(x.emp) == antes, "no se creó nada")
    await ejecutar("INSERT INTO ciudadano_empresa_validacion (id_ciudadano_empresa, id_agente, documento_presentado, "
                   "id_municipio) VALUES (:v, :ag, 'Estatuto', :m)", v=x.v_rl, ag=x.agente, m=x.mun)
    await ejecutar("UPDATE tipo_tramite SET exige_identidad_validada = TRUE WHERE id_tipo_tramite = :t", t=tid)
    r = await _iniciar(c, x, "rl", emp=x.emp)
    check(r.status_code == 422 and r.json().get("detail") == MSG_IDENTIDAD_PORTAL, "falta la identidad de la persona: 422",
          f"{r.status_code} {r.text[:150]}")
    await ejecutar("INSERT INTO ciudadano_identidad_validacion (id_ciudadano, id_agente, documento_presentado, observacion, "
                   "id_municipio) VALUES (:c, :ag, 'DNI', 'smoke-empresa', :m)", c=x.rl, ag=x.agente, m=x.mun)
    r = await _iniciar(c, x, "rl", emp=x.emp)
    check(r.status_code == 201, "validadas las dos: 201", f"{r.status_code} {r.text[:150]}")
    await ejecutar("UPDATE tipo_tramite SET exige_identidad_validada = FALSE, exige_representacion_validada = FALSE "
                   "WHERE id_tipo_tramite = :t", t=tid)


async def test_lista_y_documentos(c, x: Ctx) -> None:
    print("[5] Lista de la empresa y documentos visibles")
    tv = await _tramite_ventanilla(x, x.emp)
    base = "/api/v1/publico/tramites"
    r = await c.get(base, headers=x.h["rl"], params={"empresa": x.emp})
    check(r.status_code == 200 and any(t["id_tramite"] == tv["id"] for t in r.json()),
          "con empresa: incluye el de ventanilla sin representante", f"{r.status_code}")
    r = await c.get(base, headers=x.h["rl"])
    check(r.status_code == 200 and all(t["id_tramite"] != tv["id"] for t in r.json()),
          "sin empresa: no se mezcla", f"{r.status_code}")
    r = await c.get(f"{base}/{tv['id']}", headers=x.h["ca"], params={"empresa": x.emp})
    docs = {d["id_tramite_documento"] for d in r.json().get("documentos", [])} if r.status_code == 200 else set()
    check(tv["doc_rep"] in docs and tv["doc_agente"] not in docs,
          "detalle: el del representante sí, el del agente no", str(docs))
    r = await c.get(f"{base}/{tv['id']}/documentos/{tv['doc_rep']}/contenido", headers=x.h["ca"],
                    params={"empresa": x.emp})
    check(r.status_code == 200, "contenido del representante 200", f"{r.status_code} {r.text[:150]}")
    r = await c.get(f"{base}/{tv['id']}/documentos/{tv['doc_agente']}/contenido", headers=x.h["ca"],
                    params={"empresa": x.emp})
    check(r.status_code == 404, "contenido del agente 404", f"{r.status_code}")


async def test_baja_corta_acceso(c, x: Ctx) -> None:
    print("[6] Vinculación dada de baja: 404 en todo")
    tv = await _tramite_ventanilla(x, x.emp)
    v = await q1("SELECT id FROM ciudadano_empresa WHERE id_ciudadano = :c AND id_empresa = :e AND activo",
                 c=x.ca, e=x.emp)
    await ejecutar("UPDATE ciudadano_empresa SET activo = FALSE WHERE id = :i", i=v["id"])
    try:
        e = {"empresa": x.emp}
        base = "/api/v1/publico/tramites"
        for nombre, url in (("lista", base), ("detalle", f"{base}/{tv['id']}"), ("tipos", f"{base}/tipos")):
            r = await c.get(url, headers=x.h["ca"], params=e)
            check(r.status_code == 404, f"{nombre} 404", f"{r.status_code}")
    finally:
        await ejecutar("UPDATE ciudadano_empresa SET activo = TRUE WHERE id = :i", i=v["id"])


async def test_vecino_sin_cambios(c, x: Ctx) -> None:
    print("[7] Sin empresa, el vecino sigue viendo lo suyo")
    r = await c.get("/api/v1/publico/tramites", headers=x.h["ajeno"])
    check(r.status_code == 200, "lista propia 200", f"{r.status_code}")



# ── Task 6 ──────────────────────────────────────────────────────────────────

MSG_PEDIDO_SIN_QUIEN_RESPONDA = ("Nadie puede responder este pedido en nombre de la empresa: revisá sus representantes "
                                 "en la ficha de la empresa")


async def _email(id_c: int) -> str:
    return (await q1("SELECT email FROM ciudadanos WHERE id_ciudadano = :c", c=id_c))["email"]


async def test_pedido_sin_quien_responda(c, x: Ctx) -> None:
    print("[8] Pedido a una empresa donde nadie puede responder: 422")
    tv = await _tramite_ventanilla(x, x.emp_ajena)   # sin vinculados
    r = await c.post(f"/api/v1/tramites/{tv['numero']}/pedidos", headers=x.ha,
                     json={"texto": "Necesitamos el plano", "pide_archivo": False})
    check(r.status_code == 422 and r.json().get("detail") == MSG_PEDIDO_SIN_QUIEN_RESPONDA, "sin vinculados 422",
          f"{r.status_code} {r.text[:200]}")
    # Solo un Contacto autorizado: tampoco.
    v = await ejecutar("INSERT INTO ciudadano_empresa (id_ciudadano, id_empresa, id_tipo_representacion, activo, "
                       "id_municipio) VALUES (:c, :e, :t, TRUE, :m) RETURNING id",
                       c=x.ajeno, e=x.emp_ajena, t=x.tipos["Contacto Autorizado"], m=x.mun)
    r = await c.post(f"/api/v1/tramites/{tv['numero']}/pedidos", headers=x.ha,
                     json={"texto": "Necesitamos el plano", "pide_archivo": False})
    check(r.status_code == 422, "solo Contacto autorizado 422", f"{r.status_code} {r.text[:200]}")
    await ejecutar("DELETE FROM ciudadano_empresa WHERE id = :i", i=v["id"])


async def test_pedido_y_avisos(c, x: Ctx) -> None:
    print("[9] Pedido a la empresa: avisos a cada vinculado y mail a la empresa; responde el Representante Legal")
    tv = await _tramite_ventanilla(x, x.emp)
    MAILS.clear()
    r = await c.post(f"/api/v1/tramites/{tv['numero']}/pedidos", headers=x.ha,
                     json={"texto": "Necesitamos el plano", "pide_archivo": False})
    check(r.status_code == 200, "pedido 200", f"{r.status_code} {r.text[:200]}")
    avisos = await qn("SELECT id_ciudadano, url_destino FROM ciudadano_aviso WHERE recurso_tipo = 'tramite' "
                      "AND recurso_id = :t AND tipo = 'tramite_pedido'", t=tv["id"])
    quienes = {a["id_ciudadano"] for a in avisos}
    check(quienes == {x.rl, x.ca}, "aviso al Representante Legal y al Contacto autorizado", str(avisos))
    check(all(a["url_destino"] == f"/tramites/{tv['id']}?empresa={x.emp}" for a in avisos), "link con la empresa",
          str(avisos))
    dest = {m["to"] for m in MAILS}
    check({await _email(x.rl), await _email(x.ca), "empresa-smoke@example.com"} <= dest,
          "mails a los dos y a la casilla de la empresa", str(dest))
    p = await q1("SELECT id_tramite_pedido FROM tramite_pedido_iniciador WHERE id_tramite = :t AND estado = 'abierto'",
                 t=tv["id"])
    r = await c.post(f"/api/v1/publico/tramites/{tv['id']}/pedidos/{p['id_tramite_pedido']}/responder",
                     headers=x.h["rl"], data={"texto": "Adjuntamos el plano", "empresa": str(x.emp)})
    check(r.status_code == 200, "responde el Representante Legal 200", f"{r.status_code} {r.text[:200]}")
    f = await q1("SELECT estado, id_ciudadano_responde FROM tramite_pedido_iniciador WHERE id_tramite_pedido = :p",
                 p=p["id_tramite_pedido"])
    check(f["estado"] == "respondido" and f["id_ciudadano_responde"] == x.rl, "respondido, con quién", str(f))
    m = await q1("SELECT id_ciudadano_actor FROM tramite_movimiento WHERE id_tramite = :t AND tipo = 'respuesta_iniciador'",
                 t=tv["id"])
    check(m and m["id_ciudadano_actor"] == x.rl, "movimiento con el representante", str(m))
    r = await c.get(f"/api/v1/publico/tramites/{tv['id']}", headers=x.h["ca"], params={"empresa": x.emp})
    hist = [h["texto"] for h in r.json().get("historial", [])] if r.status_code == 200 else []
    check(any("respondió el pedido" in h for h in hist), "el historial dice quién respondió", str(hist))


async def test_fin_ventanilla_solo_mail_empresa(c, x: Ctx) -> None:
    print("[10] Fin de un trámite de ventanilla sin vinculados: solo el mail a la empresa")
    tv = await _tramite_ventanilla(x, x.emp_ajena)
    await ejecutar("UPDATE tramite SET resultado = 'aprobado' WHERE id_tramite = :t", t=tv["id"])
    MAILS.clear()
    await _ciclo_vida.al_terminar(tv["id"], con_email=True)
    dest = [m["to"] for m in MAILS]
    check(dest == ["empresa-smoke@example.com"], "un mail, a la empresa", str(dest))
    n = await q1("SELECT count(*) AS n FROM ciudadano_aviso WHERE recurso_tipo = 'tramite' AND recurso_id = :t",
                 t=tv["id"])
    check(n["n"] == 0, "sin avisos en ninguna bandeja", str(n))


async def test_encuesta_empresa(c, x: Ctx) -> None:
    print("[11] Encuesta: al representante del trámite; sin representante, no sale")
    from app.services import encuestas_service as svc_enc
    r = await _iniciar(c, x, "rl", emp=x.emp)
    idt = r.json()["id_tramite"] if r.status_code == 201 else None
    tv = await _tramite_ventanilla(x, x.emp)
    for t_ in (idt, tv["id"]):
        await ejecutar("UPDATE tramite SET resultado = 'aprobado' WHERE id_tramite = :t", t=t_)
    async with AsyncSessionLocal() as s:
        envio, motivo = await svc_enc.crear_envio_para_tramite(s, idt)
    e = await q1("SELECT id_ciudadano FROM encuesta_envio WHERE id_tramite = :t", t=idt)
    check(e is not None and e["id_ciudadano"] == x.rl, "encuesta al representante", f"{motivo} {e}")
    async with AsyncSessionLocal() as s:
        envio, motivo = await svc_enc.crear_envio_para_tramite(s, tv["id"])
    check(envio is None, "ventanilla sin representante: no sale", str(motivo))



# ── Task 7 ──────────────────────────────────────────────────────────────────

async def test_mis_empresas(c, x: Ctx) -> None:
    print("[12] GET /publico/empresas: rol y validación")
    r = await c.get("/api/v1/publico/empresas", headers=x.h["rl"])
    f = next((e for e in r.json() if e["id_empresa"] == x.emp), {}) if r.status_code == 200 else {}
    check(f.get("puede_actuar") is True, "Representante Legal puede actuar", str(f))
    check(f.get("representacion_validada") is True, "validada (la cargó el caso 4)", str(f))
    r = await c.get("/api/v1/publico/empresas", headers=x.h["ca"])
    f = next((e for e in r.json() if e["id_empresa"] == x.emp), {}) if r.status_code == 200 else {}
    check(f.get("puede_actuar") is False and f.get("representacion_validada") is False,
          "Contacto autorizado: no actúa, sin validar", str(f))


async def test_mi_resumen(c, x: Ctx) -> None:
    print("[13] mi-resumen suma los trámites de las empresas donde actúa")
    vig_emp = (await q1(
        "SELECT count(*) AS n FROM tramite t JOIN tipo_tramite_estado e ON e.id_tipo_tramite_estado = "
        "t.id_tipo_tramite_estado_actual WHERE t.iniciador_tipo = 'empresa' AND t.id_empresa_iniciadora = :e "
        "AND t.activo AND t.fecha_archivado IS NULL AND NOT e.es_final", e=x.emp))["n"]
    check(vig_emp > 0, "la empresa tiene trámites vigentes", str(vig_emp))
    async def _vig(quien: int) -> int:
        return (await q1(
            "SELECT count(*) AS n FROM tramite t JOIN tipo_tramite_estado e ON e.id_tipo_tramite_estado = "
            "t.id_tipo_tramite_estado_actual WHERE t.id_ciudadano_iniciador = :c AND t.activo "
            "AND t.fecha_archivado IS NULL AND NOT e.es_final", c=quien))["n"]
    r = await c.get("/api/v1/publico/portal/mi-resumen", headers=x.h["rl"])
    v = r.json()["tramites"]["vigentes"] if r.status_code == 200 else None
    check(v == await _vig(x.rl) + vig_emp, "Representante Legal: los suyos + los de la empresa", f"{v}")
    r = await c.get("/api/v1/publico/portal/mi-resumen", headers=x.h["ca"])
    v = r.json()["tramites"]["vigentes"] if r.status_code == 200 else None
    check(v == await _vig(x.ca), "Contacto autorizado: solo los suyos", f"{v}")


async def test_configurador(c, x: Ctx) -> None:
    print("[14] Configurador: exige_representacion_validada y ofrecer un tipo solo de empresa")
    tid = x.tipo_emp["id_tipo_tramite"]
    r = await c.put(f"/api/v1/admin/tramites/tipos/{tid}", headers=x.ha,
                    json={"exige_representacion_validada": True, "ofrecer_al_vecino": True})
    check(r.status_code == 200, "PUT 200", f"{r.status_code} {r.text[:200]}")
    r = await c.get(f"/api/v1/admin/tramites/tipos/{tid}/admin", headers=x.ha)
    check(r.status_code == 200 and r.json().get("exige_representacion_validada") is True, "GET lo devuelve",
          f"{r.status_code} {r.text[:200]}")
    r = await c.put(f"/api/v1/admin/tramites/tipos/{tid}", headers=x.ha, json={"exige_representacion_validada": False})
    check(r.status_code == 200 and r.json().get("exige_representacion_validada") is False, "se apaga", f"{r.status_code}")



# ── Revisión final ──────────────────────────────────────────────────────────

async def test_pedido_a_representante_con_cuenta_pendiente(c, x: Ctx) -> None:
    print("[15] Pedido con el único representante con la cuenta pendiente de activar: le llega el mail")
    pend = await q1(
        "SELECT c.id_ciudadano, c.email FROM ciudadanos c JOIN ciudadano_credencial cc ON cc.id_ciudadano = c.id_ciudadano "
        "AND cc.activo AND cc.activado_en IS NULL WHERE c.activo AND c.id_municipio = :m AND c.email LIKE '%@%' "
        "AND NOT EXISTS (SELECT 1 FROM ciudadano_empresa ce WHERE ce.id_ciudadano = c.id_ciudadano) "
        "ORDER BY c.id_ciudadano LIMIT 1", m=x.mun)
    if not pend:
        check(False, "datos de partida: un vecino con la cuenta pendiente")
        return
    tv = await _tramite_ventanilla(x, x.emp_ajena)
    v = await ejecutar("INSERT INTO ciudadano_empresa (id_ciudadano, id_empresa, id_tipo_representacion, activo, "
                       "id_municipio) VALUES (:c, :e, :t, TRUE, :m) RETURNING id",
                       c=pend["id_ciudadano"], e=x.emp_ajena, t=x.tipos["Representante Legal"], m=x.mun)
    try:
        MAILS.clear()
        r = await c.post(f"/api/v1/tramites/{tv['numero']}/pedidos", headers=x.ha,
                         json={"texto": "Necesitamos el plano", "pide_archivo": False})
        check(r.status_code == 200, "pedido 200", f"{r.status_code} {r.text[:200]}")
        dest = {m["to"] for m in MAILS}
        check(pend["email"] in dest, "le llega el mail al representante con la cuenta pendiente", str(dest))
        n = await q1("SELECT count(*) AS n FROM ciudadano_aviso WHERE recurso_tipo = 'tramite' AND recurso_id = :t",
                     t=tv["id"])
        check(n["n"] == 0, "sin aviso en la bandeja (todavía no entró a la app)", str(n))
    finally:
        await ejecutar("DELETE FROM ciudadano_empresa WHERE id = :i", i=v["id"])


async def test_mail_empresa_aunque_fallen_vinculados(c, x: Ctx) -> None:
    print("[16] Si falla la búsqueda de vinculados, el mail a la casilla de la empresa sale igual")
    from app.services.tramites import destinatarios as _dest
    original = _dest.vinculados_con_cuenta

    async def _falla(*a, **kw):
        raise RuntimeError("falla simulada")

    tv = await _tramite_ventanilla(x, x.emp)
    await ejecutar("UPDATE tramite SET resultado = 'aprobado' WHERE id_tramite = :t", t=tv["id"])
    _dest.vinculados_con_cuenta = _falla
    try:
        MAILS.clear()
        await _ciclo_vida.al_terminar(tv["id"], con_email=True)
        check("empresa-smoke@example.com" in {m["to"] for m in MAILS}, "ciclo de vida: mail a la empresa",
              str([m["to"] for m in MAILS]))
        from app.services import notificaciones as _notif
        orig_mail = _notif.enviar_mail
        _notif.enviar_mail = _capturar  # notificaciones lo importó por nombre
        MAILS.clear()
        try:
            async with AsyncSessionLocal() as s:
                n = await _notif.notificar_estado_final_a_iniciador(s, tv["id"], "Aprobado")
        finally:
            _notif.enviar_mail = orig_mail
        check(n >= 1 and "empresa-smoke@example.com" in {m["to"] for m in MAILS},
              "estado final: mail a la empresa", f"{n} {[m['to'] for m in MAILS]}")
    finally:
        _dest.vinculados_con_cuenta = original


# ── Pendientes menores (2026-12-10) ─────────────────────────────────────────

async def test_sin_mails_repetidos(c, x: Ctx) -> None:
    print("[17] La casilla de la empresa y un representante con el mismo correo: un solo mail")
    mail_rl = await _email(x.rl)
    orig = (await q1("SELECT email FROM empresas WHERE id_empresa = :e", e=x.emp))["email"]
    await ejecutar("UPDATE empresas SET email = :m WHERE id_empresa = :e", m=mail_rl.upper(), e=x.emp)
    try:
        tv = await _tramite_ventanilla(x, x.emp)
        await ejecutar("UPDATE tramite SET resultado = 'aprobado' WHERE id_tramite = :t", t=tv["id"])
        MAILS.clear()
        await _ciclo_vida.al_terminar(tv["id"], con_email=True)
        n = sum(1 for m in MAILS if (m["to"] or "").lower() == mail_rl.lower())
        check(n == 1, "ciclo de vida: uno solo", f"{n} {[m['to'] for m in MAILS]}")
        from app.services import notificaciones as _notif
        orig_mail = _notif.enviar_mail
        _notif.enviar_mail = _capturar
        MAILS.clear()
        try:
            async with AsyncSessionLocal() as s_:
                await _notif.notificar_estado_final_a_iniciador(s_, tv["id"], "Aprobado")
        finally:
            _notif.enviar_mail = orig_mail
        n = sum(1 for m in MAILS if (m["to"] or "").lower() == mail_rl.lower())
        check(n == 1, "estado final: uno solo", f"{n} {[m['to'] for m in MAILS]}")
        MAILS.clear()
        r = await _iniciar(c, x, "rl", emp=x.emp)
        n = sum(1 for m in MAILS if (m["to"] or "").lower() == mail_rl.lower())
        check(r.status_code == 201 and n == 1, "inicio: uno solo", f"{r.status_code} {n} {[m['to'] for m in MAILS]}")
    finally:
        await ejecutar("UPDATE empresas SET email = :m WHERE id_empresa = :e", m=orig, e=x.emp)


async def test_aviso_pedido_al_contacto(c, x: Ctx) -> None:
    print("[18] Aviso de un pedido: al Contacto autorizado no le dice que lo responda")
    tv = await _tramite_ventanilla(x, x.emp)
    MAILS.clear()
    r = await c.post(f"/api/v1/tramites/{tv['numero']}/pedidos", headers=x.ha,
                     json={"texto": "Necesitamos el plano", "pide_archivo": False})
    check(r.status_code == 200, "pedido 200", f"{r.status_code} {r.text[:200]}")
    av = {a["id_ciudadano"]: a["mensaje"] for a in await qn(
        "SELECT id_ciudadano, mensaje FROM ciudadano_aviso WHERE recurso_tipo = 'tramite' AND recurso_id = :t "
        "AND tipo = 'tramite_pedido'", t=tv["id"])}
    check("Respondelo" in (av.get(x.rl) or ""), "al Representante Legal: «Respondelo»", str(av.get(x.rl)))
    cuerpo_ca = av.get(x.ca) or ""
    check(bool(cuerpo_ca) and "Respondelo" not in cuerpo_ca and "representante" in cuerpo_ca,
          "al Contacto autorizado: que lo responde un representante", cuerpo_ca)
    mail_ca = await _email(x.ca)
    html_ca = " ".join(m["html"] for m in MAILS if m["to"] == mail_ca)
    check(bool(html_ca) and "Respondelo" not in html_ca, "mail al Contacto autorizado sin «Respondelo»", html_ca[:200])
    d = {"numero_expediente": "X-1", "tipo_nombre": "Tipo"}
    try:
        textos = [_ciclo_vida._texto_aviso_pedido(n, d, "el plano", 10, 72, solo_ve=True)[1] for n in (1, 2, 3)]
        ok_ = all("Respondelo" not in t and "respondés" not in t and "representante" in t for t in textos)
    except TypeError as e:
        textos, ok_ = [str(e)], False
    check(ok_, "avisos del timer al Contacto autorizado sin pedirle que responda", str(textos))
    try:
        textos = [_ciclo_vida._texto_aviso(n, d, 10, 72, solo_ve=True)[1] for n in (1, 2, 3)]
        ok_ = all("complet" not in t and "tu respuesta" not in t and "representante" in t for t in textos)
    except TypeError as e:
        textos, ok_ = [str(e)], False
    check(ok_, "avisos de la espera al Contacto autorizado sin pedirle que complete", str(textos))


async def test_nombre_escapado_en_mail_final(c, x: Ctx) -> None:
    print("[19] Mail de estado final: el nombre del destinatario va escapado")
    orig = (await q1("SELECT nombre FROM empresas WHERE id_empresa = :e", e=x.emp))["nombre"]
    await ejecutar("UPDATE empresas SET nombre = 'Empresa <b>smoke</b>' WHERE id_empresa = :e", e=x.emp)
    try:
        tv = await _tramite_ventanilla(x, x.emp)
        from app.services import notificaciones as _notif
        orig_mail = _notif.enviar_mail
        _notif.enviar_mail = _capturar
        MAILS.clear()
        try:
            async with AsyncSessionLocal() as s_:
                await _notif.notificar_estado_final_a_iniciador(s_, tv["id"], "Aprobado")
        finally:
            _notif.enviar_mail = orig_mail
        html_e = " ".join(m["html"] for m in MAILS if m["to"] == "empresa-smoke@example.com")
        check("&lt;b&gt;smoke" in html_e and "<b>smoke" not in html_e, "escapado", html_e[:200])
    finally:
        await ejecutar("UPDATE empresas SET nombre = :n WHERE id_empresa = :e", n=orig, e=x.emp)


async def test_mi_resumen_empresas(c, x: Ctx) -> None:
    print("[20] mi-resumen: detalle por empresa y sin las empresas dadas de baja")
    async def _vig(quien: int) -> int:
        return (await q1(
            "SELECT count(*) AS n FROM tramite t JOIN tipo_tramite_estado e ON e.id_tipo_tramite_estado = "
            "t.id_tipo_tramite_estado_actual WHERE t.id_ciudadano_iniciador = :c AND t.activo "
            "AND t.fecha_archivado IS NULL AND NOT e.es_final", c=quien))["n"]
    tv = await _tramite_ventanilla(x, x.emp)
    await ejecutar("INSERT INTO tramite_pedido_iniciador (id_tramite, texto, id_agente_pide, id_municipio) "
                   "VALUES (:t, 'smoke', :ag, :m)", t=tv["id"], ag=x.agente, m=x.mun)
    r = await c.get("/api/v1/publico/portal/mi-resumen", headers=x.h["rl"])
    emps = (r.json()["tramites"].get("empresas") or []) if r.status_code == 200 else []
    mia = next((e for e in emps if e.get("id_empresa") == x.emp), None)
    check(bool(mia) and mia.get("nombre") == "Empresa smoke trámites" and (mia.get("pedidos_abiertos") or 0) >= 1
          and (mia.get("vigentes") or 0) >= 1, "detalle de la empresa con su pedido abierto", str(emps))
    r = await c.get("/api/v1/publico/portal/mi-resumen", headers=x.h["ca"])
    emps = (r.json()["tramites"].get("empresas") or []) if r.status_code == 200 else None
    check(emps == [], "Contacto autorizado: sin empresas en el detalle", str(emps))
    await ejecutar("UPDATE empresas SET activo = FALSE WHERE id_empresa = :e", e=x.emp)
    try:
        r = await c.get("/api/v1/publico/portal/mi-resumen", headers=x.h["rl"])
        t = r.json()["tramites"] if r.status_code == 200 else {}
        check(t.get("vigentes") == await _vig(x.rl) and not t.get("empresas"),
              "empresa dada de baja: no cuenta", str(t))
    finally:
        await ejecutar("UPDATE empresas SET activo = TRUE WHERE id_empresa = :e", e=x.emp)


async def test_contacto_con_vieja_validada(c, x: Ctx) -> None:
    print("[21] Contacto autorizado con la vieja de Representante Legal inactiva pero VALIDADA: sigue sin actuar")
    vieja = await q1("SELECT id FROM ciudadano_empresa WHERE id_ciudadano = :c AND id_empresa = :e AND NOT activo",
                     c=x.ca, e=x.emp)
    val = await ejecutar(
        "INSERT INTO ciudadano_empresa_validacion (id_ciudadano_empresa, id_agente, documento_presentado, "
        "activo, id_municipio) VALUES (:v, :ag, 'Poder', TRUE, :m) RETURNING id_ciudadano_empresa_validacion AS id_validacion",
        v=vieja["id"], ag=x.agente, m=x.mun)
    await ejecutar("UPDATE tipo_tramite SET exige_representacion_validada = TRUE WHERE id_tipo_tramite = :t",
                   t=x.tipo_emp["id_tipo_tramite"])
    try:
        antes = await _cuantos_de(x.emp)
        r = await _iniciar(c, x, "ca", emp=x.emp)
        check(r.status_code == 403 and r.json().get("detail") == MSG_SOLO_LECTURA, "alta 403",
              f"{r.status_code} {r.text[:150]}")
        check(await _cuantos_de(x.emp) == antes, "no se creó nada")
        r = await c.get("/api/v1/publico/tramites/tipos", headers=x.h["ca"], params={"empresa": x.emp})
        tipos = r.json() if r.status_code == 200 else []
        check(bool(tipos) and all(t["puede_iniciar"] is False for t in tipos), "tipos: no puede iniciar", str(tipos[:1]))
    finally:
        await ejecutar("UPDATE tipo_tramite SET exige_representacion_validada = FALSE WHERE id_tipo_tramite = :t",
                       t=x.tipo_emp["id_tipo_tramite"])
        await ejecutar("DELETE FROM ciudadano_empresa_validacion WHERE id_ciudadano_empresa_validacion = :i", i=val["id_validacion"])


async def test_escrituras_tras_la_baja(c, x: Ctx) -> None:
    print("[22] Representante Legal dado de baja: iniciar, subir y responder dan 404 y no escriben")
    tv = await _tramite_ventanilla(x, x.emp)
    ped = await ejecutar("INSERT INTO tramite_pedido_iniciador (id_tramite, texto, id_agente_pide, id_municipio) "
                         "VALUES (:t, 'smoke', :ag, :m) RETURNING id_tramite_pedido", t=tv["id"], ag=x.agente, m=x.mun)
    await ejecutar("UPDATE ciudadano_empresa SET activo = FALSE WHERE id = :i", i=x.v_rl)
    e = {"empresa": str(x.emp)}
    base = "/api/v1/publico/tramites"
    try:
        antes_t = await _cuantos_de(x.emp)
        antes_d = (await q1("SELECT count(*) AS n FROM tramite_documento WHERE id_tramite = :t", t=tv["id"]))["n"]
        r = await _iniciar(c, x, "rl", emp=x.emp)
        check(r.status_code == 404, "iniciar 404", f"{r.status_code} {r.text[:150]}")
        r = await c.post(f"{base}/{tv['id']}/documentos", headers=x.h["rl"], data={"documentos": "[]", **e},
                         files=[("archivos", ("a.pdf", b"%PDF-1.4", "application/pdf"))])
        check(r.status_code == 404, "subir 404", f"{r.status_code} {r.text[:150]}")
        r = await c.post(f"{base}/{tv['id']}/pedidos/{ped['id_tramite_pedido']}/responder", headers=x.h["rl"],
                         data={"texto": "respuesta smoke", **e})
        check(r.status_code == 404, "responder 404", f"{r.status_code} {r.text[:150]}")
        check(await _cuantos_de(x.emp) == antes_t, "no se creó ningún trámite")
        d = (await q1("SELECT count(*) AS n FROM tramite_documento WHERE id_tramite = :t", t=tv["id"]))["n"]
        check(d == antes_d, "no se subió ningún documento", f"{antes_d}->{d}")
        p = await q1("SELECT estado FROM tramite_pedido_iniciador WHERE id_tramite_pedido = :p", p=ped["id_tramite_pedido"])
        check(p["estado"] == "abierto", "el pedido sigue abierto", str(p))
    finally:
        await ejecutar("UPDATE ciudadano_empresa SET activo = TRUE WHERE id = :i", i=x.v_rl)


CASOS = [test_ajena_404_en_todas, test_iniciar_representante_legal, test_contacto_autorizado,
         test_representacion_e_identidad, test_lista_y_documentos, test_baja_corta_acceso, test_vecino_sin_cambios,
         test_pedido_sin_quien_responda, test_pedido_y_avisos, test_fin_ventanilla_solo_mail_empresa,
         test_encuesta_empresa, test_mis_empresas, test_mi_resumen, test_configurador,
         test_pedido_a_representante_con_cuenta_pendiente, test_mail_empresa_aunque_fallen_vinculados,
         test_sin_mails_repetidos, test_aviso_pedido_al_contacto, test_nombre_escapado_en_mail_final,
         test_mi_resumen_empresas, test_contacto_con_vieja_validada, test_escrituras_tras_la_baja]


async def main() -> int:
    x = await preparar()
    try:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://smoke.local", timeout=90) as c:
            solo = [n for n in os.environ.get("SMOKE_CASOS", "").split(",") if n]
            for caso in CASOS:
                if solo and caso.__name__ not in solo:
                    continue
                await caso(c, x)
    finally:
        await limpiar(x)
    print(f"\n{OK}/{OK + FAIL} OK")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
