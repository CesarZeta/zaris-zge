# -*- coding: utf-8 -*-
"""
Smoke in-process — baja de la cuenta del portal del vecino (Ley 25.326, mig 152).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_baja_cuenta.py

SOLO LOCAL. Crea sus propios vecinos (DNI al azar), turnos, reservas, eventos y reclamos; al terminar
da de baja las fichas y borra lo demás que creó. Ningún correo sale (MOCK + contador). Correr con
DB_BARRERA=true y false.

Spec: planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md
"""
import asyncio
import os
import random
import sys
from datetime import datetime, time, timedelta

os.environ.setdefault("ENV_FILE", ".env.local")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

from fastapi import BackgroundTasks, HTTPException  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")
settings.RESEND_API_KEY = ""

from app.core.auth import hash_password  # noqa: E402
from app.core.database import sesion_municipio  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.utils.fechas import hoy_local  # noqa: E402

MUN = 1
CLAVE = "ClaveSmoke123"
RES: list[bool] = []
CREADOS: dict[str, list[int]] = {"ciudadanos": [], "turnos": [], "ocupaciones": [], "reservas": [],
                                 "eventos": [], "reclamos": [], "usuarios": []}
TAREAS: list = []  # (función, args, kwargs) encoladas por BackgroundTasks


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


async def sql(q: str, **p) -> list[dict]:
    async with SesionSistema() as db:
        r = await db.execute(text(q), p)
        filas = r.mappings().all() if r.returns_rows else []
        await db.commit()
        return [dict(f) for f in filas]


async def q1(q: str, **p) -> dict | None:
    f = await sql(q, **p)
    return f[0] if f else None


class Tareas(BackgroundTasks):
    def add_task(self, func, *args, **kwargs) -> None:  # noqa: D401
        TAREAS.append((getattr(func, "__name__", str(func)), args, kwargs))


async def llamar(fn, *a, **k):
    """Corre una función de servicio con el municipio fijado (como una request) y commitea."""
    async with sesion_municipio(MUN) as db:
        try:
            r = await fn(db, *a, **k)
        except BaseException:
            await db.rollback()
            raise
        await db.commit()
        return r


async def status_de(fn, *a, **k):
    try:
        await llamar(fn, *a, **k)
        return 200, None
    except HTTPException as e:
        return e.status_code, e.detail


def _cuil(dni: str, pref: str = "20") -> str:
    base = pref + dni.zfill(8)
    dv = 11 - sum(int(d) * p for d, p in zip(base, (5, 4, 3, 2, 7, 6, 5, 4, 3, 2))) % 11
    if dv == 10:
        return _cuil(dni, "23")
    return base + str(0 if dv == 11 else dv)


async def nuevo_vecino(apellido: str, *, email: str | None = None) -> int:
    dni = str(random.randint(40_000_000, 49_999_999))
    email = email or f"{dni}@baja-cuenta.test"
    v = await q1("""
        INSERT INTO ciudadanos (doc_tipo, doc_nro, cuil, nombre, apellido, sexo, fecha_nac, id_nacionalidad,
                                calle, localidad, provincia, telefono, email, ren_chk, email_chk, emp_chk,
                                activo, id_municipio)
        SELECT 'DNI', CAST(:d AS varchar), :cuil, 'Baja', :ape, 'OTROS', DATE '1990-01-01', n.id,
               'Av. Smoke 1', 'Olivos', 'Buenos Aires', :tel, :em, FALSE, TRUE, FALSE, TRUE, :m
          FROM nacionalidades n ORDER BY n.id LIMIT 1
        RETURNING id_ciudadano""", d=dni, cuil=_cuil(dni), ape=apellido, em=email, m=MUN,
                 tel="11" + str(random.randint(20_000_000, 79_999_999)))
    c = v["id_ciudadano"]
    CREADOS["ciudadanos"].append(c)
    await sql("""INSERT INTO ciudadano_credencial (id_ciudadano, password_hash, activado, activado_en, activo,
                                                   id_municipio, numero_usuario)
                 VALUES (:c, :h, TRUE, NOW(), TRUE, :m,
                         (SELECT COALESCE(MAX(numero_usuario), 100000) + 1 FROM ciudadano_credencial WHERE id_municipio = :m))""",
              c=c, h=hash_password(CLAVE), m=MUN)
    await sql("""INSERT INTO ciudadano_canal_preferido (id_ciudadano, canal_email, canal_push, id_municipio)
                 VALUES (:c, TRUE, TRUE, :m)""", c=c, m=MUN)
    await sql("""INSERT INTO ciudadano_push_subscription (id_ciudadano, endpoint, p256dh, auth_secret, activo, id_municipio)
                 VALUES (:c, :e, :p, :a, TRUE, :m)""",
              c=c, e=f"https://push.invalid/baja-{c}", p="x" * 40, a="y" * 20, m=MUN)
    return c


async def cred(c: int) -> dict:
    return await q1("SELECT * FROM ciudadano_credencial WHERE id_ciudadano = :c", c=c)


async def movimientos(c: int) -> list[dict]:
    return await sql("SELECT * FROM ciudadano_cuenta_movimiento WHERE id_ciudadano = :c "
                     "ORDER BY id_ciudadano_cuenta_movimiento", c=c)


