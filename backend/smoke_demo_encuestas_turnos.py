# -*- coding: utf-8 -*-
"""
Smoke — encuestas de turnos demo atrasadas (plan KPI de gestión, Task 1).

Desde el cron diario (2026-10-21) los turnos demo se reservan por adelantado y los completa
`avanzar_pendientes_atencion` el mismo día: la encuesta «todavía no salió» y nadie la creaba
después. `completar_encuestas_turnos` la crea cuando ya pasó un día de la atención.

    cd backend
    $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_demo_encuestas_turnos.py

SOLO LOCAL. Todo corre en una transacción que se revierte: no deja nada escrito.
"""
import asyncio
import os
import random
import sys
from datetime import datetime, timedelta, timezone

os.environ.setdefault("ENV_FILE", ".env.local")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from sqlalchemy import text  # noqa: E402

from app.core.config import settings  # noqa: E402

if "zaris_dev" not in settings.ASYNC_DATABASE_URI:
    sys.exit("ABORT: este smoke es SOLO LOCAL (la DB configurada no es zaris_dev).")

from app.core.sistema import SesionSistema  # noqa: E402
from app.services import demo_atencion  # noqa: E402
from app.services.demo_atencion import completar_encuestas_turnos  # noqa: E402

RES: list[bool] = []


def check(nombre: str, ok, detalle="") -> None:
    RES.append(bool(ok))
    print(f"  {'OK  ' if ok else 'FAIL'} {nombre}{(' — ' + str(detalle)[:400]) if not ok else ''}")


async def main() -> None:
    ahora = datetime.now(timezone.utc)
    async with SesionSistema() as db:
        try:
            cat = await demo_atencion._cargar_catalogos(db, random.Random(1))
            uid = cat.uid
            check("hay plantilla de turnos", cat.id_plantilla_turnos is not None)
            # Dos turnos demo cumplidos del municipio demo, sin tocar su historia salvo la encuesta.
            filas = (await db.execute(text("""
                SELECT t.id_turno FROM turnos t
                 WHERE t.activo AND t.estado = 'cumplido' AND t.id_usuario_alta = :uid AND t.id_municipio = :mun
                 ORDER BY t.fecha DESC, t.id_turno DESC LIMIT 40"""), {"uid": uid, "mun": cat.id_municipio})).scalars().all()
            # El «viejo» es uno al que el sorteo le da encuesta: así se ejercita el camino que la crea.
            con_encuesta = [i for i in filas if random.Random(i).random() < 0.85]
            check("hay turnos demo cumplidos en local", len(filas) >= 2 and con_encuesta, len(filas))
            viejo = con_encuesta[0]
            reciente = next(i for i in filas if i != viejo)
            await db.execute(text("""
                DELETE FROM encuesta_respuesta WHERE id_envio IN (
                    SELECT id_encuesta_envio FROM encuesta_envio WHERE id_turno = ANY(:ids))"""), {"ids": [viejo, reciente]})
            await db.execute(text("DELETE FROM encuesta_envio WHERE id_turno = ANY(:ids)"), {"ids": [viejo, reciente]})
            await db.execute(text("""
                UPDATE turnos SET fecha = (:hoy)::date - 3, fecha_modificacion = :fm WHERE id_turno = :id"""),
                {"hoy": ahora.date(), "fm": ahora - timedelta(days=3), "id": viejo})
            await db.execute(text("""
                UPDATE turnos SET fecha = (:hoy)::date, fecha_modificacion = :fm WHERE id_turno = :id"""),
                {"hoy": ahora.date(), "fm": ahora - timedelta(hours=2), "id": reciente})
            max_antes = (await db.execute(text("SELECT COALESCE(MAX(id_encuesta_envio), 0) FROM encuesta_envio"))).scalar()

            print("1. Primera corrida")
            n1 = await completar_encuestas_turnos(db, cat, uid, ahora)
            espera_viejo = 1 if random.Random(viejo).random() < 0.85 else 0
            check("cuenta al menos la del turno de prueba", n1 >= 1 and espera_viejo == 1, (n1, espera_viejo))
            n_viejo = (await db.execute(text(
                "SELECT COUNT(*) FROM encuesta_envio WHERE id_turno = :id AND activo"), {"id": viejo})).scalar()
            check("turno de hace 3 días: encuesta según el sorteo con semilla en su id", n_viejo == espera_viejo,
                  (n_viejo, espera_viejo))
            n_rec = (await db.execute(text(
                "SELECT COUNT(*) FROM encuesta_envio WHERE id_turno = :id AND activo"), {"id": reciente})).scalar()
            check("turno atendido hace 2 h: todavía sin encuesta", n_rec == 0, n_rec)
            pend = (await db.execute(text(
                "SELECT COUNT(*) FROM encuesta_envio WHERE id_encuesta_envio > :m AND estado = 'pendiente'"),
                {"m": max_antes})).scalar()
            check("ninguna encuesta nueva queda pendiente", pend == 0, pend)
            fuera = (await db.execute(text("""
                SELECT COUNT(*) FROM encuesta_envio e JOIN turnos t ON t.id_turno = e.id_turno
                 WHERE e.id_encuesta_envio > :m AND (t.id_usuario_alta <> :uid OR t.estado <> 'cumplido'
                       OR t.fecha < (:hoy)::date - 60)"""), {"m": max_antes, "uid": uid, "hoy": ahora.date()})).scalar()
            check("solo turnos demo cumplidos de los últimos 60 días", fuera == 0, fuera)

            print("2. Segunda corrida (idempotente)")
            n2 = await completar_encuestas_turnos(db, cat, uid, ahora)
            check("la segunda corrida no crea nada", n2 == 0, n2)

            print("3. Sorteo con semilla en el id")
            ids = range(500_000, 500_200)
            a = [random.Random(i).random() < 0.85 for i in ids]
            b = [random.Random(i).random() < 0.85 for i in ids]
            check("misma decisión en dos corridas", a == b)
            check("entre 78 y 92 % recibe encuesta", 156 <= sum(a) <= 184, sum(a))
        finally:
            await db.rollback()

    print(f"\n{sum(RES)}/{len(RES)} OK")
    sys.exit(0 if all(RES) else 1)


if __name__ == "__main__":
    asyncio.run(main())
