import { useSyncExternalStore } from 'react'

// Tema del documento (`<html data-theme="dark">`, §13). El shell lo cambia EN VIVO dentro del iframe
// cuando el usuario toca «Modo oscuro» (menu.js), así que leerlo una sola vez al montar deja colores
// del tema anterior hasta recargar: lo que pinta con valores literales (Leaflet, SVG, canvas) usa este
// hook para enterarse del cambio. Lo que se puede pintar con tokens CSS no lo necesita.

function esOscuro(): boolean {
  return typeof document !== 'undefined' && document.documentElement.dataset.theme === 'dark'
}

function suscribir(avisar: () => void): () => void {
  if (typeof MutationObserver === 'undefined') return () => {}
  const mo = new MutationObserver(avisar)
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
  return () => mo.disconnect()
}

/** true con el modo oscuro activo; se actualiza al cambiar el tema sin recargar. */
export function useTemaOscuro(): boolean {
  return useSyncExternalStore(suscribir, esOscuro, () => false)
}
