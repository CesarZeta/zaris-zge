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

# Estado del reclamo que ve el vecino (mig 112): la auditoría posterior al cierre es interna.
# Mismo criterio que _ESTADO_VECINO de publico_reclamos.py.
_ESTADO_RECLAMO_VECINO = "CASE WHEN r.estado IN ('En auditoría', 'Auditado') THEN 'Resuelto' ELSE r.estado END"

# Colores por estado que ya usa la app del vecino (zaris-vecinos src/lib/turnos.ts y entradas.ts) y,
# en emergencias, el módulo del COM (ESTADO_COLOR). Sin color la chapa cae en un gris ilegible.
# «Desistido» / «Desistida» (mig 149; turnos / entradas, como «Cancelado» / «Cancelada»): cancelado con
# causa `sin_confirmar` (no lo confirmó a tiempo). Se muestra distinto de lo cancelado, con su propio
# color (el gris azulado del «Desistido» de trámites, ResultadoChip.tsx).
_COLOR_DESISTIDO = "'#78909c'"
_DESISTIDO_TURNO = "t.causa_cancelacion = 'sin_confirmar'"
_DESISTIDO_ENTRADA = "er.causa_cancelacion = 'sin_confirmar'"
# Evento suspendido (estado del evento 'cancelado'): sus reservas siguen «reservada»; no está abierta,
# no es «Sin registrar» y se nombra como en la app y la página del correo (2026-12-09).
_SUSPENDIDA_ENTRADA = "(es.codigo = 'reservada' AND ee.codigo = 'cancelado')"
_COLOR_TURNO_VECINO = (f"CASE WHEN {_DESISTIDO_TURNO} THEN {_COLOR_DESISTIDO} ELSE "
                       "CASE t.estado WHEN 'reservado' THEN '#1565c0' WHEN 'llamado' THEN '#f57f17' "
                       "WHEN 'cumplido' THEN '#1f8a65' WHEN 'ausente' THEN '#c62828' "
                       "WHEN 'cancelado' THEN '#616161' END END")
_COLOR_ENTRADA_VECINO = (f"CASE WHEN {_DESISTIDO_ENTRADA} THEN {_COLOR_DESISTIDO} "
                         f"WHEN {_SUSPENDIDA_ENTRADA} THEN '#616161' ELSE "
                         "CASE es.codigo WHEN 'reservada' THEN '#1565c0' WHEN 'asistio' THEN '#1f8a65' "
                         "WHEN 'cancelada' THEN '#616161' END END")
_COLOR_EMERGENCIA = ("CASE est.codigo WHEN 'PENDIENTE' THEN '#c62828' WHEN 'EN_PREPARACION' THEN '#f57f17' "
                     "WHEN 'EN_CAMINO' THEN '#1565c0' WHEN 'EN_SITIO' THEN '#1f8a65' WHEN 'DERIVADO' THEN '#6a1b9a' "
                     "WHEN 'RESUELTO' THEN '#1f8a65' WHEN 'DESESTIMADO' THEN '#616161' END")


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
    # El vecino no ve la auditoría posterior al cierre: para él es «Resuelto» (publico_reclamos.py).
    estado = (_ESTADO_RECLAMO_VECINO if alcance.vista == "vecino" else "r.estado")
    # Al vecino el color lo pone la app con la paleta de sus otras pantallas (formato.ts).
    color = ("CAST(NULL AS text)" if alcance.vista == "vecino" else "er.color")
    sql = f"""
        SELECT 'reclamo' AS tipo, r.id_reclamo AS id, r.nro_reclamo AS numero, tr.nombre AS titulo,
               {estado} AS estado, {color} AS color,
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
          LEFT JOIN estado_reclamo er ON er.nombre = {estado} AND er.activo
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
    # El número del llamador (numero_diario) es el de la sala ese día, no identifica el turno: el
    # vecino no lo ve como número (su pantalla de Turnos tampoco lo muestra); el backoffice sí.
    numero = "CAST(NULL AS text)" if alcance.vista == "vecino" else "t.numero_diario"
    if alcance.vista == "vecino":
        # Como lo muestra hoy la app (zaris-vecinos src/lib/turnos.ts): sin «Sin registrar».
        estado = (f"CASE WHEN {_DESISTIDO_TURNO} THEN 'Desistido' "
                  "ELSE CASE t.estado WHEN 'reservado' THEN 'Reservado' WHEN 'llamado' THEN 'Llamado' "
                  "WHEN 'cumplido' THEN 'Atendido' WHEN 'ausente' THEN 'Ausente' "
                  "WHEN 'cancelado' THEN 'Cancelado' ELSE t.estado END END")
        vencido = "FALSE"
        color_turno = _COLOR_TURNO_VECINO
    else:
        # El backoffice no colorea los demás estados de turnos (lo hace la pantalla); el desistido sí.
        color_turno = f"CASE WHEN {_DESISTIDO_TURNO} THEN {_COLOR_DESISTIDO} END"
        estado = (f"CASE WHEN {vencido} THEN 'Sin registrar' WHEN {_DESISTIDO_TURNO} THEN 'Desistido' "
                  "ELSE CASE t.estado WHEN 'reservado' THEN 'Reservado' WHEN 'llamado' THEN 'Llamado' "
                  "WHEN 'cumplido' THEN 'Cumplido' WHEN 'ausente' THEN 'Ausente' "
                  "WHEN 'cancelado' THEN 'Cancelado' ELSE t.estado END END")
    sql = f"""
        SELECT 'turno' AS tipo, t.id_turno AS id, {numero} AS numero,
               CASE WHEN m.enmascarado THEN 'Turno de Salud' ELSE tp.nombre END AS titulo,
               {estado} AS estado,
               {color_turno} AS color,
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
    vencida = f"es.codigo = 'reservada' AND ev.fecha < :hoy AND NOT {_SUSPENDIDA_ENTRADA}"
    if alcance.vista == "vecino":
        # Como lo muestra hoy la app (zaris-vecinos src/lib/entradas.ts): sin «Sin registrar».
        estado = (f"CASE WHEN {_DESISTIDO_ENTRADA} THEN 'Desistida' WHEN {_SUSPENDIDA_ENTRADA} THEN 'Evento suspendido' "
                  "ELSE CASE es.codigo WHEN 'reservada' THEN 'Reservada' WHEN 'asistio' THEN 'Utilizada' "
                  "WHEN 'cancelada' THEN 'Cancelada' ELSE es.descripcion END END")
        vencida = "FALSE"
        color_entrada = _COLOR_ENTRADA_VECINO
    else:
        color_entrada = f"CASE WHEN {_DESISTIDO_ENTRADA} THEN {_COLOR_DESISTIDO} WHEN {_SUSPENDIDA_ENTRADA} THEN '#616161' END"
        estado = (f"CASE WHEN {vencida} THEN 'Sin registrar' WHEN {_DESISTIDO_ENTRADA} THEN 'Desistida' "
                  f"WHEN {_SUSPENDIDA_ENTRADA} THEN 'Evento suspendido' "
                  "ELSE CASE es.codigo WHEN 'reservada' THEN 'Reservada' WHEN 'asistio' THEN 'Asistió' "
                  "WHEN 'cancelada' THEN 'Cancelada' ELSE es.descripcion END END")
    sql = f"""
        SELECT 'entrada' AS tipo, er.id_evento_reserva AS id, CAST(NULL AS text) AS numero, ev.nombre AS titulo,
               {estado} AS estado,
               {color_entrada} AS color,
               es.codigo = 'reservada' AND ev.fecha >= :hoy AND NOT {_SUSPENDIDA_ENTRADA} AS abierto,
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
          LEFT JOIN estado_evento ee ON ee.id_estado_evento = ev.id_estado_evento
          LEFT JOIN espacios_agenda esp ON esp.id_espacio = ev.id_espacio
          LEFT JOIN subarea s ON s.id_subarea = ev.id_subarea
         WHERE er.activo AND er.id_municipio = :mun AND er.id_ciudadano = :suj
    """
    return sql, {}