async def preparar_recursos() -> dict:
    admin = (await q1("SELECT id_usuario FROM usuarios WHERE id_municipio = :m AND nivel_acceso = 1 AND activo "
                      "ORDER BY id_usuario LIMIT 1", m=MUN))["id_usuario"]
    esp = (await q1("SELECT id_espacio FROM espacios_agenda WHERE activo AND id_municipio = :m "
                    "ORDER BY id_espacio LIMIT 1", m=MUN))["id_espacio"]
    prest = (await q1("SELECT id_tipo_prestacion FROM tipo_prestacion WHERE activo AND id_municipio = :m "
                      "ORDER BY id_tipo_prestacion LIMIT 1", m=MUN))["id_tipo_prestacion"]
    est_res = {f["codigo"]: f["id_estado_reserva"] for f in await sql("SELECT codigo, id_estado_reserva FROM estado_reserva")}
    est_ev = {f["codigo"]: f["id_estado_evento"] for f in await sql("SELECT codigo, id_estado_evento FROM estado_evento")}
    return {"admin": admin, "esp": esp, "prest": prest, "est_res": est_res, "est_ev": est_ev}


async def nuevo_turno(r: dict, c: int, estado: str = "reservado") -> int:
    fecha = hoy_local() + timedelta(days=random.randint(400, 700))
    hi = time(random.randint(6, 20), random.randint(0, 49))
    hf = (datetime.combine(fecha, hi) + timedelta(minutes=10)).time()
    io = (await q1("""
        INSERT INTO ocupaciones (tipo, tipo_recurso, id_recurso, fecha, hora_inicio, hora_fin, id_ciudadano,
                                 motivo, id_municipio, id_usuario_alta)
        VALUES ('turno', 'espacio', :e, :f, :hi, :hf, :c, 'Smoke baja de cuenta', :m, :u)
        RETURNING id_ocupacion""", e=r["esp"], f=fecha, hi=hi, hf=hf, c=c, m=MUN, u=r["admin"]))["id_ocupacion"]
    CREADOS["ocupaciones"].append(io)
    it = (await q1("""
        INSERT INTO turnos (id_ciudadano, id_espacio, id_espacio_ubicacion, id_tipo_prestacion, id_ocupacion, fecha,
                            hora_inicio, hora_fin, estado, observaciones, id_municipio, id_usuario_alta,
                            id_usuario_modificacion)
        VALUES (:c, :e, :e, :p, :io, :f, :hi, :hf, :est, 'Smoke baja de cuenta', :m, :u, :u)
        RETURNING id_turno""", c=c, e=r["esp"], p=r["prest"], io=io, f=fecha, hi=hi, hf=hf, est=estado,
                   m=MUN, u=r["admin"]))["id_turno"]
    CREADOS["turnos"].append(it)
    return it


async def nueva_reserva(r: dict, c: int) -> int:
    ie = (await q1("""
        INSERT INTO eventos (nombre, fecha, hora_inicio, hora_fin, capacidad_ciudadanos, id_estado_evento,
                             id_municipio, id_usuario_alta, id_espacio, admite_autoservicio)
        VALUES ('Smoke baja de cuenta', :f, '18:00', '20:00', 10, :ee, :m, :u, :e, FALSE)
        RETURNING id_evento""", f=hoy_local() + timedelta(days=500), ee=r["est_ev"]["activo"], m=MUN,
                   u=r["admin"], e=r["esp"]))["id_evento"]
    CREADOS["eventos"].append(ie)
    ir = (await q1("""
        INSERT INTO evento_reservas (id_evento, id_ciudadano, id_estado_reserva, origen, id_municipio, id_usuario_alta)
        VALUES (:ev, :c, :er, 'backoffice', :m, :u)
        RETURNING id_evento_reserva""", ev=ie, c=c, er=r["est_res"]["reservada"], m=MUN, u=r["admin"]))["id_evento_reserva"]
    CREADOS["reservas"].append(ir)
    return ir


async def nuevo_reclamo(c: int) -> int:
    i = (await q1("""INSERT INTO reclamos (id_ciudadano, descripcion, estado, id_municipio, canal_origen)
                     VALUES (:c, 'Smoke baja de cuenta', 'En gestión', :m, 'app_movil') RETURNING id_reclamo""",
                  c=c, m=MUN))["id_reclamo"]
    CREADOS["reclamos"].append(i)
    return i


# ── Task 2: servicio ──────────────────────────────────────────────────────────

