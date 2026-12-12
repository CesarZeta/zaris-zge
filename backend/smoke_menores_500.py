# -*- coding: utf-8 -*-
"""
Smoke in-process — menores diferidos de IT-01 que respondían 500 o dejaban pasar un valor
(planes/PLAN_MULTI_MUNICIPIO.md → «Menores diferidos», 2026-12-12).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_menores_500.py

SOLO LOCAL. El caso del código de 6 dígitos de ancho completo está en smoke_segundo_factor.py.
"""
import asyncio
import os
import sys

os.environ.setdefault("ENV_FILE", ".env.local")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")
settings.RESEND_API_KEY = ""  # .env.local tiene la clave real de Resend: ningún correo sale

from app.core.sistema import SesionSistema  # noqa: E402
import httpx  # noqa: E402

from app.main import app  # noqa: E402
from smoke_alta_municipio import _municipio_c, _super_headers, _token  # noqa: E402


def _cliente() -> httpx.AsyncClient:
    # Sin propagar las excepciones de la app: un error sin atrapar tiene que verse como el 500 que ve el usuario.
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test")

RES: list[bool] = []
SUB_MODELO_VIEJO = "modelo-viejo-smoke"


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


async def test_maestros_fecha_y_hora_invalidas() -> None:
    print("\n1. Maestros: fecha u hora inválida → 422 con el campo, no 500")
    C = await _municipio_c()
    h1 = _token(C["n1"], C["id"])
    async with _cliente() as c:
        for valor in ("2026-13-45", "no-es-fecha"):
            r = await c.post("/api/v1/admin/agenda_feriado", headers=h1,
                             json={"fecha": valor, "descripcion": "Smoke fecha inválida", "ambito": "nacional"})
            check(f"feriado con fecha {valor!r} → 422", r.status_code == 422 and "fecha" in r.text,
                  f"{r.status_code} {r.text[:160]}")
        for valor in ("25:99", "a las nueve"):
            r = await c.post("/api/v1/admin/equipos", headers=h1,
                             json={"nombre": "Smoke hora inválida", "hora_inicio": valor, "hora_fin": "10:00"})
            check(f"equipo con hora {valor!r} → 422", r.status_code == 422 and "hora_inicio" in r.text,
                  f"{r.status_code} {r.text[:160]}")


async def test_reactivar_modelo_con_otro_vigente() -> None:
    print("\n2. Reactivar un modelo dado de baja con otro modelo vigente → 409, no 500")
    async with SesionSistema() as db:
        vigente = (await db.execute(text("SELECT id_municipio FROM municipios WHERE estado = 'modelo'"))).scalar()
        if vigente is None:
            check("hay un modelo vigente en la base local", False)
            return
        mid = (await db.execute(text("SELECT id_municipio FROM municipios WHERE subdominio = :s"),
                                {"s": SUB_MODELO_VIEJO})).scalar()
        if mid is None:
            mid = (await db.execute(text("""
                INSERT INTO municipios (nombre, codigo_corto, subdominio, codigo_pais, pais, provincia, id_provincia,
                                        estado, estado_antes_baja)
                VALUES ('Modelo viejo (smoke)', 'MVSK', :s, 'AR', 'Argentina', 'Buenos Aires',
                        (SELECT id_provincia FROM provincias WHERE codigo_pais = 'AR' AND nombre = 'Buenos Aires'),
                        'baja', 'modelo')
                RETURNING id_municipio"""), {"s": SUB_MODELO_VIEJO})).scalar()
        await db.execute(text("UPDATE municipios SET estado = 'baja', estado_antes_baja = 'modelo' "
                              "WHERE id_municipio = :m"), {"m": mid})
        await db.commit()
        hs = await _super_headers(db)
    async with _cliente() as c:
        r = await c.post(f"/api/v1/super/municipios/{mid}/estado", headers=hs, json={"estado": "reactivar"})
        check("→ 409 con el motivo", r.status_code == 409 and "modelo" in r.text.lower(), f"{r.status_code} {r.text[:200]}")
    async with SesionSistema() as db:
        estado = (await db.execute(text("SELECT estado FROM municipios WHERE id_municipio = :m"), {"m": mid})).scalar()
        sigue = (await db.execute(text("SELECT estado FROM municipios WHERE id_municipio = :m"), {"m": vigente})).scalar()
    check("el modelo viejo sigue de baja y el vigente sigue siendo modelo", estado == "baja" and sigue == "modelo",
          (estado, sigue))


