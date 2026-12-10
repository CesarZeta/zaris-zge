// URL de un HTML de docs/ (servido por el shell vanilla en /docs/), desde el bundle React.
// Venía del módulo Guías, retirado al pasar la ayuda a la base de conocimiento (2026-12-10);
// hoy lo usa «Mi perfil» para la guía de la app de agentes.

export function urlDocs(htmlName: string): string {
  // En prod (shell vanilla en /), el HTML vive en /docs/X.html.
  // En dev (localhost:5173 standalone), el archivo no está disponible (porque vite no sirve /docs).
  // En ese caso usamos el dev del shell vanilla en http://localhost:8080/docs/...
  if (typeof window === 'undefined') return `/docs/${htmlName}`

  // Caso 1: estamos dentro del iframe del shell vanilla (prod o local 8080).
  // El parent location nos da el root del shell (con su pathname).
  if (window.self !== window.top) {
    try {
      const parentLoc = window.parent.location
      const base = parentLoc.pathname.replace(/[^/]*$/, '')  // strip "index.html"
      return `${parentLoc.origin}${base}docs/${htmlName}`
    } catch {
      // cross-origin (no debería pasar en prod): fallback al origin actual
    }
  }

  // Caso 2: standalone en dev (localhost:5173). El docs/ no está disponible acá;
  // apuntamos al shell vanilla local en 8080.
  if (window.location.hostname === 'localhost' && window.location.port === '5173') {
    return `http://localhost:8080/docs/${htmlName}`
  }

  // Caso 3: standalone en prod (no debería pasar, hay un redirect en el bundle).
  return `${window.location.origin}/docs/${htmlName}`
}
