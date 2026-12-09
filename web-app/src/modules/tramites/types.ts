export type IniciadorTipo = 'ciudadano' | 'empresa' | 'area_interna'
export type DestinatarioTipo = 'subarea' | 'equipo' | 'agente'
// Marca de resultado del tramite, paralela al estado FSM (mig 74).
export type TramiteResultado = 'pendiente' | 'aprobado' | 'rechazado' | 'desistido'
export type EstadoFirma = 'no_requiere' | 'pendiente' | 'firmado' | 'rechazado'
export type RolIntervencion = 'firma' | 'visado' | 'notificacion'
export type TipoMovimiento =
  | 'creacion' | 'numeracion' | 'pase' | 'toma' | 'liberacion'
  | 'cambio_estado' | 'transicion' | 'adjunto'
  | 'firma_solicitada' | 'firma_realizada' | 'firma_rechazada'
  | 'comentario' | 'relacion' | 'desistido' | 'reapertura'
  | 'aprobacion' | 'resultado'
  | 'archivado_inactividad' | 'purga_binario' | 'aviso_iniciador'
  | 'pedido_iniciador' | 'respuesta_iniciador' | 'pedido_cancelado'  // mig 139

/** Quién actuó (mig 139): el vecino desde el portal también es actor. */
export type ActorTipo = 'agente' | 'ciudadano' | 'sistema'

export type TipoDatoCampo =
  | 'texto' | 'texto_largo' | 'numero' | 'decimal' | 'fecha' | 'fecha_hora'
  | 'booleano' | 'seleccion' | 'seleccion_multiple' | 'direccion'
  | 'ciudadano' | 'empresa' | 'agente' | 'subarea' | 'equipo'
  | 'archivo' | 'moneda'

export interface TipoTramite {
  id_tipo_tramite: number
  codigo: string
  nombre: string
  descripcion: string | null
  prefijo: string
  iniciadores_permitidos: IniciadorTipo[]
  permite_representante: boolean
  icono: string | null
  color: string | null
  id_version_publicada: number | null
}

export interface TipoTramiteCampo {
  id_tipo_tramite_campo: number
  nombre_interno: string
  etiqueta: string
  tipo_dato: TipoDatoCampo
  obligatorio: boolean
  orden: number
  opciones_jsonb: Array<{ valor: string; etiqueta: string }> | null
  validacion_jsonb: Record<string, unknown> | null
  ayuda: string | null
  visible_en_listado: boolean
}

export interface TipoTramiteEstado {
  id_tipo_tramite_estado: number
  codigo: string
  etiqueta: string
  color: string | null
  orden: number
  es_inicial: boolean
  es_final: boolean
  permite_adjuntar: boolean
  permite_comentar: boolean
  // mig 101: el expediente espera al iniciador en este estado (timer de desistimiento)
  espera_iniciador?: boolean
}

export type TipoAccionTransicion = 'aprobar' | 'rechazar' | 'derivar' | 'avanzar' | 'otro'

export interface TipoTramiteTransicion {
  id_tipo_tramite_transicion: number
  id_estado_origen: number
  id_estado_destino: number
  etiqueta_accion: string
  tipo_accion?: TipoAccionTransicion
  orden: number
  requiere_comentario: boolean
  requiere_adjunto: boolean
  notifica_iniciador?: boolean
  mensaje_iniciador?: string | null
  quien_puede_jsonb: {
    subareas?: number[]
    equipos?: number[]
    roles?: string[]
    iniciador?: boolean
  }
  destino_automatico_jsonb: { tipo: DestinatarioTipo; id: number } | null
}

export interface TipoTramiteDocRequerido {
  id_tipo_tramite_documento_requerido: number
  nombre: string
  descripcion: string | null
  obligatorio: boolean
  formatos_permitidos: string[]
  tamano_max_mb: number
  requiere_firma: boolean
  quien_debe_adjuntar: string
  cantidad_max_archivos?: number
  orden: number
  // Solo viene del endpoint admin /versiones/{id}, no del público /tipos/{id}.
  id_tipo_tramite_estado?: number | null
}

export interface TipoTramiteDetalle extends TipoTramite {
  // El backend (GET /tramites/tipos/{id}, TipoTramiteDetalleOut) devuelve
  // `version` solo como metadata de la versión publicada, y la estructura del
  // formulario (campos/estados/transiciones/docs) a NIVEL RAÍZ — no anidada.
  version: {
    id_tipo_tramite_version: number
    version_num: number
    estado: string
    publicada_en: string | null
  } | null
  campos: TipoTramiteCampo[]
  estados: TipoTramiteEstado[]
  transiciones: TipoTramiteTransicion[]
  documentos_requeridos: TipoTramiteDocRequerido[]
}

/* ── Admin del catalogo (CRUD de tipos) ───────────────── */

export type EstadoVersion = 'borrador' | 'publicado' | 'archivado'