async def test_subdominio_y_codigo_con_salto_de_linea() -> None:
    print("\n3. Subdominio o código con salto de línea final → rechazados (alta y edición usan estas funciones)")
    from app.services.municipios.alta import problema_codigo, problema_subdominio
    async with SesionSistema() as db:
        for sub in ("prueba-smoke\n", "prueba-smoke ", "prueba-smoke\r\n"):
            p = await problema_subdominio(db, sub)
            check(f"subdominio {sub!r} → 422", p is not None and p[0] == 422, p)
        for cod in ("PRUE\n", "PRUE "):
            p = await problema_codigo(db, cod)
            check(f"código {cod!r} → 422", p is not None and p[0] == 422, p)
        check("subdominio válido pasa", await problema_subdominio(db, "prueba-smoke-ok") is None)


async def test_vaciado_no_toca_configuracion() -> None:
    print("\n4. Vaciado: un plan que incluye una tabla de configuración se frena (salvo los numeradores)")
    from fastapi import HTTPException
    from app.services.municipios import vaciado as v
    grupos = {"encuesta_plantilla": "configuracion", "numerador_municipio": "configuracion", "reclamos": "operativo"}
    for nombre, plan in (
            ("borrar una tabla de configuración", v.Plan(borrar={"encuesta_plantilla": {1}, "reclamos": {2}})),
            ("desvincular en una tabla de configuración", v.Plan(desvincular={("encuesta_plantilla", "x"): {1}})),
            ("borrar por municipio una tabla de configuración", v.Plan(por_municipio={"encuesta_plantilla": 3}))):
        try:
            v.verificar_sin_configuracion(plan, grupos)
            check(f"{nombre} → se frena", False, "no se frenó")
        except HTTPException as e:
            check(f"{nombre} → se frena (409)", e.status_code == 409 and "encuesta_plantilla" in e.detail, e.detail)
    try:
        v.verificar_sin_configuracion(v.Plan(borrar={"reclamos": {2}}, por_municipio={"numerador_municipio": 3}), grupos)
        check("operativo + numeradores (decisión de César del 2026-12-10) → sigue", True)
    except HTTPException as e:
        check("operativo + numeradores (decisión de César del 2026-12-10) → sigue", False, e.detail)


async def test_editar_subdominio_carrera() -> None:
    print("\n5. Editar el subdominio: si otro lo toma entre la validación y el guardado → 409, no 500")
    import app.api.routes.super_admin as sa_mod
    C = await _municipio_c()
    async with SesionSistema() as db:
        hs = await _super_headers(db)
        otro = (await db.execute(text("SELECT subdominio FROM municipios WHERE subdominio IS NOT NULL "
                                      "AND id_municipio <> :m ORDER BY id_municipio LIMIT 1"), {"m": C["id"]})).scalar()
        m = dict((await db.execute(text(
            "SELECT nombre, subdominio, codigo_pais, id_provincia, id_partido, zona_horaria FROM municipios "
            "WHERE id_municipio = :m"), {"m": C["id"]})).mappings().one())
    async with _cliente() as c:
        body = {"nombre": m["nombre"], "subdominio": otro, "codigo_pais": m["codigo_pais"],
                "id_provincia": m.get("id_provincia"), "id_partido": m.get("id_partido"), "zona_horaria": m["zona_horaria"]}
        original = sa_mod.problema_subdominio

        async def sin_validar(*_a, **_k):  # la carrera: la validación pasó y el otro guardó antes
            return None
        sa_mod.problema_subdominio = sin_validar
        try:
            r = await c.put(f"/api/v1/super/municipios/{C['id']}", headers=hs, json=body)
        finally:
            sa_mod.problema_subdominio = original
        check("→ 409 con el motivo", r.status_code == 409 and "subdominio" in r.text.lower(), f"{r.status_code} {r.text[:200]}")
    async with SesionSistema() as db:
        sub = (await db.execute(text("SELECT subdominio FROM municipios WHERE id_municipio = :m"), {"m": C["id"]})).scalar()
    check("el subdominio de C no cambió", sub == m["subdominio"], (sub, m["subdominio"]))


