import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { Orden } from '../../../ui/orden'
import { cambiarEstadoNoticia, crearNoticia, editarNoticia, listarNoticias, obtenerNoticia } from '../lib/api'
import type { CampoOrden, FiltrosNoticias, NoticiaIn } from '../lib/types'

export function useListadoNoticias(f: FiltrosNoticias | null, orden: Orden<CampoOrden> | null, version: number) {
  return useQuery({
    queryKey: ['noticias', 'listado', f, orden, version],
    queryFn: () => listarNoticias(f as FiltrosNoticias, orden),
    enabled: f != null,
    placeholderData: keepPreviousData,
  })
}

export function useNoticia(id: number | null) {
  return useQuery({
    queryKey: ['noticias', 'una', id],
    queryFn: () => obtenerNoticia(id as number),
    enabled: id != null,
    // El formulario se llena con la lectura hecha al abrirlo (FormView, isFetchedAfterMount): sin esto, con
    // el staleTime global de 30 s, no se relee y la pantalla queda esperando.
    refetchOnMount: 'always',
  })
}

export function useGuardarNoticia() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, datos }: { id: number | null; datos: NoticiaIn }) =>
      id == null ? crearNoticia(datos) : editarNoticia(id, datos),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['noticias'] }),
  })
}

export function useEstadoNoticia() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, activo }: { id: number; activo: boolean }) => cambiarEstadoNoticia(id, activo),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['noticias'] }),
  })
}
