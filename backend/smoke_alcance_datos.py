# -*- coding: utf-8 -*-
"""
Smoke in-process — quién ve Datos y Encuestas (Vecino 360, fase 4a; spec §8.1b, mig 147).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_alcance_datos.py

SOLO LOCAL. Correr con DB_BARRERA=true y con false. Cambia a propósito, y repone al final, el tilde
«Jerárquico», el nivel y la gestión del agente de dos supervisores de prueba.

Cubre: supervisor sin tilde (Datos de su gestión, sin Encuestas) · jerárquico (todo + Encuestas) ·
supervisor sin gestión (403) · gestión vacía en TODAS las rutas de /bi (nada se filtra de otra
gestión) · conteos contra la base en los tres tableros · niveles 1 y 3 · el tilde en Usuarios.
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

from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")

from app.core.auth import create_access_token  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402
from app.services.alcance_datos import SIN_GESTION, SOLO_JERARQUICOS, SOLO_SUPERVISOR  # noqa: E402
from app.services.municipios.modulos import invalidar_modulos  # noqa: E402

M = 1
RES: list[bool] = []
# Claves numéricas que no son conteos (período, ids, parámetros): no cuentan como «datos».
NO_CONTEO = {"anio", "mes", "dia", "tolerancia_min", "orden", "n", "meses", "limit", "offset",
             "umbral_recurrencia"}


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)[:600]) if not ok else ''}")


async def sql(q: str, **p):
    async with SesionSistema() as db:
        r = await db.execute(text(q), p)
        filas = r.mappings().all() if r.returns_rows else []
        await db.commit()
        return [dict(f) for f in filas]


def h(uid: int) -> dict:
    return {"Authorization": "Bearer " + create_access_token({"sub": str(uid), "mun": M, "sf": True})}


def rutas_bi() -> list[str]:
    return sorted(p for p, m in app.openapi()["paths"].items()
                  if p.startswith("/api/v1/bi/") and "get" in m and "{" not in p)


def conteos(obj, clave="") -> list[tuple[str, float]]:
    """Hojas numéricas distintas de cero que parecen datos (no ids ni período)."""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out += conteos(v, k)
    elif isinstance(obj, list):
        for v in obj:
            out += conteos(v, clave)
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool) and obj:
        if clave not in NO_CONTEO and not clave.startswith("id_"):
            out.append((clave, obj))
    return out


async def main() -> None:
    sup = (await sql("""
        SELECT u.id_usuario, ag.id_agente, ag.id_subarea, u.nivel_acceso, u.es_jerarquico
          FROM usuarios u JOIN agentes ag ON ag.id_usuario = u.id_usuario AND ag.activo
          JOIN tipo_reclamo tr ON tr.id_subarea = ag.id_subarea
          JOIN reclamos r ON r.id_tipo_reclamo = tr.id_tipo_reclamo AND r.activo AND r.id_municipio = :m
         WHERE u.id_municipio = :m AND u.activo AND u.nivel_acceso = 2
           AND NOT COALESCE(u.debe_cambiar_password, FALSE)
           AND NOT EXISTS (SELECT 1 FROM usuario_modulos x WHERE x.id_usuario = u.id_usuario AND x.activo)
         GROUP BY 1, 2, 3, 4, 5 ORDER BY COUNT(*) DESC LIMIT 1""", m=M))[0]
    # Atención: un segundo supervisor, al que se le asigna por un rato la gestión con más turnos
    # (en local ningún supervisor pertenece a una gestión con turnos).
    sup_at = (await sql("""
        SELECT u.id_usuario, ag.id_agente, ag.id_subarea AS original FROM usuarios u
          JOIN agentes ag ON ag.id_usuario = u.id_usuario AND ag.activo
         WHERE u.id_municipio = :m AND u.activo AND u.nivel_acceso = 2 AND u.id_usuario <> :u
           AND NOT COALESCE(u.debe_cambiar_password, FALSE) AND NOT u.es_jerarquico
           AND NOT EXISTS (SELECT 1 FROM usuario_modulos x WHERE x.id_usuario = u.id_usuario AND x.activo)
         ORDER BY u.id_usuario LIMIT 1""", m=M, u=sup["id_usuario"]))[0]
    sup_at["id_subarea"] = (await sql("""
        SELECT COALESCE(ub.id_subarea, tp.id_subarea) AS s FROM turnos t
          LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
          LEFT JOIN espacios_agenda ub ON ub.id_espacio = COALESCE(t.id_espacio_ubicacion, tp.id_espacio_ubicacion, t.id_espacio)
         WHERE t.activo AND t.id_municipio = :m AND COALESCE(ub.id_subarea, tp.id_subarea) IS NOT NULL
         GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1""", m=M))[0]["s"]
    vacia = (await sql("""
        SELECT s.id_subarea FROM subarea s WHERE s.id_municipio = :m AND s.activo
           AND NOT EXISTS (SELECT 1 FROM tipo_reclamo tr WHERE tr.id_subarea = s.id_subarea)
           AND NOT EXISTS (SELECT 1 FROM espacios_agenda e WHERE e.id_subarea = s.id_subarea)
           AND NOT EXISTS (SELECT 1 FROM tipo_prestacion tp WHERE tp.id_subarea = s.id_subarea)
           AND NOT EXISTS (SELECT 1 FROM eventos ev WHERE ev.id_subarea = s.id_subarea)
         ORDER BY 1 LIMIT 1""", m=M))[0]["id_subarea"]
    cuentas = {f["nivel_acceso"]: f["id_usuario"] for f in await sql("""
        SELECT DISTINCT ON (u.nivel_acceso) u.nivel_acceso, u.id_usuario FROM usuarios u
         WHERE u.id_municipio = :m AND u.activo AND NOT COALESCE(u.debe_cambiar_password, FALSE)
           AND u.nivel_acceso IN (1, 3, 4)
           AND NOT EXISTS (SELECT 1 FROM usuario_modulos x WHERE x.id_usuario = u.id_usuario AND x.activo)
         ORDER BY u.nivel_acceso, u.id_usuario""", m=M)}
    U, SUB = sup["id_usuario"], sup["id_subarea"]
    print(f"supervisor {U} (gestión {SUB}) · supervisor de atención {sup_at['id_usuario']} "
          f"(gestión {sup_at['id_subarea']}) · gestión vacía {vacia} · cuentas {cuentas}")
    invalidar_modulos()
    rutas = rutas_bi()
    periodo = {"anio": 2026}

    async def gestion_agente(id_agente: int, id_subarea):
        await sql("UPDATE agentes SET id_subarea = :s WHERE id_agente = :a", s=id_subarea, a=id_agente)

    async def tilde(uid: int, valor: bool):
        await sql("UPDATE usuarios SET es_jerarquico = :v WHERE id_usuario = :u", v=valor, u=uid)

    originales: list[dict] = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=180) as c:
        try:
            await tilde(U, False)
            await gestion_agente(sup_at["id_agente"], sup_at["id_subarea"])
            print("1. Supervisor sin el tilde: Datos de su gestión, sin Encuestas")
            me = (await c.get("/api/v1/auth/me", headers=h(U))).json()
            check("ve Datos", "bi" in me["modulos_permitidos"], me["modulos_permitidos"])
            check("ve Encuestas (solo los pedidos de contacto, mig 148)", "encuestas" in me["modulos_permitidos"],
                  me["modulos_permitidos"])
            mi = (await c.get("/api/v1/bi/mi-area", headers=h(U))).json()
            check("mi-area: recortado a su gestión", mi.get("todo_municipio") is False and mi.get("id_subarea") == SUB, mi)
            res = {r: (await c.get(r, headers=h(U), params=periodo)).status_code for r in rutas}
            check(f"entra en las {len(rutas)} rutas de Datos", all(s == 200 for s in res.values()),
                  {r: s for r, s in res.items() if s != 200})
            r = await c.get("/api/v1/admin/encuestas/dashboard/resumen", headers=h(U))
            check("Encuestas: 403 con el motivo", r.status_code == 403 and r.json().get("detail") == SOLO_JERARQUICOS,
                  (r.status_code, r.text[:200]))

            print("2. Conteos contra la base")
            esperado = (await sql("""
                SELECT COUNT(*) AS n FROM reclamos r JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo
                 WHERE r.activo AND r.id_municipio = :m AND NOT r.es_relevamiento AND tr.id_subarea = :s
                   AND EXTRACT(YEAR FROM r.fecha_alta) = 2026""", m=M, s=SUB))[0]["n"]
            total_mun = (await sql("""
                SELECT COUNT(*) AS n FROM reclamos r WHERE r.activo AND r.id_municipio = :m
                   AND NOT r.es_relevamiento AND EXTRACT(YEAR FROM r.fecha_alta) = 2026""", m=M))[0]["n"]
            op = (await c.get("/api/v1/bi/resumen", headers=h(U), params=periodo)).json()
            check("Operativo: total = reclamos de su gestión", op["total"] == esperado and esperado < total_mun,
                  (op["total"], esperado, total_mun))
            adm = (await c.get("/api/v1/bi/resumen", headers=h(cuentas[1]), params=periodo)).json()
            check("Operativo: el administrador ve todo el municipio", adm["total"] == total_mun, (adm["total"], total_mun))
            ej_u = (await c.get("/api/v1/bi/ejecutivo/score", headers=h(U), params=periodo)).json()
            ej_a = (await c.get("/api/v1/bi/ejecutivo/score", headers=h(cuentas[1]),
                                params={**periodo, "id_subarea": SUB})).json()
            check("Ejecutivo: igual al del administrador filtrando su gestión",
                  ej_u.get("actual", ej_u) == ej_a.get("actual", ej_a), (str(ej_u)[:200], str(ej_a)[:200]))
            otra_sub = (await sql("""
                SELECT tr.id_subarea AS s FROM reclamos r JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo
                 WHERE r.activo AND r.id_municipio = :m AND tr.id_subarea <> :s AND NOT r.es_relevamiento
                   AND EXTRACT(YEAR FROM r.fecha_alta) = 2026
                 GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1""", m=M, s=SUB))[0]["s"]
            con_datos = (await c.get("/api/v1/bi/ejecutivo/score", headers=h(cuentas[1]),
                                     params={**periodo, "id_subarea": otra_sub})).json()
            otra = await c.get("/api/v1/bi/ejecutivo/score", headers=h(U),
                               params={**periodo, "id_subarea": otra_sub})
            check("(la otra gestión tiene datos para el administrador)", conteos(con_datos), con_datos)
            check("Ejecutivo: pedir otra gestión no trae nada",
                  otra.status_code == 200 and not conteos(otra.json()), otra.text[:300])
            esperado_t = (await sql("""
                SELECT COUNT(*) AS n FROM turnos t
                  LEFT JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
                  LEFT JOIN espacios_agenda ub ON ub.id_espacio = COALESCE(t.id_espacio_ubicacion, tp.id_espacio_ubicacion, t.id_espacio)
                 WHERE t.activo AND t.id_municipio = :m AND COALESCE(ub.id_subarea, tp.id_subarea) = :s
                   AND EXTRACT(YEAR FROM t.fecha) = 2026""", m=M, s=sup_at["id_subarea"]))[0]["n"]
            at = (await c.get("/api/v1/bi/atencion/score", headers=h(sup_at["id_usuario"]), params=periodo)).json()
            check("Atención: turnos = los de su gestión", at.get("total") == esperado_t, (at.get("total"), esperado_t))

            print("3. Gestión sin datos: ninguna ruta de Datos trae nada de otra gestión")
            await gestion_agente(sup["id_agente"], vacia)
            fugas = {}
            for ruta in rutas:
                if "/catalogo/" in ruta or ruta.endswith("/mi-area"):
                    continue
                r = await c.get(ruta, headers=h(U), params=periodo)
                if r.status_code != 200:
                    fugas[ruta] = r.status_code
                elif (n := conteos(r.json())):
                    fugas[ruta] = n[:4]
            check("todas vacías", not fugas, fugas)
            cat = (await c.get("/api/v1/bi/catalogo/areas", headers=h(U))).json()
            check("catálogo de áreas: solo la suya", len(cat) <= 1, cat)

            print("4. Sin gestión en la ficha: 403")
            await gestion_agente(sup["id_agente"], None)
            for ruta in ("/api/v1/bi/resumen", "/api/v1/bi/mi-area", "/api/v1/bi/ejecutivo/score", "/api/v1/bi/atencion/score"):
                r = await c.get(ruta, headers=h(U))
                check(f"{ruta}: 403 con el motivo", r.status_code == 403 and r.json().get("detail") == SIN_GESTION,
                      (r.status_code, r.text[:200]))
            await gestion_agente(sup["id_agente"], SUB)

            print("5. Jerárquico: todo el municipio y Encuestas")
            await tilde(U, True)
            me = (await c.get("/api/v1/auth/me", headers=h(U))).json()
            check("ve Datos y Encuestas", {"bi", "encuestas"} <= set(me["modulos_permitidos"]), me["modulos_permitidos"])
            mi = (await c.get("/api/v1/bi/mi-area", headers=h(U))).json()
            check("mi-area: todo el municipio", mi.get("todo_municipio") is True, mi)
            op = (await c.get("/api/v1/bi/resumen", headers=h(U), params=periodo)).json()
            check("Operativo: igual que el administrador", op["total"] == total_mun, (op["total"], total_mun))
            r = await c.get("/api/v1/admin/encuestas/dashboard/resumen", headers=h(U))
            check("Encuestas: entra", r.status_code == 200, (r.status_code, r.text[:200]))
            u = (await c.get(f"/api/v1/buc/usuarios/{U}", headers=h(cuentas[1]))).json()
            check("Usuarios: la ficha muestra el tilde y Encuestas", u.get("es_jerarquico") is True
                  and "encuestas" in u.get("modulos_permitidos", []), {k: u.get(k) for k in ("es_jerarquico", "modulos_permitidos")})
            await sql("INSERT INTO usuario_modulos (id_usuario, modulo_codigo, permitido, activo, id_municipio) "
                      "VALUES (:u, 'encuestas', FALSE, TRUE, :m)", u=U, m=M)
            r = await c.get("/api/v1/admin/encuestas/dashboard/resumen", headers=h(U))
            check("un permiso en contra le saca Encuestas", r.status_code == 403, r.status_code)
            await sql("DELETE FROM usuario_modulos WHERE id_usuario = :u AND modulo_codigo = 'encuestas'", u=U)

            print("6. Otros niveles")
            r = await c.get("/api/v1/admin/encuestas/dashboard/resumen", headers=h(cuentas[1]))
            check("administrador: Encuestas entra", r.status_code == 200, r.status_code)
            for nivel in (3, 4):
                if nivel in cuentas:
                    r1 = await c.get("/api/v1/bi/resumen", headers=h(cuentas[nivel]))
                    r2 = await c.get("/api/v1/admin/encuestas/dashboard/resumen", headers=h(cuentas[nivel]))
                    check(f"nivel {nivel}: 403 en Datos y en Encuestas", (r1.status_code, r2.status_code) == (403, 403),
                          (r1.status_code, r2.status_code))
            await sql("UPDATE usuarios SET es_jerarquico = TRUE WHERE id_usuario = :u", u=cuentas[3])
            me3 = (await c.get("/api/v1/auth/me", headers=h(cuentas[3]))).json()
            check("el tilde no vale fuera del nivel 2", not ({"bi", "encuestas"} & set(me3["modulos_permitidos"])),
                  me3["modulos_permitidos"])
            await tilde(cuentas[3], False)

            print("7b. Pedidos de contacto: el supervisor, solo los de reclamos de su gestión")
            await tilde(U, False)
            hp = "/api/v1/admin/encuestas"
            muestras = {}
            for clave, cond in (("propio", "ee.id_reclamo IS NOT NULL AND tr.id_subarea = :s"),
                                ("otra", "ee.id_reclamo IS NOT NULL AND tr.id_subarea <> :s"),
                                ("turno", "ee.id_turno IS NOT NULL")):
                f = (await sql(f"""
                    SELECT rsp.id_encuesta_respuesta AS id, rsp.solicita_contacto, rsp.atendida,
                           rsp.atendida_por, rsp.fecha_atendida
                      FROM encuesta_respuesta rsp JOIN encuesta_envio ee ON ee.id_encuesta_envio = rsp.id_envio
                      LEFT JOIN reclamos r ON r.id_reclamo = ee.id_reclamo
                      LEFT JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo
                     WHERE rsp.activo AND rsp.id_municipio = :m AND {cond}
                     ORDER BY rsp.id_encuesta_respuesta LIMIT 1""", m=M, s=SUB))
                if f:
                    muestras[clave] = f[0]
            check("(hay respuestas de prueba de los tres casos)", len(muestras) == 3, list(muestras))
            originales.extend(muestras.values())
            for f in muestras.values():
                await sql("UPDATE encuesta_respuesta SET solicita_contacto = TRUE, atendida = FALSE, "
                          "atendida_por = NULL, fecha_atendida = NULL WHERE id_encuesta_respuesta = :i", i=f["id"])

            alc = await c.get(f"{hp}/mi-alcance", headers=h(U))
            check("mi-alcance: su gestión", alc.status_code == 200 and alc.json().get("todo_municipio") is False
                  and alc.json().get("id_subarea") == SUB, alc.text[:200])
            r = await c.get(f"{hp}/respuestas/pendientes-contacto", headers=h(U), params={"limit": 200})
            ids = {x["id_encuesta_respuesta"] for x in r.json()} if r.status_code == 200 else set()
            check("ve el pedido de un reclamo de su gestión", muestras["propio"]["id"] in ids, (r.status_code, r.text[:200]))
            check("no ve el de otra gestión ni el de un turno",
                  muestras["otra"]["id"] not in ids and muestras["turno"]["id"] not in ids, ids)
            esperado_c = (await sql("""
                SELECT COUNT(*) AS n FROM encuesta_respuesta rsp
                  JOIN encuesta_envio ee ON ee.id_encuesta_envio = rsp.id_envio
                  JOIN reclamos r ON r.id_reclamo = ee.id_reclamo
                  JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo
                 WHERE rsp.solicita_contacto AND NOT rsp.atendida AND rsp.activo AND rsp.id_municipio = :m
                   AND tr.id_subarea = :s""", m=M, s=SUB))[0]["n"]
            check("el total coincide con la base", r.headers.get("X-Total-Count") == str(esperado_c),
                  (r.headers.get("X-Total-Count"), esperado_c))
            for ruta in ("/envios", "/plantillas", "/dashboard/por-area"):
                rr = await c.get(hp + ruta, headers=h(U))
                check(f"el resto sigue cerrado: {ruta} → 403", rr.status_code == 403, rr.status_code)
            rr = await c.patch(f"{hp}/respuestas/{muestras['otra']['id']}/atender", headers=h(U))
            check("atender uno de otra gestión: 404", rr.status_code == 404, rr.status_code)
            rr = await c.patch(f"{hp}/respuestas/{muestras['turno']['id']}/atender", headers=h(U))
            check("atender uno de un turno: 404", rr.status_code == 404, rr.status_code)
            rr = await c.patch(f"{hp}/respuestas/{muestras['propio']['id']}/atender", headers=h(U))
            check("atender uno de su gestión: 200", rr.status_code == 200, (rr.status_code, rr.text[:200]))
            r3 = await c.get(f"{hp}/respuestas/pendientes-contacto", headers=h(cuentas[3]))
            check("nivel 3: 403", r3.status_code == 403, r3.status_code)

            await tilde(U, True)
            r = await c.get(f"{hp}/respuestas/pendientes-contacto", headers=h(U), params={"limit": 200})
            ids = {x["id_encuesta_respuesta"] for x in r.json()} if r.status_code == 200 else set()
            check("jerárquico: ve los de otra gestión y los de turnos",
                  muestras["otra"]["id"] in ids and muestras["turno"]["id"] in ids, (r.status_code, ids))
            await tilde(U, False)

            print("7c. Correo del pedido de contacto")
            from app.services import encuestas_service as svc_enc
            enviados: list[str] = []

            async def capturar_mail(to, *a, **k):
                enviados.append(to)
                return True
            mail_original = svc_enc.enviar_mail
            svc_enc.enviar_mail = capturar_mail
            try:
                email_u = (await sql("SELECT email FROM usuarios WHERE id_usuario = :u", u=U))[0]["email"]
                admins = {f["email"] for f in await sql(
                    "SELECT email FROM usuarios WHERE id_municipio = :m AND activo AND nivel_acceso = 1 "
                    "AND email IS NOT NULL AND email <> ''", m=M)}
                async with SesionSistema() as db:
                    await svc_enc._notificar_solicitud_contacto(db, id_municipio=M, referencia="Reclamo #prueba",
                                                                id_subarea_reclamo=SUB)
                check("reclamo: le llega al supervisor de la gestión", email_u in enviados, enviados)
                check("reclamo: no les llega a los administradores", not (admins & set(enviados)), enviados)
                enviados.clear()
                async with SesionSistema() as db:
                    await svc_enc._notificar_solicitud_contacto(db, id_municipio=M, referencia="Turno #prueba")
                check("turno sin jerárquicos: a los administradores", set(enviados) == admins and admins, enviados)
                enviados.clear()
                await tilde(U, True)
                async with SesionSistema() as db:
                    await svc_enc._notificar_solicitud_contacto(db, id_municipio=M, referencia="Turno #prueba")
                check("turno con un jerárquico: solo a él", enviados == [email_u], enviados)
                await tilde(U, False)
            finally:
                svc_enc.enviar_mail = mail_original

            print("7. El tilde en Usuarios")
            ha = h(cuentas[1])
            r = await c.put(f"/api/v1/buc/usuarios/{cuentas[3]}", headers=ha, json={"es_jerarquico": True})
            check("marcarlo en un nivel 3: 422", r.status_code == 422 and r.json().get("detail") == SOLO_SUPERVISOR,
                  (r.status_code, r.text[:200]))
            await tilde(U, False)
            r = await c.put(f"/api/v1/buc/usuarios/{U}", headers=ha, json={"es_jerarquico": True})
            check("marcarlo en un supervisor: 200", r.status_code == 200 and r.json().get("es_jerarquico") is True,
                  (r.status_code, r.text[:200]))
            r = await c.put(f"/api/v1/buc/usuarios/{U}", headers=ha, json={"nivel_acceso": 3})
            check("pasar a nivel 3 lo apaga", r.status_code == 200 and r.json().get("es_jerarquico") is False,
                  (r.status_code, r.text[:200]))
            r = await c.put(f"/api/v1/buc/usuarios/{U}", headers=ha, json={"nivel_acceso": 2})
            check("vuelve a supervisor sin el tilde", r.status_code == 200 and r.json().get("es_jerarquico") is False,
                  (r.status_code, r.text[:200]))
            r = await c.put(f"/api/v1/buc/usuarios/{U}", headers=h(sup_at["id_usuario"]), json={"es_jerarquico": True})
            check("un supervisor no puede marcarse: 403", r.status_code == 403, r.status_code)
        finally:
            await sql("UPDATE usuarios SET nivel_acceso = :n, es_jerarquico = :j WHERE id_usuario = :u",
                      n=sup["nivel_acceso"], j=sup["es_jerarquico"], u=U)
            await sql("UPDATE usuarios SET es_jerarquico = FALSE WHERE id_usuario = :u", u=cuentas.get(3, -1))
            await sql("DELETE FROM usuario_modulos WHERE id_usuario = :u AND modulo_codigo = 'encuestas'", u=U)
            await gestion_agente(sup["id_agente"], SUB)
            await gestion_agente(sup_at["id_agente"], sup_at["original"])
            for f in originales:
                await sql("UPDATE encuesta_respuesta SET solicita_contacto = :sc, atendida = :a, atendida_por = :ap, "
                          "fecha_atendida = :fa WHERE id_encuesta_respuesta = :i",
                          sc=f["solicita_contacto"], a=f["atendida"], ap=f["atendida_por"], fa=f["fecha_atendida"], i=f["id"])


asyncio.run(main())
print(f"\n{sum(RES)}/{len(RES)} OK (barrera={settings.DB_BARRERA})")
sys.exit(0 if RES and all(RES) else 1)
