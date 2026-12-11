"""
ZARIS API - PORTAL del vecino (home / resumen del autoservicio logueado).

Bajo /api/v1/publico/portal/*. Guard get_current_ciudadano (JWT scope 'publico').

Pensado para la pantalla de inicio del portal del vecino: una sola llamada que
devuelve los conteos de lo que el ciudadano tiene activo (reclamos, turnos,
entradas, trámites), sin pedir cada listado por separado. Todo scopeado al id_ciudadano
del token (nunca de un parámetro).

Mono-tenant (§38): el deploy es de un municipio; no se filtra por municipio acá
(los datos del vecino ya son de este municipio por construcción).
"""
import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_ciudadano
from app.core.database import get_db
from app.core.municipio import municipio_vecino

logger = logging.getLogger("zaris.publico_portal")

router = APIRouter(prefix="/api/v1/publico/portal", tags=["publico-portal"])


@router.get("/mi-resumen")
async def mi_resumen(
    db: AsyncSession = Depends(get_db),
    current: dict = Depends(get_current_ciudadano),
    id_municipio: int = Depends(municipio_vecino),
):
    """
    Conteos del vecino logueado para la home del portal. Un solo round-trip.

    Define "vigente" por dominio:
      - reclamos: activo=TRUE y estado NO final (≠ Resuelto, Cancelado, En auditoría,
        Auditado — la auditoría posterior es interna, mig 112). Los retrabajos de
        una auditoría observada cuentan como cualquier reclamo (F4).
      - turnos:   activo=TRUE y estado='reservado' (cumplido/cancelado no son vigentes).
      - entradas: activo=TRUE y reserva en estado 'reservada' (asistio/cancelada no).
      - emergencias (2026-12-11): el mismo universo que su listado (GET /publico/emergencias/eventos:
        activas, suyas y del municipio del token); vigente = estado no terminal (no RESUELTO ni
        DESESTIMADO). Antes la app las contaba del listado, que trae como mucho 50.
    Devuelve además el total histórico de cada dominio (para "ver todos").
    """
    id_c = current["id_ciudadano"]

    row = (await db.execute(text("""
        SELECT
          -- Reclamos
          -- Mig 112: 'En auditoría'/'Auditado' son cerrados para el vecino.
          (SELECT COUNT(*) FROM reclamos
             WHERE id_ciudadano = :id_c AND activo = TRUE
               AND estado NOT IN ('Resuelto', 'Cancelado', 'En auditoría', 'Auditado')) AS reclamos_vigentes,
          (SELECT COUNT(*) FROM reclamos
             WHERE id_ciudadano = :id_c AND activo = TRUE)             AS reclamos_total,
          -- Turnos
          (SELECT COUNT(*) FROM turnos
             WHERE id_ciudadano = :id_c AND activo = TRUE
               AND estado = 'reservado')                              AS turnos_vigentes,
          (SELECT COUNT(*) FROM turnos
             WHERE id_ciudadano = :id_c AND activo = TRUE)             AS turnos_total,
          -- Entradas (reservas de eventos)
          (SELECT COUNT(*) FROM evento_reservas er
             JOIN estado_reserva es ON es.id_estado_reserva = er.id_estado_reserva
             WHERE er.id_ciudadano = :id_c AND er.activo = TRUE
               AND es.codigo = 'reservada')                           AS entradas_vigentes,
          (SELECT COUNT(*) FROM evento_reservas
             WHERE id_ciudadano = :id_c AND activo = TRUE)             AS entradas_total,
          -- Emergencias: las mismas que su listado (publico_emergencias.listar_mis_emergencias)
          (SELECT COUNT(*) FROM emergencia_evento e
             JOIN emergencia_estado est ON est.id_emergencia_estado = e.id_estado
             WHERE e.id_ciudadano_buc = :id_c AND e.activo AND e.id_municipio = :mun
               AND NOT est.es_terminal)                               AS emergencias_vigentes,
          (SELECT COUNT(*) FROM emergencia_evento e
             WHERE e.id_ciudadano_buc = :id_c AND e.activo AND e.id_municipio = :mun) AS emergencias_total,
          -- Avisos (bandeja mig 99) — badge de la campana
          (SELECT COUNT(*) FROM ciudadano_aviso
             WHERE id_ciudadano = :id_c AND activo = TRUE
               AND leido = FALSE)                                     AS avisos_no_leidos,
          -- Trámites (suyos, de ventanilla o de la app; y los de las empresas activas en las que actúa,
          -- 2026-12-09; el detalle por empresa va aparte, en "empresas"):
          -- vigente = no archivado y estado no final
          (SELECT COUNT(*) FROM tramite t
             JOIN tipo_tramite_estado e ON e.id_tipo_tramite_estado = t.id_tipo_tramite_estado_actual
             WHERE (t.id_ciudadano_iniciador = :id_c OR (t.iniciador_tipo = 'empresa' AND t.id_empresa_iniciadora IN (SELECT ce.id_empresa FROM ciudadano_empresa ce JOIN tipo_representacion tr ON tr.id = ce.id_tipo_representacion AND tr.puede_actuar JOIN empresas em ON em.id_empresa = ce.id_empresa AND em.activo WHERE ce.id_ciudadano = :id_c AND ce.activo))) AND t.activo = TRUE
               AND t.fecha_archivado IS NULL AND e.es_final = FALSE)  AS tramites_vigentes,
          (SELECT COUNT(*) FROM tramite t
             WHERE (t.id_ciudadano_iniciador = :id_c OR (t.iniciador_tipo = 'empresa' AND t.id_empresa_iniciadora IN (SELECT ce.id_empresa FROM ciudadano_empresa ce JOIN tipo_representacion tr ON tr.id = ce.id_tipo_representacion AND tr.puede_actuar JOIN empresas em ON em.id_empresa = ce.id_empresa AND em.activo WHERE ce.id_ciudadano = :id_c AND ce.activo))) AND t.activo = TRUE)        AS tramites_total,
          (SELECT COUNT(*) FROM tramite_pedido_iniciador p
             JOIN tramite t ON t.id_tramite = p.id_tramite
             WHERE (t.id_ciudadano_iniciador = :id_c OR (t.iniciador_tipo = 'empresa' AND t.id_empresa_iniciadora IN (SELECT ce.id_empresa FROM ciudadano_empresa ce JOIN tipo_representacion tr ON tr.id = ce.id_tipo_representacion AND tr.puede_actuar JOIN empresas em ON em.id_empresa = ce.id_empresa AND em.activo WHERE ce.id_ciudadano = :id_c AND ce.activo))) AND t.activo = TRUE
               AND p.estado = 'abierto' AND p.activo = TRUE)          AS tramites_pedidos_abiertos
    """), {"id_c": id_c, "mun": id_municipio})).fetchone()

    # Detalle por empresa (2026-12-10): el inicio dice de qué empresa es un pedido y lleva a esa empresa,
    # porque «Mis trámites» abre en los propios. Mismo criterio que arriba: empresas activas donde actúa.
    empresas = (await db.execute(text("""
        SELECT em.id_empresa, em.nombre,
               (SELECT COUNT(*) FROM tramite t
                  JOIN tipo_tramite_estado e ON e.id_tipo_tramite_estado = t.id_tipo_tramite_estado_actual
                 WHERE t.iniciador_tipo = 'empresa' AND t.id_empresa_iniciadora = em.id_empresa AND t.activo
                   AND t.fecha_archivado IS NULL AND e.es_final = FALSE) AS vigentes,
               (SELECT COUNT(*) FROM tramite_pedido_iniciador p
                  JOIN tramite t ON t.id_tramite = p.id_tramite
                 WHERE t.iniciador_tipo = 'empresa' AND t.id_empresa_iniciadora = em.id_empresa AND t.activo
                   AND p.estado = 'abierto' AND p.activo) AS pedidos_abiertos
          FROM ciudadano_empresa ce
          JOIN tipo_representacion tr ON tr.id = ce.id_tipo_representacion AND tr.puede_actuar
          JOIN empresas em ON em.id_empresa = ce.id_empresa AND em.activo
         WHERE ce.id_ciudadano = :id_c AND ce.activo
         ORDER BY em.nombre
    """), {"id_c": id_c})).mappings().all()

    return {
        "ciudadano": {
            "id_ciudadano": id_c,
            "nombre": current.get("nombre"),
            "apellido": current.get("apellido"),
        },
        "reclamos": {"vigentes": row.reclamos_vigentes, "total": row.reclamos_total},
        "turnos":   {"vigentes": row.turnos_vigentes,   "total": row.turnos_total},
        "entradas": {"vigentes": row.entradas_vigentes, "total": row.entradas_total},
        "emergencias": {"vigentes": row.emergencias_vigentes, "total": row.emergencias_total},
        "avisos":   {"no_leidos": row.avisos_no_leidos},
        "tramites": {"vigentes": row.tramites_vigentes, "total": row.tramites_total,
                     "pedidos_abiertos": row.tramites_pedidos_abiertos,
                     "empresas": [dict(e) for e in empresas]},
    }
