// Vecino 360, fase 2: interacciones de una persona o empresa (GET /api/v1/interacciones/*).
// Spec: planes/superpowers/specs/2026-11-24-vecino-360-design.md §6.
import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { api } from '../../../lib/api'

export type TipoInteraccion = 'reclamo' | 'turno' | 'entrada' | 'tramite' | 'emergencia'

export interface Interaccion {
  tipo: TipoInteraccion
  id: number
  numero: string | null
  titulo: string
  estado: string
  color: string | null
  abierto: boolean
  sin_registrar: boolean
  enmascarado: boolean
  fecha: string
  fecha_cierre: string | null
  gestion: string | null
  canal: string | null
  calificacion: number | null
  empresa: { id: number; nombre: string } | null
  detalle: { lugar: string | null; atiende: string | null } | null
}

export interface ResumenInteracciones {
  abiertos: Partial<Record<TipoInteraccion, number>>
  total: number
  ultimo_contacto: string | null
  calificacion_promedio: number | null
}

export interface VinculoEmpresa { id_empresa: number; nombre: string; cuit: string | null }
export interface VinculoCiudadano { id_ciudadano: number; apellido: string; nombre: string; doc_nro: string | null }

export interface PaginaInteracciones {
  resumen: ResumenInteracciones
  tipos_visibles: TipoInteraccion[]
  total: number
  items: Interaccion[]
  vinculos: (VinculoEmpresa | VinculoCiudadano)[]
}

export interface SujetoInteracciones { clase: 'ciudadano' | 'empresa'; id: number }
export interface FiltrosInteracciones { tipo: TipoInteraccion | null; soloAbiertos: boolean }

export const POR_PAGINA = 20

export const ETIQUETA_TIPO: Record<TipoInteraccion, { una: string; varias: string }> = {
  reclamo:    { una: 'Reclamo',    varias: 'Reclamos' },
  turno:      { una: 'Turno',      varias: 'Turnos' },
  entrada:    { una: 'Entrada',    varias: 'Entradas' },
  tramite:    { una: 'Trámite',    varias: 'Trámites' },
  emergencia: { una: 'Emergencia', varias: 'Emergencias' },
}

/** Tipos que el usuario ve. Vacío = la ficha no muestra la pestaña. */
export function useTiposInteraccion() {
  return useQuery({
    queryKey: ['interacciones', 'tipos'],
    queryFn: () => api.get<{ tipos: TipoInteraccion[] }>('/api/v1/interacciones/tipos'),
    staleTime: 5 * 60_000,
    select: (d) => d.tipos,
  })
}

export function useInteracciones(sujeto: SujetoInteracciones, filtros: FiltrosInteracciones) {
  return useInfiniteQuery({
    queryKey: ['interacciones', sujeto.clase, sujeto.id, filtros.tipo, filtros.soloAbiertos],
    initialPageParam: 0,
    // Al cambiar un filtro la lista vieja queda a la vista hasta que llega la nueva (CLAUDE.md §23).
    placeholderData: keepPreviousData,
    queryFn: ({ pageParam }) =>
      api.get<PaginaInteracciones>(`/api/v1/interacciones/${sujeto.clase}/${sujeto.id}`, {
        params: {
          tipos: filtros.tipo ?? undefined,
          solo_abiertos: filtros.soloAbiertos || undefined,
          limit: POR_PAGINA,
          offset: pageParam,
        },
      }),
    getNextPageParam: (ultima, paginas) => {
      const cargados = paginas.reduce((n, p) => n + p.items.length, 0)
      return cargados < ultima.total ? cargados : undefined
    },
  })
}