async def test_nacionalidad_primer_administrador() -> None:
    print("\n6. Nacionalidad del primer administrador: la del país del municipio, con el ayudante de valores por defecto")
    from app.services.municipios.defectos import nacionalidad_por_pais
    import inspect
    from app.services.municipios import alta
    fuente = inspect.getsource(alta._administrador)
    check("el alta no busca la nacionalidad por un prefijo del nombre del país", "LIKE lower(:p)" not in fuente)
    async with SesionSistema() as db:
        n = await nacionalidad_por_pais(db, 1)
        nombre = (await db.execute(text("SELECT pais FROM nacionalidades WHERE id = :i"), {"i": n})).scalar() if n else None
    check("el municipio 1 (Argentina) resuelve su nacionalidad", n is not None and (nombre or "").lower().startswith("argentin"),
          (n, nombre))


async def test_login_tope_por_email_en_todos_los_municipios() -> None:
    print("\n7. Login: el mismo email desde varias direcciones no suma 5 intentos por municipio")
    from app.middleware import rate_limit as rl
    C = await _municipio_c()
    async with SesionSistema() as db:
        subs = [r[0] for r in (await db.execute(text(
            "SELECT subdominio FROM municipios WHERE subdominio IS NOT NULL AND estado IN "
            "('puesta_en_marcha','produccion','demo') AND id_municipio <> :c AND NOT direccion_base "
            "ORDER BY id_municipio LIMIT 1"),
            {"c": C["id"]})).all()]
    origenes = [None, "https://c-prueba.zge.zaris.com.ar"] + [f"https://{s}.zge.zaris.com.ar" for s in subs]
    rl._buckets.clear()
    codigos = []
    async with _cliente() as c:
        for i in range(12):
            o = origenes[i % len(origenes)]
            h = {"Origin": o, "X-Forwarded-For": f"10.9.{i}.1"} if o else {"X-Forwarded-For": f"10.9.{i}.1"}
            r = await c.post("/api/v1/auth/login", json={"identificador": "nadie.smoke@menores.test", "password": "x"},
                             headers=h)
            codigos.append(r.status_code)
    rl._buckets.clear()
    check(f"con {len(origenes)} direcciones: los 10 primeros responden, el 11 da 429",
          429 not in codigos[:10] and codigos[10] == 429, codigos)


async def test_corte_de_sesiones_mismo_reloj() -> None:
    print("\n8. Corte de sesiones: la marca usa el mismo reloj que los tokens (reloj de la app 5 s atrás de la base)")
    import app.core.auth as auth
    C = await _municipio_c()
    real = auth._ahora_epoch
    auth._ahora_epoch = lambda: real() - 5
    try:
        async with SesionSistema() as db:
            await auth.cortar_sesiones(db, C["n2"])
            await db.commit()
        tok = auth.create_access_token({"sub": str(C["n2"]), "mun": C["id"], "sf": True})
        async with _cliente() as c:
            r = await c.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"})
        check("la sesión emitida justo después del corte vale", r.status_code == 200, f"{r.status_code} {r.text[:160]}")
        viejo = auth.create_access_token({"sub": str(C["n2"]), "mun": C["id"], "sf": True, "iat": real() - 3600})
        async with _cliente() as c:
            r = await c.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {viejo}"})
        check("una sesión de antes del corte no vale", r.status_code == 401, f"{r.status_code}")
    finally:
        auth._ahora_epoch = real


