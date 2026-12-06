import { useEffect, useMemo, useState } from 'react'
import { useMiArea } from '../hooks/useBi'
import { AvisoAcceso } from '../components/AvisoAcceso'
import { FiltrosTramites } from '../components/FiltrosTramites'
import { TableroPagina, type SeccionTablero } from '../components/TableroPagina'
import { periodoEjecutivoDefault } from '../lib/periodo'
import { useTrGestiones, type FiltrosTr, type GestionCatalogo } from '../lib/tramites'
import { CircuitoTrSection, PendientesTrSection, RespuestaTrSection, ResumenTrSection } from '../sections/TramitesOperativoSections'
import { esAdministrador, useAuthStore } from '../../../stores/auth'

// «Trámites — Operativo» (spec 2026-12-06 §5): el mismo tratamiento que el Operativo de reclamos.
// La GESTIÓN es el selector principal: el administrador y el jerárquico arrancan en «Todas las
// gestiones»; el resto, en la suya (el servidor recorta igual). Período por defecto: año en curso
// con el mes anterior tildado; «Limpiar» vuelve a ese default.
const SECCIONES: SeccionTablero[] = [
  { id: 'resumen', label: 'Resumen', desc: 'Volumen y composición de los trámites iniciados en el período' },
  { id: 'respuesta', label: 'Respuesta', desc: 'Trámites terminados, tiempos de cierre y plazos' },
  { id: 'pendientes', label: 'Pendientes', desc: 'Trámites abiertos, demora y dónde están' },
  { id: 'circuito', label: 'Circuito', desc: 'Pases, visados, pedidos al vecino y devoluciones' },
]
const COLAPSADO_KEY = 'zaris_bi_tr_filtros_colapsados'

export function useDefectoTramites() {
  const nivel = useAuthStore((s) => s.user?.nivel_acceso ?? 99)
  const miArea = useMiArea()
  const gestiones = useTrGestiones()
  const veTodo = miArea.data?.todo_municipio ?? esAdministrador(nivel)
  const [defecto, setDefecto] = useState<FiltrosTr | null>(null)
  // Una cuenta recortada ve SIEMPRE su gestión, aunque todavía no tenga trámites (el catálogo solo
  // trae gestiones con tipos o trámites): se suma para que el selector y el título la nombren.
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

export function useColapsado(clave: string) {
  const [colapsado, setColapsado] = useState<boolean>(() => {
    try { return localStorage.getItem(clave) === '1' } catch { return false }
  })
  useEffect(() => {
    try { localStorage.setItem(clave, colapsado ? '1' : '0') } catch { /* sin persistencia */ }
  }, [clave, colapsado])
  return [colapsado, setColapsado] as const
}

export function TramitesOperativoPage() {
  const { defecto, veTodo, miArea, gestiones } = useDefectoTramites()
  const [filtros, setFiltros] = useState<FiltrosTr | null>(null)
  const [colapsado, setColapsado] = useColapsado(COLAPSADO_KEY)
  useEffect(() => { if (defecto && !filtros) setFiltros(defecto) }, [defecto, filtros])

  if (miArea.isError) return <AvisoAcceso texto={(miArea.error as Error).message} />
  if (!filtros || !defecto) {
    return <div style={{ color: 'var(--fg-3)', fontSize: '0.86rem', padding: 24, textAlign: 'center' }}>Cargando tablero…</div>
  }
  const nombre = filtros.id_subarea ? gestiones.find((g) => g.id_subarea === filtros.id_subarea)?.subarea : 'Todas las gestiones'

  return (
    <TableroPagina
      secciones={SECCIONES}
      listo={filtros}
      etiqueta={<>Gestión: <strong style={{ color: 'var(--fg-1)' }}>{nombre ?? '—'}</strong>
        {miArea.data?.todo_municipio === false && <span style={{ color: 'var(--fg-3)' }}> · solo tu gestión</span>}</>}
      panel={<FiltrosTramites variante="operativo" filtros={filtros} onChange={setFiltros} defecto={defecto}
        gestiones={gestiones} permiteTodas={veTodo} colapsado={colapsado} onColapsar={setColapsado} />}
    >
      <ResumenTrSection f={filtros} />
      <RespuestaTrSection f={filtros} />
      <PendientesTrSection f={filtros} />
      <CircuitoTrSection f={filtros} />
    </TableroPagina>
  )
}
