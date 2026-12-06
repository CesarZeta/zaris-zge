// Tableros de Trámites en Datos (spec 2026-12-06-tablero-tramites). Consume /api/v1/bi/tramites/*.
// El alcance (todo el municipio o la gestión de quien mira) lo impone el servidor.
import { useQuery, keepPreviousData } from '@tanstack/react-query'
import { api } from '../../../lib/api'
import type {
  BiFiltros, Comparativo, EjAltasCierresItem, EjEvolucionItem, EjMatriz, EjSatCierreItem, EjScore, EjTopTipo,
  HistogramaDinamico, ItemTemporal,
} from './types'

const BASE = '/api/v1/bi/tramites'

export type IniciadorTr = 'ciudadano' | 'empresa' | 'area_interna'
export type CanalTr = 'portal' | 'ventanilla'
export type SituacionTr = 'en_municipio' | 'espera_vecino' | 'aprobado' | 'rechazado' | 'desistido' | 'sin_resultado' | 'archivado'

/** Filtros de los tableros de trámites. Reusa los de período, área y gestión (`id_subarea`) de BiFiltros. */
export interface FiltrosTr extends Pick<BiFiltros, 'desde' | 'hasta' | 'anio' | 'meses' | 'id_area' | 'id_subarea'> {
  id_tipo_tramite?: number
  iniciador?: IniciadorTr
  canal?: CanalTr
  situacion?: SituacionTr
}

export const SITUACIONES: SituacionTr[] = ['en_municipio', 'espera_vecino', 'aprobado', 'rechazado', 'desistido', 'sin_resultado', 'archivado']
export const LABEL_SITUACION: Record<string, string> = {
  en_municipio: 'En curso — en el municipio',
  espera_vecino: 'En curso — esperando al vecino',
  aprobado: 'Aprobado',
  rechazado: 'Rechazado',
  desistido: 'Desistido',
  sin_resultado: 'Terminado sin resultado',
  archivado: 'Archivado por inactividad',
}
// Sin naranja (es el del brand, CLAUDE.md §4).
export const COLOR_SITUACION: Record<string, string> = {
  en_municipio: '#29b6f6',
  espera_vecino: '#fbc02d',
  aprobado: '#1f8a65',
  rechazado: '#cf2d56',
  desistido: '#8d6e63',
  sin_resultado: '#9e9e9e',
  archivado: '#6a1b9a',
}
export const LABEL_INICIADOR: Record<string, string> = { ciudadano: 'Vecino', empresa: 'Empresa', area_interna: 'Área interna' }
export const LABEL_CANAL_TR: Record<string, string> = { portal: 'Portal del vecino', ventanilla: 'Ventanilla' }
export const etiqueta = (mapa: Record<string, string>, v: string | null | undefined) => (v ? mapa[v] ?? v : '—')

function qp(f: FiltrosTr) {
  return {
    desde: f.desde, hasta: f.hasta, anio: f.anio, meses: f.meses?.length ? f.meses.join(',') : undefined,
    id_area: f.id_area, id_subarea: f.id_subarea, id_tipo_tramite: f.id_tipo_tramite,
    iniciador: f.iniciador, canal: f.canal, situacion: f.situacion,
  }
}
function qpSinFechas(f: FiltrosTr) {
  const { desde: _d, hasta: _h, anio: _a, meses: _m, ...resto } = qp(f)
  return resto
}

/** Clave de react-query con TODOS los filtros (regla del módulo: filtro nuevo ⇒ entra acá). */
export const trKey = (f: FiltrosTr) => JSON.stringify(qp(f))

