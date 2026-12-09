# -*- coding: utf-8 -*-
"""
Smoke in-process — Vecino 360, fase 2: interacciones de una persona o empresa (servicio + endpoints).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_interacciones.py

SOLO LOCAL. Correr con DB_BARRERA=true y con false. Lo que crea o cambia para probar, lo repone al final.
Plan: planes/superpowers/plans/2026-12-05-vecino-360-fase-2.md · Spec: planes/superpowers/specs/2026-11-24-vecino-360-design.md
"""
import asyncio
import datetime as dt
import json
import os
import sys
import time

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
from app.services.interacciones import (  # noqa: E402
    CODIGO_MODULO, TIPOS, alcance_vecino, listar_interacciones, resolver_alcance)
from app.services.municipios.modulos import invalidar_modulos  # noqa: E402
from app.utils.fechas import hoy_local  # noqa: E402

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
    c["supervisor_no_salud"] = (await sql(base + """ AND a.id_subarea IS NOT NULL
           AND (SELECT s.id_area FROM subarea s WHERE s.id_subarea = a.id_subarea) IS DISTINCT FROM
               (SELECT CAST(valor AS integer) FROM configuracion_general WHERE clave = 'id_area_salud' AND id_municipio = :m)
         ORDER BY u.id_usuario LIMIT 1""", m=MUN, n=2))[0]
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


async def listar(uid: int, sujeto, **kw) -> dict:
    async with sesion_municipio(MUN) as db:
        alc = await resolver_alcance(db, await usuario_de(uid), MUN)
        return await listar_interacciones(db, alc, sujeto, id_municipio=MUN, **kw)


async def recorrer(uid: int, sujeto, paso: int, **kw) -> list:
    """Todas las claves (tipo, id) recorriendo de a `paso`."""
    claves, offset = [], 0
    while True:
        r = await listar(uid, sujeto, limit=paso, offset=offset, **kw)
        claves += [(i["tipo"], i["id"]) for i in r["items"]]
        offset += paso
        if offset >= r["total"]:
            return claves


async def todos(uid: int, sujeto, **kw) -> list:
    """Todos los ítems recorriendo de a 100. Para buscar un ítem puntual: el vecino de prueba acumula
    cientos de turnos de otras pruebas locales y el que se busca puede no estar en la primera página."""
    items, offset = [], 0
    while True:
        r = await listar(uid, sujeto, limit=100, offset=offset, **kw)
        items += r["items"]
        offset += 100
        if offset >= r["total"]:
            return items


async def conteo_sql(cid: int) -> dict:
    """Cuadre del spec §10: lo que hay del ciudadano, contado a mano, para el administrador."""
    q = {
        "reclamo": "SELECT count(*) AS n FROM reclamos WHERE activo AND id_municipio = :m AND id_ciudadano = :c "
                   "AND NOT COALESCE(es_relevamiento, FALSE)",
        "turno": "SELECT count(*) AS n FROM turnos WHERE activo AND id_municipio = :m AND id_ciudadano = :c",
        "entrada": "SELECT count(*) AS n FROM evento_reservas er JOIN eventos ev ON ev.id_evento = er.id_evento "
                   "AND ev.activo WHERE er.activo AND er.id_municipio = :m AND er.id_ciudadano = :c",
        "tramite": "SELECT count(*) AS n FROM tramite WHERE activo AND id_municipio = :m "
                   "AND (id_ciudadano_iniciador = :c OR id_ciudadano_representante = :c)",
        "emergencia": "SELECT count(*) AS n FROM emergencia_evento WHERE activo AND id_municipio = :m "
                      "AND id_ciudadano_buc = :c",
    }
    return {t: (await sql(s, m=MUN, c=cid))[0]["n"] for t, s in q.items()}


