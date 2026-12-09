import { useEffect, useMemo, useState } from 'react'
import type { UseQueryResult } from '@tanstack/react-query'
import { useMiArea } from './useBi'
import { periodoEjecutivoDefault } from '../lib/periodo'
import type { FiltrosTr, GestionCatalogo } from '../lib/tramites'
import { esAdministrador, useAuthStore } from '../../../stores/auth'

/**
 * Filtros por defecto de los tableros por gestión (Trámites, KPI de gestión). El administrador y
 * el jerárquico arrancan en «Todas las gestiones»; el resto, en la suya (el servidor recorta
 * igual). Período: año en curso con el mes anterior tildado. `gestiones` es el catálogo propio de
 * cada tablero.
 */
export function useDefectoGestion(gestiones: UseQueryResult<GestionCatalogo[]>) {
  const nivel = useAuthStore((s) => s.user?.nivel_acceso ?? 99)
  const miArea = useMiArea()
  const veTodo = miArea.data?.todo_municipio ?? esAdministrador(nivel)
  const [defecto, setDefecto] = useState<FiltrosTr | null>(null)
  // Una cuenta recortada ve SIEMPRE su gestión, aunque todavía no tenga datos (el catálogo solo
  // trae gestiones con datos o fuentes): se suma para que el selector y el título la nombren.
  const cat = useMemo<GestionCatalogo[]>(() => {
    const base = gestiones.data ?? []
    const propia = miArea.data?.todo_municipio === false ? miArea.data : null
    if (!propia?.id_subarea || base.some((g) => g.id_subarea === propia.id_subarea)) return base
    return [...base, { id_subarea: propia.id_subarea, subarea: propia.subarea ?? '—', id_area: propia.id_area ?? null, area: propia.nombre ?? null }]
  }, [gestiones.data, miArea.data])
  useEffect(() => {
    if (defecto || miArea.isLoading || gestiones.isLoading) return
    const propia = cat.find((g) => g.id_subarea === miArea.data?.id_subarea)?.id_subarea
    const id_subarea = veTodo ? undefined : (propia ?? cat[0]?.id_subarea)
    setDefecto({ ...periodoEjecutivoDefault(), id_subarea })
  }, [defecto, miArea.isLoading, gestiones.isLoading, miArea.data, cat, veTodo])
  return { defecto, veTodo, miArea, gestiones: cat }
}

/** Panel de filtros contraído o no, recordado por tablero. */
export function useColapsado(clave: string) {
  const [colapsado, setColapsado] = useState<boolean>(() => {
    try { return localStorage.getItem(clave) === '1' } catch { return false }
  })
  useEffect(() => {
    try { localStorage.setItem(clave, colapsado ? '1' : '0') } catch { /* sin persistencia */ }
  }, [clave, colapsado])
  return [colapsado, setColapsado] as const
}
