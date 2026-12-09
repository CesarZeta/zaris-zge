// KPI de gestión (planes/PLAN_KPI_GESTION_DISENO.md). Consume /api/v1/bi/kpi/*.
// Las fórmulas viven en el servidor (services/kpi_gestion.py); acá solo se dibuja.
import { useQuery, keepPreviousData } from '@tanstack/react-query'
import { api } from '../../../lib/api'
import type { FiltrosTr, GestionCatalogo } from './tramites'

const BASE = '/api/v1/bi/kpi'

/** Filtros del tablero: período + área + gestión (`id_subarea`). */
export type FiltrosKpi = Pick<FiltrosTr, 'desde' | 'hasta' | 'anio' | 'meses' | 'id_area' | 'id_subarea'>

export type Fuente = 'reclamos' | 'tramites' | 'turnos' | 'entradas'
export type Componente = 'satisfaccion' | 'cierre' | 'plazo' | 'cumplimiento' | 'puntualidad'
export type FamiliaNombre = 'eventuales' | 'programados'

export interface ComponenteKpi { valor: number | null; peso: number; num: number; den: number }
export interface KpiFuente {
  kpi: number | null; volumen: number; parcial: boolean; muestra_chica: boolean
  componentes: Partial<Record<Componente, ComponenteKpi>>
}
export interface Familia {
  kpi: number | null; volumen: number; parcial: boolean; muestra_chica: boolean
  fuentes: Partial<Record<Fuente, KpiFuente>>
}
export interface KpiResumen {
  eventuales: Familia; programados: Familia
  anterior: Record<FamiliaNombre, number | null> | null
}
export interface KpiEvolucionItem {
  mes: string; eventuales: number | null; programados: number | null
  fuentes: Record<Fuente, number | null>
}
export interface KpiGestionFila {
  id_gestion: number | null; gestion: string; id_area: number | null; area: string | null
  eventuales: Familia & { ant: number | null }
  programados: Familia & { ant: number | null }
}

export const FUENTES_DE: Record<FamiliaNombre, Fuente[]> = {
  eventuales: ['reclamos', 'tramites'],
  programados: ['turnos', 'entradas'],
}
export const COMPONENTES_DE: Record<FamiliaNombre, Componente[]> = {
  eventuales: ['satisfaccion', 'cierre', 'plazo'],
  programados: ['satisfaccion', 'cumplimiento', 'puntualidad'],
}
export const LABEL_FAMILIA: Record<FamiliaNombre, string> = { eventuales: 'Eventuales', programados: 'Programados' }
export const DESC_FAMILIA: Record<FamiliaNombre, string> = {
  eventuales: 'Reclamos y trámites',
  programados: 'Turnos y entradas',
}
export const LABEL_FUENTE: Record<Fuente, string> = { reclamos: 'Reclamos', tramites: 'Trámites', turnos: 'Turnos', entradas: 'Entradas' }
export const LABEL_COMPONENTE: Record<Componente, string> = {
  satisfaccion: 'Satisfacción',
  cierre: 'Tasa de cierre',
  plazo: 'Cumplimiento del plazo',
  cumplimiento: 'Cumplimiento del municipio',
  puntualidad: 'Puntualidad',
}

function qp(f: FiltrosKpi) {
  return {
    desde: f.desde, hasta: f.hasta, anio: f.anio, meses: f.meses?.length ? f.meses.join(',') : undefined,
    id_area: f.id_area, id_subarea: f.id_subarea,
  }
}
/** Clave de react-query con TODOS los filtros (filtro nuevo ⇒ entra acá). */
export const kpiKey = (f: FiltrosKpi) => JSON.stringify(qp(f))

export const kpiApi = {
  resumen: (f: FiltrosKpi) => api.get<KpiResumen>(`${BASE}/resumen`, { params: qp(f) }),
  evolucion: (f: FiltrosKpi) => api.get<KpiEvolucionItem[]>(`${BASE}/evolucion`, { params: qp(f) }),
  gestiones: (f: FiltrosKpi) => api.get<KpiGestionFila[]>(`${BASE}/gestiones`, { params: qp(f) }),
  catalogo: () => api.get<GestionCatalogo[]>(`${BASE}/catalogo/gestiones`),
}

export const useKpiResumen = (f: FiltrosKpi) =>
  useQuery({ queryKey: ['bi-kpi', 'resumen', kpiKey(f)], queryFn: () => kpiApi.resumen(f), placeholderData: keepPreviousData })
// La evolución ignora el período: la clave solo lleva área y gestión.
export const useKpiEvolucion = (f: FiltrosKpi) =>
  useQuery({
    queryKey: ['bi-kpi', 'evolucion', f.id_area ?? null, f.id_subarea ?? null],
    queryFn: () => kpiApi.evolucion({ id_area: f.id_area, id_subarea: f.id_subarea }),
    placeholderData: keepPreviousData,
  })
export const useKpiGestiones = (f: FiltrosKpi) =>
  useQuery({ queryKey: ['bi-kpi', 'gestiones', kpiKey(f)], queryFn: () => kpiApi.gestiones(f), placeholderData: keepPreviousData })
export const useKpiCatalogoGestiones = () =>
  useQuery({ queryKey: ['bi-kpi', 'catalogo'], queryFn: kpiApi.catalogo, staleTime: 5 * 60_000 })

/** «72,4» — un decimal con coma, o «—». */
export const fmtKpi = (v: number | null | undefined) =>
  v == null ? '—' : v.toLocaleString('es-AR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