export interface VersionAdmin {
  id_tipo_tramite_version: number
  id_tipo_tramite: number
  version_num: number
  estado: EstadoVersion
  publicada_en: string | null
  activo: boolean
  cant_tramites?: number
}

export interface TipoTramiteAdmin {
  id_tipo_tramite: number
  codigo: string
  nombre: string
  descripcion: string | null
  prefijo: string
  iniciadores_permitidos: IniciadorTipo[]
  permite_representante: boolean
  incluye_municipio: boolean
  incluye_anio: boolean
  largo_correlativo: number
  separador: string
  correlativo_reinicia_anual: boolean
  icono: string | null
  color: string | null
  activo: boolean
  es_sistema: boolean
  retencion_nunca_depurar: boolean
  ofrecer_al_vecino: boolean          // mig 139: aparece en la app del vecino
  exige_identidad_validada: boolean   // mig 139: el vecino necesita la identidad validada en ventanilla
  exige_representacion_validada?: boolean // mig 150
  sla_dias: number | null  // mig 101: null = default global (Config → Sistema)
  // mig 104: gestión responsable del tipo. El área no se guarda: la deriva el
  // backend por JOIN subarea → area (fuente única, §27).
  id_subarea: number | null
  subarea_nombre: string | null
  area_nombre: string | null
  id_version_publicada: number | null
  versiones: Array<{
    id_tipo_tramite_version: number
    version_num: number
    estado: EstadoVersion
    publicada_en: string | null
  }>
}

/** Item de la lista de administración de tipos (incluye borradores). */
export interface TipoTramiteAdminListItem {
  id_tipo_tramite: number
  codigo: string
  nombre: string
  prefijo: string
  iniciadores_permitidos: IniciadorTipo[]
  es_sistema: boolean
  id_subarea: number | null       // mig 104
  subarea_nombre: string | null
  area_nombre: string | null
  ofrecer_al_vecino: boolean        // mig 139
  exige_identidad_validada: boolean // mig 139
  exige_representacion_validada?: boolean // mig 150
  id_version_publicada: number | null
  /** Marcado «se ofrece al vecino» pero el portal no lo ofrece: el motivo. */
  portal_motivo_excluido?: string | null
  estado_version: 'publicado' | 'borrador' | 'sin_estados' | 'archivado'
}

export interface TramiteBandejaItem {
  id_tramite: number
  numero_expediente: string
  asunto: string
  tipo_codigo: string
  tipo_nombre: string
  estado_codigo: string
  estado_etiqueta: string
  estado_color: string | null
  iniciador_tipo: IniciadorTipo
  iniciador_nombre: string
  destinatario_actual_tipo: DestinatarioTipo | null
  destinatario_actual_nombre: string | null
  tomado_por_nombre: string | null
  tomado_en: string | null
  fecha_alta: string
  dias_en_estado_actual: number
  pedido_abierto?: boolean     // mig 139: hay un pedido al vecino sin responder
  respuesta_sin_ver?: boolean  // mig 139: el vecino respondió y nadie abrió el detalle
}

export interface TramiteDetalle {
  id_tramite: number
  numero_expediente: string
  asunto: string
  datos_jsonb: Record<string, unknown>
  iniciador_tipo: IniciadorTipo
  iniciador_nombre: string | null
  representante_nombre: string | null
  tipo_codigo: string
  tipo_nombre: string
  tipo_prefijo: string
  id_tipo_tramite_version: number
  version_num: number
  estado_codigo: string
  estado_etiqueta: string
  estado_color: string | null
  resultado: TramiteResultado
  fecha_archivado: string | null   // mig 75: archivado (manual o por inactividad)
  archivado_motivo: 'inactividad' | 'manual' | null  // mig 75
  fecha_entrada_estado_actual: string
  destinatario_actual_tipo: string | null
  destinatario_actual_nombre: string | null
  tomado_por_nombre: string | null
  tomado_en: string | null
  ultimo_movimiento_tipo: string | null
  ultimo_movimiento_comentario: string | null
  ultimo_movimiento_fecha: string | null
  cant_documentos: number
  cant_firmas_pendientes: number
  relaciones: TramiteRelacion[]
  aprobaciones: TramiteAprobacion[]
  pedidos: PedidoTramite[]   // mig 139: pedidos del municipio al vecino
  fecha_alta: string
  id_municipio: number
}

/** Pedido del municipio al vecino iniciador (mig 139). No cambia el estado del trámite. */
export interface PedidoTramite {
  id_tramite_pedido: number
  texto: string
  pide_archivo: boolean
  estado: 'abierto' | 'respondido' | 'cancelado'
  fecha_pedido: string
  agente_pide: string | null
  respuesta_texto: string | null
  fecha_respuesta: string | null
  respuesta_vista_en: string | null
  documentos_respuesta: Array<{
    id_tramite_documento: number
    nombre: string
    nombre_archivo_original: string | null
    fecha_alta: string
    binario_purgado: boolean
  }>
  motivo_cancelacion: string | null
}

