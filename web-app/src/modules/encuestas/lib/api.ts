import { api } from '../../../lib/api'
import type {
  Circuito,
  DashboardComentarioItem,
  DashboardEvolucionItem,
  DashboardPorAreaItem,
  DashboardPorCircuitoItem,
  DashboardMotivoItem,
  DashboardResumen,
  EncuestaEnvio,
  EncuestaEnvioConRespuesta,
  EncuestaPlantilla,
  EncuestaPlantillaDetalle,
  EncuestaRespuesta,
  RespuestaPendienteContacto,
} from './types'

// Todos los paths cuelgan de /api/v1/admin/encuestas (router con guard JWT, §39).
// Los dashboards exigen nivel <= 2 en el backend (_require_supervisor); el modulo
// gatea la UI igual (ver index.tsx).
const BASE = '/api/v1/admin/encuestas'

/** Columnas ordenables del listado de envíos (espejo de `_ORDEN_ENVIOS` en
 *  encuestas_admin.py). El listado tiene tope: ordena el backend (§23). */
export type OrdenEnvios = 'envio' | 'tipo' | 'referencia' | 'email' | 'estado' | 'enviada' | 'completada' | 'vence'

export interface ParamsEnvios {
  estado?: string
  tipo?: string
  id_plantilla?: number
  orden?: OrdenEnvios
  dir?: 'asc' | 'desc'
  limit?: number
  offset?: number
}

export interface ResumenParams {
  desde?: string // 'YYYY-MM-DD'
  hasta?: string
  id_area?: number
  tipo?: Circuito
}

/** Qué ve la cuenta en Encuestas (spec Vecino 360 §8.1b): todo, o solo los pedidos de contacto
 *  de los reclamos de su gestión (supervisor sin el tilde «Jerárquico»). */
export interface AlcanceEncuestas {
  todo_municipio: boolean
  id_subarea: number | null
  subarea: string | null
}

export const encuestasApi = {
  miAlcance: () => api.get<AlcanceEncuestas>(`${BASE}/mi-alcance`),

  resumen: (p: ResumenParams = {}) =>
    api.get<DashboardResumen>(`${BASE}/dashboard/resumen`, { params: { ...p } }),

  porArea: (p: { desde?: string; hasta?: string; limit?: number; tipo?: Circuito } = {}) =>
    api.get<DashboardPorAreaItem[]>(`${BASE}/dashboard/por-area`, { params: { ...p } }),

  porCircuito: (p: { desde?: string; hasta?: string } = {}) =>
    api.get<DashboardPorCircuitoItem[]>(`${BASE}/dashboard/por-circuito`, { params: { ...p } }),

  motivos: (p: ResumenParams = {}) =>
    api.get<DashboardMotivoItem[]>(`${BASE}/dashboard/motivos`, { params: { ...p } }),

  evolucion: (p: { meses?: number; tipo?: Circuito } = {}) =>
    api.get<DashboardEvolucionItem[]>(`${BASE}/dashboard/evolucion`, { params: { ...p } }),

  comentarios: (p: { clasificacion?: number; limit?: number; offset?: number; tipo?: Circuito } = {}) =>
    api.get<DashboardComentarioItem[]>(`${BASE}/dashboard/comentarios`, { params: { ...p } }),

  // pendientes-contacto SIEMPRE devuelve los no-atendidos (solicita_contacto=TRUE
  // AND atendida=FALSE). No hay flag para incluir atendidos — al atender una, sale
  // de la lista. Por eso no exponemos filtro pendiente/atendido acá.
  pendientesContacto: (p: { limit?: number; offset?: number } = {}) =>
    api.get<RespuestaPendienteContacto[]>(`${BASE}/respuestas/pendientes-contacto`, { params: { ...p } }),

  atender: (idRespuesta: number) =>
    api.patch<EncuestaRespuesta>(`${BASE}/respuestas/${idRespuesta}/atender`),

  /** Página de envíos + total sin paginar (`X-Total-Count`), para avisar el tope. */
  envios: async (p: ParamsEnvios = {}) => {
    const { data, headers } = await api.getWithHeaders<EncuestaEnvio[]>(`${BASE}/envios`, { params: { ...p } })
    return { filas: data, total: Number(headers.get('X-Total-Count') ?? data.length) }
  },

  envioDetalle: (idEnvio: number) =>
    api.get<EncuestaEnvioConRespuesta>(`${BASE}/envios/${idEnvio}`),

  // Catálogo de plantillas (encuestas configuradas). Lectura: cualquier autenticado.
  plantillas: () =>
    api.get<EncuestaPlantilla[]>(`${BASE}/plantillas`),

  plantillaDetalle: (idPlantilla: number) =>
    api.get<EncuestaPlantillaDetalle>(`${BASE}/plantillas/${idPlantilla}`),
}
