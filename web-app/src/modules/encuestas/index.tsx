import { BarChart3 } from 'lucide-react'
import type { ModuleManifest } from '../../lib/types'
import { EncuestasLayout } from './EncuestasLayout'
import { ResumenView } from './views/ResumenView'
import { ContactoView } from './views/ContactoView'
import { EnviosView } from './views/EnviosView'
import { PlantillasView } from './views/PlantillasView'
import { Navigate } from 'react-router-dom'
import { useAuthStore } from '../../stores/auth'
import { useMiAlcance } from './hooks/useEncuestas'

// Módulo Encuestas (CSAT): resultados de las encuestas de satisfacción que se
// envían al cerrar reclamos (CLAUDE.md §42). Consume los dashboards del backend
// (/api/v1/admin/encuestas/*), que ya existían. moduloCodigo='encuestas' (catálogo
// `modulos`). Desde la fase 4a de Vecino 360 (spec §8.1b) Encuestas es de los administradores y
// de los supervisores JERÁRQUICOS; el servidor lo exige. La UI mira los módulos de la sesión
// para no mostrar una pantalla vacía con errores 403.

// `soloTodo`: la vista es del administrador y del jerárquico. El supervisor sin el tilde ve el
// módulo con una sola pestaña, «Pedidos de contacto» (los de los reclamos de su gestión, mig 148).
const Wrap = (Component: React.FC, soloTodo = true) => () => {
  const ok = useAuthStore((s) => {
    const mods = s.user?.modulos_permitidos
    return mods ? mods.includes('encuestas') : (s.user?.nivel_acceso ?? 99) <= 1
  })
  const alcance = useMiAlcance()
  if (!ok) return <EncuestasLayout><SinAcceso /></EncuestasLayout>
  if (alcance.isLoading) return null
  if (alcance.isError) {
    return <EncuestasLayout soloContacto><SinAcceso texto={(alcance.error as Error).message} /></EncuestasLayout>
  }
  const todo = alcance.data?.todo_municipio ?? false
  if (soloTodo && !todo) return <Navigate to="/encuestas/contacto" replace />
  return (
    <EncuestasLayout soloContacto={!todo}>
      <Component />
    </EncuestasLayout>
  )
}

function SinAcceso({ texto }: { texto?: string }) {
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
        {texto ?? <>Los resultados de encuestas son para los <strong>administradores</strong> y los <strong>supervisores jerárquicos</strong>.</>}
      </p>
    </div>
  )
}

export const encuestasModule: ModuleManifest = {
  id: 'encuestas',
  label: 'encuestas',
  icon: BarChart3,
  moduloCodigo: 'encuestas',
  routes: [
    { index: true,        element: Wrap(ResumenView),     handle: { breadcrumb: 'Encuestas' } },
    { path: 'contacto',   element: Wrap(ContactoView, false), handle: { breadcrumb: 'Encuestas · Contacto' } },
    { path: 'envios',     element: Wrap(EnviosView),      handle: { breadcrumb: 'Encuestas · Envíos' } },
    { path: 'plantillas', element: Wrap(PlantillasView),  handle: { breadcrumb: 'Encuestas · Plantillas' } },
  ],
}
