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


async def main() -> int:
    print(f"DB_BARRERA={settings.DB_BARRERA}")
    for t in (test_maestros_fecha_y_hora_invalidas, test_reactivar_modelo_con_otro_vigente,
              test_subdominio_y_codigo_con_salto_de_linea):
        await t()
    print(f"\n== {sum(RES)}/{len(RES)} OK ==")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
