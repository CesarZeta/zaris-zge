// Tablero «Vecino 360» de Datos (spec Vecino 360 §8.2, fase 4b). Consume /api/v1/bi/vecino360/*.
// El alcance (todo el municipio o la gestión de quien mira) lo impone el servidor (spec §8.1b).
import { useQuery, keepPreviousData } from '@tanstack/react-query'
import { api } from '../../../lib/api'

const BASE = '/api/v1/bi/vecino360'

export type SujetoV360 = 'ciudadano' | 'empresa'
export type TipoV360 = 'reclamo' | 'turno' | 'entrada' | 'tramite'
export type VistaListaV360 = 'mas_interacciones' | 'abiertos_antiguos'
export type OrdenListaV360 = 'nombre' | 'localidad' | 'reclamos' | 'turnos' | 'entradas' | 'tramites' | 'total' | 'abiertos' | 'dias'

export interface FiltrosV360 {
  sujeto: SujetoV360
  tipo?: TipoV360
  localidad?: string
  anio?: number
  meses?: number[]
  desde?: string
  hasta?: string
}

export interface ResumenV360 {
  activos: number
  interacciones: number
  con_abiertos: number
  recurrentes: number
  umbral_recurrencia: number
  respuestas: number
  satisfechos: number
  pct_satisfaccion: number | null
}
export interface PorTipoV360 { tipo: TipoV360; interacciones: number; sujetos: number }
export interface PorCantidadTiposV360 { tipos: number; sujetos: number }
export interface PorLocalidadV360 { clave: string; localidad: string; interacciones: number; sujetos: number }
export interface PorCanalV360 { canal: string; interacciones: number }
export interface EvolucionV360 { mes: string; sujetos: number; interacciones: number }
export interface LocalidadCatalogoV360 { clave: string; localidad: string; sujetos: number }
export interface FilaListaV360 {
  id: number
  nombre: string | null
  localidad: string | null
  reclamos: number
  turnos: number
  entradas: number
  tramites: number
  total: number
  abiertos: number
  dias: number | null
}

export const TIPOS_V360: TipoV360[] = ['reclamo', 'turno', 'entrada', 'tramite']
export const LABEL_TIPO_V360: Record<TipoV360, string> = {
  reclamo: 'Reclamos', turno: 'Turnos', entrada: 'Entradas', tramite: 'Trámites',
}
// Colores por tipo: los del contorno de cada capa en el mapa del inicio (reclamo pizarra,
// trámite marrón) y tonos del DS para turnos y entradas. Sin naranja (es el del brand).
export const COLOR_TIPO_V360: Record<TipoV360, string> = {
  reclamo: '#455a64', turno: '#2f7fd1', entrada: '#1f8a65', tramite: '#8d6e63',
}

export function paramsV360(f: FiltrosV360): Record<string, string | number> {
  const p: Record<string, string | number> = { sujeto: f.sujeto }
  if (f.tipo) p.tipo = f.tipo
  if (f.localidad) p.localidad = f.localidad
  if (f.anio) p.anio = f.anio
  if (f.meses?.length) p.meses = f.meses.join(',')
  if (f.desde) p.desde = f.desde
  if (f.hasta) p.hasta = f.hasta
  return p
}

function useV360<T>(ruta: string, f: FiltrosV360, extra: Record<string, string | number> = {}) {
  const params = { ...paramsV360(f), ...extra }
  return useQuery({
    queryKey: ['bi', 'v360', ruta, params],
    queryFn: () => api.get<T>(`${BASE}${ruta}`, { params }),
    placeholderData: keepPreviousData,
  })
}

export const useResumenV360 = (f: FiltrosV360) => useV360<ResumenV360>('/resumen', f)
export const usePorTipoV360 = (f: FiltrosV360) => useV360<PorTipoV360[]>('/por-tipo', f)
export const usePorCantidadTiposV360 = (f: FiltrosV360) => useV360<PorCantidadTiposV360[]>('/por-cantidad-tipos', f)
export const usePorLocalidadV360 = (f: FiltrosV360) => useV360<PorLocalidadV360[]>('/por-localidad', f)
export const usePorCanalV360 = (f: FiltrosV360) => useV360<PorCanalV360[]>('/por-canal', f)
/** Últimos 12 meses: no sigue al período (como las series del Ejecutivo). */
export const useEvolucionV360 = (f: FiltrosV360) =>
  useV360<EvolucionV360[]>('/evolucion', { ...f, anio: undefined, meses: undefined, desde: undefined, hasta: undefined })

export function useLocalidadesV360(sujeto: SujetoV360) {
  return useQuery({
    queryKey: ['bi', 'v360', 'localidades', sujeto],
    queryFn: () => api.get<LocalidadCatalogoV360[]>(`${BASE}/catalogo/localidades`, { params: { sujeto } }),
    staleTime: 5 * 60_000,
  })
}

/** Tope de la exportación de una lista (el mismo `le` de `limit` en el servidor). */
export const TOPE_EXPORTACION_V360 = 10_000

/** La lista entera (no la página en pantalla), con el mismo orden, para exportarla. */
export async function traerListaCompletaV360(f: FiltrosV360, vista: VistaListaV360,
                                             orden: { campo: OrdenListaV360; dir: 'asc' | 'desc' } | null) {
  const params: Record<string, string | number> = {
    ...paramsV360(f), vista, limit: TOPE_EXPORTACION_V360, offset: 0,
    ...(orden ? { orden: orden.campo, dir: orden.dir } : {}),
  }
  const r = await api.getWithHeaders<FilaListaV360[]>(`${BASE}/lista`, { params })
  return { filas: r.data, total: Number(r.headers.get('X-Total-Count') ?? r.data.length) }
}

export function useListaV360(f: FiltrosV360, vista: VistaListaV360, orden: { campo: OrdenListaV360; dir: 'asc' | 'desc' } | null,
                             pagina: number, porPagina = 20) {
  const params: Record<string, string | number> = {
    ...paramsV360(f), vista, limit: porPagina, offset: pagina * porPagina,
    ...(orden ? { orden: orden.campo, dir: orden.dir } : {}),
  }
  return useQuery({
    queryKey: ['bi', 'v360', 'lista', params],
    queryFn: async () => {
      const r = await api.getWithHeaders<FilaListaV360[]>(`${BASE}/lista`, { params })
      return { filas: r.data, total: Number(r.headers.get('X-Total-Count') ?? r.data.length) }
    },
    placeholderData: keepPreviousData,
  })
}
