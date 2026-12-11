import { Newspaper } from 'lucide-react'
import type { ModuleManifest } from '../../lib/types'
import { FormView } from './views/FormView'
import { ListadoView } from './views/ListadoView'

// Noticias del municipio para el portal del vecino (mig 156). moduloCodigo='noticias' (nivel 1; a otra
// cuenta se le da con los permisos por usuario). Publicar no manda avisos.
// Spec: planes/superpowers/specs/2026-12-11-noticias-portal-design.md
export const noticiasModule: ModuleManifest = {
  id: 'noticias',
  label: 'Noticias',
  icon: Newspaper,
  moduloCodigo: 'noticias',
  routes: [
    { index: true, element: ListadoView, handle: { breadcrumb: 'Noticias' } },
    { path: 'nueva', element: FormView, handle: { breadcrumb: 'Nueva' } },
    { path: ':id', element: FormView, handle: { breadcrumb: 'Editar' } },
  ],
}
