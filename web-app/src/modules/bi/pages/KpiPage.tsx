import { useEffect, useState } from 'react'
import { AvisoAcceso } from '../components/AvisoAcceso'
import { FiltrosTramites } from '../components/FiltrosTramites'
import { TableroPagina, type SeccionTablero } from '../components/TableroPagina'
import { useColapsado, useDefectoGestion } from '../hooks/useDefectoGestion'
import { useKpiCatalogoGestiones, type FiltrosKpi } from '../lib/kpi'
import { CalculoKpiSection, EvolucionKpiSection, GestionesKpiSection, ResumenKpiSection } from '../sections/KpiSections'

// «KPI de gestión» (planes/PLAN_KPI_GESTION_DISENO.md §3): un número por gestión para compararlas.
// Filtros: período + área + gestión (el KPI es de la gestión entera, sin tipo ni canal).
const SECCIONES: SeccionTablero[] = [
  { id: 'resumen', label: 'Resumen', desc: 'KPI de eventuales y de programados, con sus componentes' },
  { id: 'evolucion', label: 'Evolución', desc: 'Los KPI mes a mes en los últimos 12 meses' },
  { id: 'gestiones', label: 'Gestiones', desc: 'Comparación del KPI entre gestiones' },
  { id: 'calculo', label: 'Cómo se calcula', desc: 'Fórmulas, pesos y qué cuenta en cada componente' },
]

export function KpiPage() {
  const { defecto, veTodo, miArea, gestiones } = useDefectoGestion(useKpiCatalogoGestiones())
  const [filtros, setFiltros] = useState<FiltrosKpi | null>(null)
  const [colapsado, setColapsado] = useColapsado('zaris_bi_kpi_filtros_colapsados')
  useEffect(() => { if (defecto && !filtros) setFiltros(defecto) }, [defecto, filtros])

  if (miArea.isError) return <AvisoAcceso texto={(miArea.error as Error).message} />
  if (!filtros || !defecto) {
    return <div style={{ color: 'var(--fg-3)', fontSize: '0.86rem', padding: 24, textAlign: 'center' }}>Cargando tablero…</div>
  }
  const gestion = filtros.id_subarea ? gestiones.find((g) => g.id_subarea === filtros.id_subarea)?.subarea : undefined
  const area = filtros.id_area ? gestiones.find((g) => g.id_area === filtros.id_area)?.area : undefined

  return (
    <TableroPagina
      secciones={SECCIONES}
      listo={filtros}
      etiqueta={<>Alcance: <strong style={{ color: 'var(--fg-1)' }}>{gestion ?? area ?? 'Todo el municipio'}</strong>
        {miArea.data?.todo_municipio === false && <span style={{ color: 'var(--fg-3)' }}> · solo tu gestión</span>}</>}
      panel={<FiltrosTramites variante="kpi" filtros={filtros} onChange={setFiltros} defecto={defecto}
        gestiones={gestiones} permiteTodas={veTodo} colapsado={colapsado} onColapsar={setColapsado} />}
    >
      <ResumenKpiSection f={filtros} />
      <EvolucionKpiSection f={filtros} />
      <GestionesKpiSection f={filtros} />
      <CalculoKpiSection />
    </TableroPagina>
  )
}