// ── Tipos de respuesta ───────────────────────────────────────────────────────
export interface GestionCatalogo { id_subarea: number; subarea: string; id_area: number | null; area: string | null }
export interface TipoTrCatalogo { id_tipo_tramite: number; nombre: string; id_subarea: number | null }
export interface TrResumen {
  iniciados: number; terminados: number; en_curso: number; espera_vecino: number; pct_sla: number | null
  por_situacion: Array<{ situacion: string; total: number }>
  por_iniciador: Array<{ iniciador: string; total: number }>
  por_canal: Array<{ canal: string; total: number }>
  por_gestion: Array<{ gestion: string; en_curso: number; terminados: number; total: number }>
}
export interface Tramos { t0_3: number; t4_7: number; tmas7: number }
export interface TrRespuesta {
  terminados: number; prom_dias: number | null; con_sla: number; pct_sla: number | null; pct_aprobados: number | null
  tramos: Tramos
  por_resultado: Array<{ resultado: string; total: number }>
  por_tipo: Array<{ tipo: string; terminados: number; prom_dias: number | null; pct_sla: number | null }>
  mensual: Array<{ mes: string; terminados: number; prom_dias: number | null; pct_sla: number | null }>
}
export interface TrPendientes {
  abiertos: number; vencidos: number; espera_vecino: number; sin_tomar: number; prom_dias: number | null
  tramos: Tramos
  por_tipo: Array<{ tipo: string; total: number; vencidos: number }>
  por_gestion_actual: Array<{ gestion: string; total: number }>
  por_mes_alta: Array<{ mes: string; total: number; vencidos: number }>
}
export interface TrCircuito {
  iniciados: number; con_circuito: number; pases: number; devoluciones: number
  visados: { aprobados: number; rechazados: number; pendientes: number }
  pedidos: { enviados: number; respondidos: number; cancelados: number; prom_horas_respuesta: number | null }
  por_tipo: Array<{ tipo: string; pases: number; visados: number; pedidos: number; devoluciones: number }>
}
export interface TrDetalle {
  numero: string; tipo: string; gestion: string; area: string; situacion: string; resultado: string
  estado: string | null; iniciador: string; canal: string; fecha_alta: string; fecha_cierre: string | null
  dias: number | null; sla_dias: number; dentro_sla: boolean | null; vencido: boolean; gestion_actual: string | null
}
export type SeccionTr = 'resumen' | 'respuesta' | 'pendientes' | 'circuito'
export type UniversoTr = 'todos' | 'terminados' | 'pendientes'

// ── API ──────────────────────────────────────────────────────────────────────
export const trApi = {
  gestiones: () => api.get<GestionCatalogo[]>(`${BASE}/catalogo/gestiones`),
  tipos: (id_subarea?: number) => api.get<TipoTrCatalogo[]>(`${BASE}/catalogo/tipos`, { params: { id_subarea } }),
  comparativo: (seccion: SeccionTr, f: FiltrosTr) => api.get<Comparativo>(`${BASE}/comparativo`, { params: { seccion, ...qp(f) } }),
  resumen: (f: FiltrosTr) => api.get<TrResumen>(`${BASE}/resumen`, { params: qp(f) }),
  mensual: (f: FiltrosTr) => api.get<ItemTemporal[]>(`${BASE}/mensual`, { params: qp(f) }),
  diario: (mes: string | null, f: FiltrosTr) =>
    api.get<ItemTemporal[]>(`${BASE}/diario`, { params: mes ? { mes, ...qpSinFechas(f) } : qp(f) }),
  mensualPorTipo: (f: FiltrosTr) => api.get<HistogramaDinamico>(`${BASE}/mensual-por-tipo`, { params: qp(f) }),
  diarioPorTipo: (mes: string | null, f: FiltrosTr) =>
    api.get<HistogramaDinamico>(`${BASE}/diario-por-tipo`, { params: mes ? { mes, ...qpSinFechas(f) } : qp(f) }),
  respuesta: (f: FiltrosTr) => api.get<TrRespuesta>(`${BASE}/respuesta`, { params: qp(f) }),
  pendientes: (f: FiltrosTr) => api.get<TrPendientes>(`${BASE}/pendientes`, { params: qp(f) }),
  circuito: (f: FiltrosTr) => api.get<TrCircuito>(`${BASE}/circuito`, { params: qp(f) }),
  detalle: (universo: UniversoTr, f: FiltrosTr) =>
    api.get<TrDetalle[]>(`${BASE}/detalle`, { params: { universo, limit: 10000, ...qp(f) } }),
  // Ejecutivo
  score: (f: FiltrosTr) => api.get<EjScore>(`${BASE}/ejecutivo/score`, { params: qp(f) }),
  matriz: (f: FiltrosTr) => api.get<EjMatriz>(`${BASE}/ejecutivo/matriz`, { params: qp(f) }),
  topTipos: (orden: 'cantidad' | 'demora', f: FiltrosTr) =>
    api.get<EjTopTipo[]>(`${BASE}/ejecutivo/top-tipos`, { params: { orden, ...qp(f) } }),
  altasCierres: (f: FiltrosTr) => api.get<EjAltasCierresItem[]>(`${BASE}/ejecutivo/altas-cierres`, { params: qp(f) }),
  evolucion: (f: FiltrosTr) => api.get<EjEvolucionItem[]>(`${BASE}/ejecutivo/evolucion-indicadores`, { params: qp(f) }),
  cierresPorResultado: (f: FiltrosTr) =>
    api.get<Array<{ resultado: string; total: number }>>(`${BASE}/ejecutivo/cierres-por-resultado`, { params: qp(f) }),
  historico: (dim: 'gestion' | 'iniciador' | 'canal', f: FiltrosTr) =>
    api.get<HistogramaDinamico>(`${BASE}/ejecutivo/historico`, { params: { dim, ...qp(f) } }),
  satCierre: (dim: 'gestion' | 'tipo', f: FiltrosTr) =>
    api.get<EjSatCierreItem[]>(`${BASE}/ejecutivo/sat-cierre`, { params: { dim, ...qp(f) } }),
}

