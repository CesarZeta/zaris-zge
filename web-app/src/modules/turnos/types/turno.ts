// mig 105 (colero): reservado -> llamado -> cumplido | ausente; y -> cancelado
export type EstadoTurno = 'reservado' | 'llamado' | 'cumplido' | 'ausente' | 'cancelado'
/** Quién canceló (mig 149). `sin_confirmar` = «Desistido»: la pone el proceso automático. */
export type CausaCancelacion = 'vecino' | 'municipio' | 'sin_confirmar'
/** Lo único que elige el backoffice al cancelar (spec §4.5). */
export type CausaCancelacionBackoffice = 'vecino' | 'municipio'

/** Body de PATCH /turnos/{id}/cancelar y /agenda/reservas/{id}/cancelar. El
 *  motivo es interno: nunca sale al vecino (≤ 500 caracteres). */
export interface CancelarConCausaBody {
  causa: CausaCancelacionBackoffice
  motivo?: string
}

/** Campos de confirmación que trae cada turno, reserva y fila de la Mesa (mig 149). */
export interface CamposConfirmacion {
  confirmacion_pedida_en: string | null
  confirmado_en: string | null
  /** Inicio − 24 h: solo si se pidió y no confirmó. */
  vence_confirmacion: string | null
  causa_cancelacion: CausaCancelacion | null
  /** Interno: solo el backoffice lo ve. */
  motivo_cancelacion: string | null
  /** La cuenta del vecino está activada: se le pide confirmación. false = «No requiere». */
  pide_confirmacion: boolean | null
}

export type ClasePrestacion = 'atencion' | 'reserva_espacio'
export type TipoRecurso = 'agente' | 'espacio'

export interface TipoPrestacion {
  id_tipo_prestacion: number
  nombre: string
  descripcion: string | null
  clase: ClasePrestacion
  duracion_min: number
  tipo_recurso: TipoRecurso | null
  id_agente: number | null
  id_espacio: number | null
  recurso_nombre: string | null
  /** Ubicación donde se atiende (mig 103). Para recurso=espacio es ese espacio. */
  id_espacio_ubicacion: number | null
  ubicacion_nombre: string | null
  id_subarea: number | null
  subarea_nombre: string | null
  id_area: number | null
  area_nombre: string | null
  registra_atencion: boolean
  activo: boolean
}

export interface PrestacionInput {
  nombre: string
  descripcion?: string | null
  clase: ClasePrestacion
  duracion_min: number
  tipo_recurso: TipoRecurso
  id_agente?: number | null
  id_espacio?: number | null
  /** Ubicación donde se atiende. Si el recurso es un espacio y se omite,
   *  el backend usa ese mismo espacio. */
  id_espacio_ubicacion?: number | null
  id_subarea?: number | null
  registra_atencion?: boolean
}

export interface Turno extends CamposConfirmacion {
  id_turno: number
  id_ciudadano: number
  ciudadano_nombre: string | null
  ciudadano_dni: string | null
  id_agente: number | null
  agente_nombre: string | null
  id_espacio: number | null
  espacio_nombre: string | null
  recurso_tipo: 'agente' | 'espacio' | null
  recurso_nombre: string | null
  /** Ubicación donde se atiende, copiada de la prestación al reservar (mig 103). */
  id_espacio_ubicacion: number | null
  ubicacion_nombre: string | null
  id_tipo_prestacion: number
  prestacion_nombre: string | null
  prestacion_clase: string | null
  registra_atencion: boolean | null
  prestacion_id_area: number | null
  prestacion_area_nombre: string | null
  id_ocupacion: number | null
  fecha: string
  hora_inicio: string
  hora_fin: string
  estado: EstadoTurno
  observaciones: string | null
  /** Colero (mig 105): número visible, asignado al primer llamado. */
  numero_diario: string | null
  ultimo_llamado_en: string | null
  ultimo_llamado_puesto: string | null
  cant_llamados: number
  activo: boolean
  id_municipio: number
  id_subarea: number | null
  fecha_alta: string
  fecha_modificacion: string
}

