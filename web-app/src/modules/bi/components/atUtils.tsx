import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'

// Helpers compartidos por las secciones del tablero de ATENCIÓN (F6, 2026-09-19):
// formateo de porcentajes / minutos / variaciones, el triangulito de variación
// vs período anterior (mismo criterio que la matriz del Ejecutivo) y la tabla
// sin scroll horizontal del módulo (regla de César 2026-09-01).

export const pct = (v: number | null | undefined) => (v == null ? '—' : `${v}%`)
export const minutos = (v: number | null | undefined) => (v == null ? '—' : `${v} min`)
export const num = (v: number | null | undefined) => (v == null ? '—' : v.toLocaleString('es-AR'))

export function varTxt(v: number | null | undefined): string {
  if (v == null) return '—'
  return `${v > 0 ? '+' : ''}${v}%`
}

// Variación de VOLUMEN (turnos otorgados, derivaciones, reservas): más no es ni
// bueno ni malo, es demanda atendida → color neutro. Para indicadores con
// valoración (ausentismo, espera) se usa Tri.
export const VAR_NEUTRO = 'var(--fg-1)'

// Triangulito de variación vs período anterior: dirección real (▲ subió / ▼
// bajó), color por VALORACIÓN (verde mejora, rojo empeora; `invertir` para
// "menos es mejor": ausentismo, espera, cancelación). ■ gris sin variación o sin
// dato previo. Copiado del Ejecutivo (ResumenEjSection) para no cruzar imports
// entre tableros.
export function Tri({ actual, anterior, invertir }: {
  actual: number | null | undefined
  anterior: number | null | undefined
  invertir?: boolean
}) {
  const base: React.CSSProperties = { marginLeft: 5, fontSize: '0.6rem', verticalAlign: 'middle' }
  if (actual == null || anterior == null) {
    return <span aria-hidden="true" style={{ ...base, color: 'var(--fg-3)', opacity: 0.55 }} title="Sin dato del período anterior">■</span>
  }
  const delta = actual - anterior
  if (Math.abs(delta) < 0.05) {
    return <span aria-hidden="true" style={{ ...base, color: 'var(--fg-3)' }} title={`Sin variación (anterior: ${anterior})`}>■</span>
  }
  const mejora = invertir ? delta < 0 : delta > 0
  return (
    <span aria-hidden="true" style={{ ...base, color: mejora ? '#1f8a65' : '#cf2d56' }} title={`Período anterior: ${anterior}`}>
      {delta > 0 ? '▲' : '▼'}
    </span>
  )
}

