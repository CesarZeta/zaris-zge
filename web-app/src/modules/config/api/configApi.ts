import { api } from '../../../lib/api'
import type {
  ModuloCambio,
  ModuloCatalogo,
  OverrideIn,
  UsuarioLite,
  UsuarioModulosResponse,
} from '../types/config'

const PERMS = '/api/v1/admin/permisos'
const ADMIN = '/api/v1/admin'

// Catalogo de modulos
export const listarModulos = () =>
  api.get<ModuloCatalogo[]>(`${PERMS}/modulos`)

export const actualizarModulo = (codigo: string, cambio: ModuloCambio) =>
  api.put<ModuloCatalogo>(`${PERMS}/modulos/${encodeURIComponent(codigo)}`, cambio)

// Permisos por usuario.
// El handler genérico de admin_tablas (GET /{tabla}) devuelve todos los usuarios
// activos sin paginar — no acepta limit/offset, así que no los mandamos.
export const listarUsuarios = () =>
  api.get<UsuarioLite[]>(`${ADMIN}/usuarios`)

export const verPermisosUsuario = (id_usuario: number) =>
  api.get<UsuarioModulosResponse>(`${PERMS}/usuarios/${id_usuario}/modulos`)

export const setPermisosUsuario = (id_usuario: number, overrides: OverrideIn[]) =>
  api.put<UsuarioModulosResponse>(`${PERMS}/usuarios/${id_usuario}/modulos`, { overrides })

// Identidad del topbar (nombre app + logo/nombre municipio)
const IDENTIDAD = '/api/v1/config/identidad'

export interface IdentidadValues {
  // `app_nombre` ('GESTIÓN ESTADO') es interno del producto — el backend lo
  // devuelve por compat con el shell vanilla pero NO es editable (§14). Por eso
  // no figura en IdentidadUpdate: el PUT lo ignoraría.
  app_nombre: string
  municipio_nombre: string
  municipio_logo_url: string
  // Marca de la App Vecinos (PWA): texto de bienvenida + colores hex #RRGGBB
  // ('' = sin definir, la PWA usa sus defaults). Unificados acá desde Sistema.
  municipio_descripcion: string
  municipio_color_primary: string
  municipio_color_accent: string
  // Slug (codigo_corto) del municipio del deploy. Solo lectura — sirve para
  // previsualizar las URLs públicas del municipio (alta de vecinos, §38).
  municipio_slug: string | null
  // URL pública de la App Vecinos (settings.APP_VECINOS_FRONTEND_URL). Solo
  // lectura; la muestra «Mi perfil» con QR. Opcional: backend viejo no la manda.
  app_vecinos_url?: string
  // Redes sociales del municipio: todas las redes, '' = no la tiene (backend/app/services/redes.py).
  // Opcional: un backend viejo no las manda.
  redes?: Record<string, string>
}

/** Redes que se pueden cargar, en el orden de la tarjeta del portal. La lista y la validación de cada
 *  dominio viven en el backend (services/redes.py); acá solo etiqueta y ejemplo. */
export const REDES_MUNICIPIO = [
  { codigo: 'instagram', etiqueta: 'Instagram', ejemplo: 'https://www.instagram.com/municipio' },
  { codigo: 'facebook', etiqueta: 'Facebook', ejemplo: 'https://www.facebook.com/municipio' },
  { codigo: 'x', etiqueta: 'X', ejemplo: 'https://x.com/municipio' },
  { codigo: 'youtube', etiqueta: 'YouTube', ejemplo: 'https://www.youtube.com/@municipio' },
  { codigo: 'tiktok', etiqueta: 'TikTok', ejemplo: 'https://www.tiktok.com/@municipio' },
  { codigo: 'linkedin', etiqueta: 'LinkedIn', ejemplo: 'https://www.linkedin.com/company/municipio' },
  { codigo: 'whatsapp', etiqueta: 'WhatsApp', ejemplo: 'https://wa.me/5491100000000' },
  { codigo: 'web', etiqueta: 'Sitio web', ejemplo: 'https://www.municipio.gob.ar' },
] as const

export interface IdentidadUpdate {
  municipio_nombre?: string
  municipio_logo_url?: string
  municipio_descripcion?: string
  municipio_color_primary?: string
  municipio_color_accent?: string
  /** {codigo: url}; '' quita la red. Las que no vienen no se tocan. */
  redes?: Record<string, string>
}

export interface LogoUploadResponse {
  upload_url: string
  public_url: string
  path: string
  bucket: string
}

// Se lee la identidad del municipio de la request (`/actual`): es el mismo en el que guarda el PUT.
// La pública resuelve por la dirección y, para el super administrador (IT-01 F3), mostraría otro.
export const getIdentidad = () => api.get<IdentidadValues>(`${IDENTIDAD}/actual`)

export const updateIdentidad = (payload: IdentidadUpdate) =>
  api.put<IdentidadValues>(IDENTIDAD, payload)

export const crearLogoUploadUrl = (mime_type: string, tamano_bytes: number) =>
  api.post<LogoUploadResponse>(`${IDENTIDAD}/logo-upload-url`, { mime_type, tamano_bytes })

// Parámetros del sistema (tabla key/value configuracion_general).
// Reusa el handler genérico de admin_tablas: GET lista todas las filas,
// PUT /{id_config} actualiza las columnas editables (acá solo `valor`).
export interface ConfigParam {
  id_config: number
  clave: string
  valor: string
  tipo: string
  descripcion: string | null
  activo: boolean
}

export const listarConfigGeneral = () =>
  api.get<ConfigParam[]>(`${ADMIN}/configuracion_general`)

export const actualizarConfigParam = (id_config: number, valor: string) =>
  api.put<ConfigParam>(`${ADMIN}/configuracion_general/${id_config}`, { valor })

// Una clave que el municipio todavía no tiene (municipio nuevo o vaciado) se crea al guardarla.
export const crearConfigParam = (clave: string, valor: string, tipo: string) =>
  api.post<ConfigParam>(`${ADMIN}/configuracion_general`, { clave, valor, tipo, descripcion: clave, activo: true })

/* ── Parámetros globales: solo el super administrador (IT-01 F3) ── */
export interface ConfigGlobal {
  id_config: number
  clave: string
  valor: string | null
  tipo: string | null
  descripcion: string | null
}

export const listarConfigGlobal = () => api.get<ConfigGlobal[]>('/api/v1/super/config-global')

export const actualizarConfigGlobal = (id_config: number, valor: string) =>
  api.put<ConfigGlobal>(`/api/v1/super/config-global/${id_config}`, { valor })

// Aviso de privacidad del municipio (Ley 25.326, mig 152). Solo administradores. Guardar crea una versión
// nueva; la vigente es la última. El texto lleva el marcador {municipio}.
const PRIVACIDAD = '/api/v1/config/privacidad'

export interface PrivacidadVersion {
  id_version: number | null
  resumen: string
  texto: string
  vigente_desde: string | null
}

export interface PrivacidadEstado {
  vigente: PrivacidadVersion
  municipio_nombre: string
  versiones: { id_version: number; fecha_alta: string; usuario: string | null }[]
}

export const leerPrivacidad = () => api.get<PrivacidadEstado>(PRIVACIDAD)

export const verVersionPrivacidad = (id: number) => api.get<PrivacidadVersion>(`${PRIVACIDAD}/${id}`)

export const guardarPrivacidad = (body: { resumen: string; texto: string }) =>
  api.post<PrivacidadEstado>(PRIVACIDAD, body)