async def casos_servicio(r: dict) -> None:
    from app.services import baja_cuenta as svc
    from app.services import cuenta_vecino as cv

    print("\n== Servicio de baja y reapertura ==")
    c = await nuevo_vecino("Servicio")
    t_res = await nuevo_turno(r, c)
    t_llam = await nuevo_turno(r, c, estado="llamado")
    res = await nueva_reserva(r, c)
    rec = await nuevo_reclamo(c)

    abierto = await llamar(svc.abierto_del_vecino, c, MUN)
    check("previa: lista el turno reservado", t_res in [t["id_turno"] for t in abierto["turnos"]], abierto["turnos"])
    check("previa: lista la reserva", res in [e["id_evento_reserva"] for e in abierto["entradas"]], abierto["entradas"])
    check("previa: lista el reclamo abierto", rec in [x["id_reclamo"] for x in abierto["reclamos"]], abierto["reclamos"])

    check("acepta_correos: True con la cuenta activa", await llamar(cv.acepta_correos, c) is True)

    TAREAS.clear()
    out = await llamar(svc.dar_baja_cuenta, id_ciudadano=c, id_municipio=MUN, origen="vecino", id_usuario=None,
                       motivo=None, background_tasks=Tareas())
    k = await cred(c)
    check("baja_basica: credencial inactiva con baja_en", k["activo"] is False and k["baja_en"] is not None, k)
    canal = await q1("SELECT canal_email, canal_push FROM ciudadano_canal_preferido WHERE id_ciudadano = :c", c=c)
    check("baja_basica: canales apagados", canal == {"canal_email": False, "canal_push": False}, canal)
    subs = await sql("SELECT activo FROM ciudadano_push_subscription WHERE id_ciudadano = :c", c=c)
    check("baja_basica: suscripciones push inactivas", subs and not any(s["activo"] for s in subs), subs)
    movs = await movimientos(c)
    check("baja_basica: un movimiento baja/vecino", [(m["tipo"], m["origen"]) for m in movs] == [("baja", "vecino")], movs)
    ficha = await q1("SELECT activo FROM ciudadanos WHERE id_ciudadano = :c", c=c)
    check("baja_basica: la ficha sigue activa", ficha["activo"] is True)
    check("baja_basica: encola el correo de baja", [t[0] for t in TAREAS] == ["enviar_mail_baja_cuenta"], TAREAS)

    tr = await q1("SELECT estado, causa_cancelacion, motivo_cancelacion FROM turnos WHERE id_turno = :i", i=t_res)
    check("cancela_futuros: turno reservado cancelado por el vecino",
          tr == {"estado": "cancelado", "causa_cancelacion": "vecino", "motivo_cancelacion": "Baja de la cuenta del portal"}, tr)
    rr = await q1("SELECT er.codigo, r.causa_cancelacion FROM evento_reservas r JOIN estado_reserva er "
                  "USING (id_estado_reserva) WHERE r.id_evento_reserva = :i", i=res)
    check("cancela_futuros: reserva cancelada por el vecino", rr == {"codigo": "cancelada", "causa_cancelacion": "vecino"}, rr)
    det = movs[0]["detalle_jsonb"] if movs else {}
    check("cancela_futuros: ids en el detalle",
          t_res in det.get("turnos", []) and res in det.get("entradas", []), det)
    check("cancela_futuros: devuelve lo cancelado", out == {"cancelados": det}, out)

    tl = await q1("SELECT estado FROM turnos WHERE id_turno = :i", i=t_llam)
    check("turno_llamado_no_se_cancela", tl["estado"] == "llamado", tl)
    rc = await q1("SELECT estado FROM reclamos WHERE id_reclamo = :i", i=rec)
    check("reclamo_sigue", rc["estado"] == "En gestión", rc)

    st, det2 = await status_de(svc.dar_baja_cuenta, id_ciudadano=c, id_municipio=MUN, origen="vecino",
                               id_usuario=None, motivo=None, background_tasks=Tareas())
    check("baja_doble_409", st == 409 and det2 == cv.MSG_YA_DE_BAJA, (st, det2))
    check("baja_doble_409: sigue un solo movimiento", len(await movimientos(c)) == 1)

    st, det3 = await status_de(cv.exigir_cuenta_vecino, c)
    check("exigir_de_baja: 422 con el mensaje de baja", st == 422 and det3 == cv.MSG_CUENTA_DE_BAJA, (st, det3))
    check("cuenta_de_baja: True", await llamar(cv.cuenta_de_baja, c) is True)
    check("acepta_correos: False tras la baja", await llamar(cv.acepta_correos, c) is False)

    ficha = await q1("SELECT nombre, apellido, email FROM ciudadanos WHERE id_ciudadano = :c", c=c)
    TAREAS.clear()
    no = await llamar(cv.asegurar_cuenta_vecino, id_ciudadano=c, nombre=ficha["nombre"], apellido=ficha["apellido"],
                      email=ficha["email"], id_municipio=MUN, id_usuario_alta=None, background_tasks=Tareas())
    check("asegurar_no_reabre: False, sigue de baja y sin correo",
          no is False and (await cred(c))["activo"] is False and not TAREAS, (no, TAREAS))

    num_antes = k["numero_usuario"]
    TAREAS.clear()
    si = await llamar(cv.asegurar_cuenta_vecino, id_ciudadano=c, nombre=ficha["nombre"], apellido=ficha["apellido"],
                      email=ficha["email"], id_municipio=MUN, id_usuario_alta=None, background_tasks=Tareas(),
                      reabrir=True)
    k2 = await cred(c)
    check("reapertura pedida: True y correo de activación", si is True and [t[0] for t in TAREAS] == ["enviar_mail_activacion_ciudadano"],
          (si, TAREAS))
    check("reapertura pedida: sigue de baja hasta que la persona elige la clave (token nuevo, clave y número guardados)",
          k2["activo"] is False and k2["activado"] is False and k2["password_hash"] is not None and k2["baja_en"] is not None
          and k2["numero_usuario"] == num_antes and k2["token_activacion"] is not None, k2)
    check("reapertura pedida: todavía sin movimiento de reapertura", [m["tipo"] for m in await movimientos(c)] == ["baja"])
    st, det4 = await status_de(cv.exigir_cuenta_vecino, c)
    check("reapertura pedida: el municipio todavía no puede cargarle nada", st == 422 and det4 == cv.MSG_CUENTA_DE_BAJA, (st, det4))
    check("acepta_correos: False con la reapertura pedida", await llamar(cv.acepta_correos, c) is False)

    # Reapertura con el correo tomado por otra cuenta activa.
    d = await nuevo_vecino("Tomado")
    await llamar(svc.dar_baja_cuenta, id_ciudadano=d, id_municipio=MUN, origen="vecino", id_usuario=None,
                 motivo=None, background_tasks=Tareas())
    fd = await q1("SELECT nombre, apellido, email FROM ciudadanos WHERE id_ciudadano = :c", c=d)
    otro = await nuevo_vecino("Otro", email=fd["email"].upper())
    TAREAS.clear()
    tomado = await llamar(cv.asegurar_cuenta_vecino, id_ciudadano=d, nombre=fd["nombre"], apellido=fd["apellido"],
                          email=fd["email"], id_municipio=MUN, id_usuario_alta=None, background_tasks=Tareas(),
                          reabrir=True)
    check("reapertura_correo_tomado: no reabre", tomado is False and (await cred(d))["activo"] is False and not TAREAS,
          (tomado, TAREAS))
    del otro

    # Funcionario: la cuenta ZARIS no cambia.
    f = await nuevo_vecino("Funcionario")
    u = (await q1("""INSERT INTO usuarios (nombre, nivel_acceso, username, password_hash, activo, buc_acceso,
                                         id_municipio, id_ciudadano, email)
                     VALUES ('Smoke Funcionario', 4, :un, 'x', TRUE, FALSE, :m, :c, :em)
                     RETURNING id_usuario""", un=f"smoke-baja-{f}", m=MUN, c=f, em=f"smoke-baja-{f}@municipio.gob.ar"))["id_usuario"]
    CREADOS["usuarios"].append(u)
    antes = await q1("SELECT activo, nivel_acceso, password_hash, id_ciudadano FROM usuarios WHERE id_usuario = :u", u=u)
    await llamar(svc.dar_baja_cuenta, id_ciudadano=f, id_municipio=MUN, origen="vecino", id_usuario=None,
                 motivo=None, background_tasks=Tareas())
    despues = await q1("SELECT activo, nivel_acceso, password_hash, id_ciudadano FROM usuarios WHERE id_usuario = :u", u=u)
    check("funcionario_conserva_zaris", antes == despues, (antes, despues))

    sin = await q1("SELECT c.id_ciudadano FROM ciudadanos c WHERE c.id_municipio = :m AND c.activo AND NOT EXISTS "
                   "(SELECT 1 FROM ciudadano_credencial k WHERE k.id_ciudadano = c.id_ciudadano) LIMIT 1", m=MUN)
    if sin:
        check("acepta_correos: True sin credencial", await llamar(cv.acepta_correos, sin["id_ciudadano"]) is True)


