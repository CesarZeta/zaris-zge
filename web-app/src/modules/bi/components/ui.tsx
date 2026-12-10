import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'

// ── KpiCard ───────────────────────────────────────────────────────────────────
// Tarjeta de número grande con etiqueta. `accent` colorea el valor. Compacta
// (2026-08-30): la fila de KPIs de cada sección va en UNA línea mientras entre
// (KpiRow la parte en filas parejas si no).
export function KpiCard({
  label,
  value,
  accent = 'var(--fg-1)',
  sub,
}: {
  label: string
  value: ReactNode
  accent?: string
  sub?: string
}) {
  return (
    <div
      style={{
        background: 'var(--surface-100)',
        border: '1px solid var(--border-primary)',
        borderRadius: 12,
        padding: '12px 14px',
        display: 'flex',
        flexDirection: 'column',
        gap: 3,
        minWidth: 0,
      }}
    >
      <span
        style={{
          fontFamily: 'var(--font-display)',
          fontSize: '0.68rem',
          textTransform: 'uppercase',
          letterSpacing: '0.05em',
          color: 'var(--fg-3)',
          fontWeight: 600,
          whiteSpace: 'nowrap',
          overflow: 'hidden',
          textOverflow: 'ellipsis',
        }}
        title={label}
      >
        {label}
      </span>
      <span data-kpi-valor="" style={{ fontFamily: 'var(--font-display)', fontSize: '1.6rem', fontWeight: 700, lineHeight: 1.05, color: accent, whiteSpace: 'nowrap' }}>
        {value}
      </span>
      {sub && (
        <span style={{ fontSize: '0.7rem', color: 'var(--fg-3)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }} title={sub}>
          {sub}
        </span>
      )}
    </div>
  )
}

// Fila de KPIs: N columnas iguales en UNA línea mientras las cifras entren
// (César, 2026-08-30). Si no entran (área de contenido angosta), pasa a filas
// parejas: 6 → 3 + 3 → 2 × 3 → 1 por fila; 4 → 2 + 2 → 1 (César, 2026-12-10).
// Mide el ancho NATURAL de cada cifra (no el de su caja) al cambiar el ancho de
// la fila o el texto, así el número de columnas no depende de sí mismo.
const KPI_GAP = 10
const KPI_RELLENO = 30 // padding 14 + 14 y el borde de KpiCard

export function KpiRow({ n, children }: { n: number; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  const [cols, setCols] = useState(n)

  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    const recalcular = () => {
      let necesario = 0
      el.querySelectorAll('[data-kpi-valor]').forEach((v) => {
        const r = document.createRange()
        r.selectNodeContents(v)
        necesario = Math.max(necesario, r.getBoundingClientRect().width)
      })
      const ancho = el.clientWidth
      if (!ancho || !necesario) return
      const divisores = Array.from({ length: n }, (_, i) => n - i).filter((d) => n % d === 0)
      const entra = divisores.find((d) => (ancho - KPI_GAP * (d - 1)) / d >= necesario + KPI_RELLENO)
      setCols(entra ?? 1)
    }
    recalcular()
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(recalcular)
    ro.observe(el)
    const mo = new MutationObserver(recalcular)
    mo.observe(el, { subtree: true, childList: true, characterData: true })
    return () => { ro.disconnect(); mo.disconnect() }
  }, [n])

  return (
    <div ref={ref} style={{ display: 'grid', gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`, gap: KPI_GAP }}>
      {children}
    </div>
  )
}

// ── ChartCard ─────────────────────────────────────────────────────────────────
// Contenedor con título para envolver una visualización.
export function ChartCard({
  title,
  children,
  height,
  action,
  nota,
}: {
  title: string
  children: ReactNode
  height?: number
  action?: ReactNode
  /** Aclaración en minúscula al lado del título (ej. "últimos 12 meses"). */
  nota?: string
}) {
  return (
    <div
      style={{
        background: 'var(--surface-100)',
        border: '1px solid var(--border-primary)',
        borderRadius: 12,
        padding: '14px 16px 8px',
        display: 'flex',
        flexDirection: 'column',
        minWidth: 0,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, margin: '0 0 10px' }}>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, minWidth: 0, flexWrap: 'wrap' }}>
          <h3
            style={{
              fontFamily: 'var(--font-display)',
              fontSize: '0.92rem',
              fontWeight: 600,
              color: 'var(--fg-1)',
              margin: 0,
            }}
          >
            {title}
          </h3>
          {nota && (
            <span style={{ fontFamily: 'var(--font-display)', fontSize: '0.74rem', color: 'var(--fg-3)', textTransform: 'lowercase' }}>
              {nota}
            </span>
          )}
        </div>
        {action}
      </div>
      <div style={{ height: height ?? 280, width: '100%' }}>{children}</div>
    </div>
  )
}

// ── Estados de carga / vacío ────────────────────────────────────────────────────
export function CenterMsg({ children }: { children: ReactNode }) {
  return (
    <div
      style={{
        height: '100%',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: 'var(--fg-3)',
        fontSize: '0.84rem',
        textAlign: 'center',
        padding: 12,
      }}
    >
      {children}
    </div>
  )
}