async def seccion_lista(c: dict, cl: httpx.AsyncClient) -> None:
    print("2. Lista")
    adm = c["admin"]["id_usuario"]
    cid = (await sql("""
        SELECT id_ciudadano, count(*) AS n FROM (
          SELECT id_ciudadano FROM reclamos WHERE activo AND id_municipio = :m
          UNION ALL SELECT id_ciudadano FROM turnos WHERE activo AND id_municipio = :m
          UNION ALL SELECT id_ciudadano FROM evento_reservas WHERE activo AND id_municipio = :m) x
        WHERE id_ciudadano IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 1""", m=MUN))[0]["id_ciudadano"]
    eid = (await sql("SELECT id_empresa_iniciadora AS e FROM tramite WHERE activo AND id_municipio = :m "
                     "AND id_empresa_iniciadora IS NOT NULL GROUP BY 1 ORDER BY count(*) DESC LIMIT 1", m=MUN))[0]["e"]
    print(f"  (ciudadano {cid}, empresa {eid})")

    # Datos de prueba: un turno reservado de ayer y uno de hoy (copias de un turno suyo), y un trámite
    # donde es iniciador y representante a la vez. Se borran o reponen en finally.
    base = (await sql("SELECT id_tipo_prestacion, id_agente, id_espacio FROM turnos WHERE id_ciudadano = :c "
                      "AND activo AND id_municipio = :m ORDER BY id_turno LIMIT 1", c=cid, m=MUN))[0]
    nuevos = []
    for dias, hora in ((-1, dt.time(23, 31)), (0, dt.time(23, 47))):
        nuevos.append((await sql("""
            INSERT INTO turnos (id_ciudadano, id_tipo_prestacion, id_agente, id_espacio, fecha, hora_inicio, hora_fin,
                                estado, origen, id_municipio)
            VALUES (:c, :tp, :ag, :es, :f, :h, :h2,
                    'reservado', 'backoffice', :m)
            RETURNING id_turno""", c=cid, tp=base["id_tipo_prestacion"], ag=base["id_agente"], es=base["id_espacio"],
            f=hoy_local() + dt.timedelta(days=dias), h=hora, h2=dt.time(hora.hour, hora.minute + 5), m=MUN))[0]["id_turno"])
    turno_ayer, turno_hoy = nuevos
    doble = (await sql("SELECT id_tramite, id_ciudadano_representante AS rep FROM tramite WHERE id_ciudadano_iniciador = :c "
                       "AND activo AND id_municipio = :m ORDER BY id_tramite LIMIT 1", c=cid, m=MUN))
    if doble:
        await sql("UPDATE tramite SET id_ciudadano_representante = :c WHERE id_tramite = :t", c=cid, t=doble[0]["id_tramite"])
    try:
        todo_r = await listar(adm, ("ciudadano", cid), limit=100)
        esperado = await conteo_sql(cid)
        check("cuadre: total = suma por tipo contada por SQL", todo_r["total"] == sum(esperado.values()),
              (todo_r["total"], esperado))
        check("resumen: total = total sin filtros", todo_r["resumen"]["total"] == todo_r["total"])
        fechas = [i["fecha"] for i in todo_r["items"]]
        check("orden: fecha descendente", fechas == sorted(fechas, reverse=True))
        check("limit: 100 ítems", len(todo_r["items"]) == 100, len(todo_r["items"]))

        todo = await recorrer(adm, ("ciudadano", cid), 100)
        de_a_7 = await recorrer(adm, ("ciudadano", cid), 7)
        check("paginado: recorrer de a 7 da el mismo conjunto que de una vez",
              de_a_7 == todo and len(set(todo)) == len(todo) == todo_r["total"], (len(de_a_7), len(set(todo)), len(todo)))

        turnos = {i["id"]: i for i in await todos(adm, ("ciudadano", cid), tipos=["turno"])}
        ay, hy = turnos.get(turno_ayer, {}), turnos.get(turno_hoy, {})
        check("abiertos: turno reservado de ayer es sin_registrar",
              ay.get("sin_registrar") is True and ay.get("abierto") is False and ay.get("estado") == "Sin registrar", ay)
        check("abiertos: turno reservado de hoy es abierto", hy.get("abierto") is True and hy.get("sin_registrar") is False, hy)

        if doble:
            ids = [i for t, i in await recorrer(adm, ("ciudadano", cid), 100, tipos=["tramite"])]
            check("tramite: iniciador y representante a la vez sale una vez", ids.count(doble[0]["id_tramite"]) == 1)

        con_resultado = await sql("SELECT id_tramite, resultado FROM tramite WHERE activo AND id_municipio = :m "
                                  "AND id_ciudadano_iniciador = :c AND resultado IN ('desistido', 'aprobado', 'rechazado') "
                                  "ORDER BY fecha_alta DESC LIMIT 1", m=MUN, c=cid)
        if con_resultado:
            tr_items = await todos(adm, ("ciudadano", cid), tipos=["tramite"])
            it = next((i for i in tr_items if i["id"] == con_resultado[0]["id_tramite"]), {})
            check("trámite: el estado muestra el resultado, como el expediente",
                  con_resultado[0]["resultado"].capitalize() in (it.get("estado") or ""), it.get("estado"))

        abiertos = (await listar(adm, ("ciudadano", cid), solo_abiertos=True, limit=100))
        check("filtro solo_abiertos", abiertos["items"] and all(i["abierto"] for i in abiertos["items"]))
        check("solo_abiertos: total = suma de abiertos del resumen",
              abiertos["total"] == sum(abiertos["resumen"]["abiertos"].values()))
        check("tipo pedido y no visible se ignora", (await listar(c["consultor"]["id_usuario"], ("ciudadano", cid),
                                                                  tipos=["emergencia"]))["total"] == 0)

        # Turno de Salud: supervisor de otra gestión lo ve, pero enmascarado.
        sup = c["supervisor_no_salud"]["id_usuario"]
        salud = await sql("""
            SELECT t.id_turno, tp.nombre FROM turnos t
              JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
              LEFT JOIN espacios_agenda eu ON eu.id_espacio = COALESCE(t.id_espacio_ubicacion, tp.id_espacio_ubicacion)
              JOIN subarea sg ON sg.id_subarea = COALESCE(tp.id_subarea, eu.id_subarea)
             WHERE t.id_ciudadano = :c AND t.activo AND t.id_municipio = :m
               AND sg.id_area = (SELECT CAST(valor AS integer) FROM configuracion_general
                                  WHERE clave = 'id_area_salud' AND id_municipio = :m)
             ORDER BY t.id_turno LIMIT 1""", c=cid, m=MUN)
        check("hay un turno de Salud para probar", bool(salud))
        if salud:
            items_sup = await todos(sup, ("ciudadano", cid), tipos=["turno"])
            crudo = json.dumps(items_sup, ensure_ascii=False, default=str)
            it = next((i for i in items_sup if i["id"] == salud[0]["id_turno"]), {})
            check("salud: el JSON crudo no contiene el nombre de la prestación", salud[0]["nombre"] not in crudo)
            check("salud: enmascarado sin calificación ni gestión",
                  it.get("titulo") == "Turno de Salud" and it.get("enmascarado") is True and it.get("calificacion") is None
                  and it.get("gestion") is None and it.get("detalle") is None, it)
            it_adm = next(i for i in await todos(adm, ("ciudadano", cid), tipos=["turno"])
                          if i["id"] == salud[0]["id_turno"])
            check("salud: el administrador lo ve completo", it_adm["titulo"] == salud[0]["nombre"] and not it_adm["enmascarado"])

        # Revisión final: prestación SIN gestión ni ubicación, turno cargado en una gestión de Salud.
        # La historia clínica lo considera de Salud por la ubicación/turno; acá tiene que enmascararse igual.
        sub_salud = (await sql("""
            SELECT s.id_subarea FROM subarea s WHERE s.activo AND s.id_municipio = :m
               AND s.id_area = (SELECT CAST(valor AS integer) FROM configuracion_general
                                 WHERE clave = 'id_area_salud' AND id_municipio = :m)
             ORDER BY s.id_subarea LIMIT 1""", m=MUN))[0]["id_subarea"]
        nombre_hueco = "Prestacion prueba V360 hueco Salud"
        tp_hueco = (await sql("""
            INSERT INTO tipo_prestacion (nombre, duracion_min, clase, tipo_recurso, id_agente, id_municipio)
            VALUES (:n, 15, 'atencion', 'agente', :ag, :m) RETURNING id_tipo_prestacion""",
            n=nombre_hueco, ag=base["id_agente"] or c["gestion"]["id_agente"], m=MUN))[0]["id_tipo_prestacion"]
        turno_hueco = None
        try:
            turno_hueco = (await sql("""
                INSERT INTO turnos (id_ciudadano, id_tipo_prestacion, id_agente, fecha, hora_inicio, hora_fin,
                                    estado, origen, id_subarea, id_municipio)
                VALUES (:c, :tp, :ag, :f, :h, :h2, 'cumplido', 'backoffice', :s, :m) RETURNING id_turno""",
                c=cid, tp=tp_hueco, ag=base["id_agente"] or c["gestion"]["id_agente"], f=hoy_local() - dt.timedelta(days=3),
                h=dt.time(23, 11), h2=dt.time(23, 16), s=sub_salud, m=MUN))[0]["id_turno"]
            items_sup = await todos(c["supervisor_no_salud"]["id_usuario"], ("ciudadano", cid), tipos=["turno"])
            it = next((i for i in items_sup if i["id"] == turno_hueco), {})
            check("salud: turno con la gestión de Salud solo en el turno también se enmascara",
                  it.get("enmascarado") is True and nombre_hueco not in json.dumps(items_sup, ensure_ascii=False, default=str), it)
        finally:
            if turno_hueco:
                await sql("DELETE FROM turnos WHERE id_turno = :t", t=turno_hueco)
            await sql("DELETE FROM tipo_prestacion WHERE id_tipo_prestacion = :t", t=tp_hueco)

        g = c["gestion"]
        r = await listar(g["id_usuario"], ("ciudadano", cid), limit=100)
        ids_rec = [i["id"] for i in r["items"] if i["tipo"] == "reclamo"]
        fuera = (await sql("SELECT count(*) AS n FROM reclamos r JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo "
                           "WHERE r.id_reclamo = ANY(:ids) AND tr.id_subarea <> :s", ids=ids_rec or [0], s=g["id_subarea"]))[0]["n"]
        check("nivel 4: los reclamos son todos de su subárea", fuera == 0, fuera)
        check("nivel 4: el resumen no nombra emergencias", "emergencia" not in r["resumen"]["abiertos"], r["resumen"])
        check("nivel 4: tipos_visibles sin emergencias", "emergencia" not in r["tipos_visibles"])

        rt = await listar(g["id_usuario"], ("ciudadano", cid), tipos=["turno"], limit=1)
        resp = await cl.get("/api/v1/turnos", params={"id_ciudadano": cid, "limit": 1}, headers=h(g["id_usuario"]))
        check("cuadre: turnos del nivel 4 = X-Total-Count de Turnos",
              resp.status_code == 200 and int(resp.headers.get("X-Total-Count", -1)) == rt["total"],
              (resp.status_code, resp.headers.get("X-Total-Count"), rt["total"]))

        r = await listar(adm, ("empresa", eid), limit=100)
        check("empresa: solo reclamos y trámites", r["items"] and {i["tipo"] for i in r["items"]} <= {"reclamo", "tramite"},
              {i["tipo"] for i in r["items"]})
        check("empresa: tipos_visibles y resumen solo con reclamo y trámite",
              r["tipos_visibles"] == ["reclamo", "tramite"] and set(r["resumen"]["abiertos"]) == {"reclamo", "tramite"},
              (r["tipos_visibles"], r["resumen"]["abiertos"]))

        await listar(adm, ("ciudadano", cid))
        t0 = time.perf_counter()
        await listar(adm, ("ciudadano", cid))
        ms = (time.perf_counter() - t0) * 1000
        check("tiempo: ciudadano más cargado < 300 ms", ms < 300, f"{ms:.0f} ms")
    finally:
        await sql("DELETE FROM turnos WHERE id_turno = ANY(:ids)", ids=nuevos)
        if doble:
            await sql("UPDATE tramite SET id_ciudadano_representante = :r WHERE id_tramite = :t",
                      r=doble[0]["rep"], t=doble[0]["id_tramite"])