# ── Task 3: rutas del vecino ──────────────────────────────────────────────────

def token_con_iat(c: int, segundos_atras: int) -> str:
    """Token de vecino emitido hace `segundos_atras` (simula una sesión abierta antes de la reactivación)."""
    from datetime import timezone
    from jose import jwt
    from app.core.auth import ALGORITHM
    ahora = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(c), "mun": MUN, "scope": "publico", "iat": int(ahora.timestamp()) - segundos_atras,
                       "exp": ahora + timedelta(days=30)}, settings.SECRET_KEY, algorithm=ALGORITHM)


def cliente():
    import httpx
    from app.main import app
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://smoke.local",
                             headers={"Origin": "https://vecinos.zaris.com.ar"})


async def casos_vecino(r: dict) -> None:
    from app.core.auth import crear_token_ciudadano
    from app.services import cuenta_vecino as cv

    print("\n== Rutas del vecino ==")
    c = await nuevo_vecino("Portal")
    t = await nuevo_turno(r, c)
    res = await nueva_reserva(r, c)
    dni = (await q1("SELECT doc_nro FROM ciudadanos WHERE id_ciudadano = :c", c=c))["doc_nro"]
    h = {"Authorization": f"Bearer {crear_token_ciudadano(c, MUN)}"}
    async with cliente() as cl:
        rp = await cl.get("/api/v1/publico/cuenta/baja/previa", headers=h)
        body = rp.json() if rp.status_code == 200 else {}
        check("previa_lista_abierto", rp.status_code == 200
              and t in [x["id_turno"] for x in body.get("turnos", [])]
              and res in [x["id_evento_reserva"] for x in body.get("entradas", [])], (rp.status_code, rp.text[:200]))

        rm = await cl.post("/api/v1/publico/cuenta/baja", headers=h, json={"password": "otra-clave-1"})
        check("baja_clave_mala_422", rm.status_code == 422 and rm.json().get("detail") == "La clave no coincide."
              and (await cred(c))["activo"] is True, (rm.status_code, rm.text[:200]))

        rb = await cl.post("/api/v1/publico/cuenta/baja", headers=h, json={"password": CLAVE})
        check("baja_ok", rb.status_code == 200 and t in rb.json()["cancelados"]["turnos"], (rb.status_code, rb.text[:200]))
        rme = await cl.get("/api/v1/publico/auth/me", headers=h)
        check("baja_ok: el token deja de valer", rme.status_code == 401, rme.status_code)

        rl = await cl.post("/api/v1/publico/auth/login", json={"identificador": dni, "password": CLAVE})
        check("login_de_baja_403", rl.status_code == 403 and rl.json().get("detail") == cv.MSG_LOGIN_DE_BAJA,
              (rl.status_code, rl.text[:200]))
        rl2 = await cl.post("/api/v1/publico/auth/login", json={"identificador": dni, "password": "otra-clave-1"})
        check("login_de_baja: clave mala da el 401 de siempre",
              rl2.status_code == 401 and rl2.json().get("detail") == "Credenciales inválidas", (rl2.status_code, rl2.text[:200]))

        slug = (await q1("SELECT codigo_corto FROM municipios WHERE id_municipio = :m", m=MUN))["codigo_corto"]
        token_viejo = token_con_iat(c, segundos_atras=120)
        ra = await cl.post("/api/v1/publico/alta/activar-existente", json={"municipio_slug": slug, "doc_nro": dni})
        k = await cred(c)
        check("activar_existente: pide la reapertura sin abrir la cuenta", ra.status_code == 200 and k["activo"] is False
              and k["token_activacion"] is not None, (ra.status_code, k["activo"], k["token_activacion"]))
        rl3 = await cl.post("/api/v1/publico/auth/login", json={"identificador": dni, "password": CLAVE})
        check("activar_existente: el login sigue explicando la baja", rl3.status_code == 403, (rl3.status_code, rl3.text[:150]))
        rcc = await cl.post("/api/v1/publico/auth/confirmar-correo", json={"token": str(k["token_activacion"])})
        check("confirmar-correo acepta el token de una reapertura", rcc.status_code == 200, (rcc.status_code, rcc.text[:150]))
        rac = await cl.post("/api/v1/publico/auth/activar", json={"token": str(k["token_activacion"]), "password": CLAVE + "x"})
        k = await cred(c)
        canal = await q1("SELECT canal_email FROM ciudadano_canal_preferido WHERE id_ciudadano = :c", c=c)
        movs = await movimientos(c)
        check("activar: completa la reapertura y vuelve a aceptar correos",
              rac.status_code == 200 and k["activo"] is True and k["activado"] is True and k["baja_en"] is None
              and canal["canal_email"] is True and [(m["tipo"], m["origen"]) for m in movs][-1] == ("reapertura", "vecino"),
              (rac.status_code, rac.text[:200], canal, movs))
        rviejo = await cl.get("/api/v1/publico/auth/me", headers={"Authorization": f"Bearer {token_viejo}"})
        check("sesiones_viejas: un token de antes de la reactivación no vale", rviejo.status_code == 401, rviejo.status_code)
        CLAVE_NUEVA = CLAVE + "x"
        del CLAVE_NUEVA

        h2 = {"Authorization": f"Bearer {crear_token_ciudadano(c, MUN)}"}
        rme2 = await cl.get("/api/v1/publico/auth/me", headers=h2)
        check("ruta_greedy_intacta: /auth/me con la cuenta reabierta", rme2.status_code == 200, rme2.status_code)

        # Bloqueo por intentos también con la cuenta de baja.
        b = await nuevo_vecino("Bloqueo")
        await llamar(__import__("app.services.baja_cuenta", fromlist=["x"]).dar_baja_cuenta, id_ciudadano=b,
                     id_municipio=MUN, origen="vecino", id_usuario=None, motivo=None, background_tasks=Tareas())
        dni_b = (await q1("SELECT doc_nro FROM ciudadanos WHERE id_ciudadano = :c", c=b))["doc_nro"]
        await sql("UPDATE ciudadano_credencial SET intentos_fallidos = 4 WHERE id_ciudadano = :c", c=b)
        await cl.post("/api/v1/publico/auth/login", json={"identificador": dni_b, "password": "otra-clave-1"})
        rlb = await cl.post("/api/v1/publico/auth/login", json={"identificador": dni_b, "password": CLAVE})
        check("lockout_de_baja: tras 5 intentos fallidos, ni la clave correcta muestra la baja",
              rlb.status_code == 401 and "bloqueada" in rlb.json().get("detail", ""), (rlb.status_code, rlb.text[:150]))