// ── Tabla o fichas, según el ancho ────────────────────────────────────────────
// Ninguna tabla del módulo lleva scroll horizontal (regla de César 2026-09-01).
// Con muchas columnas numéricas, ni partiendo los nombres entran en una tarjeta
// angosta (área de contenido < ~650 px): las cifras no se pueden partir. Este
// hook mide la tabla en el layout (antes de pintar) y, si no entra, avisa que hay
// que mostrar las filas como FICHAS (nombre arriba + grilla «indicador: valor»).
// Vuelve a la tabla cuando el contenedor alcanza el ancho que la tabla necesitaba,
// y re-mide cuando cambian los datos (`dep`, que tiene que ser ESTABLE entre
// renders: un valor de react-query o un string, nunca un arreglo armado en el
// render, porque cada render volvería a la tabla y el cambio no terminaría).
export function useCabeTabla(dep: unknown) {
  const contRef = useRef<HTMLDivElement>(null)
  const tablaRef = useRef<HTMLTableElement>(null)
  const necesario = useRef(0)
  const [fichas, setFichas] = useState(false)
  const [depPrevio, setDepPrevio] = useState(dep)

  // Datos nuevos: volver a probar la tabla (en el render, como recomienda React
  // para derivar estado de una prop; la medición de abajo decide antes de pintar).
  if (dep !== depPrevio) {
    setDepPrevio(dep)
    setFichas(false)
  }

  useLayoutEffect(() => {
    if (fichas) return
    const t = tablaRef.current
    const c = contRef.current
    if (t && c && t.scrollWidth > c.clientWidth + 1) {
      necesario.current = t.scrollWidth
      setFichas(true)
    }
  }, [fichas, dep])

  // Cambios de ancho del contenedor, y de la tabla (desplegar filas la puede
  // ensanchar): pasar a fichas o volver a la tabla.
  useLayoutEffect(() => {
    const c = contRef.current
    if (!c || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(() => {
      const w = c.clientWidth
      const t = tablaRef.current
      if (fichas) {
        if (w >= necesario.current) setFichas(false)
      } else if (t && t.scrollWidth > w + 1) {
        necesario.current = t.scrollWidth
        setFichas(true)
      }
    })
    ro.observe(c)
    if (!fichas && tablaRef.current) ro.observe(tablaRef.current)
    return () => ro.disconnect()
  }, [fichas, dep])

  return { contRef, tablaRef, fichas }
}

// Ficha de una fila (modo angosto): el nombre arriba y las cifras en una grilla
// que se acomoda sola al ancho.
export function FichaAt({ nombre, datos, fondo, sangria }: {
  nombre: ReactNode
  datos: { etiqueta: string; valor: ReactNode; color?: string }[]
  fondo?: string
  sangria?: boolean
}) {
  return (
    <div role="listitem" style={{ ...fichaStyle, background: fondo, paddingLeft: sangria ? 22 : fichaStyle.paddingLeft }}>
      <div style={fichaNombreStyle}>{nombre}</div>
      <dl style={fichaGridStyle}>
        {datos.map((d) => (
          <div key={d.etiqueta} style={{ minWidth: 0 }}>
            <dt style={fichaDtStyle}>{d.etiqueta}</dt>
            <dd style={{ ...fichaDdStyle, color: d.color }}>{d.valor}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

// Las columnas numéricas van a su ancho mínimo (width 1%, nowrap en el td) y las
// columnas de TEXTO (`texto: true`) absorben el resto envolviendo con
// overflowWrap 'anywhere' (el único valor que reduce el min-content). Los th NO
// llevan nowrap: en cards angostas se parten en dos líneas. Si aun así no entra,
// la tabla pasa a fichas (useCabeTabla).
export interface ColumnaAt<T> {
  header: string
  render: (fila: T) => ReactNode
  /** Columna de nombres: alineada a la izquierda y envuelve. */
  texto?: boolean
  color?: string
}

export function TablaAt<T>({ columnas, filas, keyOf, total, maxAlto }: {
  columnas: ColumnaAt<T>[]
  filas: T[]
  keyOf: (fila: T) => string | number
  /** Fila de totales (opcional), se pinta al pie con fondo. */
  total?: T
  /** Alto máximo con scroll VERTICAL (nunca horizontal). */
  maxAlto?: number
}) {
  // Por contenido, no por referencia: hay llamadas que arman las filas en cada
  // render (un .slice o un .map) y eso reiniciaría la medición sin fin.
  const { contRef, tablaRef, fichas } = useCabeTabla(JSON.stringify([filas, total]))
  const textos = columnas.filter((c) => c.texto)
  const numericas = columnas.filter((c) => !c.texto)
  const ficha = (f: T, key: string | number, fondo?: string) => (
    <FichaAt
      key={key}
      nombre={textos.map((c) => <span key={c.header}>{c.render(f)}</span>)}
      datos={numericas.map((c) => ({ etiqueta: c.header, valor: c.render(f), color: c.color }))}
      fondo={fondo}
    />
  )
  const tabla = fichas ? (
    <div role="list">
      {filas.map((f) => ficha(f, keyOf(f)))}
      {total && ficha(total, '__total', 'var(--surface-400)')}
    </div>
  ) : (
    <table ref={tablaRef} style={tableStyle}>
      <thead>
        <tr>
          {columnas.map((c) => (
            <th key={c.header} style={c.texto ? thTextoStyle : thStyle}>{c.header}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {filas.map((f) => (
          <tr key={keyOf(f)}>
            {columnas.map((c) => (
              <td key={c.header} style={{ ...(c.texto ? tdTextoStyle : tdStyle), color: c.color }}>{c.render(f)}</td>
            ))}
          </tr>
        ))}
        {total && (
          <tr style={{ background: 'var(--surface-400)' }}>
            {columnas.map((c) => (
              <td key={c.header} style={{ ...(c.texto ? tdTextoStyle : tdStyle), fontWeight: 700 }}>{c.render(total)}</td>
            ))}
          </tr>
        )}
      </tbody>
    </table>
  )
  if (maxAlto) {
    return <div ref={contRef} style={{ maxHeight: maxAlto, overflowY: 'auto', overflowX: 'hidden', paddingRight: 10 }}>{tabla}</div>
  }
  return <div ref={contRef} style={{ minWidth: 0 }}>{tabla}</div>
}

export const cardStyle: React.CSSProperties = {
  background: 'var(--surface-100)', border: '1px solid var(--border-primary)',
  borderRadius: 12, padding: '14px 16px', minWidth: 0,
}
export const h3Style: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.92rem', fontWeight: 600,
  color: 'var(--fg-1)', margin: '0 0 4px',
}
export const notaStyle: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.72rem', color: 'var(--fg-3)',
  margin: '0 0 10px',
}

const tableStyle: React.CSSProperties = {
  width: '100%', borderCollapse: 'collapse',
  fontFamily: 'var(--font-display)', fontSize: '0.8rem', color: 'var(--fg-1)',
}
const thStyle: React.CSSProperties = {
  textAlign: 'right', padding: '6px 6px', fontSize: '0.68rem', textTransform: 'uppercase',
  letterSpacing: '0.05em', color: 'var(--fg-3)', fontWeight: 700,
  borderBottom: '2px solid var(--zaris-orange)', width: '1%',
  position: 'sticky', top: 0, background: 'var(--surface-100)',
}
const thTextoStyle: React.CSSProperties = { ...thStyle, textAlign: 'left', width: 'auto' }
const tdStyle: React.CSSProperties = {
  textAlign: 'right', padding: '6px 6px', whiteSpace: 'nowrap',
  borderBottom: '1px solid var(--border-primary)',
}
const tdTextoStyle: React.CSSProperties = {
  ...tdStyle, textAlign: 'left', whiteSpace: 'normal', overflowWrap: 'anywhere',
}

const fichaStyle: React.CSSProperties = {
  padding: '8px 6px', borderBottom: '1px solid var(--border-primary)',
  fontFamily: 'var(--font-display)', fontSize: '0.8rem', color: 'var(--fg-1)',
}
const fichaNombreStyle: React.CSSProperties = { overflowWrap: 'anywhere', marginBottom: 6 }
const fichaGridStyle: React.CSSProperties = {
  display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(88px, 1fr))',
  gap: '6px 12px', margin: 0,
}
const fichaDtStyle: React.CSSProperties = {
  fontSize: '0.62rem', textTransform: 'uppercase', letterSpacing: '0.05em',
  color: 'var(--fg-3)', fontWeight: 700, overflowWrap: 'anywhere',
}
const fichaDdStyle: React.CSSProperties = { margin: 0, whiteSpace: 'nowrap', fontWeight: 500 }
