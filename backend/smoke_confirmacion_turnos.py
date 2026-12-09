# -*- coding: utf-8 -*-
"""
Smoke in-process — servicio de confirmación y cancelación de turnos y entradas
(spec planes/superpowers/specs/2026-12-07-confirmacion-turnos-entradas-design.md §4-§6.1, mig 149).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_confirmacion_turnos.py

SOLO LOCAL. El servicio no manda avisos (los manda quien llama, después del commit); igual se apagan el
correo (modo MOCK) y las notificaciones, que se capturan. Correr con DB_BARRERA=true y con false.
Usa el vecino demo 3 (cuenta activada) y otro con la cuenta sin activar. Cada caso crea su turno o su
reserva con SQL directo, en fechas lejanas, y al final se borra todo lo que el smoke creó.
La sección de endpoints (7 en adelante) llama a la API in-process (ASGI), como smoke_avisos_turnos.py.
"""
import asyncio
import json
import os
import random
import sys
from datetime import date, datetime, time, timedelta

import httpx

os.environ.setdefault("ENV_FILE", ".env.local")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from sqlalchemy import text  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")
settings.RESEND_API_KEY = ""

from app.api.routes import agenda_v2 as rutas_agenda  # noqa: E402
from app.core.auth import create_access_token, crear_token_ciudadano  # noqa: E402
from app.core.database import fijar_municipio, sesion_municipio  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.main import app  # noqa: E402
from app.services import avisos_turnos as svc_avisos  # noqa: E402
from app.services import email as svc_email  # noqa: E402
from app.services import confirmacion_turnos as svc  # noqa: E402
from app.utils.fechas import TZ_MUNICIPIO, ahora_local, hoy_local  # noqa: E402

MAILS: list[dict] = []
PUSH: list[dict] = []
MOTIVO = "MOTIVO-INTERNO-123"
MUN_AJENO = 2_000_000_000


async def _mail(to, subject, body_html, body_text=None, from_override=None):
    MAILS.append({"to": to, "subject": subject, "html": body_html or "", "text": body_text or ""})
    return True


async def _push(id_ciudadano, titulo, cuerpo, url="/inicio"):
    PUSH.append({"c": id_ciudadano, "titulo": titulo, "cuerpo": cuerpo})
    return 1


svc_email.enviar_mail = _mail
svc_avisos.enviar_push_ciudadano = _push

MUN = 1
VECINO = 3
RES: list[bool] = []
CREADOS: dict[str, list[int]] = {"turnos": [], "ocupaciones": [], "reservas": [], "eventos": []}
SLOTS_USADOS: set = set()


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)) if not ok else ''}")


async def sql(q: str, **p):
    async with SesionSistema() as db:
        r = await db.execute(text(q), p)
        filas = r.mappings().all() if r.returns_rows else []
        await db.commit()
        return [dict(f) for f in filas]


async def llamar(fn, *a, **k):
    """Corre una función del servicio en una sesión con el municipio fijado (como una request) y
    commitea, como hace quien la llama."""
    async with sesion_municipio(MUN) as db:
        try:
            r = await fn(db, *a, **k)
        except BaseException:
            await db.rollback()
            raise
        await db.commit()
        return r


async def estado_invalido(fn, *a, **k):
    """Devuelve el `estado_actual` de la excepción, o lo que haya devuelto si no levantó."""
    try:
        return ("sin excepción", await llamar(fn, *a, **k))
    except svc.EstadoInvalido as e:
        return e.estado_actual