# ── Task 4: rutas del backoffice ──────────────────────────────────────────────

async def token_nivel(nivel: int) -> tuple[dict, int]:
    from app.core.auth import create_access_token
    u = await q1("SELECT u.id_usuario FROM usuarios u WHERE u.activo AND u.id_municipio = :m AND u.nivel_acceso = :n "
                 "AND NOT COALESCE(u.debe_cambiar_password, FALSE) ORDER BY u.id_usuario LIMIT 1", m=MUN, n=nivel)
    assert u, f"no hay usuario de nivel {nivel} en el municipio {MUN}"
    tok = create_access_token({"sub": str(u["id_usuario"]), "mun": MUN, "sf": True})
    return {"Authorization": f"Bearer {tok}"}, u["id_usuario"]


async def casos_backoffice(r: dict) -> None:
    print("\n== Rutas del backoffice ==")
    ha, id_admin = await token_nivel(1)
    h2, _ = await token_nivel(2)
    h3, _ = await token_nivel(3)
    c = await nuevo_vecino("Ficha")
    t = await nuevo_turno(r, c)
    base = f"/api/v1/buc/ciudadanos/{c}/cuenta-vecino/baja"
    async with cliente() as cl:
        rp = await cl.get(f"{base}/previa", headers=ha)
        check("admin_previa", rp.status_code == 200 and t in [x["id_turno"] for x in rp.json().get("turnos", [])],
              (rp.status_code, rp.text[:200]))
        r2 = await cl.post(base, headers=h2, json={"motivo": "Pedido en ventanilla"})
        check("nivel2_403", r2.status_code == 403 and (await cred(c))["activo"] is True, (r2.status_code, r2.text[:150]))
        rc = await cl.post(base, headers=ha, json={"motivo": "abc"})
        check("motivo_corto_422", rc.status_code == 422, (rc.status_code, rc.text[:150]))
        rs = await cl.post(base, headers=ha, json={"motivo": "        "})
        check("motivo_solo_espacios_422", rs.status_code == 422 and (await cred(c))["activo"] is True, (rs.status_code, rs.text[:150]))
        otro_mun = await q1("SELECT c.id_ciudadano FROM ciudadanos c JOIN ciudadano_credencial k USING (id_ciudadano) "
                            "WHERE c.id_municipio <> :m AND c.activo AND k.activo LIMIT 1", m=MUN)
        if otro_mun:
            ro = await cl.post(f"/api/v1/buc/ciudadanos/{otro_mun['id_ciudadano']}/cuenta-vecino/baja", headers=ha,
                               json={"motivo": "Pedido en ventanilla"})
            check("otro_municipio_404", ro.status_code == 404, (ro.status_code, ro.text[:150]))
        TAREAS.clear()
        ra = await cl.post(base, headers=ha, json={"motivo": "Pedido en ventanilla, nota 123"})
        movs = await movimientos(c)
        check("admin_da_baja", ra.status_code == 200 and (await cred(c))["activo"] is False
              and [(m["tipo"], m["origen"], m["id_usuario"], m["motivo"]) for m in movs]
              == [("baja", "municipio", id_admin, "Pedido en ventanilla, nota 123")], (ra.status_code, ra.text[:150], movs))
        tr = await q1("SELECT estado FROM turnos WHERE id_turno = :i", i=t)
        check("admin_da_baja: cancela el turno", tr["estado"] == "cancelado", tr)

        dni_c = (await q1("SELECT doc_nro FROM ciudadanos WHERE id_ciudadano = :c", c=c))["doc_nro"]
        rb = await cl.get("/api/v1/buc/ciudadanos/buscar", headers=h3, params={"q": dni_c})
        item = next((x for x in rb.json() if x["id_ciudadano"] == c), {}) if rb.status_code == 200 else {}
        check("buscador: informa la cuenta dada de baja", item.get("tiene_cuenta") is False and item.get("cuenta_de_baja") is True,
              (rb.status_code, item))
        rq = await cl.get(f"/api/v1/buc/ciudadanos/{c}/cuentas", headers=h3)
        v = rq.json().get("vecino", {}) if rq.status_code == 200 else {}
        check("cuentas_estado_baja", v.get("estado") == "baja" and v.get("baja_origen") == "municipio"
              and v.get("baja_en") and v.get("baja_por"), (rq.status_code, v))

        ficha = await q1("SELECT * FROM ciudadanos WHERE id_ciudadano = :c", c=c)
        rput = await cl.put(f"/api/v1/buc/ciudadanos/{c}", headers=h3, json={"telefono": "1155550000"})
        check("put_ficha_no_reabre", rput.status_code == 200 and (await cred(c))["activo"] is False,
              (rput.status_code, rput.text[:200]))
        del ficha

        rr = await cl.post(f"/api/v1/buc/ciudadanos/{c}/cuenta-vecino", headers=h3)
        kc = await cred(c)
        check("reenvio: pide la reapertura (sigue de baja hasta que el vecino elige la clave)",
              rr.status_code == 200 and kc["activo"] is False and kc["token_activacion"] is not None, (rr.status_code, rr.text[:150]))
        rac = await cl.post("/api/v1/publico/auth/activar", json={"token": str(kc["token_activacion"]), "password": CLAVE})
        movs = await movimientos(c)
        _, id_h3 = await token_nivel(3)
        check("reenvio: al activar queda la reapertura pedida por el municipio",
              rac.status_code == 200 and (await cred(c))["activo"] is True and bool(movs)
              and (movs[-1]["tipo"], movs[-1]["origen"], movs[-1]["id_usuario"]) == ("reapertura", "municipio", id_h3),
              (rac.status_code, rac.text[:150], movs[-1:] if movs else movs))

        # Correo tomado por otra cuenta activa mientras estaba de baja.
        d = await nuevo_vecino("FichaTomada")
        await cl.post(f"/api/v1/buc/ciudadanos/{d}/cuenta-vecino/baja", headers=ha, json={"motivo": "Pedido en ventanilla"})
        em = (await q1("SELECT email FROM ciudadanos WHERE id_ciudadano = :c", c=d))["email"]
        await nuevo_vecino("OtraTomada", email=em)
        rt = await cl.post(f"/api/v1/buc/ciudadanos/{d}/cuenta-vecino", headers=h3)
        check("reenvio_correo_tomado_409", rt.status_code == 409 and (await cred(d))["activo"] is False,
              (rt.status_code, rt.text[:150]))