export interface CrearTurnoBody {
  id_ciudadano: number
  id_tipo_prestacion: number
  fecha: string
  hora_inicio: string
  hora_fin?: string
  observaciones?: string | null
  id_subarea?: number | null
}

export interface ReprogramarTurnoBody {
  id_tipo_prestacion?: number
  fecha?: string
  hora_inicio?: string
  hora_fin?: string
  observaciones?: string | null
}

/** Body de PATCH /turnos/{id}/cumplir. Si la prestación registra historia de
 *  atención, `intervencion` es obligatoria (el backend rechaza con 422). */
export interface CumplirTurnoBody {
  observaciones?: string | null
  intervencion?: string | null
  recomendaciones?: string | null
}

/** Una atención registrada al cumplir un turno (historia del ciudadano). */
export interface TurnoAtencion {
  id_turno_atencion: number
  id_turno: number
  id_ciudadano: number
  fecha: string
  prestacion_nombre: string | null
  recurso_nombre: string | null
  /** null con `reservado=true` si el usuario no pasa el guard de historia clínica. */
  intervencion: string | null
  recomendaciones: string | null
  /** El backend ocultó el contenido clínico (solo gestión Salud y nivel 1 lo ven). */
  reservado: boolean
  atendido_por: string | null
  fecha_alta: string
}

/** Una ubicación de atención (espacio con prestaciones o agentes vinculados),
 *  con su gestión (área vía subárea) y los contadores de turnos del día. */
export interface UbicacionTurnos {
  id_espacio: number
  nombre: string
  direccion: string | null
  id_subarea: number | null
  subarea_nombre: string | null
  id_area: number | null
  area_nombre: string | null
  prestaciones: number
  agentes: number
  reservados: number
  llamados: number
  cumplidos: number
  ausentes: number
  cancelados: number
  /** Guardia (mig 106, F4): la ubicación señalada por `id_espacio_guardia`. Sus
   *  "turnos" son las derivaciones pendientes del COM. */
  es_guardia: boolean
  guardia_pendientes: number
}

export interface MesaRango {
  hora_inicio: string
  hora_fin: string
}

/** Los campos de confirmación solo llegan en un turno de ESTA ubicación (si no, null). */
export interface MesaOcupacion extends CamposConfirmacion {
  id_ocupacion: number
  tipo: string // 'turno' | 'evento' | 'ot' | 'bloqueo'
  hora_inicio: string
  hora_fin: string
  motivo: string | null
  id_turno: number | null
  turno_estado: string | null
  ciudadano_nombre: string | null
  prestacion_nombre: string | null
  /** Turno del mismo agente pero en OTRA ubicación: viene enmascarado (solo
   *  el bloque horario) — muestra al agente ocupado sin exponer la otra mesa. */
  de_otra_ubicacion: boolean
}

export interface MesaRecurso {
  tipo: 'espacio' | 'agente'
  id_recurso: number
  nombre: string
  disponibilidad: MesaRango[]
  ocupaciones: MesaOcupacion[]
}

/** Mesa del día de una ubicación: disponibilidad + ocupación por recurso. */
export interface MesaUbicacion {
  id_espacio: number
  nombre: string
  direccion: string | null
  fecha: string
  /** Colero (mig 105): token de la pantalla de sala. Sólo llega a nivel <= 2. */
  token_pantalla: string | null
  recursos: MesaRecurso[]
  /** Guardia (mig 106, F4): la mesa muestra el panel de derivaciones del COM. */
  es_guardia: boolean
}

/* ── Guardia (mig 106, F4): atenciones derivadas desde el COM, sin turno ──── */

export type EstadoAtencionGuardia = 'pendiente' | 'atendida' | 'ausente'

