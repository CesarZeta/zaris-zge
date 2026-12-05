"""Una subconsulta normalizada por tipo de interacción (spec §4).

Cada fuente devuelve un SELECT con EXACTAMENTE las columnas de `COLUMNAS`, en ese orden, para que
el UNION ALL cierre. Parámetros compartidos por todas: `:suj` (id del ciudadano o de la empresa),
`:mun` y `:hoy`; los del recorte de cada tipo llevan prefijo (`:rec_sub`, `:tur_ag`, …).
Lo que el alcance no deja ver se resuelve en el SQL: el dato no sale de la base.
"""
from __future__ import annotations

from typing import Literal, Optional

from app.services.interacciones.alcance import Alcance

Sujeto = tuple[Literal["ciudadano", "empresa"], int]

COLUMNAS = ("tipo", "id", "numero", "titulo", "estado", "color", "abierto", "sin_registrar", "enmascarado",
            "fecha", "fecha_alta", "fecha_cierre", "gestion", "canal", "calificacion", "id_empresa",
            "empresa_nombre", "lugar", "atiende")

TZ = "'America/Argentina/Buenos_Aires'"


def _calificacion(columna: str, valor: str) -> str:
    """Calificación (1 a 5) de la encuesta respondida de ese asunto, o NULL."""
    return f"""(SELECT resp.clasificacion_inicial FROM encuesta_envio env
                  JOIN encuesta_respuesta resp ON resp.id_envio = env.id_encuesta_envio AND resp.activo
                 WHERE env.{columna} = {valor} AND env.activo
                 ORDER BY resp.fecha_alta DESC LIMIT 1)"""


def fuente_reclamo(alcance: Alcance, sujeto: Sujeto) -> Optional[tuple[str, dict]]:
    clase, _ = sujeto
    filtro = "r.id_ciudadano = :suj" if clase == "ciudadano" else "r.id_empresa = :suj"
    params: dict = {}
    recorte = ""
    if alcance.subarea_reclamos is not None:
        recorte = "AND tr.id_subarea = :rec_sub"
        params["rec_sub"] = alcance.subarea_reclamos
    sql = f"""
        SELECT 'reclamo' AS tipo, r.id_reclamo AS id, r.nro_reclamo AS numero, tr.nombre AS titulo,
               r.estado AS estado, er.color AS color,
               r.estado IN ('Sin asignar', 'En gestión', 'En espera') AS abierto,
               FALSE AS sin_registrar, FALSE AS enmascarado,
               r.fecha_alta AS fecha, r.fecha_alta AS fecha_alta, r.fecha_cierre AS fecha_cierre,
               s.nombre AS gestion, r.canal_origen AS canal,
               {_calificacion("id_reclamo", "r.id_reclamo")} AS calificacion,
               r.id_empresa AS id_empresa, emp.nombre AS empresa_nombre,
               CAST(NULL AS text) AS lugar, CAST(NULL AS text) AS atiende
          FROM reclamos r
          JOIN tipo_reclamo tr ON tr.id_tipo_reclamo = r.id_tipo_reclamo
          LEFT JOIN subarea s ON s.id_subarea = tr.id_subarea
          LEFT JOIN estado_reclamo er ON er.nombre = r.estado AND er.activo
          LEFT JOIN empresas emp ON emp.id_empresa = r.id_empresa
         WHERE r.activo AND r.id_municipio = :mun AND {filtro}
           AND NOT COALESCE(r.es_relevamiento, FALSE) {recorte}
    """
    return sql, params