async def seccion_endpoints(c: dict, cl: httpx.AsyncClient) -> None:
    print("3. Endpoints")
    adm = c["admin"]["id_usuario"]
    rel = (await sql("""
        SELECT ce.id_ciudadano, ce.id_empresa FROM ciudadano_empresa ce
          JOIN ciudadanos ci ON ci.id_ciudadano = ce.id_ciudadano AND ci.activo
          JOIN empresas em ON em.id_empresa = ce.id_empresa AND em.activo
         WHERE ce.activo AND ce.id_municipio = :m ORDER BY ce.id LIMIT 1""", m=MUN))[0]
    cid, eid = rel["id_ciudadano"], rel["id_empresa"]
    url_c, url_e = f"/api/v1/interacciones/ciudadano/{cid}", f"/api/v1/interacciones/empresa/{eid}"

    check("sin sesión: 401", (await cl.get(url_c)).status_code == 401)
    hv = {"Authorization": "Bearer " + crear_token_ciudadano(cid, MUN)}
    check("con sesión de vecino: 401", (await cl.get(url_c, headers=hv)).status_code == 401)

    r = await cl.get("/api/v1/interacciones/ciudadano/3", headers=h(adm))
    check("admin: 200 con 20 ítems por defecto", r.status_code == 200 and len(r.json()["items"]) == 20,
          (r.status_code, len(r.json().get("items", [])) if r.status_code == 200 else r.text[:200]))
    if r.status_code == 200:
        check("respuesta: resumen, tipos_visibles, total, items y vínculos",
              {"resumen", "tipos_visibles", "total", "items", "vinculos"} <= set(r.json()))

    r = await cl.get(url_c, headers=h(adm))
    check("vínculos: la ficha del vecino lista su empresa",
          r.status_code == 200 and eid in [v["id_empresa"] for v in r.json()["vinculos"]], r.text[:200])
    r = await cl.get(url_e, headers=h(adm))
    check("vínculos: la ficha de la empresa lista a su representante",
          r.status_code == 200 and cid in [v["id_ciudadano"] for v in r.json()["vinculos"]], r.text[:200])

    otro_c = (await sql("SELECT id_ciudadano AS i FROM ciudadanos WHERE id_municipio <> :m AND activo LIMIT 1", m=MUN))[0]["i"]
    otro_e = (await sql("SELECT id_empresa AS i FROM empresas WHERE id_municipio <> :m AND activo LIMIT 1", m=MUN))[0]["i"]
    check("ciudadano de otro municipio: 404",
          (await cl.get(f"/api/v1/interacciones/ciudadano/{otro_c}", headers=h(adm))).status_code == 404)
    check("empresa de otro municipio: 404",
          (await cl.get(f"/api/v1/interacciones/empresa/{otro_e}", headers=h(adm))).status_code == 404)
    check("ciudadano inexistente: 404",
          (await cl.get("/api/v1/interacciones/ciudadano/2147483000", headers=h(adm))).status_code == 404)
    await sql("UPDATE ciudadanos SET activo = FALSE WHERE id_ciudadano = :c", c=cid)
    try:
        check("ciudadano dado de baja: 404", (await cl.get(url_c, headers=h(adm))).status_code == 404)
    finally:
        await sql("UPDATE ciudadanos SET activo = TRUE WHERE id_ciudadano = :c", c=cid)

    check("tipos inválido: 422", (await cl.get(url_c, params={"tipos": "otro"}, headers=h(adm))).status_code == 422)
    check("limit 101: 422", (await cl.get(url_c, params={"limit": 101}, headers=h(adm))).status_code == 422)
    check("id fuera de int4: 422",
          (await cl.get("/api/v1/interacciones/ciudadano/3000000000", headers=h(adm))).status_code == 422)
    r = await cl.get("/api/v1/interacciones/ciudadano/3", params=[("tipos", "reclamo"), ("tipos", "tramite")],
                     headers=h(adm))
    check("tipos repetido filtra", r.status_code == 200 and {i["tipo"] for i in r.json()["items"]} <= {"reclamo", "tramite"})

    r = await cl.get("/api/v1/interacciones/tipos", headers=h(adm))
    check("/tipos del admin: los cinco", r.status_code == 200 and r.json() == {"tipos": list(TIPOS)}, r.text[:200])

    con = c["consultor"]["id_usuario"]
    for mod in ("reclamos", "turnos", "entradas", "tramites", "emergencias"):
        await sql("INSERT INTO usuario_modulos (id_usuario, modulo_codigo, permitido, activo, id_municipio) "
                  "VALUES (:u, :mo, FALSE, TRUE, :m)", u=con, mo=mod, m=MUN)
    try:
        st = (await cl.get(url_c, headers=h(con))).status_code
        tipos = (await cl.get("/api/v1/interacciones/tipos", headers=h(con))).json().get("tipos")
        check("sin tipos: 403 y /tipos vacío", st == 403 and tipos == [], (st, tipos))
    finally:
        await sql("DELETE FROM usuario_modulos WHERE id_usuario = :u AND id_municipio = :m "
                  "AND modulo_codigo IN ('reclamos','turnos','entradas','tramites','emergencias')", u=con, m=MUN)

    r = await cl.get("/api/v1/interacciones/ciudadano/3", params={"tipos": "turno", "limit": 100},
                     headers=h_super(c["super"]["id_usuario"]))
    check("super con X-Municipio: 200 y Salud enmascarada",
          r.status_code == 200 and any(i["enmascarado"] for i in r.json()["items"]), r.status_code)