async def test_registro_super_nombres_y_orden() -> None:
    print("\n9. Registro del super: cada acción con su nombre, y el orden por «Acción» sigue al nombre")
    C = await _municipio_c()
    async with SesionSistema() as db:
        sid = (await db.execute(text("SELECT id_usuario FROM usuarios WHERE nivel_acceso = 0 AND id_municipio IS NULL "
                                     "AND activo ORDER BY id_usuario LIMIT 1"))).scalar()
        for accion in ("municipio_estado", "vaciado", "exportacion", "municipio_modulos", "seleccion"):
            await db.execute(text("INSERT INTO super_admin_acceso (id_usuario, id_municipio, accion, detalle) "
                                  "VALUES (:u, :m, :a, 'smoke menores')"), {"u": sid, "m": C["id"], "a": accion})
        await db.commit()
    async with _cliente() as c:
        r = await c.get("/api/v1/auditoria/accesos-super", headers=_token(C["n1"], C["id"]),
                        params={"orden": "accion", "dir": "asc", "limit": 200})
        filas = r.json() if r.status_code == 200 else []
    sin_nombre = sorted({f["accion"] for f in filas if not f.get("accion_etiqueta") or f["accion_etiqueta"] == f["accion"]})
    check("toda fila trae el nombre de su acción", r.status_code == 200 and filas and not sin_nombre,
          f"{r.status_code} sin nombre: {sin_nombre}")
    nombres = [f.get("accion_etiqueta") or "" for f in filas]
    check("orden por acción = orden alfabético del nombre", nombres == sorted(nombres, key=str.casefold),
          nombres[:8])


async def test_email_unico_sin_municipio() -> None:
    print("\n10. Cuentas sin municipio (super): el email es único también en la base")
    from sqlalchemy.exc import IntegrityError
    async with SesionSistema() as db:
        existe = (await db.execute(text("SELECT to_regclass('public.uq_usuarios_email_sin_municipio') IS NOT NULL"))).scalar()
        check("existe el índice uq_usuarios_email_sin_municipio", existe)
        email = (await db.execute(text("SELECT email FROM usuarios WHERE id_municipio IS NULL AND email IS NOT NULL "
                                       "ORDER BY id_usuario LIMIT 1"))).scalar()
        try:
            await db.execute(text("""
                INSERT INTO usuarios (nombre, nivel_acceso, username, email, password_hash, id_municipio, activo,
                                      buc_acceso, debe_cambiar_password)
                VALUES ('Smoke email repetido', 0, 'smoke.email.repetido', upper(:e), 'x', NULL, FALSE, FALSE, FALSE)"""),
                {"e": email})
            check("otra cuenta sin municipio con el mismo email (en mayúsculas) → rechazada", False, "se insertó")
        except IntegrityError:
            check("otra cuenta sin municipio con el mismo email (en mayúsculas) → rechazada", True)
        await db.rollback()


async def main() -> int:
    print(f"DB_BARRERA={settings.DB_BARRERA}")
    for t in (test_maestros_fecha_y_hora_invalidas, test_reactivar_modelo_con_otro_vigente,
              test_subdominio_y_codigo_con_salto_de_linea, test_vaciado_no_toca_configuracion,
              test_editar_subdominio_carrera, test_nacionalidad_primer_administrador,
              test_login_tope_por_email_en_todos_los_municipios, test_corte_de_sesiones_mismo_reloj,
              test_registro_super_nombres_y_orden, test_email_unico_sin_municipio):
        await t()
    print(f"\n== {sum(RES)}/{len(RES)} OK ==")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
