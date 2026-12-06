import { useEffect, useRef, useState, type ReactNode } from 'react'

// Página única con barra fija (índice de secciones + panel de filtros + sección activa), copiada
// del Operativo de reclamos para los tableros de trámites (2026-12-06): mismo cover sobre el
// padding del scroller, scroll-spy por posición con lock durante el salto y z-index 1100.
export interface SeccionTablero { id: string; label: string; desc: string }

export function TableroPagina({ secciones, panel, etiqueta, children, listo }: {
  secciones: SeccionTablero[]
  /** Panel «Filtrado de análisis». */
  panel: ReactNode
  /** Texto a la derecha del índice (gestión elegida, «solo tu gestión»…). */
  etiqueta?: ReactNode
  children: ReactNode
  /** Se pasa cuando los filtros ya están listos: re-engancha el scroll-spy. */
  listo: unknown
}) {
  const stickyRef = useRef<HTMLDivElement>(null)
  const [stickyH, setStickyH] = useState(200)
  const [activa, setActiva] = useState(secciones[0]?.id)
  const lockHastaRef = useRef(0)
  const calcularRef = useRef<() => void>(() => {})

  useEffect(() => {
    const el = stickyRef.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(() => setStickyH(el.offsetHeight))
    ro.observe(el)
    setStickyH(el.offsetHeight)
    return () => ro.disconnect()
  }, [listo])

  useEffect(() => {
    let raf = 0
    let timer: number | undefined
    const calcular = () => {
      raf = 0
      if (Date.now() < lockHastaRef.current) return
      const rect = stickyRef.current?.getBoundingClientRect()
      const limite = (rect ? rect.bottom : stickyH) + 24
      let actual = secciones[0]?.id
      for (const s of secciones) {
        const el = document.getElementById(s.id)
        if (el && el.getBoundingClientRect().top <= limite) actual = s.id
      }
      setActiva((prev) => (prev === actual ? prev : actual))
    }
    calcularRef.current = calcular
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(calcular)
      window.clearTimeout(timer)
      timer = window.setTimeout(calcular, 120)
    }
    window.addEventListener('scroll', onScroll, true)
    window.addEventListener('resize', onScroll)
    calcular()
    return () => {
      window.removeEventListener('scroll', onScroll, true)
      window.removeEventListener('resize', onScroll)
      if (raf) cancelAnimationFrame(raf)
      window.clearTimeout(timer)
    }
  }, [listo, stickyH, secciones])

  const irA = (id: string) => {
    setActiva(id)
    lockHastaRef.current = Date.now() + 900
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    window.setTimeout(() => calcularRef.current(), 1000)
  }
  const sec = secciones.find((s) => s.id === activa) ?? secciones[0]

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 48, ['--bi-sticky' as string]: `${stickyH}px` } as React.CSSProperties}>
      <div ref={stickyRef} style={stickyStyle}>
        <div aria-hidden="true" style={coverStyle} />
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginBottom: 8 }}>
          <nav aria-label="Secciones del tablero" style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
            {secciones.map((s) => (
              <button key={s.id} type="button" onClick={() => irA(s.id)} aria-current={activa === s.id ? 'true' : undefined}
                style={indiceBtnStyle(activa === s.id)}>
                {s.label}
              </button>
            ))}
          </nav>
          {etiqueta && (
            <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-display)', fontSize: '0.78rem', color: 'var(--fg-2)' }}>{etiqueta}</span>
          )}
        </div>
        {panel}
        <div style={seccionActivaStyle} aria-live="polite">
          <span style={{ fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--fg-3)', fontWeight: 600 }}>Sección</span>
          <span style={{ fontSize: '1.05rem', fontWeight: 700, color: 'var(--fg-1)' }}>{sec?.label}</span>
          <span style={{ fontSize: '0.8rem', color: 'var(--fg-3)' }}>— {sec?.desc}</span>
        </div>
      </div>
      {children}
    </div>
  )
}

const stickyStyle: React.CSSProperties = {
  position: 'sticky', top: 0, zIndex: 1100, background: 'var(--zaris-cream)', padding: '8px 0 0',
  borderBottom: '1px solid var(--border-primary)',
}
// Tapa el padding-top del scroller embebido por encima de la barra pegada.
const coverStyle: React.CSSProperties = { position: 'absolute', top: -24, left: 0, right: 0, height: 24, background: 'var(--zaris-cream)' }
const seccionActivaStyle: React.CSSProperties = {
  display: 'flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap', fontFamily: 'var(--font-display)', padding: '8px 2px 8px',
}
function indiceBtnStyle(active: boolean): React.CSSProperties {
  return {
    fontFamily: 'var(--font-display)', fontSize: '0.84rem', fontWeight: 600, padding: '6px 12px', borderRadius: 8,
    border: `1px solid ${active ? 'var(--zaris-orange)' : 'transparent'}`,
    background: active ? 'var(--zaris-orange)' : 'transparent', color: active ? '#fff' : 'var(--zaris-orange)', cursor: 'pointer',
  }
}
