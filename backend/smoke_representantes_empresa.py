# -*- coding: utf-8 -*-
"""
Smoke in-process — representantes de una empresa en el backoffice (trámites de empresa, Tasks 2 y 3;
spec planes/superpowers/specs/2026-12-09-tramites-empresa-portal-design.md §5.0 y §5.2).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_representantes_empresa.py
    (repetir con $env:DB_BARRERA="true")

SOLO LOCAL. App FastAPI real con httpx.ASGITransport; los datos los prepara el dueño de la base
(SesionSistema) y cada corrida borra lo que crea.
"""
import asyncio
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

from app.core.auth import create_access_token  # noqa: E402
from app.core.sistema import SesionSistema as AsyncSessionLocal  # noqa: E402
from app.main import app  # noqa: E402

MSG_YA_VINCULADA = "Ya está vinculada a esta empresa: cambiale el tipo de representación"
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
    otro_mun: int
    emp: int
    emp_otro: int
    con_cuenta: list[int]
    sin_cuenta: int
    tipos: dict[str, int]
    h: dict[int, dict]  # nivel -> headers


async def _token_nivel(mun: int, nivel: int) -> dict:
    u = await q1(
        "SELECT u.id_usuario FROM usuarios u JOIN agentes a ON a.id_usuario = u.id_usuario AND a.activo "
        "WHERE u.activo AND u.id_municipio = :m AND u.nivel_acceso = :n "
        "AND NOT COALESCE(u.debe_cambiar_password, FALSE) ORDER BY u.id_usuario LIMIT 1", m=mun, n=nivel)
    assert u, f"no hay usuario de nivel {nivel} con agente en el municipio {mun}"
    tok = create_access_token({"sub": str(u["id_usuario"]), "mun": mun, "sf": True})
    return {"Authorization": f"Bearer {tok}"}


async def preparar() -> Ctx:
    x = Ctx()
    x.mun = (await q1("SELECT id_municipio FROM municipios WHERE direccion_base LIMIT 1"))["id_municipio"]
    x.otro_mun = (await q1(
        "SELECT id_municipio FROM municipios WHERE NOT direccion_base AND id_municipio <> :m "
        "AND estado IN ('produccion','demo','puesta_en_marcha') ORDER BY id_municipio LIMIT 1", m=x.mun))["id_municipio"]
    x.tipos = {r["tipo"]: r["id"] for r in await qn("SELECT id, tipo FROM tipo_representacion WHERE activo IS NOT FALSE")}
    filas = await qn(
        "SELECT c.id_ciudadano FROM ciudadanos c WHERE c.activo AND c.id_municipio = :m "
        "AND EXISTS (SELECT 1 FROM ciudadano_credencial cc WHERE cc.id_ciudadano = c.id_ciudadano AND cc.activo) "
        "AND NOT EXISTS (SELECT 1 FROM ciudadano_empresa ce WHERE ce.id_ciudadano = c.id_ciudadano) "
        "ORDER BY c.id_ciudadano LIMIT 4", m=x.mun)
    x.con_cuenta = [f["id_ciudadano"] for f in filas]
    x.sin_cuenta = (await q1(
        "SELECT c.id_ciudadano FROM ciudadanos c WHERE c.activo AND c.id_municipio = :m "
        "AND NOT EXISTS (SELECT 1 FROM ciudadano_credencial cc WHERE cc.id_ciudadano = c.id_ciudadano) "
        "ORDER BY c.id_ciudadano LIMIT 1", m=x.mun))["id_ciudadano"]
    act = (await q1("SELECT id FROM actividades ORDER BY id LIMIT 1"))["id"]

    async def _empresa(mun: int) -> int:
        cuit = "30" + str(uuid.uuid4().int)[:8] + "9"
        return (await ejecutar(
            "INSERT INTO empresas (cuit, nombre, id_actividad, telefono, email, email_chk, activo, id_municipio) "
            "VALUES (:c, 'Empresa smoke representantes', :a, '1100000000', 'smoke@example.com', FALSE, TRUE, :m) "
            "RETURNING id_empresa", c=cuit, a=act, m=mun))["id_empresa"]

    x.emp = await _empresa(x.mun)
    x.emp_otro = await _empresa(x.otro_mun)
    x.h = {n: await _token_nivel(x.mun, n) for n in (1, 2, 3, 4, 5)}
    return x