# ── Task 5: silencio después de la baja ───────────────────────────────────────

MAILS: list[str] = []


def contar_correos() -> None:
    """Reemplaza enviar_mail en cada módulo que lo usa (los que lo importaron con from guardan su referencia)."""
    from app.services import email, encuestas_service, notificaciones
    from app.services.tramites import ciclo_vida

    async def _mail(to, subject=None, body_html=None, body_text=None, from_override=None, **_k):
        MAILS.append(to)
        return True
    for mod in (email, encuestas_service, notificaciones, ciclo_vida):
        mod.enviar_mail = _mail


async def casos_silencio(r: dict) -> None:
    from app.services import avisos as svc_avisos_bandeja
    from app.services import avisos_turnos, baja_cuenta as svc, encuestas_service as enc, notificaciones, push
    from app.services.push import enviar_push_ciudadano

    print("\n== Silencio después de la baja ==")
    contar_correos()
    activo = await nuevo_vecino("Control")
    c = await nuevo_vecino("Silencio")
    t_viejo = await nuevo_turno(r, c)  # su encuesta pendiente nace antes de la baja
    plant = await q1("SELECT id_encuesta_plantilla FROM encuesta_plantilla WHERE tipo = 'turnos' AND activo "
                     "AND id_municipio = :m ORDER BY 1 LIMIT 1", m=MUN)
    env = (await q1("""INSERT INTO encuesta_envio (id_plantilla, id_ciudadano, id_turno, token_unico,
                                                   email_destino_snapshot, fecha_expiracion, estado, id_municipio)
                       SELECT :p, :c, :t, gen_random_uuid(), c.email, NOW() + INTERVAL '7 days', 'pendiente', :m
                         FROM ciudadanos c WHERE c.id_ciudadano = :c
                       RETURNING id_encuesta_envio""", p=plant["id_encuesta_plantilla"], c=c, t=t_viejo, m=MUN))["id_encuesta_envio"]
    await llamar(svc.dar_baja_cuenta, id_ciudadano=c, id_municipio=MUN, origen="vecino", id_usuario=None,
                 motivo=None, background_tasks=Tareas())

    async def rec(cid: int, canal: str = "telefono", origen: int | None = None) -> int:
        i = (await q1("""INSERT INTO reclamos (id_ciudadano, descripcion, estado, id_municipio, canal_origen,
                                               id_reclamo_origen_auditoria)
                         VALUES (:c, 'Smoke baja de cuenta', 'Sin asignar', :m, :k, :o) RETURNING id_reclamo""",
                      c=cid, m=MUN, k=canal, o=origen))["id_reclamo"]
        CREADOS["reclamos"].append(i)
        return i

    MAILS.clear()
    await push.notificar_alta_reclamo_agente(await rec(activo))
    check("vecino_activo_si_recibe (control)", len(MAILS) == 1, MAILS)

    MAILS.clear()
    await push.notificar_alta_reclamo_agente(await rec(c))
    check("reclamo_alta_sin_correo", MAILS == [], MAILS)

    MAILS.clear()
    await push.notificar_retrabajo_auditoria(await rec(c, origen=await rec(c)))
    check("retrabajo_sin_correo", MAILS == [], MAILS)

    tram = await q1("SELECT id_tramite, id_ciudadano_iniciador FROM tramite WHERE id_municipio = :m "
                    "AND id_ciudadano_iniciador IS NOT NULL AND activo ORDER BY id_tramite LIMIT 1", m=MUN)
    if tram:
        await sql("UPDATE tramite SET id_ciudadano_iniciador = :c WHERE id_tramite = :t", c=c, t=tram["id_tramite"])
        try:
            MAILS.clear()
            async with sesion_municipio(MUN) as db:
                await notificaciones.notificar_inicio_a_iniciador(db, tram["id_tramite"])
            check("tramite_sin_correo", MAILS == [], MAILS)
        finally:
            await sql("UPDATE tramite SET id_ciudadano_iniciador = :o WHERE id_tramite = :t",
                      o=tram["id_ciudadano_iniciador"], t=tram["id_tramite"])

    t_nuevo = await nuevo_turno(r, c)
    MAILS.clear()
    await avisos_turnos.avisar_turno(t_nuevo, "confirmado")
    check("aviso_turno_sin_correo", MAILS == [], MAILS)

    MAILS.clear()
    async with sesion_municipio(MUN) as db:
        res_env = await enc.enviar_email_encuesta(db, env)  # sin commit del llamador: el servicio guarda lo suyo
    check("encuesta_pendiente_no_sale: no cuenta como falla", res_env is None, res_env)
    e = await q1("SELECT estado, ultimo_error_envio, intentos_envio FROM encuesta_envio WHERE id_encuesta_envio = :e", e=env)
    check("encuesta_pendiente_no_sale", MAILS == [] and e["estado"] == "expirada"
          and e["ultimo_error_envio"] == "Cuenta del portal dada de baja" and not e["intentos_envio"], (MAILS, e))
    await sql("DELETE FROM encuesta_envio WHERE id_encuesta_envio = :e", e=env)

    t_cumplido = await nuevo_turno(r, c, estado="cumplido")
    async with sesion_municipio(MUN) as db:
        nuevo, motivo = await enc.crear_envio_para_turno(db, t_cumplido)
        await db.commit()
    filas = await sql("SELECT id_encuesta_envio FROM encuesta_envio WHERE id_turno = :t", t=t_cumplido)
    check("encuesta_no_se_crea", nuevo is None and motivo == enc.MOTIVO_CUENTA_DE_BAJA and not filas, (nuevo, motivo, filas))

    aviso = await svc_avisos_bandeja.registrar_aviso_ciudadano(c, "reclamo_estado", "Smoke baja de cuenta")
    n = await q1("SELECT count(*) AS n FROM ciudadano_aviso WHERE id_ciudadano = :c", c=c)
    check("sin_avisos_bandeja", aviso is None and n["n"] == 0, (aviso, n))

    enviados = await enviar_push_ciudadano(c, titulo="Smoke", cuerpo="Smoke", url="/inicio")
    check("push_no_sale", not enviados, enviados)


