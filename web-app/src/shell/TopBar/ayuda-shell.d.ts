// Tipos del panel de ayuda del shell vanilla (frontend/js/ayuda.js), que el topbar de desarrollo
// carga con import() (BotonAyuda.tsx).

declare module '*/frontend/js/ayuda.js'

interface ZarisAyudaRespuesta {
  temas: { codigo: string; nombre: string }[]
  preguntas: unknown[]
}

interface ZarisAyudaOpciones {
  boton?: HTMLElement | null
  buscar: (q: string, pantalla: string | null) => Promise<ZarisAyudaRespuesta>
  pantallaActual?: () => string | null
  irA?: (codigo: string) => void
  arriba?: number
  abajo?: number
}

interface Window {
  ZarisAyuda?: {
    montar: (opciones: ZarisAyudaOpciones) => void
    abrir: () => void
    cerrar: () => void
    pantallaDeUrl: (url: string) => string | null
    urlDePantalla: (codigo: string) => string | null
    nombreDePantalla: (codigo: string) => string
  }
}