export interface GuardiaAtencion {
  id_emergencia_atencion: number
  id_emergencia_evento: number
  id_espacio_ubicacion: number
  numero_operativo: string
  direccion_evento: string | null
  tipo_nombre: string | null
  subtipo_nombre: string | null
  prioridad_codigo: string | null
  prioridad_color_token: string | null
  estado_evento: string | null
  id_ciudadano: number | null
  /** "Apellido, Nombre" (BUC) o el nombre libre que cargó el COM. */
  paciente_nombre: string | null
  ciudadano_dni: string | null
  motivo_derivacion: string
  estado: EstadoAtencionGuardia
  derivado_en: string
  derivado_por: string | null
  id_agente_atiende: number | null
  agente_atiende_nombre: string | null
  /** null con `reservado=true` salvo que se pida con `contenido` y se pase el guard de historia clínica. */
  intervencion: string | null
  recomendaciones: string | null
  atendido_en: string | null
  fecha_modificacion: string | null
  reservado: boolean
}

export interface GuardiaAtenderBody {
  intervencion: string
  recomendaciones?: string | null
  id_ciudadano?: number | null
  paciente_nombre?: string | null
}

/** Columnas ordenables del listado (espejo de `_ORDEN_TURNOS` en turnos.py). */
export type OrdenTurnos = 'fecha' | 'ciudadano' | 'atiende' | 'prestacion' | 'estado'

export interface ListarTurnosFiltros {
  estado?: EstadoTurno
  id_agente?: number
  id_espacio?: number
  id_espacio_ubicacion?: number
  id_ciudadano?: number
  id_tipo_prestacion?: number
  fecha_desde?: string
  fecha_hasta?: string
  /** Orden por columna: lo resuelve el backend (el listado tiene tope, §23). */
  orden?: OrdenTurnos
  dir?: 'asc' | 'desc'
}

/** Pantalla de sala del colero (mig 105). Respuesta PÚBLICA: sólo número y
 *  "Nombre I." — nunca apellido completo, DNI, prestación ni id de turno. */
export interface PantallaLlamado {
  numero: string | null
  nombre_display: string
  puesto: string | null
  llamado_en: string
}

export interface PantallaColero {
  ubicacion_nombre: string
  fecha: string
  llamando: PantallaLlamado[]
  previos: PantallaLlamado[]
}

/* ── Historia clínica (F5, migs 107/107b) — espejo exacto de HistoriaClinica*Out ── */
export type HistoriaClinicaContexto = 'turno' | 'guardia' | 'mesa' | 'consulta' | 'otro'
export type HistoriaClinicaMotivo =
  'admin' | 'admin_sin_config' | 'salud' | 'nivel' | 'sin_agente' | 'sin_subarea' | 'fuera_salud' | 'sin_config'
  // Super administrador (IT-01 F3): sin motivo declarado / con motivo.
  | 'requiere_motivo' | 'super_admin'

export interface HistoriaClinicaPermiso { puede: boolean; motivo: HistoriaClinicaMotivo }

export interface HistoriaClinicaCiudadano {
  id_ciudadano: number
  apellido: string | null; nombre: string | null
  doc_tipo: string | null; doc_nro: string | null
  fecha_nac: string | null; edad: number | null
  activo: boolean
}

export interface HistoriaClinicaItem {
  origen: 'turno' | 'emergencia'
  id: number
  fecha_hora: string                 // ISO timestamptz
  estado: 'atendida' | 'ausente'
  titulo: string
  gestion_nombre: string | null
  ubicacion_nombre: string | null
  profesional_nombre: string | null
  id_turno: number | null
  id_emergencia_evento: number | null
  numero_operativo: string | null
  motivo_derivacion: string | null
  intervencion: string | null
  recomendaciones: string | null
  registrado_en: string | null
}

export interface HistoriaClinica {
  ciudadano: HistoriaClinicaCiudadano
  total: number; limit: number; offset: number
  items: HistoriaClinicaItem[]
}