async def listar_vecino(sujeto, **kw) -> dict:
    async with sesion_municipio(MUN) as db:
        alc = await alcance_vecino(db, MUN)
        return await listar_interacciones(db, alc, sujeto, id_municipio=MUN, **kw)


async def todos_vecino(sujeto, **kw) -> list:
    """Todos los ítems de la vista del vecino, recorriendo de a 100."""
    items, offset = [], 0
    while True:
        r = await listar_vecino(sujeto, limit=100, offset=offset, **kw)
        items += r["items"]
        offset += 100
        if offset >= r["total"]:
            return items


async def seccion_vista_vecino(c: dict) -> None:
    print("4. Vista del vecino (servicio)")
    cid = 3
    invalidar_modulos(MUN)
    async with sesion_municipio(MUN) as db:
        a = await alcance_vecino(db, MUN)
    habilitados = {f["modulo_codigo"] for f in await sql(
        "SELECT mm.modulo_codigo FROM municipio_modulo mm JOIN modulos m ON m.modulo_codigo = mm.modulo_codigo "
        "AND m.activo WHERE mm.id_municipio = :m AND mm.habilitado AND mm.activo", m=MUN)}
    esperado = tuple(t for t in TIPOS if CODIGO_MODULO[t] in habilitados)
    check("vecino: tipos = módulos habilitados", a.tipos == esperado and a.vista == "vecino", (a.tipos, esperado))

    rec_aud = (await sql("SELECT id_reclamo FROM reclamos WHERE id_ciudadano = :c AND id_municipio = :m AND activo "
                         "AND estado IN ('En auditoría', 'Auditado') ORDER BY id_reclamo LIMIT 1", c=cid, m=MUN))[0]["id_reclamo"]
    color_resuelto = (await sql("SELECT color FROM estado_reclamo WHERE nombre = 'Resuelto' AND activo"))[0]["color"]
    reclamos = {i["id"]: i for i in await todos_vecino(("ciudadano", cid), tipos=["reclamo"])}
    it = reclamos.get(rec_aud, {})
    check("portal: reclamo en auditoría se ve Resuelto", it.get("estado") == "Resuelto" and it.get("abierto") is False, it)
    # Revisión final: el color del reclamo lo pone la app con su paleta de siempre (formato.ts); el de
    # estado_reclamo es otra paleta y el mismo reclamo saldría de otro color que en «Mis reclamos».
    check("portal: el reclamo viaja sin color (lo pinta la app)", all(i.get("color") is None for i in reclamos.values()),
          [i.get("color") for i in reclamos.values() if i.get("color")][:3])
    check("portal: ningún reclamo dice auditoría", not any("uditor" in (i["estado"] or "") for i in reclamos.values()))

    # Estado oculto: se oculta el estado actual de un trámite de cid que ya pasó por otro estado visible.
    tr = (await sql("""
        SELECT t.id_tramite, t.id_tipo_tramite_estado_actual AS est, e.etiqueta, e.color
          FROM tramite t JOIN tipo_tramite_estado e ON e.id_tipo_tramite_estado = t.id_tipo_tramite_estado_actual
         WHERE t.id_ciudadano_iniciador = :c AND t.id_municipio = :m AND t.activo AND NOT e.es_inicial
           AND EXISTS (SELECT 1 FROM tramite_movimiento mv JOIN tipo_tramite_estado e2
                          ON e2.id_tipo_tramite_estado = mv.id_estado_destino
                        WHERE mv.id_tramite = t.id_tramite AND mv.activo
                          AND mv.tipo IN ('creacion', 'transicion', 'cambio_estado')
                          AND e2.id_tipo_tramite_estado <> t.id_tipo_tramite_estado_actual
                          AND e2.etiqueta <> e.etiqueta)
         ORDER BY t.id_tramite LIMIT 1""", c=cid, m=MUN))[0]
    # Un trámite de otro iniciador con cid como representante: no es «Míos».
    rep = (await sql("SELECT id_tramite, id_ciudadano_representante AS r FROM tramite WHERE id_municipio = :m AND activo "
                     "AND id_ciudadano_iniciador IS DISTINCT FROM :c ORDER BY id_tramite LIMIT 1", c=cid, m=MUN))[0]
    await sql("UPDATE tipo_tramite_estado SET oculto_para_iniciador = TRUE WHERE id_tipo_tramite_estado = :e", e=tr["est"])
    await sql("UPDATE tramite SET id_ciudadano_representante = :c WHERE id_tramite = :t", c=cid, t=rep["id_tramite"])
    try:
        tramites = {i["id"]: i for i in await todos_vecino(("ciudadano", cid), tipos=["tramite"])}
        it = tramites.get(tr["id_tramite"], {})
        check("portal: estado oculto del trámite no viaja",
              it and not (it.get("estado") or "").startswith(tr["etiqueta"]) and it.get("color") != tr["color"],
              (tr["etiqueta"], it.get("estado"), it.get("color")))
        check("portal: trámite como representante no es «Míos»", rep["id_tramite"] not in tramites)
        nombres = {f["id"]: f["n"] for f in await sql(
            "SELECT t.id_tramite AS id, tt.nombre AS n FROM tramite t JOIN tipo_tramite_version v "
            "ON v.id_tipo_tramite_version = t.id_tipo_tramite_version JOIN tipo_tramite tt "
            "ON tt.id_tipo_tramite = v.id_tipo_tramite WHERE t.id_ciudadano_iniciador = :c", c=cid)}
        check("portal: el título del trámite es el tipo, sin el asunto",
              tramites and all(i["titulo"] == nombres[i["id"]] for i in tramites.values()),
              [(i["titulo"], nombres[i["id"]]) for i in tramites.values() if i["titulo"] != nombres[i["id"]]][:2])
        it_adm = next((i for i in await todos(c["admin"]["id_usuario"], ("ciudadano", cid), tipos=["tramite"])
                       if i["id"] == tr["id_tramite"]), None)
        if it_adm:
            check("backoffice sin cambios: el admin ve el estado real", it_adm["estado"].startswith(tr["etiqueta"]))
    finally:
        await sql("UPDATE tipo_tramite_estado SET oculto_para_iniciador = FALSE WHERE id_tipo_tramite_estado = :e", e=tr["est"])
        await sql("UPDATE tramite SET id_ciudadano_representante = :r WHERE id_tramite = :t", r=rep["r"], t=rep["id_tramite"])

    # Turnos: etiquetas de la app, sin «Sin registrar», y Salud completo.
    base = (await sql("SELECT id_tipo_prestacion, id_agente, id_espacio FROM turnos WHERE id_ciudadano = :c "
                      "AND activo AND id_municipio = :m ORDER BY id_turno LIMIT 1", c=cid, m=MUN))[0]
    vencido = (await sql("""
        INSERT INTO turnos (id_ciudadano, id_tipo_prestacion, id_agente, id_espacio, fecha, hora_inicio, hora_fin,
                            estado, origen, id_municipio)
        VALUES (:c, :tp, :ag, :es, :f, :h, :h2, 'reservado', 'backoffice', :m) RETURNING id_turno""",
        c=cid, tp=base["id_tipo_prestacion"], ag=base["id_agente"], es=base["id_espacio"],
        f=hoy_local() - dt.timedelta(days=2), h=dt.time(23, 21), h2=dt.time(23, 26), m=MUN))[0]["id_turno"]
    try:
        turnos = {i["id"]: i for i in await todos_vecino(("ciudadano", cid), tipos=["turno"])}
        it = turnos.get(vencido, {})
        check("portal: turno reservado vencido dice Reservado y no es abierto",
              it.get("estado") == "Reservado" and it.get("abierto") is False and it.get("sin_registrar") is False, it)
        cumplidos = [i for i in turnos.values() if i["estado"] == "Atendido"]
        check("portal: turno cumplido dice Atendido", cumplidos and not any(i["estado"] == "Cumplido" for i in turnos.values()))
        check("portal: turnos de Salud completos", not any(i["enmascarado"] for i in turnos.values()))
        it_adm = next(i for i in await todos(c["admin"]["id_usuario"], ("ciudadano", cid), tipos=["turno"])
                      if i["id"] == vencido)
        check("backoffice sin cambios: el admin ve «Sin registrar»", it_adm["estado"] == "Sin registrar")
    finally:
        await sql("DELETE FROM turnos WHERE id_turno = :t", t=vencido)

    entradas = await todos_vecino(("ciudadano", cid), tipos=["entrada"])
    check("portal: entradas con las etiquetas de la app",
          # «Desistida»: cancelada por no confirmar a tiempo (confirmación de turnos y entradas, 2026-12-09).
          entradas and {i["estado"] for i in entradas} <= {"Reservada", "Utilizada", "Cancelada", "Desistida"},
          {i["estado"] for i in entradas})
    # Colores como la app de hoy (src/lib/turnos.ts, entradas.ts, emergencias.ts): sin ellos la chapa
    # cae en un gris casi invisible en el tema oscuro.
    paleta = {"Reservado": "#1565c0", "Atendido": "#1f8a65", "Cancelado": "#616161",
              "Reservada": "#1565c0", "Utilizada": "#1f8a65", "Cancelada": "#616161"}
    con_color = [i for i in turnos.values() if i["estado"] in paleta] + [i for i in entradas if i["estado"] in paleta]
    check("portal: turnos y entradas con el color de la app",
          con_color and all(i["color"] == paleta[i["estado"]] for i in con_color),
          [(i["estado"], i["color"]) for i in con_color if i["color"] != paleta[i["estado"]]][:3])
    emergencias = await todos_vecino(("ciudadano", cid), tipos=["emergencia"])
    codigos = {f["id"]: f["codigo"] for f in await sql(
        "SELECT e.id_emergencia_evento AS id, est.codigo FROM emergencia_evento e JOIN emergencia_estado est "
        "ON est.id_emergencia_estado = e.id_estado WHERE e.id_ciudadano_buc = :c", c=cid)}
    color_em = {"PENDIENTE": "#c62828", "EN_PREPARACION": "#f57f17", "EN_CAMINO": "#1565c0", "EN_SITIO": "#1f8a65",
                "DERIVADO": "#6a1b9a", "RESUELTO": "#1f8a65", "DESESTIMADO": "#616161"}
    check("portal: emergencias con el color de su estado",
          emergencias and all(i["color"] == color_em.get(codigos[i["id"]]) for i in emergencias),
          [(codigos[i["id"]], i["color"]) for i in emergencias][:3])