def fuente_turno(alcance: Alcance, sujeto: Sujeto) -> Optional[tuple[str, dict]]:
    if sujeto[0] != "ciudadano":
        return None
    params: dict = {}
    recorte = ""
    if alcance.scope_turnos is not None:
        # Mismo alcance que el listado de Turnos (turnos.py, _scope_turnos_para_usuario).
        recorte = ("AND (t.id_agente = :tur_ag OR t.id_espacio IN "
                   "(SELECT id_espacio FROM espacios_agenda WHERE id_subarea = :tur_sub AND activo = TRUE))")
        params["tur_ag"] = alcance.scope_turnos["id_agente"]
        params["tur_sub"] = alcance.scope_turnos["id_subarea"]
    if alcance.ve_salud or alcance.id_area_salud is None:
        mascara = "FALSE"
    else:
        # Es de Salud si CUALQUIER vía llega al área: la gestión de la prestación, la de su
        # ubicación (la de historia_clinica, que incluye t.id_espacio) o la cargada en el turno.
        mascara = ("(COALESCE(sp.id_area = :tur_salud, FALSE) OR COALESCE(sub.id_area = :tur_salud, FALSE)"
                   " OR COALESCE(st.id_area = :tur_salud, FALSE))")
        params["tur_salud"] = alcance.id_area_salud
    vencido = "t.estado IN ('reservado', 'llamado') AND t.fecha < :hoy"
    sql = f"""
        SELECT 'turno' AS tipo, t.id_turno AS id, t.numero_diario AS numero,
               CASE WHEN m.enmascarado THEN 'Turno de Salud' ELSE tp.nombre END AS titulo,
               CASE WHEN {vencido} THEN 'Sin registrar'
                    ELSE CASE t.estado WHEN 'reservado' THEN 'Reservado' WHEN 'llamado' THEN 'Llamado'
                                       WHEN 'cumplido' THEN 'Cumplido' WHEN 'ausente' THEN 'Ausente'
                                       WHEN 'cancelado' THEN 'Cancelado' ELSE t.estado END END AS estado,
               CAST(NULL AS text) AS color,
               t.estado IN ('reservado', 'llamado') AND t.fecha >= :hoy AS abierto,
               {vencido} AS sin_registrar, m.enmascarado AS enmascarado,
               (t.fecha + t.hora_inicio) AT TIME ZONE {TZ} AS fecha, t.fecha_alta AS fecha_alta,
               CAST(NULL AS timestamptz) AS fecha_cierre,
               CASE WHEN m.enmascarado THEN NULL ELSE COALESCE(sp.nombre, sub.nombre, st.nombre) END AS gestion,
               t.origen AS canal,
               CASE WHEN m.enmascarado THEN NULL ELSE {_calificacion("id_turno", "t.id_turno")} END AS calificacion,
               CAST(NULL AS integer) AS id_empresa, CAST(NULL AS text) AS empresa_nombre,
               CASE WHEN m.enmascarado THEN NULL ELSE ub.nombre END AS lugar,
               CASE WHEN m.enmascarado THEN NULL
                    WHEN t.id_agente IS NOT NULL THEN ag.apellido || ', ' || ag.nombre
                    ELSE esp.nombre END AS atiende
          FROM turnos t
          JOIN tipo_prestacion tp ON tp.id_tipo_prestacion = t.id_tipo_prestacion
          LEFT JOIN espacios_agenda ub ON ub.id_espacio = COALESCE(t.id_espacio_ubicacion, tp.id_espacio_ubicacion, t.id_espacio)
          LEFT JOIN espacios_agenda esp ON esp.id_espacio = t.id_espacio
          LEFT JOIN agentes ag ON ag.id_agente = t.id_agente
          LEFT JOIN subarea sp ON sp.id_subarea = tp.id_subarea
          LEFT JOIN subarea sub ON sub.id_subarea = ub.id_subarea
          LEFT JOIN subarea st ON st.id_subarea = t.id_subarea
          CROSS JOIN LATERAL (SELECT {mascara} AS enmascarado) m
         WHERE t.activo AND t.id_municipio = :mun AND t.id_ciudadano = :suj {recorte}
    """
    return sql, params


def fuente_entrada(alcance: Alcance, sujeto: Sujeto) -> Optional[tuple[str, dict]]:
    if sujeto[0] != "ciudadano":
        return None
    vencida = "es.codigo = 'reservada' AND ev.fecha < :hoy"
    sql = f"""
        SELECT 'entrada' AS tipo, er.id_evento_reserva AS id, CAST(NULL AS text) AS numero, ev.nombre AS titulo,
               CASE WHEN {vencida} THEN 'Sin registrar'
                    ELSE CASE es.codigo WHEN 'reservada' THEN 'Reservada' WHEN 'asistio' THEN 'Asistió'
                                        WHEN 'cancelada' THEN 'Cancelada' ELSE es.descripcion END END AS estado,
               CAST(NULL AS text) AS color,
               es.codigo = 'reservada' AND ev.fecha >= :hoy AS abierto,
               {vencida} AS sin_registrar, FALSE AS enmascarado,
               (ev.fecha + ev.hora_inicio) AT TIME ZONE {TZ} AS fecha, er.fecha_alta AS fecha_alta,
               CAST(NULL AS timestamptz) AS fecha_cierre,
               s.nombre AS gestion, er.origen AS canal,
               {_calificacion("id_evento_reserva", "er.id_evento_reserva")} AS calificacion,
               CAST(NULL AS integer) AS id_empresa, CAST(NULL AS text) AS empresa_nombre,
               esp.nombre AS lugar, CAST(NULL AS text) AS atiende
          FROM evento_reservas er
          JOIN eventos ev ON ev.id_evento = er.id_evento AND ev.activo
          JOIN estado_reserva es ON es.id_estado_reserva = er.id_estado_reserva
          LEFT JOIN espacios_agenda esp ON esp.id_espacio = ev.id_espacio
          LEFT JOIN subarea s ON s.id_subarea = ev.id_subarea
         WHERE er.activo AND er.id_municipio = :mun AND er.id_ciudadano = :suj
    """
    return sql, {}