// ── Hooks ────────────────────────────────────────────────────────────────────
function useTr<T>(nombre: string, f: FiltrosTr, fn: () => Promise<T>, extra: unknown = null) {
  return useQuery({ queryKey: ['bi-tr', nombre, trKey(f), extra], queryFn: fn, placeholderData: keepPreviousData })
}
export const useTrGestiones = () =>
  useQuery({ queryKey: ['bi-tr', 'gestiones'], queryFn: trApi.gestiones, staleTime: 5 * 60_000 })
export const useTrTipos = (id_subarea?: number) =>
  useQuery({ queryKey: ['bi-tr', 'tipos', id_subarea ?? null], queryFn: () => trApi.tipos(id_subarea), staleTime: 5 * 60_000 })
export const useTrComparativo = (s: SeccionTr, f: FiltrosTr) => useTr(`comparativo-${s}`, f, () => trApi.comparativo(s, f))
export const useTrResumen = (f: FiltrosTr) => useTr('resumen', f, () => trApi.resumen(f))
export const useTrRespuesta = (f: FiltrosTr) => useTr('respuesta', f, () => trApi.respuesta(f))
export const useTrPendientes = (f: FiltrosTr) => useTr('pendientes', f, () => trApi.pendientes(f))
export const useTrCircuito = (f: FiltrosTr) => useTr('circuito', f, () => trApi.circuito(f))
export const useTrScore = (f: FiltrosTr) => useTr('score', f, () => trApi.score(f))
export const useTrMatriz = (f: FiltrosTr) => useTr('matriz', f, () => trApi.matriz(f))
export const useTrTopTipos = (o: 'cantidad' | 'demora', f: FiltrosTr) => useTr('top', f, () => trApi.topTipos(o, f), o)
export const useTrAltasCierres = (f: FiltrosTr) => useTr('altas-cierres', f, () => trApi.altasCierres(f))
export const useTrEvolucion = (f: FiltrosTr) => useTr('evolucion', f, () => trApi.evolucion(f))
export const useTrCierres = (f: FiltrosTr) => useTr('cierres', f, () => trApi.cierresPorResultado(f))
export const useTrHistorico = (d: 'gestion' | 'iniciador' | 'canal', f: FiltrosTr) => useTr('historico', f, () => trApi.historico(d, f), d)
export const useTrSatCierre = (d: 'gestion' | 'tipo', f: FiltrosTr) => useTr('sat', f, () => trApi.satCierre(d, f), d)
