import { useRef } from 'react'
import { Search } from 'lucide-react'
import { headerMunicipio } from '../../lib/municipioActivo'
import { useAuthStore } from '../../stores/auth'

// Lupa de ayuda del shell DEV (localhost:5173): monta el MISMO panel que el shell vanilla de
// producción (frontend/js/ayuda.js + frontend/css/ayuda.css), cargado recién al primer clic. Este
// topbar no existe embebido en el iframe, así que en producción el panel nunca se baja desde acá.
// Base de conocimiento, fase 2: planes/superpowers/plans/2026-12-10-base-conocimiento-personal.md

const API = import.meta.env.VITE_API_BASE as string

async function buscar(q: string, pantalla: string | null) {
  const p = new URLSearchParams()
  if (q) p.set('q', q)
  if (pantalla) p.set('pantalla', pantalla)
  const token = useAuthStore.getState().accessToken
  const res = await fetch(`${API}/api/v1/ayuda?${p.toString()}`, {
    headers: { ...headerMunicipio(), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

export function BotonAyuda() {
  const montado = useRef(false)

  // El primer clic carga el panel y lo abre; desde ahí el botón lo maneja el propio panel.
  async function primerClic(boton: HTMLButtonElement) {
    if (montado.current) return
    montado.current = true
    await import('../../../../frontend/css/ayuda.css')
    await import('../../../../frontend/js/ayuda.js')
    const ayuda = window.ZarisAyuda
    if (!ayuda) return
    ayuda.montar({
      boton,
      arriba: 52,
      abajo: 30,
      buscar,
      pantallaActual: () => ayuda.pantallaDeUrl('web-app/dist/index.html' + window.location.hash),
      irA: (codigo) => {
        const url = ayuda.urlDePantalla(codigo)
        const i = url ? url.indexOf('#') : -1
        if (url && i >= 0) window.location.hash = url.slice(i)
      },
    })
    ayuda.abrir()
  }

  return (
    <button
      type="button"
      aria-label="Ayuda"
      title="Ayuda"
      onClick={(e) => { void primerClic(e.currentTarget) }}
      style={{
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        width: 34, height: 34, border: 'none', background: 'transparent',
        borderRadius: 8, color: 'var(--fg-3)', cursor: 'pointer',
      }}
    >
      <Search size={16} strokeWidth={1.5} />
    </button>
  )
}
