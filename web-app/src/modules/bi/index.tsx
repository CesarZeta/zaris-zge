import { Database } from 'lucide-react'
import type { ModuleManifest } from '../../lib/types'
import { BiLayout } from './BiLayout'
import { DatosLanding } from './pages/DatosLanding'
import { OperativoPage } from './pages/OperativoPage'
import { EjecutivoPage } from './pages/EjecutivoPage'
import { AtencionPage } from './pages/AtencionPage'
import { Vecino360Page } from './pages/Vecino360Page'
import { TramitesOperativoPage } from './pages/TramitesOperativoPage'
import { TramitesEjecutivoPage } from './pages/TramitesEjecutivoPage'
import { KpiPage } from './pages/KpiPage'
import { useAuthStore } from '../../stores/auth'

// Módulo DATOS: landing con dos tableros analíticos sobre reclamos.
//   /bi                        → landing (tarjetas Operativo / Ejecutivo)
//   /bi/operativo              → tablero Operativo en UNA página (2026-08-30):
//                                Resumen → Respuesta → Pendientes → Subreclamos
//   /bi/operativo/<seccion>    → misma página, desplazada a esa sección (compat
//                                con las rutas de los tabs viejos)
//   /bi/ejecutivo              → tablero Ejecutivo "Análisis de demanda ciudadana" (2026-08-30)
// Consume /api/v1/bi/* (router con guard JWT). moduloCodigo='bi' (catálogo
// `modulos`, mig 65, min_nivel_acceso=2). Gateamos la UI a nivel <= 2.

const MIN_NIVEL = 2

function useNivelOk() {
  return useAuthStore((s) => (s.user?.nivel_acceso ?? 99) <= MIN_NIVEL)
}

// Operativo: envuelto en el BiLayout (breadcrumb + título).
const WrapOperativo = (seccion?: string) => () => {
  const ok = useNivelOk()
  return <BiLayout>{ok ? <OperativoPage seccion={seccion} /> : <SinAcceso />}</BiLayout>
}

// Ejecutivo: página única con 5 secciones (2026-08-30).
function WrapEjecutivo() {
  const ok = useNivelOk()
  return (
    <BiLayout
      titulo="Análisis de datos Ejecutivo"
      subtitulo="Análisis de demanda ciudadana: score del período, evolución, histórico, mayores incidentes y satisfacción por subárea."
    >
      {ok ? <EjecutivoPage /> : <SinAcceso />}
    </BiLayout>
  )
}

// Atención: página única con 6 secciones (proyecto ATENCIÓN F6, 2026-09-19).
function WrapAtencion() {
  const ok = useNivelOk()
  return (
    <BiLayout
      titulo="Análisis de datos de Atención"
      subtitulo="Atención al vecino por gestión y ubicación: turnos otorgados, cumplidos y ausentes, espera real y llamados, atención por agente, Guardia y reservas de eventos."
    >
      {ok ? <AtencionPage /> : <SinAcceso />}
    </BiLayout>
  )
}

// Vecino 360 (spec §8.2, fase 4b, 2026-12-05).
function WrapVecino360() {
  const ok = useNivelOk()
  return (
    <BiLayout
      titulo="Vecino 360"
      subtitulo="Quiénes interactúan con el municipio: actividad, asuntos abiertos, recurrencia y satisfacción de vecinos y empresas."
    >
      {ok ? <Vecino360Page /> : <SinAcceso />}
    </BiLayout>
  )
}

// Trámites (spec 2026-12-06): el mismo tratamiento que los reclamos, en dos tableros.
function WrapTramitesOperativo() {
  const ok = useNivelOk()
  return (
    <BiLayout
      titulo="Trámites — Operativo"
      subtitulo="Trámites del día a día: iniciados y su composición, tiempos de cierre y plazos, pendientes y el circuito de cada expediente."
    >
      {ok ? <TramitesOperativoPage /> : <SinAcceso />}
    </BiLayout>
  )
}

function WrapTramitesEjecutivo() {
  const ok = useNivelOk()
  return (
    <BiLayout
      titulo="Trámites — Ejecutivo"
      subtitulo="Trámites para la conducción: cierre, plazos y satisfacción por gestión y tipo, evolución, históricos y los tipos con más demanda y demora."
    >
      {ok ? <TramitesEjecutivoPage /> : <SinAcceso />}
    </BiLayout>
  )
}

// KPI de gestión (planes/PLAN_KPI_GESTION_DISENO.md, 2026-12-09).
function WrapKpi() {
  const ok = useNivelOk()
  return (
    <BiLayout
      titulo="KPI de gestión"
      subtitulo="Un número por gestión para compararlas: satisfacción, cierre y plazos de reclamos y trámites; cumplimiento, puntualidad y satisfacción de turnos y entradas."
    >
      {ok ? <KpiPage /> : <SinAcceso />}
    </BiLayout>
  )
}

// Landing: sin el BiLayout.
function WrapLanding() {
  const ok = useNivelOk()
  return ok ? <DatosLanding /> : <SinAcceso />
}

function SinAcceso() {
  return (
    <div style={{
      background: 'var(--surface-100)', border: '1px solid var(--border-primary)',
      borderRadius: 12, padding: '36px 28px', textAlign: 'center',
      color: 'var(--fg-2)', maxWidth: 520, margin: '12px auto',
    }}>
      <div style={{ fontFamily: 'var(--font-display)', fontSize: '1.05rem', fontWeight: 600, color: 'var(--fg-1)', marginBottom: 8 }}>
        Acceso restringido
      </div>
      <p style={{ fontSize: '0.88rem', lineHeight: 1.5, margin: 0 }}>
        El análisis de datos es para los <strong>administradores</strong> y los <strong>supervisores</strong> (con los datos de su gestión).
      </p>
    </div>
  )
}

export const biModule: ModuleManifest = {
  id: 'bi',
  label: 'datos',
  icon: Database,
  moduloCodigo: 'bi',
  routes: [
    { index: true, element: WrapLanding, handle: { breadcrumb: 'Datos' } },
    { path: 'operativo', element: WrapOperativo(), handle: { breadcrumb: 'Datos · Operativo' } },
    { path: 'ejecutivo', element: WrapEjecutivo, handle: { breadcrumb: 'Datos · Ejecutivo' } },
    { path: 'atencion', element: WrapAtencion, handle: { breadcrumb: 'Datos · Atención' } },
    { path: 'vecino360', element: WrapVecino360, handle: { breadcrumb: 'Datos · Vecino 360' } },
    { path: 'tramites/operativo', element: WrapTramitesOperativo, handle: { breadcrumb: 'Datos · Trámites · Operativo' } },
    { path: 'tramites/ejecutivo', element: WrapTramitesEjecutivo, handle: { breadcrumb: 'Datos · Trámites · Ejecutivo' } },
    { path: 'kpi', element: WrapKpi, handle: { breadcrumb: 'Datos · KPI de gestión' } },
    // Compat con las rutas de los tabs viejos: misma página, desplazada a la sección.
    { path: 'operativo/resueltos', element: WrapOperativo('respuesta'), handle: { breadcrumb: 'Datos · Operativo · Respuesta' } },
    { path: 'operativo/pendientes', element: WrapOperativo('pendientes'), handle: { breadcrumb: 'Datos · Operativo · Pendientes' } },
    { path: 'operativo/subreclamos', element: WrapOperativo('subreclamos'), handle: { breadcrumb: 'Datos · Operativo · Subreclamos' } },
  ],
}