def fuente_tramite(alcance: Alcance, sujeto: Sujeto) -> Optional[tuple[str, dict]]:
    clase, _ = sujeto
    filtro = ("(tr.id_ciudadano_iniciador = :suj OR tr.id_ciudadano_representante = :suj)" if clase == "ciudadano"
              else "tr.id_empresa_iniciadora = :suj")
    sql = f"""
        SELECT 'tramite' AS tipo, tr.id_tramite AS id, tr.numero_expediente AS numero,
               tt.nombre || COALESCE(' — ' || NULLIF(btrim(tr.asunto), ''), '') AS titulo,
               -- El resultado va al lado del estado, como la chapa del expediente («Iniciado · Desistido»).
               est.etiqueta || CASE tr.resultado WHEN 'aprobado' THEN ' · Aprobado' WHEN 'rechazado' THEN ' · Rechazado'
                                                 WHEN 'desistido' THEN ' · Desistido' ELSE '' END AS estado,
               est.color AS color,
               tr.fecha_archivado IS NULL AND NOT COALESCE(est.es_final, FALSE) AS abierto,
               FALSE AS sin_registrar, FALSE AS enmascarado,
               tr.fecha_alta AS fecha, tr.fecha_alta AS fecha_alta,
               COALESCE(tr.fecha_archivado,
                        CASE WHEN est.es_final THEN tr.fecha_entrada_estado_actual END) AS fecha_cierre,
               s.nombre AS gestion,
               CASE WHEN EXISTS (SELECT 1 FROM tramite_movimiento mv
                                  WHERE mv.id_tramite = tr.id_tramite AND mv.tipo = 'creacion'
                                    AND mv.id_ciudadano_actor IS NOT NULL)
                    THEN 'portal' ELSE 'atencion_municipal' END AS canal,
               {_calificacion("id_tramite", "tr.id_tramite")} AS calificacion,
               tr.id_empresa_iniciadora AS id_empresa, emp.nombre AS empresa_nombre,
               CAST(NULL AS text) AS lugar, CAST(NULL AS text) AS atiende
          FROM tramite tr
          JOIN tipo_tramite_version v ON v.id_tipo_tramite_version = tr.id_tipo_tramite_version
          JOIN tipo_tramite tt ON tt.id_tipo_tramite = v.id_tipo_tramite
          LEFT JOIN tipo_tramite_estado est ON est.id_tipo_tramite_estado = tr.id_tipo_tramite_estado_actual
          LEFT JOIN subarea s ON s.id_subarea = tr.id_subarea_actual
          LEFT JOIN empresas emp ON emp.id_empresa = tr.id_empresa_iniciadora
         WHERE tr.activo AND tr.id_municipio = :mun AND {filtro}
    """
    return sql, {}


def fuente_emergencia(alcance: Alcance, sujeto: Sujeto) -> Optional[tuple[str, dict]]:
    if sujeto[0] != "ciudadano":
        return None
    params: dict = {}
    recorte = ""
    if alcance.subarea_emergencias is not None:
        recorte = "AND e.id_subarea = :em_sub"
        params["em_sub"] = alcance.subarea_emergencias
    sql = f"""
        SELECT 'emergencia' AS tipo, e.id_emergencia_evento AS id, e.numero_operativo AS numero,
               COALESCE(e.clasificacion_vecino, et.nombre) AS titulo,
               est.nombre AS estado, CAST(NULL AS text) AS color,
               NOT est.es_terminal AS abierto, FALSE AS sin_registrar, FALSE AS enmascarado,
               e.fecha_hora_recepcion AS fecha, e.fecha_alta AS fecha_alta, e.fecha_hora_cierre AS fecha_cierre,
               s.nombre AS gestion, can.codigo AS canal,
               CAST(NULL AS smallint) AS calificacion,
               CAST(NULL AS integer) AS id_empresa, CAST(NULL AS text) AS empresa_nombre,
               CAST(NULL AS text) AS lugar, CAST(NULL AS text) AS atiende
          FROM emergencia_evento e
          JOIN emergencia_estado est ON est.id_emergencia_estado = e.id_estado
          LEFT JOIN emergencia_tipo et ON et.id_emergencia_tipo = e.id_tipo
          LEFT JOIN emergencia_canal_ingreso can ON can.id_emergencia_canal_ingreso = e.id_canal_ingreso
          LEFT JOIN subarea s ON s.id_subarea = e.id_subarea
         WHERE e.activo AND e.id_municipio = :mun AND e.id_ciudadano_buc = :suj {recorte}
    """
    return sql, params


FUENTES = {
    "reclamo": fuente_reclamo,
    "turno": fuente_turno,
    "entrada": fuente_entrada,
    "tramite": fuente_tramite,
    "emergencia": fuente_emergencia,
}