async def main() -> int:
    print(f"DB_BARRERA={settings.DB_BARRERA}")
    admin =(await sql("SELECT id_usuario FROM usuarios WHERE id_municipio = :m AND nivel_acceso = 1 AND activo "
                       "ORDER BY id_usuario LIMIT 1", m=MUN))[0]["id_usuario"]
    otro = (await sql("SELECT c.id_ciudadano FROM ciudadanos c JOIN ciudadano_credencial k USING (id_ciudadano) "
                      "WHERE c.id_municipio = :m AND c.activo AND k.activo AND NOT k.activado "
                      "AND c.id_ciudadano <> :v ORDER BY c.id_ciudadano DESC LIMIT 1", m=MUN, v=VECINO))[0]["id_ciudadano"]
    fila_esp = (await sql("SELECT id_espacio, nombre, direccion FROM espacios_agenda WHERE activo AND id_municipio = :m "
                          "ORDER BY id_espacio LIMIT 1", m=MUN))[0]
    esp = fila_esp["id_espacio"]
    prest = (await sql("SELECT id_tipo_prestacion FROM tipo_prestacion WHERE activo AND id_municipio = :m "
                       "ORDER BY id_tipo_prestacion LIMIT 1", m=MUN))[0]["id_tipo_prestacion"]
    est_res = {f["codigo"]: f["id_estado_reserva"] for f in await sql("SELECT codigo, id_estado_reserva FROM estado_reserva")}
    est_ev = {f["codigo"]: f["id_estado_evento"] for f in await sql("SELECT codigo, id_estado_evento FROM estado_evento")}

    def slot_lejano():
        while True:
            s = (hoy_local() + timedelta(days=random.randint(400, 700)), time(random.randint(6, 20), random.randint(0, 49)))
            if s not in SLOTS_USADOS:
                SLOTS_USADOS.add(s)
                return s

    async def nuevo_turno(*, ciudadano=VECINO, slot=None, estado="reservado", confirmado=False, pedido=False,
                          causa=None) -> int:
        fecha, hi = slot or slot_lejano()
        hf = (datetime.combine(fecha, hi) + timedelta(minutes=10)).time()
        io = (await sql("""
            INSERT INTO ocupaciones (tipo, tipo_recurso, id_recurso, fecha, hora_inicio, hora_fin, id_ciudadano,
                                     motivo, id_municipio, id_usuario_alta)
            VALUES ('turno', 'espacio', :e, :f, :hi, :hf, :c, 'Smoke confirmación', :m, :u)
            RETURNING id_ocupacion""", e=esp, f=fecha, hi=hi, hf=hf, c=ciudadano, m=MUN, u=admin))[0]["id_ocupacion"]
        CREADOS["ocupaciones"].append(io)
        it = (await sql("""
            INSERT INTO turnos (id_ciudadano, id_espacio, id_espacio_ubicacion, id_tipo_prestacion, id_ocupacion, fecha,
                                hora_inicio, hora_fin, estado, observaciones, id_municipio, id_usuario_alta,
                                id_usuario_modificacion, confirmado_en, confirmacion_pedida_en, causa_cancelacion)
            VALUES (:c, :e, :e, :p, :io, :f, :hi, :hf, :est, 'Smoke confirmación', :m, :u, :u,
                    CASE WHEN :conf THEN NOW() END, CASE WHEN :ped THEN NOW() END, :causa)
            RETURNING id_turno""", c=ciudadano, e=esp, p=prest, io=io, f=fecha, hi=hi, hf=hf, est=estado, m=MUN,
                         u=admin, conf=confirmado, ped=pedido, causa=causa))[0]["id_turno"]
        CREADOS["turnos"].append(it)
        return it

    async def turno(i: int) -> dict:
        return (await sql("SELECT t.*, o.activo AS ocup_activa FROM turnos t "
                          "LEFT JOIN ocupaciones o ON o.id_ocupacion = t.id_ocupacion WHERE t.id_turno = :i", i=i))[0]

    async def nuevo_evento(dias: int = 500, estado: str = "activo", autoservicio: bool = False) -> int:
        ie = (await sql("""
            INSERT INTO eventos (nombre, fecha, hora_inicio, hora_fin, capacidad_ciudadanos, id_estado_evento,
                                 id_municipio, id_usuario_alta, id_espacio, admite_autoservicio)
            VALUES ('Smoke confirmación', :f, '18:00', '20:00', 10, :ee, :m, :u, :e, :auto)
            RETURNING id_evento""", f=hoy_local() + timedelta(days=dias), ee=est_ev[estado], m=MUN, u=admin,
                         e=esp, auto=autoservicio))[0]["id_evento"]
        CREADOS["eventos"].append(ie)
        return ie

    async def nueva_reserva(ev: int, *, ciudadano=VECINO, codigo="reservada", confirmado=False, pedido=False) -> int:
        ir = (await sql("""
            INSERT INTO evento_reservas (id_evento, id_ciudadano, id_estado_reserva, origen, id_municipio,
                                         id_usuario_alta, confirmado_en, confirmacion_pedida_en)
            VALUES (:ev, :c, :er, 'backoffice', :m, :u, CASE WHEN :conf THEN NOW() END, CASE WHEN :ped THEN NOW() END)
            RETURNING id_evento_reserva""", ev=ev, c=ciudadano, er=est_res[codigo], m=MUN, u=admin,
                         conf=confirmado, ped=pedido))[0]["id_evento_reserva"]
        CREADOS["reservas"].append(ir)
        return ir

    async def reserva(i: int) -> dict:
        return (await sql("SELECT r.*, er.codigo FROM evento_reservas r "
                          "JOIN estado_reserva er ON er.id_estado_reserva = r.id_estado_reserva "
                          "WHERE r.id_evento_reserva = :i", i=i))[0]

    async def avisos(tipo: str, recurso: int) -> list[dict]:
        return await sql("SELECT titulo, mensaje, url_destino FROM ciudadano_aviso WHERE tipo = :t AND recurso_id = :r "
                         "ORDER BY id_ciudadano_aviso", t=tipo, r=recurso)

    async def auditoria(ir: int, accion: str) -> list[dict]:
        return await sql("SELECT datos_nuevos FROM agenda_audit_log WHERE entidad = 'reserva' AND id_entidad = :i "
                         "AND accion = :a", i=ir, a=accion)

    async def registrar_turno_api(it: int) -> None:
        """Un turno creado por la API: se borra al final con su ocupación espejo."""
        CREADOS["turnos"].append(it)
        io = (await turno(it))["id_ocupacion"]
        if io:
            CREADOS["ocupaciones"].append(io)

    def xff() -> dict:
        return {"X-Forwarded-For": f"10.77.{random.randint(1, 250)}.{random.randint(1, 250)}"}

    def detalle(r) -> str:
        try:
            return str(r.json().get("detail"))
        except Exception:  # noqa: BLE001
            return r.text[:200]

    def instante(v):
        return datetime.fromisoformat(v) if v else None

    def inicio_z(fecha, hora) -> datetime:
        return datetime.combine(fecha, hora).replace(tzinfo=TZ_MUNICIPIO)

    try:
        print("1. Cancelar un turno")
        t = await nuevo_turno()
        r = await llamar(svc.cancelar_turno, t, causa="vecino", motivo="   " + "x" * 600, uid=None)
        f = await turno(t)
        check("devuelve True", r is True, r)
        check("queda cancelado, con causa y momento", f["estado"] == "cancelado" and f["causa_cancelacion"] == "vecino"
              and f["cancelado_en"] is not None, f)
        check("el motivo queda recortado a 500", len(f["motivo_cancelacion"] or "") == 500, len(f["motivo_cancelacion"] or ""))
        check("sin usuario no pisa el que estaba", f["id_usuario_modificacion"] == admin, f["id_usuario_modificacion"])
        check("libera la ocupación espejo", f["ocup_activa"] is False, f["ocup_activa"])
        r = await llamar(svc.cancelar_turno, t, causa="municipio", motivo="otra", uid=admin)
        f = await turno(t)
        check("repetirla devuelve False y no cambia la causa", r is False and f["causa_cancelacion"] == "vecino", (r, f["causa_cancelacion"]))

        t = await nuevo_turno()
        await llamar(svc.cancelar_turno, t, causa="municipio", motivo="   ", uid=admin)
        f = await turno(t)
        check("motivo vacío queda NULL; causa municipio", f["motivo_cancelacion"] is None
              and f["causa_cancelacion"] == "municipio", f)
        try:
            await llamar(svc.cancelar_turno, t, causa="sin_dato", motivo=None, uid=None)
            check("una causa fuera de la lista se rechaza", False, "no levantó")
        except ValueError:
            check("una causa fuera de la lista se rechaza", True)

        print("2. Estados que no se cancelan")
        t = await nuevo_turno(estado="cumplido")
        e = await estado_invalido(svc.cancelar_turno, t, causa="municipio", motivo=None, uid=admin)
        check("un cumplido → EstadoInvalido('cumplido')", e == "cumplido", e)
        check("y sigue cumplido", (await turno(t))["estado"] == "cumplido")
        t = await nuevo_turno(estado="llamado")
        e = await estado_invalido(svc.cancelar_turno, t, causa="municipio", motivo=None, uid=admin)
        check("un llamado, sin permitirlo → EstadoInvalido('llamado')", e == "llamado", e)
        r = await llamar(svc.cancelar_turno, t, causa="vecino", motivo=None, uid=admin,
                         desde_estados=("reservado", "llamado"))
        check("con desde_estados del backoffice, el llamado se cancela", r is True
              and (await turno(t))["estado"] == "cancelado", r)
        e = await estado_invalido(svc.cancelar_turno, 2_000_000_000, causa="vecino", motivo=None, uid=None)
        check("uno inexistente → EstadoInvalido('inexistente')", e == "inexistente", e)

        print("3. Confirmar un turno")
        t = await nuevo_turno()
        r = await llamar(svc.confirmar_turno, t, uid=None)
        check("devuelve True y marca confirmado_en", r is True and (await turno(t))["confirmado_en"] is not None, r)
        r = await llamar(svc.confirmar_turno, t, uid=admin)
        check("repetirlo devuelve False", r is False, r)
        t = await nuevo_turno(estado="llamado")
        check("un llamado también se confirma", await llamar(svc.confirmar_turno, t, uid=admin) is True)
        t = await nuevo_turno(estado="cancelado", causa="vecino")
        e = await estado_invalido(svc.confirmar_turno, t, uid=None)
        check("sobre un cancelado → EstadoInvalido('cancelado')", e == "cancelado", e)
        ayer = (hoy_local() - timedelta(days=1), time(random.randint(6, 20), random.randint(0, 49)))
        SLOTS_USADOS.add(ayer)
        t = await nuevo_turno(slot=ayer)
        e = await estado_invalido(svc.confirmar_turno, t, uid=None)
        check("uno cuyo inicio ya pasó → EstadoInvalido('pasado')", e == "pasado", e)

        print("4. Desistir un turno")
        t = await nuevo_turno(pedido=True, confirmado=True)
        r = await llamar(svc.desistir_turno, t)
        check("confirmado un segundo antes: False y sigue reservado", r is False
              and (await turno(t))["estado"] == "reservado", r)
        t = await nuevo_turno(pedido=False)
        r = await llamar(svc.desistir_turno, t)
        check("sin pedido (cuenta sin activar o reprogramado): False", r is False
              and (await turno(t))["estado"] == "reservado", r)
        t = await nuevo_turno(estado="llamado", pedido=True)
        check("llamado: False", await llamar(svc.desistir_turno, t) is False)
        slot = slot_lejano()
        t = await nuevo_turno(slot=slot, pedido=True)
        r = await llamar(svc.desistir_turno, t)
        f = await turno(t)
        check("sin confirmar: True, cancelado con causa sin_confirmar", r is True and f["estado"] == "cancelado"
              and f["causa_cancelacion"] == "sin_confirmar" and f["cancelado_en"] is not None, f)
        check("libera la ocupación espejo", f["ocup_activa"] is False, f["ocup_activa"])
        check("repetirlo devuelve False", await llamar(svc.desistir_turno, t) is False)
        try:
            await nuevo_turno(ciudadano=otro, slot=slot)
            check("otro vecino toma el mismo lugar (uq_turnos_slot_espacio no choca)", True)
        except IntegrityError as ex:
            check("otro vecino toma el mismo lugar (uq_turnos_slot_espacio no choca)", False, str(ex)[:200])

        print("5. Entradas")
        ev = await nuevo_evento()
        ir = await nueva_reserva(ev)
        r = await llamar(svc.cancelar_reserva, ir, causa="vecino", motivo="  llamó  ", uid=None, origen="app_vecinos")
        f = await reserva(ir)
        check("cancelar: True, cancelada con causa, momento y motivo", r is True and f["codigo"] == "cancelada"
              and f["causa_cancelacion"] == "vecino" and f["cancelado_en"] is not None
              and f["motivo_cancelacion"] == "llamó", f)
        aud = await sql("SELECT accion, datos_nuevos FROM agenda_audit_log "
                        "WHERE entidad = 'reserva' AND id_entidad = :i", i=ir)
        check("deja su registro en la auditoría de Agenda, sin el motivo", len(aud) == 1 and aud[0]["accion"] == "cancelar"
              and aud[0]["datos_nuevos"].get("causa") == "vecino" and "llamó" not in str(aud[0]["datos_nuevos"]), aud)
        r = await llamar(svc.cancelar_reserva, ir, causa="municipio", motivo=None, uid=admin)
        check("repetirla devuelve False", r is False and (await reserva(ir))["causa_cancelacion"] == "vecino", r)
        ir2 = None
        try:
            ir2 = await nueva_reserva(ev, ciudadano=VECINO)
            check("tras cancelar, el mismo vecino vuelve a reservar (uq_evento_reservas_ciudadano_vigente)", True)
        except IntegrityError as ex:
            check("tras cancelar, el mismo vecino vuelve a reservar (uq_evento_reservas_ciudadano_vigente)", False,
                  str(ex)[:200])
            ir2 = await nueva_reserva(await nuevo_evento())

        ir3 = await nueva_reserva(await nuevo_evento(), codigo="asistio")
        e = await estado_invalido(svc.cancelar_reserva, ir3, causa="municipio", motivo=None, uid=admin)
        check("una usada, sin permitirlo → EstadoInvalido('asistio')", e == "asistio", e)
        r = await llamar(svc.cancelar_reserva, ir3, causa="municipio", motivo=None, uid=admin,
                         desde_codigos=("reservada", "asistio"))
        check("con desde_codigos del backoffice, se cancela", r is True and (await reserva(ir3))["codigo"] == "cancelada")

        r = await llamar(svc.confirmar_reserva, ir2, uid=None)
        check("confirmar: True y marca confirmado_en", r is True and (await reserva(ir2))["confirmado_en"] is not None, r)
        check("repetirlo devuelve False", await llamar(svc.confirmar_reserva, ir2, uid=admin) is False)
        e = await estado_invalido(svc.confirmar_reserva, ir, uid=None)
        check("confirmar una cancelada → EstadoInvalido('cancelada')", e == "cancelada", e)
        ir4 = await nueva_reserva(await nuevo_evento(estado="cancelado"))
        e = await estado_invalido(svc.confirmar_reserva, ir4, uid=None)
        check("confirmar la de un evento suspendido → EstadoInvalido('evento_cancelado')", e == "evento_cancelado", e)
        ir5 = await nueva_reserva(await nuevo_evento(dias=-1))
        e = await estado_invalido(svc.confirmar_reserva, ir5, uid=None)
        check("confirmar la de un evento que ya empezó → EstadoInvalido('pasado')", e == "pasado", e)

        ev2 = await nuevo_evento()
        conf = await nueva_reserva(ev2, pedido=True, confirmado=True)
        check("desistir una confirmada: False y sigue reservada", await llamar(svc.desistir_reserva, conf) is False
              and (await reserva(conf))["codigo"] == "reservada")
        sin_ped = await nueva_reserva(ev2, ciudadano=otro)
        check("desistir una sin pedido: False", await llamar(svc.desistir_reserva, sin_ped) is False)
        ev3 = await nuevo_evento()
        des = await nueva_reserva(ev3, pedido=True)
        r = await llamar(svc.desistir_reserva, des)
        f = await reserva(des)
        check("desistir una sin confirmar: True, cancelada con causa sin_confirmar", r is True
              and f["codigo"] == "cancelada" and f["causa_cancelacion"] == "sin_confirmar", f)
        check("repetirlo devuelve False", await llamar(svc.desistir_reserva, des) is False)
        try:
            await nueva_reserva(ev3, ciudadano=VECINO)
            check("tras desistir, el mismo vecino vuelve a reservar el evento", True)
        except IntegrityError as ex:
            check("tras desistir, el mismo vecino vuelve a reservar el evento", False, str(ex)[:200])
        des2 = await nueva_reserva(await nuevo_evento(estado="cancelado"), pedido=True)
        check("desistir la de un evento suspendido: False", await llamar(svc.desistir_reserva, des2) is False
              and (await reserva(des2))["codigo"] == "reservada")

        print("6. Plazos")
        ahora = ahora_local()
        ahora_z = ahora.replace(tzinfo=TZ_MUNICIPIO)
        r47 = svc.confirmado_al_reservar(ahora + timedelta(hours=47), ahora)
        check("a 47 h, reservar es confirmar (ahora, con zona)", r47 == ahora_z and r47.tzinfo is not None, r47)
        check("a 49 h, queda pendiente", svc.confirmado_al_reservar(ahora + timedelta(hours=49), ahora) is None)
        inicio = ahora + timedelta(hours=72)
        c = svc.campos_al_reprogramar(inicio, ahora)
        check("reprogramado a 72 h: todo pendiente", c == {"confirmado_en": None, "confirmacion_pedida_en": None,
              "confirmacion_reiterada_en": None, "recordado_en": svc_avisos.marca_recordatorio(inicio.date())}, c)
        c = svc.campos_al_reprogramar(ahora + timedelta(hours=10), ahora)
        check("reprogramado a 10 h: confirmado y ya recordado", c["confirmado_en"] == ahora_z
              and c["recordado_en"] is not None and c["confirmacion_pedida_en"] is None, c)
        check("constantes del plan", (svc.HORAS_PEDIDO, svc.HORAS_SEGUNDO_PEDIDO, svc.HORAS_VENCIMIENTO,
              svc.HORAS_MARGEN, svc.VENTANA_AVISOS, svc.CAUSAS_BACKOFFICE) == (48, 36, 24, 12, (8, 22),
              ("vecino", "municipio")))

        check("el servicio no avisa (lo hace quien llama, después del commit)", not MAILS and not PUSH, (MAILS, PUSH))

        print("7. El municipio en el servicio (defensa en profundidad)")
        t = await nuevo_turno(pedido=True)
        e = await estado_invalido(svc.cancelar_turno, t, causa="vecino", motivo=None, uid=None, id_municipio=MUN_AJENO)
        check("cancelar con un municipio ajeno → inexistente", e == "inexistente", e)
        e = await estado_invalido(svc.confirmar_turno, t, uid=None, id_municipio=MUN_AJENO)
        check("confirmar con un municipio ajeno → inexistente", e == "inexistente", e)
        check("desistir con un municipio ajeno → False", await llamar(svc.desistir_turno, t, id_municipio=MUN_AJENO) is False)
        f = await turno(t)
        check("y el turno no se tocó", f["estado"] == "reservado" and f["confirmado_en"] is None, f)
        check("con su municipio, sí", await llamar(svc.confirmar_turno, t, uid=None, id_municipio=MUN) is True)
        ir = await nueva_reserva(await nuevo_evento(), pedido=True)
        e = await estado_invalido(svc.cancelar_reserva, ir, causa="vecino", motivo=None, uid=None,
                                  id_municipio=MUN_AJENO)
        check("cancelar una reserva con un municipio ajeno → inexistente", e == "inexistente", e)
        e = await estado_invalido(svc.confirmar_reserva, ir, uid=None, id_municipio=MUN_AJENO)
        check("confirmar una reserva con un municipio ajeno → inexistente", e == "inexistente", e)
        check("desistir una reserva con un municipio ajeno → False",
              await llamar(svc.desistir_reserva, ir, id_municipio=MUN_AJENO) is False)
        f = await reserva(ir)
        check("y la reserva no se tocó", f["codigo"] == "reservada" and f["confirmado_en"] is None, f)

        print("8. Revivir una reserva cancelada limpia la causa")
        ir = await nueva_reserva(await nuevo_evento())
        await llamar(svc.cancelar_reserva, ir, causa="municipio", motivo="algo", uid=admin)
        async with sesion_municipio(MUN) as db:
            await rutas_agenda._patch_reserva_estado(db, ir, "reservada", admin, MUN)
        f = await reserva(ir)
        check("vuelve a reservada con causa, motivo y momento en NULL", f["codigo"] == "reservada"
              and f["causa_cancelacion"] is None and f["motivo_cancelacion"] is None and f["cancelado_en"] is None, f)
        aud = await auditoria(ir, "modificar")
        check("la auditoría del revivir registra que se limpió la causa", len(aud) == 1
              and "causa" in aud[0]["datos_nuevos"] and aud[0]["datos_nuevos"]["causa"] is None, aud)

        HA = {"Authorization": "Bearer " + create_access_token({"sub": str(admin), "mun": MUN, "sf": True})}
        HV = {"Authorization": "Bearer " + crear_token_ciudadano(VECINO, MUN)}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=60) as c:
            print("9. Backoffice: cancelar turnos con causa")
            MAILS.clear()
            PUSH.clear()
            t = await nuevo_turno()
            r = await c.patch(f"/api/v1/turnos/{t}/cancelar", headers=HA)
            f = await turno(t)
            check("sin body → 200 y causa municipio", r.status_code == 200 and f["causa_cancelacion"] == "municipio"
                  and r.json().get("causa_cancelacion") == "municipio", (r.status_code, detalle(r)))
            check("avisa «El municipio canceló tu turno»",
                  [a["titulo"] for a in await avisos("turno", t)] == ["El municipio canceló tu turno"], await avisos("turno", t))
            t_motivo = await nuevo_turno(estado="llamado")
            r = await c.patch(f"/api/v1/turnos/{t_motivo}/cancelar", headers=HA,
                              json={"causa": "vecino", "motivo": MOTIVO})
            f = await turno(t_motivo)
            check("con causa vecino y motivo (y un llamado se cancela): los guarda", r.status_code == 200
                  and f["causa_cancelacion"] == "vecino" and f["motivo_cancelacion"] == MOTIVO
                  and r.json().get("motivo_cancelacion") == MOTIVO, (r.status_code, detalle(r)))
            av = await avisos("turno", t_motivo)
            check("avisa «Cancelamos tu turno, como pediste»", [a["titulo"] for a in av]
                  == ["Cancelamos tu turno, como pediste"], av)
            n = len(av)
            r = await c.patch(f"/api/v1/turnos/{t_motivo}/cancelar", headers=HA)
            check("repetirla → 200 sin otro aviso y sin cambiar la causa", r.status_code == 200
                  and len(await avisos("turno", t_motivo)) == n
                  and (await turno(t_motivo))["causa_cancelacion"] == "vecino", (r.status_code, detalle(r)))
            t = await nuevo_turno()
            r = await c.patch(f"/api/v1/turnos/{t}/cancelar", headers=HA, json={"causa": "vecino", "motivo": "x" * 501})
            check("motivo de 501 caracteres → 422 y no cancela", r.status_code == 422
                  and (await turno(t))["estado"] == "reservado", (r.status_code, detalle(r)))
            r = await c.patch(f"/api/v1/turnos/{t}/cancelar", headers=HA, json={"causa": "sin_confirmar"})
            check("la causa sin_confirmar no la elige el backoffice → 422", r.status_code == 422, r.status_code)
            tc = await nuevo_turno(estado="cumplido")
            r = await c.patch(f"/api/v1/turnos/{tc}/cancelar", headers=HA)
            check("cancelar un cumplido → 409 con texto para personas", r.status_code == 409
                  and "atendido" in detalle(r), (r.status_code, detalle(r)))

            print("10. Backoffice: confirmar turnos")
            t = await nuevo_turno(pedido=True)
            f = await turno(t)
            r = await c.get(f"/api/v1/turnos/{t}", headers=HA)
            j = r.json()
            check("pendiente: vence_confirmacion = inicio − 24 h", r.status_code == 200
                  and instante(j.get("vence_confirmacion")) == inicio_z(f["fecha"], f["hora_inicio"]) - timedelta(hours=24)
                  and j.get("confirmacion_pedida_en") and j.get("confirmado_en") is None, j)
            r = await c.patch(f"/api/v1/turnos/{t}/confirmar", headers=HA)
            j = r.json()
            check("confirmar → 200 con confirmado_en y sin vencimiento", r.status_code == 200
                  and j.get("confirmado_en") and j.get("vence_confirmacion") is None, (r.status_code, j))
            r = await c.patch(f"/api/v1/turnos/{t}/confirmar", headers=HA)
            check("repetirlo → 200", r.status_code == 200, (r.status_code, detalle(r)))
            r = await c.patch(f"/api/v1/turnos/{t_motivo}/confirmar", headers=HA)
            check("confirmar un cancelado → 409 «Este turno ya fue cancelado»", r.status_code == 409
                  and detalle(r) == "Este turno ya fue cancelado", (r.status_code, detalle(r)))
            r = await c.patch(f"/api/v1/turnos/{MUN_AJENO}/confirmar", headers=HA)
            check("confirmar uno inexistente → 404", r.status_code == 404, r.status_code)

            print("11. Portal del vecino")
            t = await nuevo_turno(pedido=True)
            r = await c.patch(f"/api/v1/publico/turnos/{t}/confirmar", headers=HV)
            check("confirmar → confirmado, no ya_confirmado", r.status_code == 200
                  and r.json() == {"id_turno": t, "confirmado": True, "ya_confirmado": False}, (r.status_code, r.text[:200]))
            r = await c.patch(f"/api/v1/publico/turnos/{t}/confirmar", headers=HV)
            check("repetirlo → ya_confirmado", r.status_code == 200 and r.json().get("ya_confirmado") is True, r.text[:200])
            r = await c.patch(f"/api/v1/publico/turnos/{t}/cancelar", headers=HV)
            f = await turno(t)
            check("cancelar → causa vecino, sin aviso", r.status_code == 200 and f["causa_cancelacion"] == "vecino"
                  and f["estado"] == "cancelado" and not await avisos("turno", t), (r.status_code, detalle(r)))
            r = await c.patch(f"/api/v1/publico/turnos/{t}/confirmar", headers=HV)
            check("confirmar un cancelado → 409 «Este turno ya fue cancelado»", r.status_code == 409
                  and detalle(r) == "Este turno ya fue cancelado", (r.status_code, detalle(r)))
            ajeno = await nuevo_turno(ciudadano=otro)
            r = await c.patch(f"/api/v1/publico/turnos/{ajeno}/confirmar", headers=HV)
            check("confirmar uno ajeno → 404", r.status_code == 404, r.status_code)
            tl = await nuevo_turno(estado="llamado")
            r = await c.patch(f"/api/v1/publico/turnos/{tl}/cancelar", headers=HV)
            check("cancelar uno llamado desde el portal → 409 (como hoy)", r.status_code == 409
                  and (await turno(tl))["estado"] == "llamado", (r.status_code, detalle(r)))
            tp = await nuevo_turno(pedido=True)
            r = await c.get("/api/v1/publico/turnos", headers=HV)
            item = next((x for x in r.json() if x["id_turno"] == tp), {}) if r.status_code == 200 else {}
            check("«Mis turnos» trae la confirmación y el vencimiento", item.get("confirmacion_pedida_en")
                  and item.get("vence_confirmacion") and "confirmado_en" in item and "causa_cancelacion" in item, item)

            ev = await nuevo_evento()
            ir = await nueva_reserva(ev, pedido=True)
            r = await c.patch(f"/api/v1/publico/entradas/{ir}/confirmar", headers=HV)
            check("entrada: confirmar → confirmado", r.status_code == 200
                  and r.json() == {"id_evento_reserva": ir, "confirmado": True, "ya_confirmado": False}, r.text[:200])
            r = await c.patch(f"/api/v1/publico/entradas/{ir}/confirmar", headers=HV)
            check("entrada: repetirlo → ya_confirmado", r.status_code == 200 and r.json().get("ya_confirmado") is True)
            r = await c.patch(f"/api/v1/publico/entradas/{ir}/cancelar", headers=HV)
            f = await reserva(ir)
            aud = await auditoria(ir, "cancelar")
            check("entrada: cancelar → causa vecino, un solo registro de auditoría con origen app_vecinos",
                  r.status_code == 200 and f["causa_cancelacion"] == "vecino" and len(aud) == 1
                  and aud[0]["datos_nuevos"].get("origen") == "app_vecinos", (r.status_code, detalle(r), aud))
            r = await c.patch(f"/api/v1/publico/entradas/{ir}/confirmar", headers=HV)
            check("entrada: confirmar una cancelada → 409 «Esta entrada ya fue cancelada»", r.status_code == 409
                  and detalle(r) == "Esta entrada ya fue cancelada", (r.status_code, detalle(r)))
            ir_aj = await nueva_reserva(ev, ciudadano=otro)
            r = await c.patch(f"/api/v1/publico/entradas/{ir_aj}/confirmar", headers=HV)
            check("entrada ajena → 404", r.status_code == 404, r.status_code)
            ir_p = await nueva_reserva(await nuevo_evento(), pedido=True)
            r = await c.get("/api/v1/publico/entradas", headers=HV)
            item = next((x for x in r.json() if x["id_evento_reserva"] == ir_p), {}) if r.status_code == 200 else {}
            check("«Mis entradas» trae la confirmación y el vencimiento", item.get("confirmacion_pedida_en")
                  and item.get("vence_confirmacion") and "confirmado_en" in item and "causa_cancelacion" in item, item)

            # Evento suspendido (2026-12-09): la reserva sigue «reservada», pero no se ofrece confirmarla y
            # el historial no la muestra como reservada ni abierta.
            ev_susp = await nuevo_evento(estado="cancelado")
            ir_s = await nueva_reserva(ev_susp, pedido=True)
            r = await c.get("/api/v1/publico/entradas", headers=HV)
            item = next((x for x in r.json() if x["id_evento_reserva"] == ir_s), {}) if r.status_code == 200 else {}
            check("«Mis entradas»: evento suspendido trae estado_evento y no pide confirmar",
                  item.get("estado_evento") == "cancelado" and item.get("vence_confirmacion") is None, item)

            async def item_historial(url: str, headers: dict, id_reserva: int) -> dict:
                offset, paso = 0, 50  # el portal admite hasta 50 por página
                while True:
                    rr = await c.get(url, headers=headers, params={"tipos": "entrada", "limit": paso, "offset": offset})
                    if rr.status_code != 200:
                        return {"status": rr.status_code}
                    j = rr.json()
                    hit = next((x for x in j["items"] if x["id"] == id_reserva), None)
                    if hit or offset + paso >= j["total"]:
                        return hit or {}
                    offset += paso

            for nombre, url, h in (("portal", "/api/v1/publico/interacciones", HV),
                                   ("Vecino 360", f"/api/v1/interacciones/ciudadano/{VECINO}", HA)):
                it_s = await item_historial(url, h, ir_s)
                # El portal no manda `abierto` (solo estado y color); el backoffice sí.
                check(f"historial {nombre}: «Evento suspendido», no abierta",
                      it_s.get("estado") == "Evento suspendido" and it_s.get("abierto", False) is False
                      and (nombre == "portal") == ("abierto" not in it_s), it_s)

            print("12. Página del correo (por código)")
            t = await nuevo_turno(pedido=True)
            antes = await turno(t)
            tok = str(antes["token_turno"])
            r = await c.get(f"/api/v1/turnos/publico/turno/{tok}")
            despues = await turno(t)
            check("GET no confirma ni cambia nada", r.status_code == 200 and despues["confirmado_en"] is None
                  and despues["estado"] == "reservado" and despues["fecha_modificacion"] == antes["fecha_modificacion"],
                  (r.status_code, despues))
            check("GET trae el vencimiento", instante(r.json().get("vence_confirmacion"))
                  == inicio_z(antes["fecha"], antes["hora_inicio"]) - timedelta(hours=24), r.text[:300])
            check("GET trae dónde (espacio y ubicación de atención, spec §8.2)",
                  r.json().get("es_espacio") is True and r.json().get("ubicacion_nombre") == fila_esp["nombre"]
                  and r.json().get("ubicacion_direccion") == fila_esp["direccion"], r.text[:400])
            r = await c.post(f"/api/v1/turnos/publico/turno/{tok}/confirmar", headers=xff())
            check("POST confirmar → 200 y confirmado", r.status_code == 200 and r.json().get("confirmado_en")
                  and (await turno(t))["confirmado_en"] is not None, (r.status_code, detalle(r)))
            r = await c.post(f"/api/v1/turnos/publico/turno/{tok}/confirmar", headers=xff())
            check("repetirlo → 200", r.status_code == 200, (r.status_code, detalle(r)))
            for metodo in ("get", "post", "delete"):
                ruta = "/api/v1/turnos/publico/turno/no-es-un-uuid" + ("/confirmar" if metodo == "post" else "")
                r = await getattr(c, metodo)(ruta, headers=xff())
                check(f"token basura ({metodo.upper()}) → 404", r.status_code == 404, r.status_code)
            t2 = await nuevo_turno()
            tok2 = str((await turno(t2))["token_turno"])
            r = await c.delete(f"/api/v1/turnos/publico/turno/{tok2}")
            check("DELETE → causa vecino", r.status_code == 200 and (await turno(t2))["causa_cancelacion"] == "vecino"
                  and r.json().get("causa_cancelacion") == "vecino", (r.status_code, detalle(r)))
            r = await c.post(f"/api/v1/turnos/publico/turno/{tok2}/confirmar", headers=xff())
            check("confirmar un cancelado → 409", r.status_code == 409 and detalle(r) == "Este turno ya fue cancelado",
                  (r.status_code, detalle(r)))

            ir = await nueva_reserva(await nuevo_evento(), pedido=True)
            tokr = str((await sql("UPDATE evento_reservas SET token_reserva = gen_random_uuid() "
                                  "WHERE id_evento_reserva = :i RETURNING token_reserva", i=ir))[0]["token_reserva"])
            antes = await reserva(ir)
            r = await c.get(f"/api/v1/agenda/publico/reserva/{tokr}")
            despues = await reserva(ir)
            check("reserva: GET no confirma ni cambia nada", r.status_code == 200 and despues["confirmado_en"] is None
                  and despues["codigo"] == "reservada" and despues["fecha_modificacion"] == antes["fecha_modificacion"],
                  (r.status_code, detalle(r)))
            check("reserva: GET trae el vencimiento", r.status_code == 200 and r.json().get("vence_confirmacion"),
                  r.text[:300])
            ev_json = r.json().get("evento", {}) if r.status_code == 200 else {}
            check("reserva: GET trae dónde (espacio del evento, spec §8.2)",
                  ev_json.get("espacio_nombre") == fila_esp["nombre"]
                  and ev_json.get("espacio_direccion") == fila_esp["direccion"], r.text[:400])
            r = await c.post(f"/api/v1/agenda/publico/reserva/{tokr}/confirmar", headers=xff())
            aud = await auditoria(ir, "modificar")
            check("reserva: POST confirmar → 200, confirmada y auditada con origen", r.status_code == 200
                  and r.json().get("confirmado_en") and (await reserva(ir))["confirmado_en"] is not None
                  and len(aud) == 1 and aud[0]["datos_nuevos"].get("origen") == "autoservicio_publico",
                  (r.status_code, detalle(r), aud))
            r = await c.delete(f"/api/v1/agenda/publico/reserva/{tokr}")
            aud = await auditoria(ir, "cancelar")
            check("reserva: DELETE → causa vecino, un solo registro de auditoría", r.status_code == 200
                  and (await reserva(ir))["causa_cancelacion"] == "vecino" and len(aud) == 1
                  and aud[0]["datos_nuevos"].get("origen") == "autoservicio_publico", (r.status_code, detalle(r), aud))
            r = await c.post(f"/api/v1/agenda/publico/reserva/{tokr}/confirmar", headers=xff())
            check("reserva: confirmar una cancelada → 409", r.status_code == 409, (r.status_code, detalle(r)))
            for metodo in ("get", "post", "delete"):
                ruta = "/api/v1/agenda/publico/reserva/no-es-un-uuid" + ("/confirmar" if metodo == "post" else "")
                r = await getattr(c, metodo)(ruta, headers=xff())
                check(f"reserva: token basura ({metodo.upper()}) → 404", r.status_code == 404, r.status_code)

            print("13. Backoffice: entradas")
            MAILS.clear()
            ev = await nuevo_evento()
            ir = await nueva_reserva(ev)
            r = await c.patch(f"/api/v1/agenda/reservas/{ir}/cancelar", headers=HA)
            check("sin body → causa municipio y aviso del municipio", r.status_code == 200
                  and (await reserva(ir))["causa_cancelacion"] == "municipio"
                  and r.json().get("causa_cancelacion") == "municipio"
                  and [a["titulo"] for a in await avisos("entrada", ir)] == ["El municipio canceló tu entrada"],
                  (r.status_code, detalle(r)))
            ir_motivo = await nueva_reserva(ev)
            r = await c.patch(f"/api/v1/agenda/reservas/{ir_motivo}/cancelar", headers=HA,
                              json={"causa": "vecino", "motivo": MOTIVO})
            f = await reserva(ir_motivo)
            check("con causa vecino y motivo: los guarda; un solo registro de auditoría", r.status_code == 200
                  and f["causa_cancelacion"] == "vecino" and f["motivo_cancelacion"] == MOTIVO
                  and r.json().get("motivo_cancelacion") == MOTIVO and len(await auditoria(ir_motivo, "cancelar")) == 1,
                  (r.status_code, detalle(r)))
            check("avisa «Cancelamos tu entrada, como pediste»", [a["titulo"] for a in await avisos("entrada", ir_motivo)]
                  == ["Cancelamos tu entrada, como pediste"], await avisos("entrada", ir_motivo))
            ir3 = await nueva_reserva(ev, pedido=True)
            r = await c.patch(f"/api/v1/agenda/reservas/{ir3}/cancelar", headers=HA, json={"motivo": "x" * 501})
            check("motivo de 501 → 422", r.status_code == 422 and (await reserva(ir3))["codigo"] == "reservada",
                  r.status_code)
            r = await c.get(f"/api/v1/agenda/eventos/{ev}/reservas", headers=HA)
            item = next((x for x in r.json() if x["id_evento_reserva"] == ir3), {}) if r.status_code == 200 else {}
            check("el listado trae el vencimiento", item.get("vence_confirmacion") and item.get("confirmado_en") is None,
                  item)
            r = await c.patch(f"/api/v1/agenda/reservas/{ir3}/confirmar", headers=HA)
            check("confirmar → 200 con confirmado_en", r.status_code == 200 and r.json().get("confirmado_en")
                  and r.json().get("vence_confirmacion") is None, (r.status_code, detalle(r)))
            r = await c.patch(f"/api/v1/agenda/reservas/{ir3}/confirmar", headers=HA)
            check("repetirlo → 200", r.status_code == 200, (r.status_code, detalle(r)))
            r = await c.patch(f"/api/v1/agenda/reservas/{ir}/confirmar", headers=HA)
            check("confirmar una cancelada → 409", r.status_code == 409 and detalle(r) == "Esta entrada ya fue cancelada",
                  (r.status_code, detalle(r)))
            usada = await nueva_reserva(await nuevo_evento(), codigo="asistio")
            r = await c.patch(f"/api/v1/agenda/reservas/{usada}/cancelar", headers=HA)
            check("una usada se puede cancelar desde el backoffice (como hoy)", r.status_code == 200
                  and (await reserva(usada))["codigo"] == "cancelada", (r.status_code, detalle(r)))

            print("14. Reservar: a menos de 48 h ya cuenta como confirmado")
            for dias, espera in ((1, True), (10, False)):
                ev = await nuevo_evento(dias=dias, autoservicio=True)
                r = await c.post(f"/api/v1/publico/entradas/eventos/{ev}/reservar", headers={**HV, **xff()})
                ir = r.json().get("id_evento_reserva") if r.status_code == 201 else None
                if ir:
                    CREADOS["reservas"].append(ir)
                check(f"portal, entrada a {dias} día(s): confirmado_en {'no ' if espera else ''}nulo",
                      ir and ((await reserva(ir))["confirmado_en"] is not None) == espera, (r.status_code, detalle(r)))
                ev = await nuevo_evento(dias=dias)
                r = await c.post(f"/api/v1/agenda/eventos/{ev}/reservas", headers=HA,
                                 json={"id_ciudadano": VECINO, "origen": "backoffice"})
                ir = r.json().get("id_evento_reserva") if r.status_code == 201 else None
                if ir:
                    CREADOS["reservas"].append(ir)
                check(f"backoffice, entrada a {dias} día(s): confirmado_en {'no ' if espera else ''}nulo",
                      ir and ((await reserva(ir))["confirmado_en"] is not None) == espera, (r.status_code, detalle(r)))

            prestaciones = [f["id_tipo_prestacion"] for f in await sql(
                "SELECT id_tipo_prestacion FROM tipo_prestacion WHERE activo AND id_municipio = :m "
                "AND nombre NOT ILIKE 'smoke%' ORDER BY id_tipo_prestacion", m=MUN)]

            async def slots(desde: date, dias: int, minimo_h: float, maximo_h: float) -> list[tuple[int, dict]]:
                """(prestación, horario libre) con inicio entre ahora + minimo_h y ahora + maximo_h."""
                ahora = ahora_local()
                out = []
                for p in prestaciones:
                    r = await c.get("/api/v1/turnos/publico/slots", params={
                        "id_tipo_prestacion": p, "fecha_desde": str(desde), "dias": dias})
                    if r.status_code != 200:
                        continue
                    for s in r.json():
                        ini = datetime.combine(date.fromisoformat(s["fecha"]), time.fromisoformat(s["hora_inicio"]))
                        if timedelta(hours=minimo_h) < ini - ahora < timedelta(hours=maximo_h):
                            out.append((p, s))
                    if len(out) >= 20:
                        break
                random.shuffle(out)
                return out

            async def vecino_libre(desde: date, dias: int) -> int:
                """Un vecino con la cuenta activada, la ficha completa y SIN turnos vigentes entre `desde` y
                `desde + dias` (prefiere al de siempre). Antes el caso usaba siempre el mismo vecino y
                cada corrida local le gastaba los días libres siguientes («un turno por día»)."""
                f = await sql("""
                    SELECT c.id_ciudadano FROM ciudadanos c
                      JOIN ciudadano_credencial cc ON cc.id_ciudadano = c.id_ciudadano AND cc.activo AND cc.activado
                     WHERE c.id_municipio = :m AND c.activo AND c.ficha_completa
                       AND NOT EXISTS (SELECT 1 FROM turnos t WHERE t.id_ciudadano = c.id_ciudadano AND t.activo
                                          AND t.estado IN ('reservado', 'llamado')
                                          AND t.fecha BETWEEN :d AND :h)
                     ORDER BY (c.id_ciudadano = :v) DESC, c.id_ciudadano LIMIT 1""",
                                m=MUN, d=desde, h=desde + timedelta(days=dias), v=VECINO)
                return f[0]["id_ciudadano"] if f else VECINO

            async def reservar_portal(candidatos, vecino: int = VECINO) -> tuple:
                # Un turno por día: se saltean los días en que el vecino ya tiene uno reservado (datos de
                # otras pruebas locales), si no el portal responde 409 y el caso falla por el entorno.
                hv = HV if vecino == VECINO else {"Authorization": "Bearer " + crear_token_ciudadano(vecino, MUN)}
                ocupados = {str(f["fecha"]) for f in await sql(
                    "SELECT DISTINCT fecha FROM turnos WHERE id_ciudadano = :c AND activo AND estado = 'reservado' "
                    "AND fecha >= :h", c=vecino, h=hoy_local())}
                candidatos = [x for x in candidatos if x[1]["fecha"] not in ocupados]
                r = None
                for p, s in candidatos[:12]:
                    r = await c.post("/api/v1/publico/turnos/reservar", headers={**hv, **xff()}, json={
                        "id_tipo_prestacion": p, "fecha": s["fecha"], "hora_inicio": s["hora_inicio"]})
                    if r.status_code == 201:
                        await registrar_turno_api(r.json()["id_turno"])
                        return r.json()["id_turno"], r
                return None, r

            it, r = await reservar_portal(await slots(hoy_local(), 3, 1, 46), await vecino_libre(hoy_local(), 3))
            check("portal, turno a menos de 48 h: confirmado_en no nulo", it
                  and (await turno(it))["confirmado_en"] is not None,
                  (r.status_code, detalle(r)) if r is not None else "sin horarios libres a menos de 48 h")
            it, r = await reservar_portal(await slots(hoy_local() + timedelta(days=4), 20, 50, 24 * 40))
            check("portal, turno a más de 48 h: confirmado_en nulo", it and (await turno(it))["confirmado_en"] is None,
                  (r.status_code, detalle(r)) if r is not None else "sin horarios libres")

            print("15. Reprogramar: la confirmación vuelve a empezar")
            idt, r = None, None
            for p, s in (await slots(hoy_local() + timedelta(days=3), 10, 50, 24 * 20))[:10]:
                r = await c.post("/api/v1/turnos", headers=HA, json={
                    "id_ciudadano": VECINO, "id_tipo_prestacion": p, "fecha": s["fecha"], "hora_inicio": s["hora_inicio"]})
                if r.status_code == 201:
                    idt = r.json()["id_turno"]
                    await registrar_turno_api(idt)
                    break
            check("backoffice, turno a más de 48 h: confirmado_en nulo", idt and r.json().get("confirmado_en") is None
                  and (await turno(idt))["confirmado_en"] is None, (r.status_code, detalle(r)) if r is not None else "")
            if idt:
                await sql("UPDATE turnos SET confirmacion_pedida_en = NOW(), confirmado_en = NOW() WHERE id_turno = :i",
                          i=idt)
                p_turno = (await turno(idt))["id_tipo_prestacion"]
                cand = [x for x in await slots(hoy_local() + timedelta(days=5), 20, 24 * 4.5, 24 * 30) if x[0] == p_turno]
                for _, s in cand[:10]:
                    r = await c.put(f"/api/v1/turnos/{idt}", headers=HA,
                                    json={"fecha": s["fecha"], "hora_inicio": s["hora_inicio"]})
                    if r.status_code == 200:
                        break
                f = await turno(idt)
                check("turno con pedido reprogramado a 5 días o más: pedido y confirmación en NULL",
                      r is not None and r.status_code == 200 and f["confirmacion_pedida_en"] is None
                      and f["confirmado_en"] is None, (r.status_code if r is not None else None, f))
            ev = await nuevo_evento(dias=10)
            r1 = await nueva_reserva(ev, pedido=True, confirmado=True)
            r2 = await nueva_reserva(ev, ciudadano=otro, codigo="cancelada")
            await sql("UPDATE evento_reservas SET confirmado_en = NOW() WHERE id_evento_reserva = :i", i=r2)
            r = await c.put(f"/api/v1/agenda/eventos/{ev}", headers=HA, json={"hora_inicio": "17:00"})
            check("evento a 10 días que cambia de hora: pedido y confirmación en NULL", r.status_code == 200
                  and (await reserva(r1))["confirmacion_pedida_en"] is None and (await reserva(r1))["confirmado_en"] is None,
                  (r.status_code, detalle(r)))
            check("la reserva cancelada no se toca", (await reserva(r2))["confirmado_en"] is not None)
            r = await c.put(f"/api/v1/agenda/eventos/{ev}", headers=HA, json={"fecha": str(hoy_local() + timedelta(days=1))})
            check("y movido a mañana: queda confirmado", r.status_code == 200
                  and (await reserva(r1))["confirmado_en"] is not None, (r.status_code, detalle(r)))

            print("16. El motivo interno no sale por el portal ni por el link")
            ev = await nuevo_evento()
            ir = await nueva_reserva(ev)
            tokr = str((await sql("UPDATE evento_reservas SET token_reserva = gen_random_uuid() "
                                  "WHERE id_evento_reserva = :i RETURNING token_reserva", i=ir))[0]["token_reserva"])
            await c.patch(f"/api/v1/agenda/reservas/{ir}/cancelar", headers=HA, json={"causa": "vecino", "motivo": MOTIVO})
            tok = str((await turno(t_motivo))["token_turno"])
            r = await c.get(f"/api/v1/turnos/{t_motivo}", headers=HA)
            check("el backoffice sí lo ve", r.status_code == 200 and r.json().get("motivo_cancelacion") == MOTIVO)
            for nombre, ruta, h in (("GET /publico/turnos", "/api/v1/publico/turnos", HV),
                                    ("GET /publico/entradas", "/api/v1/publico/entradas", HV),
                                    ("GET …/publico/turno/{token}", f"/api/v1/turnos/publico/turno/{tok}", {}),
                                    ("GET …/publico/reserva/{token}", f"/api/v1/agenda/publico/reserva/{tokr}", {})):
                r = await c.get(ruta, headers=h)
                check(f"{nombre}: sin el motivo", r.status_code == 200 and MOTIVO not in r.text
                      and "motivo_cancelacion" not in r.text, (r.status_code, r.text[:200]))
            filas = await sql("SELECT titulo, mensaje FROM ciudadano_aviso WHERE id_ciudadano = :c AND "
                              "(mensaje LIKE :patron OR titulo LIKE :patron)", c=VECINO, patron=f"%{MOTIVO}%")
            check("ni en ciudadano_aviso", not filas, filas)
            afuera = json.dumps(MAILS + PUSH, ensure_ascii=False)
            check("ni en correos ni notificaciones", MOTIVO not in afuera, afuera[:200])

            print("17. Vecino 360")
            td = await nuevo_turno(estado="cancelado", causa="sin_confirmar", pedido=True)
            rd = await nueva_reserva(await nuevo_evento(), codigo="cancelada", pedido=True)
            await sql("UPDATE evento_reservas SET causa_cancelacion = 'sin_confirmar' WHERE id_evento_reserva = :i", i=rd)
            r = await c.get(f"/api/v1/interacciones/ciudadano/{VECINO}", headers=HA,
                            params={"tipos": ["turno", "entrada"], "limit": 100})
            items = r.json().get("items", []) if r.status_code == 200 else []
            it_t = next((x for x in items if x["tipo"] == "turno" and x["id"] == td), {})
            it_e = next((x for x in items if x["tipo"] == "entrada" and x["id"] == rd), {})
            check("el turno desistido aparece «Desistido», con color", it_t.get("estado") == "Desistido"
                  and it_t.get("color"), (r.status_code, it_t))
            check("la entrada desistida aparece «Desistida», con color", it_e.get("estado") == "Desistida"
                  and it_e.get("color"), it_e)

            print("18. Pantallas del backoffice: confirmación y «No requiere» (pide_confirmacion)")
            tp = await nuevo_turno(pedido=True)
            tn = await nuevo_turno(ciudadano=otro)
            ft = await turno(tp)
            r = await c.get(f"/api/v1/turnos/{tp}", headers=HA)
            check("detalle: pide_confirmacion True con la cuenta activada", r.status_code == 200
                  and r.json().get("pide_confirmacion") is True, r.text[:200])
            r = await c.get(f"/api/v1/turnos/{tn}", headers=HA)
            check("detalle: pide_confirmacion False con la cuenta sin activar («No requiere»)", r.status_code == 200
                  and r.json().get("pide_confirmacion") is False, r.text[:200])
            r = await c.get("/api/v1/turnos", headers=HA, params={"id_ciudadano": VECINO, "fecha_desde": str(ft["fecha"]),
                                                                 "fecha_hasta": str(ft["fecha"])})
            item = next((x for x in r.json() if x["id_turno"] == tp), {}) if r.status_code == 200 else {}
            check("listado (Overview, Mis turnos, Consultas): confirmación, vencimiento y pide_confirmacion",
                  item.get("pide_confirmacion") is True and item.get("vence_confirmacion")
                  and "motivo_cancelacion" in item, item)
            r = await c.get(f"/api/v1/turnos/ubicaciones/{esp}/mesa", headers=HA, params={"fecha": str(ft["fecha"])})
            ocups = [o for rec in (r.json().get("recursos", []) if r.status_code == 200 else []) for o in rec["ocupaciones"]]
            oc = next((o for o in ocups if o.get("id_turno") == tp), {})
            check("Mesa del día: el turno trae su confirmación, vencimiento y pide_confirmacion",
                  oc.get("pide_confirmacion") is True and oc.get("confirmacion_pedida_en")
                  and instante(oc.get("vence_confirmacion")) == inicio_z(ft["fecha"], ft["hora_inicio"]) - timedelta(hours=24)
                  and "causa_cancelacion" in oc, (r.status_code, oc))
            ev = await nuevo_evento()
            ra = await nueva_reserva(ev, pedido=True)
            rn = await nueva_reserva(ev, ciudadano=otro)
            r = await c.get(f"/api/v1/agenda/eventos/{ev}/reservas", headers=HA)
            por_id = {x["id_evento_reserva"]: x for x in r.json()} if r.status_code == 200 else {}
            check("reservas del evento (ReservaModal): pide_confirmacion True / False",
                  por_id.get(ra, {}).get("pide_confirmacion") is True and por_id.get(rn, {}).get("pide_confirmacion") is False
                  and por_id.get(ra, {}).get("vence_confirmacion"), por_id.get(ra))

            print("19. Guard de subárea de Agenda en cancelar y confirmar reservas")
            sup = (await sql("""
                SELECT u.id_usuario, a.id_subarea FROM usuarios u
                  JOIN agentes a ON a.id_usuario = u.id_usuario AND a.activo AND a.id_subarea IS NOT NULL
                 WHERE u.id_municipio = :m AND u.nivel_acceso = 2 AND u.activo
                   AND NOT COALESCE(u.debe_cambiar_password, FALSE)
                 ORDER BY u.id_usuario LIMIT 1""", m=MUN))
            otra_sub = (await sql("SELECT s.id_subarea FROM subarea s JOIN area a ON a.id_area = s.id_area "
                                  "WHERE s.activo AND a.id_municipio = :m AND s.id_subarea <> :s "
                                  "ORDER BY s.id_subarea LIMIT 1", m=MUN, s=sup[0]["id_subarea"] if sup else -1))
            check("hay un supervisor con gestión para probar", bool(sup) and bool(otra_sub), (sup, otra_sub))
            if sup and otra_sub:
                HS = {"Authorization": "Bearer " + create_access_token({"sub": str(sup[0]["id_usuario"]), "mun": MUN})}
                ev_ajeno = await nuevo_evento()
                await sql("UPDATE eventos SET id_subarea = :s WHERE id_evento = :e", s=otra_sub[0]["id_subarea"], e=ev_ajeno)
                rj = await nueva_reserva(ev_ajeno)
                r = await c.patch(f"/api/v1/agenda/reservas/{rj}/confirmar", headers=HS)
                check("confirmar una reserva de un evento de otra gestión → 403 y no confirma", r.status_code == 403
                      and (await reserva(rj))["confirmado_en"] is None, (r.status_code, detalle(r)))
                r = await c.patch(f"/api/v1/agenda/reservas/{rj}/cancelar", headers=HS)
                check("cancelarla → 403 y sigue reservada", r.status_code == 403
                      and (await reserva(rj))["codigo"] == "reservada", (r.status_code, detalle(r)))
                # Las otras tres vías del backoffice con el mismo guard (2026-12-09).
                r = await c.patch(f"/api/v1/agenda/reservas/{rj}/asistio", headers=HS)
                check("acreditarla por id → 403 y sigue reservada", r.status_code == 403
                      and (await reserva(rj))["codigo"] == "reservada", (r.status_code, detalle(r)))
                qr_ajeno = f"smoke-scope-{rj}"
                await sql("UPDATE evento_reservas SET qr_codigo = :cod WHERE id_evento_reserva = :i", cod=qr_ajeno, i=rj)
                r = await c.post("/api/v1/agenda/reservas/acreditar-qr", headers=HS, json={"qr_codigo": qr_ajeno})
                check("acreditarla por QR → 403 y sigue reservada", r.status_code == 403
                      and (await reserva(rj))["codigo"] == "reservada", (r.status_code, detalle(r)))
                # Evento ajeno SIN reservas: con el código anterior la reserva se creaba (201).
                ev_ajeno_vacio = await nuevo_evento()
                await sql("UPDATE eventos SET id_subarea = :s WHERE id_evento = :e", s=otra_sub[0]["id_subarea"], e=ev_ajeno_vacio)
                r = await c.post(f"/api/v1/agenda/eventos/{ev_ajeno_vacio}/reservas", headers=HS,
                                 json={"id_ciudadano": VECINO, "origen": "backoffice"})
                if r.status_code == 201:
                    CREADOS["reservas"].append(r.json()["id_evento_reserva"])
                despues = await sql("SELECT COUNT(*) AS n FROM evento_reservas WHERE id_evento = :e", e=ev_ajeno_vacio)
                check("reservar en un evento de otra gestión → 403 y no crea nada", r.status_code == 403
                      and despues[0]["n"] == 0, (r.status_code, detalle(r)))
                ev_propio = await nuevo_evento()
                await sql("UPDATE eventos SET id_subarea = :s WHERE id_evento = :e", s=sup[0]["id_subarea"], e=ev_propio)
                rp = await nueva_reserva(ev_propio)
                r = await c.patch(f"/api/v1/agenda/reservas/{rp}/confirmar", headers=HS)
                check("la de un evento de su gestión sí la confirma", r.status_code == 200
                      and (await reserva(rp))["confirmado_en"] is not None, (r.status_code, detalle(r)))
                r = await c.patch(f"/api/v1/agenda/reservas/{rp}/asistio", headers=HS)
                check("y la acredita", r.status_code == 200 and (await reserva(rp))["codigo"] == "asistio", (r.status_code, detalle(r)))
                ev_propio_vacio = await nuevo_evento()
                await sql("UPDATE eventos SET id_subarea = :s WHERE id_evento = :e", s=sup[0]["id_subarea"], e=ev_propio_vacio)
                r = await c.post(f"/api/v1/agenda/eventos/{ev_propio_vacio}/reservas", headers=HS,
                                 json={"id_ciudadano": VECINO, "origen": "backoffice"})
                if r.status_code == 201:
                    CREADOS["reservas"].append(r.json()["id_evento_reserva"])
                check("y reserva en un evento de su gestión", r.status_code == 201, (r.status_code, detalle(r)))

            print("20. Proceso automático: pedido, último aviso, desistimiento y recordatorio")
            # `ahora` inyectado en días lejanos (1000+), uno por escenario: las ventanas del proceso solo
            # ven lo que crea esta sección (nuevo_turno usa 400-700 días) y los conteos son exactos.
            correo = (await sql("SELECT email FROM ciudadanos WHERE id_ciudadano = :i", i=VECINO))[0]["email"]

            async def correr(ahora: datetime) -> dict:
                """Como el cron: `por_cada_municipio` fija el municipio de la sesión y del contexto (los avisos
                abren su propia sesión y lo heredan de ahí)."""
                async with sesion_municipio(MUN) as db:
                    await fijar_municipio(db, MUN)
                    return await svc_avisos.procesar_confirmaciones(db, MUN, ahora=ahora)

            def base(dias: int, hora: time = time(10, 0)) -> datetime:
                return datetime.combine(hoy_local() + timedelta(days=dias), hora)

            async def turno_en(ini: datetime, **k) -> int:
                SLOTS_USADOS.add((ini.date(), ini.time()))
                return await nuevo_turno(slot=(ini.date(), ini.time()), **k)

            async def pedido_hace(tabla: str, i: int, ahora: datetime, horas: float) -> None:
                col = "id_turno" if tabla == "turnos" else "id_evento_reserva"
                await sql(f"UPDATE {tabla} SET confirmacion_pedida_en = :p WHERE {col} = :i",
                          p=(ahora - timedelta(hours=horas)).replace(tzinfo=TZ_MUNICIPIO), i=i)

            async def evento_en(ini: datetime) -> int:
                ie = (await sql("""
                    INSERT INTO eventos (nombre, fecha, hora_inicio, hora_fin, capacidad_ciudadanos, id_estado_evento,
                                         id_municipio, id_usuario_alta, id_espacio)
                    VALUES ('Smoke confirmación', :f, :hi, :hf, 10, :ee, :m, :u, :e)
                    RETURNING id_evento""", f=ini.date(), hi=ini.time(), hf=(ini + timedelta(hours=2)).time(),
                                 ee=est_ev["activo"], m=MUN, u=admin, e=esp))[0]["id_evento"]
                CREADOS["eventos"].append(ie)
                return ie

            def cta(tipo: str) -> list[str]:
                """URLs de «Confirmar o cancelar» de los correos capturados."""
                import re
                return [u for m in MAILS for u in re.findall(r'href="([^"]+)"', m["html"])
                        if f"/confirmar/{tipo}/" in u and "Confirmar o cancelar" in m["html"]]

            claves = {"pedidos", "segundos", "recordatorios", "desistidos", "fallidos"}

            A = base(1000)
            MAILS.clear()
            PUSH.clear()
            t_ped = await turno_en(A + timedelta(hours=47))
            t_sin = await turno_en(A + timedelta(hours=47, minutes=20), ciudadano=otro)
            r = await correr(A)
            f = await turno(t_ped)
            tok = str(f["token_turno"])
            check("devuelve las cinco claves", claves <= set(r), r)
            check("a 47 h con la cuenta activada: un pedido y queda marcado", r.get("pedidos") == 1
                  and f["confirmacion_pedida_en"] is not None, (r, f["confirmacion_pedida_en"]))
            urls = cta("turno")
            check("un correo con «Confirmar o cancelar» que termina en /confirmar/turno/<token>",
                  [m["to"] for m in MAILS] == [correo] and len(urls) == 1 and urls[0].endswith(f"/confirmar/turno/{tok}"),
                  (urls, [m["subject"] for m in MAILS]))
            av = await avisos("turno", t_ped)
            check("un aviso «Confirmá tu turno» que abre /turnos y dice hasta cuándo", [a["titulo"] for a in av]
                  == ["Confirmá tu turno"] and av[0]["url_destino"] == "/turnos"
                  and "Confirmalo antes del" in av[0]["mensaje"] and "el turno se libera para otro vecino" in av[0]["mensaje"], av)
            check("una notificación «Confirmá tu turno» que abre /turnos", [(p["titulo"], p["c"]) for p in PUSH]
                  == [("Confirmá tu turno", VECINO)], PUSH)
            check("cuenta sin activar: no se le pide", (await turno(t_sin))["confirmacion_pedida_en"] is None
                  and not await avisos("turno", t_sin))
            MAILS.clear()
            r = await correr(A)
            check("repetir la corrida: ningún pedido nuevo (idempotente)", r.get("pedidos") == 0 and not MAILS
                  and len(await avisos("turno", t_ped)) == 1, r)
            if urls:
                tok_link = urls[0].rsplit("/", 1)[-1]
                rr = await c.post(f"/api/v1/turnos/publico/turno/{tok_link}/confirmar", headers=xff())
                check("el código del link confirma el turno real (POST …/confirmar → 200)", rr.status_code == 200
                      and (await turno(t_ped))["confirmado_en"] is not None, (rr.status_code, detalle(rr)))

            B = base(1010)
            MAILS.clear()
            t_seg = await turno_en(B + timedelta(hours=35))
            await pedido_hace("turnos", t_seg, B, 12)
            t_seg_conf = await turno_en(B + timedelta(hours=35, minutes=15), confirmado=True)
            await pedido_hace("turnos", t_seg_conf, B, 12)
            t_tarde = await turno_en(B + timedelta(hours=30))
            r = await correr(B)
            check("a 35 h, con pedido y sin confirmar: un último aviso", r.get("segundos") == 1
                  and (await turno(t_seg))["confirmacion_reiterada_en"] is not None, r)
            check("titulado «Último aviso: confirmá tu turno»", [a["titulo"] for a in await avisos("turno", t_seg)]
                  == ["Último aviso: confirmá tu turno"], await avisos("turno", t_seg))
            # (es para mañana y está confirmado: sí recibe el recordatorio del día anterior)
            check("el confirmado no recibe el último aviso", (await turno(t_seg_conf))["confirmacion_reiterada_en"] is None
                  and not [a for a in await avisos("turno", t_seg_conf) if a["titulo"].startswith("Último aviso")],
                  await avisos("turno", t_seg_conf))
            f = await turno(t_tarde)
            check("un pedido tardío (cuenta activada a 30 h) no recibe el último aviso en la misma pasada",
                  r.get("pedidos") == 1 and f["confirmacion_pedida_en"] is not None
                  and f["confirmacion_reiterada_en"] is None, (r, f["confirmacion_reiterada_en"]))
            r = await correr(B)
            check("repetir la corrida: ningún último aviso nuevo", r.get("segundos") == 0, r)

            Cc = base(1020)
            MAILS.clear()
            t_des = await turno_en(Cc + timedelta(hours=23))
            await pedido_hace("turnos", t_des, Cc, 13)
            t_5h = await turno_en(Cc + timedelta(hours=23, minutes=15))
            await pedido_hace("turnos", t_5h, Cc, 5)
            ir_des = await nueva_reserva(await evento_en(Cc + timedelta(hours=23)))
            await pedido_hace("evento_reservas", ir_des, Cc, 13)
            # Una fila cuyo desistimiento falla con un error de la base (va primero: es la más temprana).
            t_falla = await turno_en(Cc + timedelta(hours=22))
            await pedido_hace("turnos", t_falla, Cc, 13)
            t_pedir = await turno_en(Cc + timedelta(hours=47))
            real_desistir = svc.desistir_turno

            async def desistir_que_falla(db, i, **k):
                if i == t_falla:
                    await db.execute(text("SELECT 1/0"))
                return await real_desistir(db, i, **k)
            desistir_que_falla.__name__ = "desistir_turno"
            svc.desistir_turno = desistir_que_falla
            try:
                r = await correr(Cc)
            finally:
                svc.desistir_turno = real_desistir
            f = await turno(t_des)
            check("pedido hace 13 h, a 23 h: desistido (turno y entrada)", r.get("desistidos") == 2
                  and f["estado"] == "cancelado" and f["causa_cancelacion"] == "sin_confirmar", (r, f["estado"]))
            check("una fila que falla al desistir: queda como estaba, cuenta en fallidos y el resto sigue",
                  r.get("fallidos") == 1 and r.get("error") and (await turno(t_falla))["estado"] == "reservado", r)
            check("y los pasos siguientes corren igual (el pedido de la misma pasada sale)", r.get("pedidos") == 1
                  and (await turno(t_pedir))["confirmacion_pedida_en"] is not None, r)
            check("libera la ocupación espejo", f["ocup_activa"] is False, f["ocup_activa"])
            av = await avisos("turno", t_des)
            check("aviso «Tu turno quedó sin efecto»", [a["titulo"] for a in av] == ["Tu turno quedó sin efecto"]
                  and "No lo confirmaste a tiempo y el lugar se liberó." in av[0]["mensaje"], av)
            fr = await reserva(ir_des)
            check("la entrada: cancelada con causa sin_confirmar y aviso «Tu entrada quedó sin efecto»",
                  fr["codigo"] == "cancelada" and fr["causa_cancelacion"] == "sin_confirmar"
                  and [a["titulo"] for a in await avisos("entrada", ir_des)] == ["Tu entrada quedó sin efecto"], fr)
            av = await avisos("entrada", ir_des)
            check("con concordancia: «No la confirmaste… Si todavía la necesitás…»", av and
                  "No la confirmaste a tiempo y el lugar se liberó. Si todavía la necesitás, podés reservar de nuevo."
                  in av[0]["mensaje"], av)
            check("pedido hace 5 h: no se desiste", (await turno(t_5h))["estado"] == "reservado")

            Dd = base(1030)
            t_rec = await turno_en(Dd + timedelta(hours=23), confirmado=True)
            t_norec = await turno_en(Dd + timedelta(hours=23, minutes=20))
            r = await correr(Dd)
            check("confirmado, mañana, reservado antes de hoy: un recordatorio", r.get("recordatorios") == 1
                  and [a["titulo"] for a in await avisos("turno", t_rec)] == ["Mañana tenés un turno"]
                  and (await turno(t_rec))["recordado_en"] is not None, r)
            check("sin confirmar: sin recordatorio", not await avisos("turno", t_norec)
                  and (await turno(t_norec))["recordado_en"] is None)

            E = base(1040)
            MAILS.clear()
            ir_tok = await nueva_reserva(await evento_en(E + timedelta(hours=47)))
            sin_token = (await reserva(ir_tok))["token_reserva"] is None
            r = await correr(E)
            fr = await reserva(ir_tok)
            urls = cta("entrada")
            check("reserva del backoffice sin código, a 47 h: pedido con código generado", sin_token
                  and r.get("pedidos") == 1 and fr["token_reserva"] is not None
                  and fr["confirmacion_pedida_en"] is not None, (sin_token, r, fr["token_reserva"]))
            check("y el correo lleva a /confirmar/entrada/<código>", len(urls) == 1
                  and urls[0].endswith(f"/confirmar/entrada/{fr['token_reserva']}"), urls)
            av = await avisos("entrada", ir_tok)
            check("aviso «Confirmá tu entrada» que abre /entradas, con «Confirmala» y «la entrada se libera»",
                  [(a["titulo"], a["url_destino"]) for a in av] == [("Confirmá tu entrada", "/entradas")]
                  and "Confirmala antes del" in av[0]["mensaje"]
                  and "la entrada se libera para otro vecino" in av[0]["mensaje"], av)

            # Cuenta sin activar con un pedido ya marcado (los datos demo lo escriben sin mirar la cuenta):
            # ni se desiste ni se le reitera, y no recibe ningún aviso (spec §4.2).
            G = base(1060)
            MAILS.clear()
            PUSH.clear()
            t_sa_des = await turno_en(G + timedelta(hours=23), ciudadano=otro)
            await pedido_hace("turnos", t_sa_des, G, 13)
            ir_sa_des = await nueva_reserva(await evento_en(G + timedelta(hours=23)), ciudadano=otro)
            await pedido_hace("evento_reservas", ir_sa_des, G, 13)
            t_sa_seg = await turno_en(G + timedelta(hours=35), ciudadano=otro)
            await pedido_hace("turnos", t_sa_seg, G, 12)
            r = await correr(G)
            f, fr = await turno(t_sa_des), await reserva(ir_sa_des)
            check("cuenta sin activar, pedido hace 13 h, a 23 h: no se desiste (turno ni entrada)",
                  r.get("desistidos") == 0 and f["estado"] == "reservado" and f["causa_cancelacion"] is None
                  and fr["codigo"] == "reservada" and fr["causa_cancelacion"] is None,
                  (r, f["estado"], fr["codigo"]))
            check("cuenta sin activar, con pedido, a 35 h: no se le reitera", r.get("segundos") == 0
                  and (await turno(t_sa_seg))["confirmacion_reiterada_en"] is None, r)
            check("y no se le crea ningún aviso, correo ni notificación",
                  not await avisos("turno", t_sa_des) and not await avisos("entrada", ir_sa_des)
                  and not await avisos("turno", t_sa_seg) and not MAILS and not PUSH, (MAILS, PUSH))

            Fh = base(1050, time(23, 30))
            MAILS.clear()
            t_noche = await turno_en(Fh + timedelta(hours=47))
            r = await correr(Fh)
            check("a las 23:30: fuera de horario y nada cambia", r.get("fuera_de_horario") is True
                  and all(r.get(k) == 0 for k in claves) and (await turno(t_noche))["confirmacion_pedida_en"] is None
                  and not MAILS, r)
    finally:
        await sql("DELETE FROM ciudadano_aviso WHERE (tipo = 'turno' AND recurso_id = ANY(:t)) "
                  "OR (tipo = 'entrada' AND recurso_id = ANY(:r))", t=CREADOS["turnos"], r=CREADOS["reservas"])
        await sql("DELETE FROM agenda_audit_log WHERE entidad = 'reserva' AND id_entidad = ANY(:i)", i=CREADOS["reservas"])
        await sql("DELETE FROM agenda_audit_log WHERE entidad = 'evento' AND id_entidad = ANY(:i)", i=CREADOS["eventos"])
        # Acreditar una reserva dispara su encuesta (mig 98): se borra antes que la reserva.
        await sql("DELETE FROM encuesta_envio WHERE id_evento_reserva = ANY(:i)", i=CREADOS["reservas"])
        await sql("DELETE FROM evento_reservas WHERE id_evento_reserva = ANY(:i)", i=CREADOS["reservas"])
        await sql("DELETE FROM eventos WHERE id_evento = ANY(:i)", i=CREADOS["eventos"])
        await sql("DELETE FROM turnos WHERE id_turno = ANY(:i)", i=CREADOS["turnos"])
        await sql("DELETE FROM ocupaciones WHERE id_ocupacion = ANY(:i)", i=CREADOS["ocupaciones"])
        quedan = await sql("SELECT (SELECT COUNT(*) FROM turnos WHERE observaciones = 'Smoke confirmación') AS t, "
                           "(SELECT COUNT(*) FROM eventos WHERE nombre = 'Smoke confirmación') AS e")
        print(f"  limpieza: {len(CREADOS['turnos'])} turnos, {len(CREADOS['reservas'])} reservas, "
              f"{len(CREADOS['eventos'])} eventos borrados; quedan {quedan[0]}")

    print(f"\n{sum(RES)} OK · {len(RES) - sum(RES)} FAIL")
    return 0 if all(RES) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
