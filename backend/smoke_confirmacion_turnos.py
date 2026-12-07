# -*- coding: utf-8 -*-
"""
Smoke in-process — servicio de confirmación y cancelación de turnos y entradas
(spec docs/superpowers/specs/2026-12-07-confirmacion-turnos-entradas-design.md §4-§6.1, mig 149).

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_confirmacion_turnos.py

SOLO LOCAL. El servicio no manda avisos (los manda quien llama, después del commit); igual se apagan el
correo (modo MOCK) y las notificaciones. Correr con DB_BARRERA=true y con false.
Usa el vecino demo 3 (cuenta activada) y otro con la cuenta sin activar. Cada caso crea su turno o su
reserva con SQL directo, en fechas lejanas, y al final se borra todo lo que el smoke creó.
"""
import asyncio
import os
import random
import sys
from datetime import datetime, time, timedelta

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

from app.core.database import sesion_municipio  # noqa: E402
from app.core.sistema import SesionSistema  # noqa: E402
from app.services import avisos_turnos as svc_avisos  # noqa: E402
from app.services import email as svc_email  # noqa: E402
from app.services import confirmacion_turnos as svc  # noqa: E402
from app.utils.fechas import TZ_MUNICIPIO, ahora_local, hoy_local  # noqa: E402

MAILS: list[dict] = []
PUSH: list[dict] = []


async def _mail(to, subject, body_html, body_text=None, from_override=None):
    MAILS.append({"to": to, "subject": subject})
    return True


async def _push(id_ciudadano, titulo, cuerpo, url="/inicio"):
    PUSH.append({"c": id_ciudadano, "titulo": titulo})
    return 1


svc_email.enviar_mail = _mail
svc_avisos.enviar_push_ciudadano = _push

MUN = 1
VECINO = 3
RES: list[bool] = []
CREADOS = {"turnos": [], "ocupaciones": [], "reservas": [], "eventos": []}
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
    esp = (await sql("SELECT id_espacio FROM espacios_agenda WHERE activo AND id_municipio = :m "
                     "ORDER BY id_espacio LIMIT 1", m=MUN))[0]["id_espacio"]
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
            INSERT INTO turnos (id_ciudadano, id_espacio, id_tipo_prestacion, id_ocupacion, fecha, hora_inicio,
                                hora_fin, estado, observaciones, id_municipio, id_usuario_alta, id_usuario_modificacion,
                                confirmado_en, confirmacion_pedida_en, causa_cancelacion)
            VALUES (:c, :e, :p, :io, :f, :hi, :hf, :est, 'Smoke confirmación', :m, :u, :u,
                    CASE WHEN :conf THEN NOW() END, CASE WHEN :ped THEN NOW() END, :causa)
            RETURNING id_turno""", c=ciudadano, e=esp, p=prest, io=io, f=fecha, hi=hi, hf=hf, est=estado, m=MUN,
                         u=admin, conf=confirmado, ped=pedido, causa=causa))[0]["id_turno"]
        CREADOS["turnos"].append(it)
        return it

    async def turno(i: int) -> dict:
        return (await sql("SELECT t.*, o.activo AS ocup_activa FROM turnos t "
                          "LEFT JOIN ocupaciones o ON o.id_ocupacion = t.id_ocupacion WHERE t.id_turno = :i", i=i))[0]

    async def nuevo_evento(dias: int = 500, estado: str = "activo") -> int:
        ie = (await sql("""
            INSERT INTO eventos (nombre, fecha, hora_inicio, hora_fin, capacidad_ciudadanos, id_estado_evento,
                                 id_municipio, id_usuario_alta, id_espacio)
            VALUES ('Smoke confirmación', :f, '18:00', '20:00', 10, :ee, :m, :u, :e)
            RETURNING id_evento""", f=hoy_local() + timedelta(days=dias), ee=est_ev[estado], m=MUN, u=admin,
                         e=esp))[0]["id_evento"]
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
        ir2 = await nueva_reserva(ev, ciudadano=VECINO)
        check("tras cancelar, el mismo vecino vuelve a reservar (uq_evento_reservas_ciudadano_vigente)", ir2 > 0)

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
    finally:
        await sql("DELETE FROM agenda_audit_log WHERE entidad = 'reserva' AND id_entidad = ANY(:i)", i=CREADOS["reservas"])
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