async def limpiar(x: Ctx) -> None:
    for e in (x.emp, x.emp_otro):
        await ejecutar("DELETE FROM ciudadano_empresa_validacion WHERE id_ciudadano_empresa IN "
                       "(SELECT id FROM ciudadano_empresa WHERE id_empresa = :e)", e=e)
        await ejecutar("DELETE FROM ciudadano_empresa WHERE id_empresa = :e", e=e)
        await ejecutar("DELETE FROM empresas WHERE id_empresa = :e", e=e)


async def _vincular(c, x: Ctx, id_ciudadano: int, tipo: str, nivel: int = 1, emp: Optional[int] = None):
    return await c.post("/api/v1/buc/ciudadano-empresa", headers=x.h[nivel], json={
        "id_ciudadano": id_ciudadano, "id_empresa": emp or x.emp, "id_tipo_representacion": x.tipos[tipo]})


async def _listar(c, x: Ctx, emp: Optional[int] = None):
    return await c.get(f"/api/v1/buc/empresas/{emp or x.emp}/representantes", headers=x.h[1])


async def test_vincular_y_listar(c, x: Ctx) -> None:
    print("[1] Vincular y listar")
    r = await _vincular(c, x, x.con_cuenta[0], "Representante Legal")
    check(r.status_code == 201, "vincular 201", f"{r.status_code} {r.text[:200]}")
    r = await _listar(c, x)
    filas = r.json() if r.status_code == 200 else []
    check(r.status_code == 200 and len(filas) == 1, "listar 200 con 1 vinculación", f"{r.status_code} {r.text[:200]}")
    if filas:
        f = filas[0]
        check(f.get("id_ciudadano") == x.con_cuenta[0], "la persona vinculada", str(f))
        check(f.get("puede_actuar") is True, "Representante Legal puede actuar", str(f.get("puede_actuar")))
        check(f.get("tiene_cuenta") is True, "tiene cuenta del portal", str(f.get("tiene_cuenta")))
        check(f.get("validacion") is None, "sin validación", str(f.get("validacion")))
        check(f.get("tipo_representacion") == "Representante Legal", "nombre del tipo", str(f.get("tipo_representacion")))


async def test_ya_vinculada_409(c, x: Ctx) -> None:
    print("[2] Vincular de nuevo a la misma persona (otro tipo): 409")
    r = await _vincular(c, x, x.con_cuenta[0], "Contacto Autorizado")
    check(r.status_code == 409 and r.json().get("detail") == MSG_YA_VINCULADA, "409 ya vinculada",
          f"{r.status_code} {r.text[:200]}")


async def test_sin_cuenta_422(c, x: Ctx) -> None:
    print("[3] Vincular a un vecino sin cuenta: 422")
    r = await _vincular(c, x, x.sin_cuenta, "Representante Legal")
    check(r.status_code == 422, "422 sin cuenta", f"{r.status_code} {r.text[:200]}")


async def test_cambiar_tipo(c, x: Ctx) -> None:
    print("[4] Cambiar el tipo: baja de la vieja y alta de la nueva")
    vieja = await q1("SELECT id FROM ciudadano_empresa WHERE id_empresa = :e AND id_ciudadano = :c AND activo",
                     e=x.emp, c=x.con_cuenta[0])
    r = await c.put(f"/api/v1/buc/ciudadano-empresa/{vieja['id']}/tipo", headers=x.h[1],
                    json={"id_tipo_representacion": x.tipos["Contacto Autorizado"]})
    check(r.status_code == 200, "cambiar tipo 200", f"{r.status_code} {r.text[:200]}")
    filas = await qn("SELECT id, id_tipo_representacion, activo FROM ciudadano_empresa "
                     "WHERE id_empresa = :e AND id_ciudadano = :c ORDER BY id", e=x.emp, c=x.con_cuenta[0])
    activas = [f for f in filas if f["activo"]]
    check(len(activas) == 1 and activas[0]["id_tipo_representacion"] == x.tipos["Contacto Autorizado"],
          "una sola activa, con el tipo nuevo", str(filas))
    check(any(f["id"] == vieja["id"] and not f["activo"] for f in filas), "la vieja quedó inactiva", str(filas))
    lst = (await _listar(c, x)).json()
    check(len(lst) == 1 and lst[0].get("puede_actuar") is False, "listar: Contacto Autorizado no actúa", str(lst))