export interface TramiteMovimiento {
  id_tramite_movimiento: number
  orden_secuencial: number
  tipo: TipoMovimiento
  comentario: string | null
  origen_jsonb: { tipo: string; id: number; nombre: string } | null
  destino_jsonb: { tipo: string; id: number; nombre: string } | null
  metadata_jsonb: Record<string, unknown> | null
  id_estado_origen: number | null
  id_estado_destino: number | null
  estado_origen_etiqueta: string | null
  estado_destino_etiqueta: string | null
  agente_nombre: string | null
  actor_tipo: ActorTipo
  actor_nombre: string | null
  ip: string | null
  fecha_alta: string
}

export interface TramiteDocumento {
  id_tramite_documento: number
  nombre: string
  nombre_archivo_original?: string
  mime_type: string
  tamano_bytes: number
  hash_sha256?: string
  requiere_firma: boolean
  estado_firma: EstadoFirma
  posicion_orden: number
  binario_purgado?: boolean   // mig 75: TRUE = archivo depurado del bucket (registro conservado)
  agente_subio_nombre?: string
  actor_tipo?: ActorTipo
  actor_nombre?: string | null
  fecha_alta: string
  firmas: TramiteFirma[]
}

export interface TramiteFirma {
  id_tramite_firma: number
  rol_intervencion: RolIntervencion
  orden: number
  /** Forma rica (no la devuelve el endpoint actual GET /documentos). */
  asignado_a?: { tipo: 'agente' | 'subarea' | 'equipo'; id: number; nombre: string }
  /** Forma plana que devuelve el backend hoy. */
  asignado_nombre?: string
  estado: 'pendiente' | 'firmado' | 'rechazado'
  firmante_nombre?: string | null
  firmado_en: string | null
  ip_firma?: string | null
  hash_documento_firmado?: string | null
  motivo_rechazo?: string | null
  rechazado_en?: string | null
}

export interface TransicionPermitida extends TipoTramiteTransicion {
  etiqueta_destino: string
  disponible: boolean
  motivo_no_disponible: string | null
}

export interface TramiteRelacion {
  id_tramite_relacion: number
  id_tramite_relacionado: number
  numero_expediente_relacionado: string
  tipo_relacion: 'asociacion_simple' | 'conjunta' | 'fusion'
  comentario: string | null
  fecha_alta: string
}

export type EstadoAprobacion = 'pendiente' | 'aprobada' | 'rechazada'

// Visado de etapa instanciado en el trámite (shape = AprobacionOut del backend).
export interface TramiteAprobacion {
  id_tramite_aprobacion: number
  id_tipo_tramite_aprobacion_requerida: number
  etiqueta: string
  estado: EstadoAprobacion
  bloqueante: boolean
  comentario: string | null
  resuelto_en: string | null
  resuelto_por_nombre: string | null
  id_tipo_tramite_estado: number
  estado_codigo: string | null
  estado_etiqueta: string | null
  aprobador_tipo: DestinatarioTipo
  aprobador_nombre: string | null
  id_tramite_documento: number | null
}

export interface TransicionesPermitidas {
  estado_actual: TipoTramiteEstado
  tomado_por_mi: boolean
  puedo_operar: boolean
  transiciones: TransicionPermitida[]
}

// Shape exacta que espera el backend (TramiteCreateIn): iniciador anidado +
// `datos` (no `datos_jsonb`). El backend deriva la versión publicada del tipo,
// así que NO se manda id_tipo_tramite_version.
export interface CrearTramiteBody {
  id_tipo_tramite: number
  asunto: string
  iniciador: {
    tipo: IniciadorTipo
    id_ciudadano?: number | null
    id_empresa?: number | null
    id_subarea?: number | null
    id_ciudadano_representante?: number | null
  }
  datos: Record<string, unknown>
}

/** Columnas ordenables de las bandejas (espejo de `_ORDEN_TRAMITES` en tramites.py). */
export type OrdenTramites =
  | 'numero' | 'tipo' | 'estado' | 'iniciador' | 'ubicacion' | 'tomado' | 'fecha' | 'dias'

export const ORDENES_TRAMITES: readonly OrdenTramites[] = [
  'numero', 'tipo', 'estado', 'iniciador', 'ubicacion', 'tomado', 'fecha', 'dias',
]

export interface BandejaParams {
  /** Orden por columna: lo resuelve el backend (la bandeja es paginada, §23). */
  orden?: OrdenTramites
  dir?: 'asc' | 'desc'
  estado_codigo?: string
  id_tipo_tramite?: number
  iniciador_tipo?: string
  iniciador_id?: number
  destinatario_tipo?: DestinatarioTipo
  destinatario_id?: number
  numero?: string
  q?: string
  desde?: string
  hasta?: string
  solo_activos?: boolean
  limit?: number
  offset?: number
}