CAMPOS_MIOS = {"tipo", "id", "numero", "titulo", "estado", "color", "fecha"}
CAMPOS_EMPRESA = {"tipo", "numero", "titulo", "estado", "fecha"}
URL_PORTAL = "/api/v1/publico/interacciones"


def hv(id_ciudadano: int) -> dict:
    return {"Authorization": "Bearer " + crear_token_ciudadano(id_ciudadano, MUN)}


async def seccion_portal(c: dict, cl: httpx.AsyncClient) -> None:
    print("5. Portal (HTTP)")
    cid = 3
    check("sin sesión: 401", (await cl.get(URL_PORTAL)).status_code == 401)
    check("token de funcionario: 401", (await cl.get(URL_PORTAL, headers=h(c["admin"]["id_usuario"]))).status_code == 401)

    r = await cl.get(URL_PORTAL, headers=hv(cid))
    d = r.json() if r.status_code == 200 else {}
    check("vecino: 200 con 20 ítems", r.status_code == 200 and len(d.get("items", [])) == 20, (r.status_code, r.text[:150]))
    check("portal: solo los campos permitidos", d.get("items") and all(set(i) <= CAMPOS_MIOS for i in d["items"]),
          [sorted(set(i) - CAMPOS_MIOS) for i in d.get("items", [])][:1])
    check("portal: respuesta sin resumen ni vínculos", set(d) == {"tipos_visibles", "total", "items"}, sorted(d))
    servicio = await listar_vecino(("ciudadano", cid), limit=1)
    check("portal: total = el de la vista del vecino en el servicio", d.get("total") == servicio["total"],
          (d.get("total"), servicio["total"]))

    claves, offset = [], 0
    while offset < d.get("total", 0):
        p = (await cl.get(URL_PORTAL, params={"offset": offset}, headers=hv(cid))).json()
        claves += [(i["tipo"], i["id"]) for i in p["items"]]
        offset += 20
    esperado = [(i["tipo"], i["id"]) for i in await todos_vecino(("ciudadano", cid))]
    check("portal: paginado de a 20 sin repetidos ni faltantes",
          claves == esperado and len(set(claves)) == len(claves), (len(claves), len(set(claves)), len(esperado)))
    # El número del llamador (numero_diario) no identifica el turno: el vecino no lo ve como número.
    t_num = (await sql("SELECT id_turno, numero_diario FROM turnos WHERE id_ciudadano = :c AND activo "
                       "ORDER BY id_turno DESC LIMIT 1", c=cid))[0]
    try:
        await sql("UPDATE turnos SET numero_diario = 'SMK-999' WHERE id_turno = :t", t=t_num["id_turno"])
        tur = []
        offset = 0
        while True:
            p = (await cl.get(URL_PORTAL, params={"tipos": "turno", "offset": offset, "limit": 50}, headers=hv(cid))).json()
            tur += p["items"]
            offset += 50
            if offset >= p["total"]:
                break
        check("portal: los turnos salen sin el número del llamador",
              any(i["id"] == t_num["id_turno"] for i in tur) and all(i["numero"] is None for i in tur),
              [i["numero"] for i in tur if i["numero"]][:3])
    finally:
        await sql("UPDATE turnos SET numero_diario = :n WHERE id_turno = :t", n=t_num["numero_diario"], t=t_num["id_turno"])
    check("limit 51: 422", (await cl.get(URL_PORTAL, params={"limit": 51}, headers=hv(cid))).status_code == 422)
    check("tipos inválido: 422", (await cl.get(URL_PORTAL, params={"tipos": "otro"}, headers=hv(cid))).status_code == 422)
    r = await cl.get(URL_PORTAL, params={"tipos": "tramite"}, headers=hv(cid))
    check("filtro por tipo", r.status_code == 200 and {i["tipo"] for i in r.json()["items"]} == {"tramite"})

    # Empresas: dos representaciones temporales de cid (se borran en finally).
    e1, e2 = 1, 3
    ajena = (await sql("SELECT id_empresa AS e FROM empresas WHERE activo AND id_municipio = :m "
                       "AND id_empresa NOT IN (:a, :b) ORDER BY id_empresa LIMIT 1", m=MUN, a=e1, b=e2))[0]["e"]
    otra_mun = (await sql("SELECT id_empresa AS e FROM empresas WHERE activo AND id_municipio <> :m LIMIT 1", m=MUN))[0]["e"]
    tipo_rep = (await sql("SELECT id FROM tipo_representacion ORDER BY id LIMIT 1"))[0]["id"]
    nuevas = []
    for e in (e1, e2):
        nuevas.append((await sql("INSERT INTO ciudadano_empresa (id_ciudadano, id_empresa, id_tipo_representacion, activo, "
                                 "id_municipio) VALUES (:c, :e, :t, TRUE, :m) RETURNING id",
                                 c=cid, e=e, t=tipo_rep, m=MUN))[0]["id"])
    try:
        r1 = await cl.get(URL_PORTAL, params={"empresa": e1, "limit": 50}, headers=hv(cid))
        d1 = r1.json() if r1.status_code == 200 else {}
        check("empresa: 200, solo reclamos y trámites, sin id",
              r1.status_code == 200 and d1["items"] and all(set(i) <= CAMPOS_EMPRESA for i in d1["items"])
              and {i["tipo"] for i in d1["items"]} <= {"reclamo", "tramite"}
              and set(d1["tipos_visibles"]) <= {"reclamo", "tramite"}, (r1.status_code, r1.text[:150]))
        nums_e1 = set()
        off = 0
        while off < d1.get("total", 0):
            nums_e1 |= {i["numero"] for i in (await cl.get(URL_PORTAL, params={"empresa": e1, "offset": off, "limit": 50},
                                                           headers=hv(cid))).json()["items"]}
            off += 50
        d2 = (await cl.get(URL_PORTAL, params={"empresa": e2, "limit": 50}, headers=hv(cid))).json()
        nums_e2 = {i["numero"] for i in d2["items"]}
        esperado_e1 = {f["n"] for f in await sql(
            "SELECT numero_expediente AS n FROM tramite WHERE activo AND id_municipio = :m AND id_empresa_iniciadora = :e "
            "UNION SELECT nro_reclamo FROM reclamos WHERE activo AND id_municipio = :m AND id_empresa = :e", m=MUN, e=e1)}
        check("portal: dos empresas, cada CUIT lo suyo",
              nums_e1 == esperado_e1 and nums_e2 and nums_e1.isdisjoint(nums_e2), (len(nums_e1), len(esperado_e1), len(nums_e2)))
        mios = {i["numero"] for i in await todos_vecino(("ciudadano", cid), tipos=["tramite"])}
        solo_empresa = {f["n"] for f in await sql(
            "SELECT numero_expediente AS n FROM tramite WHERE activo AND id_municipio = :m "
            "AND id_empresa_iniciadora = :e AND id_ciudadano_iniciador IS DISTINCT FROM :c", m=MUN, e=e1, c=cid)}
        check("portal: «Míos» no mezcla lo de la empresa", mios.isdisjoint(solo_empresa))
        check("empresa ajena: 404", (await cl.get(URL_PORTAL, params={"empresa": ajena}, headers=hv(cid))).status_code == 404)
        check("empresa de otro municipio: 404",
              (await cl.get(URL_PORTAL, params={"empresa": otra_mun}, headers=hv(cid))).status_code == 404)
        check("empresa inexistente: 404",
              (await cl.get(URL_PORTAL, params={"empresa": 2147483000}, headers=hv(cid))).status_code == 404)
        await sql("UPDATE ciudadano_empresa SET activo = FALSE WHERE id = :i", i=nuevas[0])
        check("portal: representación dada de baja da 404",
              (await cl.get(URL_PORTAL, params={"empresa": e1}, headers=hv(cid))).status_code == 404)
    finally:
        await sql("DELETE FROM ciudadano_empresa WHERE id = ANY(:ids)", ids=nuevas)

    await sql("UPDATE municipio_modulo SET habilitado = FALSE WHERE id_municipio = :m AND modulo_codigo = 'entradas'", m=MUN)
    invalidar_modulos(MUN)
    try:
        r = await cl.get(URL_PORTAL, params={"limit": 50}, headers=hv(cid))
        d = r.json()
        todos_tipos = set()
        off = 0
        while off < d["total"]:
            todos_tipos |= {i["tipo"] for i in (await cl.get(URL_PORTAL, params={"limit": 50, "offset": off},
                                                             headers=hv(cid))).json()["items"]}
            off += 50
        check("portal: módulo deshabilitado no aparece", "entrada" not in d["tipos_visibles"] and "entrada" not in todos_tipos,
              (d["tipos_visibles"], todos_tipos))
    finally:
        await sql("UPDATE municipio_modulo SET habilitado = TRUE WHERE id_municipio = :m AND modulo_codigo = 'entradas'", m=MUN)
        invalidar_modulos(MUN)

    check("la consulta vieja sigue viva", (await cl.get("/api/v1/publico/reclamos", headers=hv(cid))).status_code == 200)


async def main() -> None:
    c = await cuentas()
    await seccion_alcance(c)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=120) as cl:
        await seccion_lista(c, cl)
        await seccion_endpoints(c, cl)
    await seccion_vista_vecino(c)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=120) as cl:
        await seccion_portal(c, cl)


asyncio.run(main())
print(f"\n{sum(RES)}/{len(RES)} OK (barrera={settings.DB_BARRERA})")
sys.exit(0 if RES and all(RES) else 1)