async def test_baja_y_revincular(c, x: Ctx) -> None:
    print("[5] Baja y revinculación con el mismo tipo (Review Focus 5)")
    # Vinculación nueva con validación activa cargada a mano.
    r = await _vincular(c, x, x.con_cuenta[1], "Apoderado Especial")
    check(r.status_code == 201, "vincular segunda persona 201", f"{r.status_code} {r.text[:200]}")
    ce = await q1("SELECT id FROM ciudadano_empresa WHERE id_empresa = :e AND id_ciudadano = :c AND activo",
                  e=x.emp, c=x.con_cuenta[1])
    ag = (await q1("SELECT id_agente FROM agentes WHERE activo AND id_municipio = :m LIMIT 1", m=x.mun))["id_agente"]
    await ejecutar("INSERT INTO ciudadano_empresa_validacion (id_ciudadano_empresa, id_agente, documento_presentado, "
                   "id_municipio) VALUES (:ce, :ag, 'Poder', :m)", ce=ce["id"], ag=ag, m=x.mun)
    r = await c.put(f"/api/v1/buc/ciudadano-empresa/{ce['id']}/baja", headers=x.h[1])
    check(r.status_code == 200, "baja 200", f"{r.status_code} {r.text[:200]}")
    f = await q1("SELECT activo FROM ciudadano_empresa WHERE id = :i", i=ce["id"])
    check(f["activo"] is False, "la vinculación quedó inactiva", str(f))
    v = await q1("SELECT activo, motivo_revocacion FROM ciudadano_empresa_validacion WHERE id_ciudadano_empresa = :i",
                 i=ce["id"])
    check(v["activo"] is False and v["motivo_revocacion"] == "Vinculación dada de baja",
          "la baja revocó la validación", str(v))
    lst = (await _listar(c, x)).json()
    check(all(x2.get("id_ciudadano") != x.con_cuenta[1] for x2 in lst), "no aparece en el listado", str(lst))
    r = await _vincular(c, x, x.con_cuenta[1], "Apoderado Especial")
    check(r.status_code == 201 and r.json().get("id") == ce["id"], "revincular reactiva la misma fila",
          f"{r.status_code} {r.text[:200]}")
    v = await q1("SELECT count(*) FILTER (WHERE activo) AS n FROM ciudadano_empresa_validacion "
                 "WHERE id_ciudadano_empresa = :i", i=ce["id"])
    check(v["n"] == 0, "la validación vieja sigue inactiva", str(v))


async def test_otro_municipio_404(c, x: Ctx) -> None:
    print("[6] Empresa o vinculación de otro municipio: 404")
    r = await _listar(c, x, emp=x.emp_otro)
    check(r.status_code == 404, "listar empresa ajena 404", f"{r.status_code}")
    otro_ciu = (await q1("SELECT id_ciudadano FROM ciudadanos WHERE activo AND id_municipio = :m LIMIT 1",
                         m=x.otro_mun))["id_ciudadano"]
    ce = await ejecutar("INSERT INTO ciudadano_empresa (id_ciudadano, id_empresa, id_tipo_representacion, activo, "
                        "id_municipio) VALUES (:c, :e, :t, TRUE, :m) RETURNING id",
                        c=otro_ciu, e=x.emp_otro, t=x.tipos["Representante Legal"], m=x.otro_mun)
    r = await c.put(f"/api/v1/buc/ciudadano-empresa/{ce['id']}/baja", headers=x.h[1])
    check(r.status_code == 404, "baja de vinculación ajena 404", f"{r.status_code}")
    r = await c.put(f"/api/v1/buc/ciudadano-empresa/{ce['id']}/tipo", headers=x.h[1],
                    json={"id_tipo_representacion": x.tipos["Contacto Autorizado"]})
    check(r.status_code == 404, "cambiar tipo de vinculación ajena 404", f"{r.status_code}")
    r = await _vincular(c, x, x.con_cuenta[0], "Representante Legal", emp=x.emp_otro)
    check(r.status_code == 404, "vincular a empresa ajena 404", f"{r.status_code}")