def fuente_tramite(alcance: Alcance, sujeto: Sujeto) -> Optional[tuple[str, dict]]:
    clase, _ = sujeto
    vecino = alcance.vista == "vecino"
    if clase == "empresa":
        filtro = "tr.id_empresa_iniciadora = :suj"
    elif vecino:
        # «Míos» del portal: solo lo que inició (el detalle /publico/tramites/{id} es del iniciador).
        filtro = "tr.id_ciudadano_iniciador = :suj"
    else:
        filtro = "(tr.id_ciudadano_iniciador = :suj OR tr.id_ciudadano_representante = :suj)"
    if vecino:
        # Un estado oculto para el iniciador no viaja: el último visible del ledger, o «En trámite»
        # sin color (como _mostrar_estado_visible de publico_tramites.py).
        etiqueta = "CASE WHEN est.oculto_para_iniciador THEN COALESCE(vis.etiqueta, 'En trámite') ELSE est.etiqueta END"
        color = "CASE WHEN est.oculto_para_iniciador THEN vis.color ELSE est.color END"
        visible = """
          LEFT JOIN LATERAL (
                SELECT e2.etiqueta, e2.color FROM tramite_movimiento mv2
                  JOIN tipo_tramite_estado e2 ON e2.id_tipo_tramite_estado = mv2.id_estado_destino
                 WHERE mv2.id_tramite = tr.id_tramite AND mv2.activo
                   AND mv2.tipo IN ('creacion', 'transicion', 'cambio_estado')
                   AND NOT e2.oculto_para_iniciador
                 ORDER BY mv2.orden_secuencial DESC LIMIT 1) vis ON est.oculto_para_iniciador"""
    else:
        etiqueta, color, visible = "est.etiqueta", "est.color", ""
    # El asunto es texto libre interno (lo escribe el agente u otro representante): el vecino ve el tipo,
    # como en /publico/tramites.
    titulo = ("tt.nombre" if vecino
              else "tt.nombre || COALESCE(' — ' || NULLIF(btrim(tr.asunto), ''), '')")
    sql = f"""
        SELECT 'tramite' AS tipo, tr.id_tramite AS id, tr.numero_expediente AS numero,
               {titulo} AS titulo,
               -- El resultado va al lado del estado, como la chapa del expediente («Iniciado · Desistido»).
               {etiqueta} || CASE tr.resultado WHEN 'aprobado' THEN ' · Aprobado' WHEN 'rechazado' THEN ' · Rechazado'
                                                WHEN 'desistido' THEN ' · Desistido' ELSE '' END AS estado,
               {color} AS color,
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
          LEFT JOIN empresas emp ON emp.id_empresa = tr.id_empresa_iniciadora{visible}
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
               est.nombre AS estado, {_COLOR_EMERGENCIA} AS color,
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