async def casos_vaciado() -> None:
    """El vaciado del grupo «usuarios» borra cuentas: un movimiento hecho por el municipio queda con id_usuario
    NULL (ON DELETE SET NULL) y el borrado no se frena (hallazgo de la revisión final)."""
    print("\n== Vaciado de usuarios con movimientos del municipio ==")
    c = await nuevo_vecino("Vaciado")
    u = (await q1("""INSERT INTO usuarios (nombre, nivel_acceso, username, password_hash, activo, buc_acceso, id_municipio, email)
                     VALUES ('Smoke Vaciado', 1, :un, 'x', TRUE, FALSE, :m, :em) RETURNING id_usuario""",
                  un=f"smoke-vaciado-{c}", m=MUN, em=f"smoke-vaciado-{c}@municipio.gob.ar"))["id_usuario"]
    await sql("""INSERT INTO ciudadano_cuenta_movimiento (id_ciudadano, tipo, origen, id_usuario, motivo, id_municipio)
                   VALUES (:c, 'baja', 'municipio', :u, 'Smoke vaciado', :m)""", c=c, u=u, m=MUN)
    try:
        await sql("DELETE FROM usuarios WHERE id_usuario = :u", u=u)
        ok = True
    except Exception as e:  # noqa: BLE001
        ok, err = False, str(e).splitlines()[0]
        CREADOS["usuarios"].append(u)
    mov = await q1("SELECT id_usuario FROM ciudadano_cuenta_movimiento WHERE id_ciudadano = :c", c=c)
    check("vaciado_usuarios: borrar la cuenta deja el movimiento con id_usuario NULL", ok and mov["id_usuario"] is None,
          locals().get("err", mov))