async def test_consultor_403(c, x: Ctx) -> None:
    print("[7] Consultor (nivel 5): solo lectura")
    ce = await q1("SELECT id FROM ciudadano_empresa WHERE id_empresa = :e AND activo LIMIT 1", e=x.emp)
    r = await _vincular(c, x, x.con_cuenta[0], "Representante Legal", nivel=5)
    check(r.status_code == 403, "vincular 403", f"{r.status_code}")
    r = await c.put(f"/api/v1/buc/ciudadano-empresa/{ce['id']}/baja", headers=x.h[5])
    check(r.status_code == 403, "baja 403", f"{r.status_code}")
    r = await c.put(f"/api/v1/buc/ciudadano-empresa/{ce['id']}/tipo", headers=x.h[5],
                    json={"id_tipo_representacion": x.tipos["Representante Legal"]})
    check(r.status_code == 403, "cambiar tipo 403", f"{r.status_code}")
    r = await c.get(f"/api/v1/buc/empresas/{x.emp}/representantes", headers=x.h[5])
    check(r.status_code == 200, "listar 200 para el Consultor", f"{r.status_code}")


async def test_validar_y_revocar(c, x: Ctx) -> None:
    print("[8] Validar y revocar la representación (Task 3)")
    ce = await q1("SELECT id FROM ciudadano_empresa WHERE id_empresa = :e AND id_ciudadano = :c AND activo",
                  e=x.emp, c=x.con_cuenta[1])
    url = f"/api/v1/buc/ciudadano-empresa/{ce['id']}"
    r = await c.post(url + "/validar", headers=x.h[4], json={"documento_presentado": "Poder"})
    check(r.status_code == 403, "nivel 4 no valida", f"{r.status_code}")
    r = await c.post(url + "/validar", headers=x.h[3], json={"documento_presentado": "Poder", "observacion": "smoke"})
    check(r.status_code == 201, "nivel 3 valida 201", f"{r.status_code} {r.text[:200]}")
    lst = (await _listar(c, x)).json()
    f = next((v for v in lst if v["id"] == ce["id"]), {})
    check(bool(f.get("validacion")) and f["validacion"].get("documento_presentado") == "Poder",
          "el listado muestra la validación", str(f.get("validacion")))
    r = await c.post(url + "/validar", headers=x.h[3], json={"documento_presentado": "Poder"})
    check(r.status_code == 409, "validar dos veces 409", f"{r.status_code}")
    r = await c.post(url + "/revocar", headers=x.h[3], json={"motivo": "smoke"})
    check(r.status_code == 403, "nivel 3 no revoca", f"{r.status_code}")
    r = await c.post(url + "/revocar", headers=x.h[2], json={"motivo": ""})
    check(r.status_code == 422, "revocar sin motivo 422", f"{r.status_code}")
    r = await c.post(url + "/revocar", headers=x.h[2], json={"motivo": "Poder vencido"})
    check(r.status_code == 200, "nivel 2 revoca 200", f"{r.status_code} {r.text[:200]}")
    lst = (await _listar(c, x)).json()
    f = next((v for v in lst if v["id"] == ce["id"]), {})
    check(f.get("validacion") is None, "revocada ya no figura", str(f.get("validacion")))
    # Validada y después cambia el tipo: la vinculación nueva sale sin validación.
    r = await c.post(url + "/validar", headers=x.h[3], json={"documento_presentado": "Estatuto"})
    check(r.status_code == 201, "validar de nuevo 201", f"{r.status_code} {r.text[:200]}")
    r = await c.put(url + "/tipo", headers=x.h[1], json={"id_tipo_representacion": x.tipos["Representante Legal"]})
    nueva = r.json().get("id") if r.status_code == 200 else None
    lst = (await _listar(c, x)).json()
    f = next((v for v in lst if v["id"] == nueva), {})
    check(nueva and nueva != ce["id"] and f.get("validacion") is None, "cambio de tipo: la nueva sin validación",
          f"{r.status_code} {f}")
    r = await c.post(url + "/validar", headers=x.h[3], json={"documento_presentado": "Poder"})
    check(r.status_code == 404, "validar una vinculación inactiva 404", f"{r.status_code}")


async def test_ficha_ciudadano(c, x: Ctx) -> None:
    print("[9] Ficha del ciudadano: empresas con su rol y su validación")
    r = await c.get(f"/api/v1/buc/ciudadanos/{x.con_cuenta[1]}/empresas-vinculadas", headers=x.h[1])
    filas = [f for f in (r.json() if r.status_code == 200 else []) if f.get("id_empresa") == x.emp]
    check(r.status_code == 200 and len(filas) == 1, "la empresa figura", f"{r.status_code} {r.text[:200]}")
    if filas:
        check(filas[0].get("puede_actuar") is True, "puede_actuar (Representante Legal)", str(filas[0]))
        check("validacion" in filas[0] and filas[0]["validacion"] is None, "validacion presente y vacía", str(filas[0]))


