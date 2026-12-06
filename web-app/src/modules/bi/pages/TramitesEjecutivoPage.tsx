import { useEffect, useState } from 'react'
import { AvisoAcceso } from '../components/AvisoAcceso'
import { FiltrosTramites } from '../components/FiltrosTramites'
import { TableroPagina, type SeccionTablero } from '../components/TableroPagina'
import type { FiltrosTr } from '../lib/tramites'
import {
  EvolucionEjTrSection, HistoricoEjTrSection, MayoresEjTrSection, ResumenEjTrSection, SatisfaccionEjTrSection,
} from '../sections/TramitesEjecutivoSections'
import { useColapsado, useDefectoTramites } from './TramitesOperativoPage'

// «Trámites — Ejecutivo» (spec 2026-12-06 §6): el Ejecutivo de reclamos para los trámites, con el
// desglose por gestión y tipo. Filtros: período + área + gestión (+ iniciador).
const SECCIONES: SeccionTablero[] = [
  { id: 'resumen', label: 'Resumen', desc: 'Score del período y matriz por gestión y tipo' },
  { id: 'evolucion', label: 'Evolución', desc: 'Iniciados vs terminados e indicadores mensuales' },
  { id: 'historico', label: 'Histórico', desc: 'Series por gestión, iniciador y canal' },
  { id: 'mayores', label: 'Mayores', desc: 'Tipos con más trámites y con más demora' },
  { id: 'satisfaccion', label: 'Satisfacción', desc: 'Satisfacción vs cierre por gestión y tipo' },
]

export function TramitesEjecutivoPage() {
  const { defecto, veTodo, miArea, gestiones } = useDefectoTramites()
  const [filtros, setFiltros] = useState<FiltrosTr | null>(null)
  const [colapsado, setColapsado] = useColapsado('zaris_bi_tr_ej_filtros_colapsados')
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
      panel={<FiltrosTramites variante="ejecutivo" filtros={filtros} onChange={setFiltros} defecto={defecto}
        gestiones={gestiones} permiteTodas={veTodo} colapsado={colapsado} onColapsar={setColapsado} />}
    >
      <ResumenEjTrSection f={filtros} />
      <EvolucionEjTrSection f={filtros} />
      <HistoricoEjTrSection f={filtros} />
      <MayoresEjTrSection f={filtros} />
      <SatisfaccionEjTrSection f={filtros} />
    </TableroPagina>
  )
}
