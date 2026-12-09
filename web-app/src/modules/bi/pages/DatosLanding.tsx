import { useNavigate } from 'react-router-dom'
import { Activity, CalendarCheck, ClipboardList, Crown, Database, FileText, Gauge, UsersRound } from 'lucide-react'
import { shellGoInicio } from '../../../lib/shellNav'
import s from './DatosLanding.module.css'

// Landing del módulo DATOS: dos tarjetas hacia los tableros analíticos.
//  - Operativo: tableros del día a día (el que ya está). Ruta /bi/operativo.
//  - Ejecutivo: "Análisis de demanda ciudadana" (2026-08-30) — réplica ZARIS de
//    los 5 tableros Power BI de referencia. Ruta /bi/ejecutivo.
export function DatosLanding() {
  const navigate = useNavigate()

  return (
    <div className={s.page}>
      <nav className={s.breadcrumb} aria-label="Ruta de navegación">
        <a href="#" onClick={(e) => { e.preventDefault(); shellGoInicio() }}>INICIO</a>
        <span className={s.sep}>›</span>
        <span className={s.current}>Datos</span>
      </nav>

      <div className={s.header}>
        <Database size={32} strokeWidth={1.5} color="var(--zaris-orange)" />
        <div>
          <h1 className={s.title}>Datos</h1>
          <p className={s.subtitle}>Análisis y tableros de gestión sobre los reclamos, los trámites, la atención y los vecinos del municipio.</p>
        </div>
      </div>

      <div className={s.grid}>
        <button type="button" className={s.card} onClick={() => navigate('/bi/operativo')}>
          <Activity className={s.icon} aria-hidden="true" />
          <span className={s.cardTitle}>Análisis de datos Operativo</span>
          <span className={s.cardDesc}>
            Tableros del día a día: volumen y composición de reclamos, tiempos de respuesta y SLA,
            pendientes con geoposicionamiento, y subreclamos.
          </span>
        </button>

        <button type="button" className={s.card} onClick={() => navigate('/bi/ejecutivo')}>
          <Crown className={s.icon} aria-hidden="true" />
          <span className={s.cardTitle}>Análisis de datos Ejecutivo</span>
          <span className={s.cardDesc}>
            Demanda ciudadana para la conducción: score de cierre, SLA y satisfacción, matriz por
            subárea, evolución de indicadores, históricos por canal y localidad, y mapas.
          </span>
        </button>

        <button type="button" className={s.card} onClick={() => navigate('/bi/tramites/operativo')}>
          <FileText className={s.icon} aria-hidden="true" />
          <span className={s.cardTitle}>Trámites — Operativo</span>
          <span className={s.cardDesc}>
            Trámites del día a día: iniciados y su composición, tiempos de cierre y plazos, pendientes
            y dónde están, y el circuito de cada expediente.
          </span>
        </button>

        <button type="button" className={s.card} onClick={() => navigate('/bi/tramites/ejecutivo')}>
          <ClipboardList className={s.icon} aria-hidden="true" />
          <span className={s.cardTitle}>Trámites — Ejecutivo</span>
          <span className={s.cardDesc}>
            Trámites para la conducción: cierre, plazos y satisfacción por gestión y tipo, evolución,
            históricos y los tipos con más demanda y demora.
          </span>
        </button>

        <button type="button" className={s.card} onClick={() => navigate('/bi/atencion')}>
          <CalendarCheck className={s.icon} aria-hidden="true" />
          <span className={s.cardTitle}>Análisis de datos de Atención</span>
          <span className={s.cardDesc}>
            Atención al vecino por gestión y ubicación: turnos otorgados, cumplidos y ausentes, espera
            real y llamados del colero, atención por agente, Guardia y reservas de eventos.
          </span>
        </button>

        <button type="button" className={s.card} onClick={() => navigate('/bi/vecino360')}>
          <UsersRound className={s.icon} aria-hidden="true" />
          <span className={s.cardTitle}>Vecino 360</span>
          <span className={s.cardDesc}>
            Quiénes interactúan con el municipio: vecinos y empresas con actividad, asuntos abiertos,
            recurrentes y satisfacción, con las listas para abrir cada ficha.
          </span>
        </button>

        <button type="button" className={s.card} onClick={() => navigate('/bi/kpi')}>
          <Gauge className={s.icon} aria-hidden="true" />
          <span className={s.cardTitle}>KPI de gestión</span>
          <span className={s.cardDesc}>
            Un número por gestión para compararlas: satisfacción, cierre y plazos de reclamos y
            trámites; cumplimiento, puntualidad y satisfacción de turnos y entradas.
          </span>
        </button>
      </div>
    </div>
  )
}