async def test_ya_vinculada_sin_cuenta_409(c, x: Ctx) -> None:
    print("[8] Persona ya vinculada y sin cuenta: 409 (no el 422 de la cuenta)")
    await ejecutar("INSERT INTO ciudadano_empresa (id_ciudadano, id_empresa, id_tipo_representacion, activo, id_municipio) "
                   "VALUES (:c, :e, :t, TRUE, :m)", c=x.sin_cuenta, e=x.emp, t=x.tipos["Contacto Autorizado"], m=x.mun)
    r = await _vincular(c, x, x.sin_cuenta, "Representante Legal")
    check(r.status_code == 409 and r.json().get("detail") == MSG_YA_VINCULADA, "409 ya vinculada aunque no tenga cuenta",
          f"{r.status_code} {r.text[:200]}")


async def test_altas_en_paralelo(c, x: Ctx) -> None:
    print("[9] Dos altas en paralelo de la misma persona: una sola vinculación activa")
    p = x.con_cuenta[2]
    r1, r2 = await asyncio.gather(_vincular(c, x, p, "Representante Legal"), _vincular(c, x, p, "Apoderado Especial"))
    codigos = sorted([r1.status_code, r2.status_code])
    check(codigos == [201, 409], "una 201 y una 409", f"{codigos} {r1.text[:120]} {r2.text[:120]}")
    n = (await q1("SELECT count(*) AS n FROM ciudadano_empresa WHERE id_ciudadano = :c AND id_empresa = :e AND activo",
                  c=p, e=x.emp))["n"]
    check(n == 1, "una sola activa", str(n))
    try:
        await ejecutar("INSERT INTO ciudadano_empresa (id_ciudadano, id_empresa, id_tipo_representacion, activo, id_municipio) "
                       "VALUES (:c, :e, :t, TRUE, :m)", c=p, e=x.emp, t=x.tipos["Contacto Autorizado"], m=x.mun)
        frenado = False
    except Exception as e:  # noqa: BLE001
        frenado = "uq_ciudadano_empresa_activa" in str(e)
    check(frenado, "la base no admite una segunda fila activa (uq_ciudadano_empresa_activa)")

    # Carrera forzada: A inserta sin commitear; B no ve la fila (no hay qué bloquear), inserta y queda
    # esperando el índice; A commitea; B tiene que terminar en 409, no en 500.
    from fastapi import HTTPException
    from app.services import representacion as rep
    p2 = x.con_cuenta[3]  # sin ninguna fila con la empresa: no hay nada que FOR UPDATE pueda bloquear
    async with AsyncSessionLocal() as sa, AsyncSessionLocal() as sb:
        await rep.vincular(sa, id_empresa=x.emp, id_ciudadano=p2, id_tipo_representacion=x.tipos["Apoderado Especial"],
                           id_municipio=x.mun)

        async def _b():
            try:
                await rep.vincular(sb, id_empresa=x.emp, id_ciudadano=p2,
                                   id_tipo_representacion=x.tipos["Contacto Autorizado"], id_municipio=x.mun)
                await sb.commit()
                return 201
            except HTTPException as e:
                await sb.rollback()
                return e.status_code
        tb = asyncio.create_task(_b())
        await asyncio.sleep(1.0)
        await sa.commit()
        cod = await tb
    check(cod == 409, "carrera forzada: la segunda alta da 409", str(cod))
    n = (await q1("SELECT count(*) AS n FROM ciudadano_empresa WHERE id_ciudadano = :c AND id_empresa = :e AND activo",
                  c=p2, e=x.emp))["n"]
    check(n == 1, "carrera forzada: una sola activa", str(n))


CASOS = [test_vincular_y_listar, test_ya_vinculada_409, test_sin_cuenta_422, test_cambiar_tipo,
         test_baja_y_revincular, test_otro_municipio_404, test_consultor_403, test_validar_y_revocar,
         test_ficha_ciudadano, test_ya_vinculada_sin_cuenta_409, test_altas_en_paralelo]


async def main() -> int:
    x = await preparar()
    try:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://smoke.local", timeout=90) as c:
            for caso in CASOS:
                await caso(c, x)
    finally:
        await limpiar(x)
    print(f"\n{OK}/{OK + FAIL} OK")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
