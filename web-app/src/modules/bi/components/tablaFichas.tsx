import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'

// ── Tabla o fichas, según el ancho ────────────────────────────────────────────
// Compartido por todos los tableros de Datos (Atención, Ejecutivos, Trámites).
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

// Ancho actual de un contenedor (0 hasta la primera medición). Para grillas que
// tienen que pasar a una columna cuando no entran (una dona con mínimo de 300 px
// al lado de una tabla le dejaba a la tabla 40 px).
export function useAncho() {
  const ref = useRef<HTMLDivElement>(null)
  const [ancho, setAncho] = useState(0)
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    setAncho(el.clientWidth)
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(() => setAncho(el.clientWidth))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return { ref, ancho }
}

// Ficha de una fila (modo angosto): el nombre arriba y las cifras en una grilla
// que se acomoda sola al ancho.
export function FichaTabla({ nombre, datos, fondo, sangria }: {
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