async def limpiar() -> None:
    cs = CREADOS["ciudadanos"]
    if cs:
        await sql("DELETE FROM encuesta_envio WHERE id_ciudadano = ANY(:c)", c=cs)
        await sql("DELETE FROM ciudadano_aviso WHERE id_ciudadano = ANY(:c)", c=cs)
        await sql("DELETE FROM ciudadano_cuenta_movimiento WHERE id_ciudadano = ANY(:c)", c=cs)
        await sql("DELETE FROM ciudadano_push_subscription WHERE id_ciudadano = ANY(:c)", c=cs)
    if CREADOS["usuarios"]:
        await sql("DELETE FROM usuarios WHERE id_usuario = ANY(:u)", u=CREADOS["usuarios"])
    if CREADOS["reservas"]:
        await sql("DELETE FROM agenda_audit_log WHERE entidad = 'reserva' AND id_entidad = ANY(:i)", i=CREADOS["reservas"])
        await sql("DELETE FROM evento_reservas WHERE id_evento_reserva = ANY(:i)", i=CREADOS["reservas"])
    if CREADOS["eventos"]:
        await sql("DELETE FROM eventos WHERE id_evento = ANY(:i)", i=CREADOS["eventos"])
    if CREADOS["turnos"]:
        await sql("DELETE FROM turnos WHERE id_turno = ANY(:i)", i=CREADOS["turnos"])
    if CREADOS["ocupaciones"]:
        await sql("DELETE FROM ocupaciones WHERE id_ocupacion = ANY(:i)", i=CREADOS["ocupaciones"])
    if CREADOS["reclamos"]:
        await sql("UPDATE reclamos SET activo = FALSE WHERE id_reclamo = ANY(:i)", i=CREADOS["reclamos"])
    if cs:
        await sql("UPDATE ciudadano_credencial SET activo = FALSE, token_activacion = NULL WHERE id_ciudadano = ANY(:c)", c=cs)
        await sql("UPDATE ciudadanos SET activo = FALSE WHERE id_ciudadano = ANY(:c)", c=cs)


async def main() -> int:
    print(f"DB_BARRERA={settings.DB_BARRERA}")
    r = await preparar_recursos()
    try:
        await casos_servicio(r)
        await casos_vecino(r)
        await casos_backoffice(r)
        await casos_silencio(r)
        await casos_vaciado()
    finally:
        await limpiar()
    ok = sum(RES)
    print(f"\n== {ok} OK · {len(RES) - ok} FAIL ==")
    return 0 if RES and all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
