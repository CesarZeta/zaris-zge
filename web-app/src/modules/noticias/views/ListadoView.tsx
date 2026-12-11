import { useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { AvisoBuscar, useBusquedaDiferida } from '../../../ui/busqueda'
import { ThOrden, useOrden, type Orden } from '../../../ui/orden'
import { useListadoNoticias } from '../hooks/useNoticias'
import { LIMITE_LISTADO } from '../lib/api'
import { ESTADO_ETIQUETA, type CampoOrden, type EstadoNoticia, type FiltrosNoticias } from '../lib/types'
import { PastillaEstado } from '../components/PastillaEstado'
import { fechaHora } from '../lib/formato'
import s from '../Noticias.module.css'

const INICIAL: FiltrosNoticias = { q: '', estado: '', desde: '', hasta: '' }

// La última búsqueda, para restablecerla al volver de una nota (guardar o «Volver al listado»). En memoria:
// dura lo que dura el módulo abierto en el iframe.
let ultima: { filtros: FiltrosNoticias; orden: Orden<CampoOrden> | null } | null = null

/** Listado de noticias del municipio: panel de búsqueda (§15), búsqueda diferida y columnas
 *  ordenables (§23). */
export function ListadoView() {
  const navigate = useNavigate()
  const { borrador, setBorrador, aplicado, buscar, buscado, version } =
    useBusquedaDiferida(INICIAL, ultima?.filtros ?? null)
  const { orden, alternar } = useOrden<CampoOrden>(ultima?.orden ?? null)
  useEffect(() => {
    if (aplicado) ultima = { filtros: aplicado, orden }
  }, [aplicado, orden])
  const listado = useListadoNoticias(aplicado, orden, version)
  const filas = listado.data?.filas ?? []
  const total = listado.data?.total ?? 0

  // «Listado»: limpia los filtros y busca todo. La búsqueda sale en el render siguiente, cuando `buscar`
  // ya ve los filtros limpios.
  const pedirListado = useRef(false)
  useEffect(() => {
    if (!pedirListado.current) return
    pedirListado.current = false
    buscar()
  }, [buscar])

  const set = <K extends keyof FiltrosNoticias>(k: K, v: FiltrosNoticias[K]) => setBorrador({ ...borrador, [k]: v })

  return (
    <div className={s.pagina}>
      <header>
        <h1 className={s.titulo}>Noticias</h1>
        <p className={s.bajada}>
          Las noticias publicadas aparecen en el portal del vecino. Publicar no le manda ningún aviso: las ve al
          entrar.
        </p>
      </header>

      <form className={s.panelBusqueda} onSubmit={(e) => { e.preventDefault(); buscar() }}>
        <div className={s.panelRotulo}>Buscar noticia existente</div>
        <div className={s.panelFila}>
          <input
            className={s.panelInput}
            value={borrador.q}
            onChange={(e) => set('q', e.target.value)}
            placeholder="Palabras del título o del resumen…"
            aria-label="Buscar en el título o el resumen"
          />
          <select className={s.select} value={borrador.estado} aria-label="Estado"
                  onChange={(e) => set('estado', e.target.value as FiltrosNoticias['estado'])}>
            <option value="">Todas (menos las dadas de baja)</option>
            {(Object.keys(ESTADO_ETIQUETA) as EstadoNoticia[]).map((e) => (
              <option key={e} value={e}>{ESTADO_ETIQUETA[e]}</option>
            ))}
          </select>
          <label className={s.fechaFiltro}>
            Alta desde
            <input type="date" className={s.select} value={borrador.desde} onChange={(e) => set('desde', e.target.value)} />
          </label>
          <label className={s.fechaFiltro}>
            hasta
            <input type="date" className={s.select} value={borrador.hasta} onChange={(e) => set('hasta', e.target.value)} />
          </label>
          <button type="submit" className={s.btnPrimario}>Buscar</button>
          <button type="button" className={s.btnAcento} onClick={() => navigate('/noticias/nueva')}>+ Nueva</button>
          <button type="button" className={s.btnContorno}
                  onClick={() => { pedirListado.current = true; setBorrador({ ...INICIAL }) }}>
            Listado
          </button>
        </div>
      </form>

      {!buscado ? (
        <AvisoBuscar texto="Elegí qué noticias querés ver y presioná Buscar." />
      ) : listado.isError ? (
        <div className={s.error} role="alert">No se pudo cargar el listado: {(listado.error as Error).message}</div>
      ) : listado.isLoading ? (
        <p className={s.nota_muted}>Buscando…</p>
      ) : filas.length === 0 ? (
        <p className={s.nota_muted}>No hay noticias con esos filtros.</p>
      ) : (
        <>
          {total > filas.length ? (
            <p className={s.aviso}>
              Se muestran las primeras {LIMITE_LISTADO} de {total}: acotá por texto, estado o fechas.
            </p>
          ) : null}
          <div className={s.tablaWrap}>
            <table className={s.tabla}>
              <thead>
                <tr>
                  <ThOrden campo="titulo" orden={orden} onOrdenar={alternar}>Título</ThOrden>
                  <ThOrden campo="estado" orden={orden} onOrdenar={alternar}>Estado</ThOrden>
                  <ThOrden campo="fecha_publicacion" orden={orden} onOrdenar={alternar}>Publicación</ThOrden>
                  <ThOrden campo="visible_hasta" orden={orden} onOrdenar={alternar}>Visible hasta</ThOrden>
                  <ThOrden campo="fecha_alta" orden={orden} onOrdenar={alternar}>Alta</ThOrden>
                </tr>
              </thead>
              <tbody>
                {filas.map((n) => (
                  <tr key={n.id_noticia} className={s.filaClic} tabIndex={0}
                      onClick={() => navigate(`/noticias/${n.id_noticia}`)}
                      onKeyDown={(e) => { if (e.key === 'Enter') navigate(`/noticias/${n.id_noticia}`) }}>
                    <td className={s.celdaTitulo}>{n.titulo}</td>
                    <td><PastillaEstado estado={n.estado} /></td>
                    <td>{fechaHora(n.fecha_publicacion)}</td>
                    <td>{fechaHora(n.visible_hasta)}</td>
                    <td>{fechaHora(n.fecha_alta)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}
