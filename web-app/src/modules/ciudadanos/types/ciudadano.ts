// Tipos del modulo Ciudadanos (BUC). Mirror de backend/app/schemas/buc.py.

export type DocTipo = 'DNI' | 'PASAPORTE'
export type Sexo = 'HOMBRE' | 'MUJER' | 'OTROS'

export interface Nacionalidad {
  id: number
  pais: string
  region: string
}

export interface TipoRepresentacion {
  id: number
  tipo: string
  descripcion: string
}

export interface Actividad {
  id: number
  codigo_clae: number
  descripcion: string
  categoria_tasa: string
}

export interface Ciudadano {
  id_ciudadano: number
  fecha_alta: string
  doc_tipo: DocTipo
  doc_nro: string
  cuil: string
  nombre: string
  apellido: string
  sexo: Sexo
  fecha_nac: string
  id_nacionalidad: number
  ren_chk: boolean
  calle: string | null
  altura: string | null
  localidad: string | null
  provincia: string | null
  latitud: number | null
  longitud: number | null
  telefono: string
  email: string
  email_chk: boolean
  emp_chk: boolean
  /** Mig 110: funcionario del municipio → habilita «Crear cuenta aplicación ZARIS». */
  es_funcionario: boolean
  observaciones: string | null
  fecha_modif: string | null
  activo: boolean
  modificado_por: number | null
}

// ── Cuentas del ciudadano (mig 110, planes/PLAN_CUENTAS_FUNCIONARIO.md) ──
export type EstadoCuentaVecino = 'sin_cuenta' | 'pendiente' | 'activa' | 'baja'

export interface CuentasCiudadano {
  /** `ficha_demo`: DNI de prueba (mig 118), nunca tiene cuenta de App Vecinos. Opcional
   *  porque un backend anterior al 2026-10-22 no lo manda. */
  vecino: {
    estado: EstadoCuentaVecino
    email: string | null
    ficha_demo?: boolean
    /** Baja de la cuenta del portal (mig 152): cuándo y quién la dio. */
    baja_en?: string | null
    baja_origen?: 'vecino' | 'municipio' | null
    baja_por?: string | null
  }
  zaris: {
    id_usuario: number
    username: string
    nivel_acceso: number
    activo: boolean
    debe_cambiar_password: boolean
  } | null
  /** Identidad validada en una ventanilla del municipio (mig 139). null = sin validar. */
  identidad_validada?: IdentidadValidada | null
}

export interface IdentidadValidada {
  fecha: string
  agente_nombre: string | null
}

/** Lo que la ficha no tiene y la cuenta ZARIS necesita. Viaja dentro del POST/PUT de la
 *  ficha (`cuenta_zaris`) cuando el tilde «funcionario» está puesto y aún no tiene cuenta. */
export interface CuentaZarisIn {
  nivel_acceso: number
  id_subarea: number
  username: string
}

export interface SubareaHit {
  id_subarea: number
  nombre: string
  area_nombre: string | null
}

export interface CiudadanoConNacionalidad extends Ciudadano {
  nacionalidad: Nacionalidad | null
}

export interface CiudadanoCreate {
  doc_tipo: DocTipo
  doc_nro: string
  cuil: string
  nombre: string
  apellido: string
  sexo: Sexo
  fecha_nac: string
  id_nacionalidad: number
  calle?: string | null
  altura?: string | null
  localidad?: string | null
  provincia?: string | null
  latitud?: number | null
  longitud?: number | null
  telefono: string
  email: string
  emp_chk?: boolean
  es_funcionario?: boolean
  /** Solo con es_funcionario y sin cuenta ZARIS todavía: el guardado la crea (solo admin). */
  cuenta_zaris?: CuentaZarisIn | null
  observaciones?: string | null
}

export type CiudadanoUpdate = Partial<CiudadanoCreate> & {
  modificado_por?: number | null
}

export interface VerificarDuplicadoResp {
  existe: boolean
  id?: number
  nombre?: string
  cuil?: string
}

export interface EmpresaVinculada {
  id_relacion: number
  id_empresa: number
  cuit: string
  nombre: string
  telefono: string
  email: string
  calle: string | null
  localidad: string | null
  provincia: string | null
  id_actividad: number
  tipo_representacion: string | null
  id_tipo_representacion: number
  /** El tipo de representación actúa en nombre de la empresa en el portal (mig 150). */
  puede_actuar?: boolean
  validacion?: { fecha: string; agente_nombre: string | null; documento_presentado: string } | null
}

export interface EmpresaCreate {
  cuit: string
  nombre: string
  id_actividad: number
  calle?: string | null
  altura?: string | null
  localidad?: string | null
  provincia?: string | null
  latitud?: number | null
  longitud?: number | null
  telefono: string
  email: string
  observaciones?: string | null
  // Toda empresa nace con su vecino representante (BUC §2): el backend crea
  // empresa + vínculo ciudadano_empresa en una sola transacción.
  id_ciudadano: number
  id_tipo_representacion: number
}

export interface CiudadanoEmpresaCreate {
  id_ciudadano: number
  id_empresa: number
  id_tipo_representacion: number
}

/** Lo que el vecino tiene en curso y qué le pasa con la baja de su cuenta del portal (mig 152). */
export interface AbiertoVecino {
  turnos: { id_turno: number; fecha: string; hora_inicio: string; prestacion: string | null }[]
  entradas: { id_evento_reserva: number; fecha: string; hora_inicio: string; evento: string }[]
  reclamos: { id_reclamo: number; nro_reclamo: string | null; estado: string }[]
  tramites: { id_tramite: number; numero_expediente: string; estado: string | null }[]
  empresas: { id_empresa: number; nombre: string }[]
}
