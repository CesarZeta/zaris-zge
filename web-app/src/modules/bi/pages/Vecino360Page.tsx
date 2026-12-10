import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Bar, BarChart, CartesianGrid, Cell, Label, LabelList, Legend, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { useMiArea } from '../hooks/useBi'
import { AvisoAcceso } from '../components/AvisoAcceso'
import { ChartCard, CenterMsg, KpiCard, KpiRow } from '../components/ui'
import { AXIS, DonaCentro, Seccion, exportBtnStyle, legendStyle, pieLabel, tooltipStyle, totalDe } from '../components/SeccionHeader'
import { TotalLabel, TotalLabelH } from '../components/barLabels'
import { exportarCsv, hoyISO } from '../components/exportCsv'
import { periodoEjecutivoDefault, periodoEnLetras } from '../lib/periodo'
import { PALETA_CATEGORICA, labelCanal, labelMes } from '../lib/theme'
import {
  COLOR_TIPO_V360, LABEL_TIPO_V360, TIPOS_V360, TOPE_EXPORTACION_V360, traerListaCompletaV360, useEvolucionV360, useListaV360, useLocalidadesV360,
  usePorCanalV360, usePorCantidadTiposV360, usePorLocalidadV360, usePorTipoV360, useResumenV360,
  type FiltrosV360, type FilaListaV360, type OrdenListaV360, type SujetoV360, type TipoV360, type VistaListaV360,
} from '../lib/vecino360'
import { ThOrden, useOrden } from '../../../ui/orden'
import { useNotificationsStore } from '../../../stores/notifications'
import { esAdministrador, useAuthStore } from '../../../stores/auth'

// Tablero «Vecino 360» (spec Vecino 360 §8.2, fase 4b, 2026-12-05): panorama de la gente que
// interactúa con el municipio. Es un tablero: carga al entrar (no lleva búsqueda diferida, §23).
// Las listas se exportan enteras, con nombre y localidad (sin documento ni contacto): pedido de
// César del 2026-12-06, que reemplaza la propuesta de no exportarlas (spec §8.2).

const MESES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
const POR_PAGINA = 20
const TOP_LOCALIDADES = 10

function defecto(sujeto: SujetoV360 = 'ciudadano'): FiltrosV360 {
  return { sujeto, ...periodoEjecutivoDefault() }
}

export function Vecino360Page() {
  const nivel = useAuthStore((s) => s.user?.nivel_acceso ?? 99)
  const miArea = useMiArea()
  const veTodo = miArea.data?.todo_municipio ?? esAdministrador(nivel)
  const [f, setF] = useState<FiltrosV360>(() => defecto())
  const nombres = f.sujeto === 'ciudadano'
    ? { plural: 'vecinos', Plural: 'Vecinos', singular: 'vecino' }
    : { plural: 'empresas', Plural: 'Empresas', singular: 'empresa' }
  const periodo = periodoEnLetras(f).actual

  if (miArea.isError) return <AvisoAcceso texto={(miArea.error as Error).message} />

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 40 }}>
      <Filtros f={f} onChange={setF} />
      {!veTodo && miArea.data?.subarea && (
        <p style={{ margin: 0, fontFamily: 'var(--font-display)', fontSize: '0.84rem', color: 'var(--fg-2)' }}>
          Ves solo las interacciones de tu gestión: <strong style={{ color: 'var(--fg-1)' }}>{miArea.data.subarea}</strong>.
        </p>
      )}

      <Seccion id="resumen" titulo={`${nombres.Plural} que interactúan con el municipio`} periodo={periodo}>
        <Tarjetas f={f} nombres={nombres} />
        <div style={grid2}>
          <GraficoPorTipo f={f} nombres={nombres} />
          <GraficoCantidadTipos f={f} nombres={nombres} />
        </div>
        <div style={grid2}>
          <GraficoLocalidad f={f} nombres={nombres} />
          <GraficoCanal f={f} />
        </div>
        <GraficoEvolucion f={f} nombres={nombres} />
      </Seccion>

      <Seccion id="listas" titulo={`${nombres.Plural}, uno por uno`} periodo={periodo}
        subtitulo="Un clic en el nombre abre la ficha en «Interacciones».">
        <Lista f={f} vista="mas_interacciones" titulo="Con más interacciones" />
        <Lista f={f} vista="abiertos_antiguos" titulo="Con asuntos abiertos más antiguos" />
      </Seccion>
    </div>
  )
}

interface Nombres { plural: string; Plural: string; singular: string }

// ── Filtros ──────────────────────────────────────────────────────────────────
function Filtros({ f, onChange }: { f: FiltrosV360; onChange: (f: FiltrosV360) => void }) {
  const set = (patch: Partial<FiltrosV360>) => onChange({ ...f, ...patch })
  const localidades = useLocalidadesV360(f.sujeto)
  const anioActual = new Date().getFullYear()
  const anios = [anioActual - 2, anioActual - 1, anioActual]
  const meses = f.meses ?? []
  const def = useMemo(() => defecto(f.sujeto), [f.sujeto])
  const hayFiltros = !!(f.desde || f.hasta || f.tipo || f.localidad || f.anio !== def.anio
    || meses.join(',') !== (def.meses ?? []).join(','))

  const toggleMes = (m: number) => {
    const nuevo = meses.includes(m) ? meses.filter((x) => x !== m) : [...meses, m].sort((a, b) => a - b)
    set({ meses: nuevo.length ? nuevo : undefined, anio: f.anio ?? anioActual, desde: undefined, hasta: undefined })
  }

  return (
    <div style={panel}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <h2 style={tituloPanel}>Filtrado de análisis</h2>
        <div role="radiogroup" aria-label="Vecinos o empresas" style={{ display: 'flex', gap: 4 }}>
          {(['ciudadano', 'empresa'] as SujetoV360[]).map((s) => (
            <button key={s} type="button" role="radio" aria-checked={f.sujeto === s}
              onClick={() => onChange({ ...f, sujeto: s, localidad: undefined,
                                        tipo: s === 'empresa' && (f.tipo === 'turno' || f.tipo === 'entrada') ? undefined : f.tipo })}
              style={chip(f.sujeto === s)}>
              {s === 'ciudadano' ? 'Vecinos' : 'Empresas'}
            </button>
          ))}
        </div>
        {hayFiltros && (
          <button type="button" onClick={() => onChange(def)} style={{ ...btnOutline, marginLeft: 'auto' }}>
            Limpiar filtros
          </button>
        )}
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, alignItems: 'flex-end' }}>
        <div>
          <label style={labelSt}>Año</label>
          <div style={{ display: 'flex', gap: 4 }}>
            {anios.map((y) => (
              <button key={y} type="button" style={chip(f.anio === y)}
                onClick={() => set(f.anio === y ? { anio: undefined } : { anio: y, desde: undefined, hasta: undefined })}>
                {y}
              </button>
            ))}
          </div>
        </div>
        <div>
          <label style={labelSt}>Meses {f.anio ? `de ${f.anio}` : `(${anioActual})`}</label>
          <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', alignItems: 'center' }}>
            {MESES.map((m) => (
              <button key={m} type="button" role="checkbox" aria-checked={meses.includes(m)} onClick={() => toggleMes(m)}
                style={chip(meses.includes(m))}>{m}</button>
            ))}
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, marginLeft: 6, fontFamily: 'var(--font-display)', fontSize: '0.78rem', fontWeight: 600, color: 'var(--fg-1)', cursor: 'pointer' }}>
              <input type="checkbox" checked={meses.length === 12}
                onChange={() => set(meses.length === 12 ? { meses: undefined }
                  : { meses: MESES, anio: f.anio ?? anioActual, desde: undefined, hasta: undefined })} />
              Seleccionar año completo
            </label>
          </div>
        </div>
        <div>
          <label style={labelSt}>Desde</label>
          <input type="date" value={f.desde ?? ''} style={input}
            onChange={(e) => set({ desde: e.target.value || undefined, anio: undefined, meses: undefined })} />
        </div>
        <div>
          <label style={labelSt}>Hasta</label>
          <input type="date" value={f.hasta ?? ''} style={input}
            onChange={(e) => set({ hasta: e.target.value || undefined, anio: undefined, meses: undefined })} />
        </div>
        <div>
          <label style={labelSt}>Tipo</label>
          <select value={f.tipo ?? ''} style={input} onChange={(e) => set({ tipo: (e.target.value || undefined) as TipoV360 | undefined })}>
            <option value="">Todos</option>
            {TIPOS_V360.filter((t) => f.sujeto === 'ciudadano' || t === 'reclamo' || t === 'tramite').map((t) => (
              <option key={t} value={t}>{LABEL_TIPO_V360[t]}</option>
            ))}
          </select>
        </div>
        <div>
          <label style={labelSt}>Localidad de la ficha</label>
          <select value={f.localidad ?? ''} style={{ ...input, maxWidth: 240 }} onChange={(e) => set({ localidad: e.target.value || undefined })}>
            <option value="">Todas</option>
            {(localidades.data ?? []).map((l) => <option key={l.clave} value={l.clave}>{l.localidad}</option>)}
          </select>
        </div>
      </div>
    </div>
  )
}

// ── Tarjetas ─────────────────────────────────────────────────────────────────
function Tarjetas({ f, nombres }: { f: FiltrosV360; nombres: Nombres }) {
  const r = useResumenV360(f)
  const d = r.data
  const v = (n: number | undefined) => (r.isLoading ? '…' : (n ?? 0).toLocaleString('es-AR'))
  return (
    <KpiRow n={4}>
      <KpiCard label={`${nombres.Plural} con actividad`} value={v(d?.activos)}
        sub={d ? `${d.interacciones.toLocaleString('es-AR')} interacciones en el período` : undefined} />
      <KpiCard label="Con algo abierto hoy" value={v(d?.con_abiertos)} accent="var(--color-error)"
        sub={nombres.singular === 'vecino' ? 'reclamos, turnos, entradas o trámites sin terminar' : 'reclamos o trámites sin terminar'} />
      <KpiCard label="Recurrentes" value={v(d?.recurrentes)}
        sub={d ? `${d.umbral_recurrencia} reclamos o más en los últimos 12 meses` : undefined} />
      <KpiCard label="Satisfacción" value={r.isLoading ? '…' : d?.pct_satisfaccion == null ? '—' : `${d.pct_satisfaccion.toLocaleString('es-AR')}%`}
        accent="#1f8a65"
        sub={d ? `calificaron 4 o 5 · ${d.respuestas.toLocaleString('es-AR')} ${d.respuestas === 1 ? 'encuesta respondida' : 'encuestas respondidas'}` : undefined} />
    </KpiRow>
  )
}

function BotonCsv({ onClick, disabled }: { onClick: () => void; disabled: boolean }) {
  return <button type="button" onClick={onClick} disabled={disabled} style={exportBtnStyle(disabled)}>↓ CSV</button>
}

// ── Gráficos ─────────────────────────────────────────────────────────────────
function GraficoPorTipo({ f, nombres }: { f: FiltrosV360; nombres: Nombres }) {
  const q = usePorTipoV360(f)
  const datos = (q.data ?? []).map((x) => ({ ...x, nombre: LABEL_TIPO_V360[x.tipo] }))
  return (
    <ChartCard title="Interacciones por tipo" height={260}
      action={<BotonCsv disabled={!datos.length} onClick={() => exportarCsv('vecino360_por_tipo.csv', [
        { header: 'Tipo', value: (x: typeof datos[number]) => x.nombre },
        { header: 'Interacciones', value: (x) => x.interacciones },
        { header: nombres.Plural, value: (x) => x.sujetos },
      ], datos)} />}>
      {q.isLoading ? <CenterMsg>Cargando…</CenterMsg> : !datos.length ? <CenterMsg>Sin interacciones en el período</CenterMsg> : (
        <ResponsiveContainer>
          <BarChart data={datos} layout="vertical" margin={{ left: 8, right: 56, top: 4, bottom: 4 }}>
            <CartesianGrid horizontal={false} stroke="var(--border-primary)" />
            <XAxis type="number" tick={AXIS} allowDecimals={false} />
            <YAxis type="category" dataKey="nombre" tick={AXIS} width={84} />
            <Tooltip contentStyle={tooltipStyle} formatter={(v: number, n: string) => [v.toLocaleString('es-AR'), n]} />
            <Legend wrapperStyle={legendStyle} />
            <Bar dataKey="interacciones" name="Interacciones" fill="var(--fg-2)">
              {datos.map((x) => <Cell key={x.tipo} fill={COLOR_TIPO_V360[x.tipo]} />)}
              <LabelList dataKey="interacciones" content={TotalLabelH} />
            </Bar>
            <Bar dataKey="sujetos" name={nombres.Plural} fill="#b0a9a0">
              <LabelList dataKey="sujetos" content={TotalLabelH} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}

function GraficoCantidadTipos({ f, nombres }: { f: FiltrosV360; nombres: Nombres }) {
  const q = usePorCantidadTiposV360(f)
  const datos = (q.data ?? []).map((x) => ({ ...x, nombre: x.tipos === 1 ? '1 tipo' : `${x.tipos} tipos` }))
  return (
    <ChartCard title={`${nombres.Plural} según cuántos tipos usaron`} height={260}
      action={<BotonCsv disabled={!datos.length} onClick={() => exportarCsv('vecino360_cantidad_tipos.csv', [
        { header: 'Tipos distintos', value: (x: typeof datos[number]) => x.tipos },
        { header: nombres.Plural, value: (x) => x.sujetos },
      ], datos)} />}>
      {q.isLoading ? <CenterMsg>Cargando…</CenterMsg> : !datos.length ? <CenterMsg>Sin interacciones en el período</CenterMsg> : (
        <ResponsiveContainer>
          <BarChart data={datos} margin={{ left: 0, right: 12, top: 26, bottom: 4 }}>
            <CartesianGrid vertical={false} stroke="var(--border-primary)" />
            <XAxis dataKey="nombre" tick={AXIS} />
            <YAxis tick={AXIS} allowDecimals={false} />
            <Tooltip contentStyle={tooltipStyle} formatter={(v: number) => [v.toLocaleString('es-AR'), nombres.Plural]} />
            <Bar dataKey="sujetos" name={nombres.Plural} fill="#2f7fd1">
              <LabelList dataKey="sujetos" content={TotalLabel} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}

function GraficoLocalidad({ f, nombres }: { f: FiltrosV360; nombres: Nombres }) {
  const q = usePorLocalidadV360(f)
  const todas = q.data ?? []
  const datos = useMemo(() => {
    const top = todas.slice(0, TOP_LOCALIDADES)
    const resto = todas.slice(TOP_LOCALIDADES)
    if (resto.length) {
      top.push({ clave: '__otras__', localidad: `Otras (${resto.length})`,
                 sujetos: resto.reduce((a, x) => a + x.sujetos, 0), interacciones: resto.reduce((a, x) => a + x.interacciones, 0) })
    }
    return top
  }, [todas])
  return (
    <ChartCard title={`${nombres.Plural} con actividad por localidad`} nota="localidad de la ficha" height={Math.max(220, 40 + datos.length * 28)}
      action={<BotonCsv disabled={!todas.length} onClick={() => exportarCsv('vecino360_por_localidad.csv', [
        { header: 'Localidad', value: (x: typeof todas[number]) => x.localidad },
        { header: nombres.Plural, value: (x) => x.sujetos },
        { header: 'Interacciones', value: (x) => x.interacciones },
      ], todas)} />}>
      {q.isLoading ? <CenterMsg>Cargando…</CenterMsg> : !datos.length ? <CenterMsg>Sin interacciones en el período</CenterMsg> : (
        <ResponsiveContainer>
          <BarChart data={datos} layout="vertical" margin={{ left: 8, right: 48, top: 4, bottom: 4 }}>
            <CartesianGrid horizontal={false} stroke="var(--border-primary)" />
            <XAxis type="number" tick={AXIS} allowDecimals={false} />
            <YAxis type="category" dataKey="localidad" tick={AXIS} width={130} interval={0} />
            <Tooltip contentStyle={tooltipStyle} formatter={(v: number) => [v.toLocaleString('es-AR'), nombres.Plural]} />
            <Bar dataKey="sujetos" name={nombres.Plural} fill="#2f7fd1">
              <LabelList dataKey="sujetos" content={TotalLabelH} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}

function GraficoCanal({ f }: { f: FiltrosV360 }) {
  const q = usePorCanalV360(f)
  const datos = (q.data ?? []).map((x) => ({ nombre: labelCanal(x.canal), total: x.interacciones }))
  return (
    <ChartCard title="Interacciones por canal" height={300}
      action={<BotonCsv disabled={!datos.length} onClick={() => exportarCsv('vecino360_por_canal.csv', [
        { header: 'Canal', value: (x: typeof datos[number]) => x.nombre },
        { header: 'Interacciones', value: (x) => x.total },
      ], datos)} />}>
      {q.isLoading ? <CenterMsg>Cargando…</CenterMsg> : !datos.length ? <CenterMsg>Sin interacciones en el período</CenterMsg> : (
        <ResponsiveContainer>
          <PieChart>
            <Pie data={datos} dataKey="total" nameKey="nombre" innerRadius="52%" outerRadius="74%" label={pieLabel} labelLine={false}>
              {datos.map((x, i) => <Cell key={x.nombre} fill={PALETA_CATEGORICA[i % PALETA_CATEGORICA.length]} />)}
              <Label content={DonaCentro} position="center" value={totalDe(datos)} />
            </Pie>
            <Tooltip contentStyle={tooltipStyle} formatter={(v: number, n: string) => [v.toLocaleString('es-AR'), n]} />
            <Legend wrapperStyle={legendStyle} />
          </PieChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}

function GraficoEvolucion({ f, nombres }: { f: FiltrosV360; nombres: Nombres }) {
  const q = useEvolucionV360(f)
  const datos = (q.data ?? []).map((x) => ({ ...x, nombre: labelMes(x.mes) }))
  return (
    <ChartCard title={`${nombres.Plural} con actividad e interacciones por mes`} nota="últimos 12 meses" height={280}
      action={<BotonCsv disabled={!datos.length} onClick={() => exportarCsv('vecino360_evolucion.csv', [
        { header: 'Mes', value: (x: typeof datos[number]) => x.mes },
        { header: nombres.Plural, value: (x) => x.sujetos },
        { header: 'Interacciones', value: (x) => x.interacciones },
      ], datos)} />}>
      {q.isLoading ? <CenterMsg>Cargando…</CenterMsg> : !datos.length ? <CenterMsg>Sin interacciones en los últimos 12 meses</CenterMsg> : (
        <ResponsiveContainer>
          <LineChart data={datos} margin={{ left: 0, right: 16, top: 26, bottom: 4 }}>
            <CartesianGrid vertical={false} stroke="var(--border-primary)" />
            <XAxis dataKey="nombre" tick={AXIS} interval={0} />
            <YAxis tick={AXIS} allowDecimals={false} />
            <Tooltip contentStyle={tooltipStyle} formatter={(v: number, n: string) => [v.toLocaleString('es-AR'), n]} />
            <Legend wrapperStyle={legendStyle} />
            <Line type="monotone" dataKey="interacciones" name="Interacciones" stroke="#455a64" strokeWidth={2} dot>
              <LabelList dataKey="interacciones" content={TotalLabel} />
            </Line>
            <Line type="monotone" dataKey="sujetos" name={nombres.Plural} stroke="#2f7fd1" strokeWidth={2} dot>
              <LabelList dataKey="sujetos" content={TotalLabel} />
            </Line>
          </LineChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}

// ── Listas ───────────────────────────────────────────────────────────────────
function Lista({ f, vista, titulo }: { f: FiltrosV360; vista: VistaListaV360; titulo: string }) {
  const { orden, alternar } = useOrden<OrdenListaV360>(null)
  const [pagina, setPagina] = useState(0)
  const clave = JSON.stringify([f, orden])
  const [claveVista, setClaveVista] = useState(clave)
  if (clave !== claveVista) { setClaveVista(clave); setPagina(0) } // filtros u orden nuevos: primera página
  const q = useListaV360(f, vista, orden, pagina, POR_PAGINA)
  const navigate = useNavigate()
  const filas = q.data?.filas ?? []
  const total = q.data?.total ?? 0
  const paginas = Math.max(1, Math.ceil(total / POR_PAGINA))
  const modulo = f.sujeto === 'ciudadano' ? 'ciudadanos' : 'empresas'
  const tipos = f.sujeto === 'ciudadano' ? TIPOS_V360 : (['reclamo', 'tramite'] as TipoV360[])
  const abiertos = vista === 'abiertos_antiguos'
  // Sin scroll horizontal (skill modulo-bi): si la tarjeta es angosta, las columnas por tipo se ocultan.
  const cajaRef = useRef<HTMLDivElement>(null)
  const [angosta, setAngosta] = useState(false)
  useEffect(() => {
    const el = cajaRef.current
    if (!el) return
    const ro = new ResizeObserver(() => setAngosta(el.clientWidth < 720))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  const tiposVisibles = angosta ? [] : tipos

  const abrir = (x: FilaListaV360) => {
    const ruta = `/${modulo}/${x.id}/interacciones`
    const padre = window.parent as Window & { shellNavigate?: (url: string) => void }
    if (window.self !== window.top && padre?.shellNavigate) padre.shellNavigate(`web-app/dist/index.html#${ruta}`)
    else navigate(ruta)
  }
  const push = useNotificationsStore((s) => s.push)
  const [exportando, setExportando] = useState(false)
  const exportar = async () => {
    setExportando(true)
    try {
      const r = await traerListaCompletaV360(f, vista, orden)
      exportarCsv(`vecino360_${vista}_${hoyISO()}.csv`, [
        { header: 'Nombre', value: (x: FilaListaV360) => x.nombre },
        { header: 'Localidad', value: (x: FilaListaV360) => x.localidad },
        ...tipos.map((t) => ({ header: LABEL_TIPO_V360[t], value: (x: FilaListaV360) => x[`${t}s` as keyof FilaListaV360] as number })),
        ...(abiertos ? [] : [{ header: 'Total', value: (x: FilaListaV360) => x.total }]),
        { header: abiertos ? 'Abiertos (total)' : 'Abiertos', value: (x: FilaListaV360) => x.abiertos },
        { header: 'Días del más antiguo abierto', value: (x: FilaListaV360) => x.dias },
      ], r.filas)
      if (r.total > r.filas.length) {
        push({ kind: 'info', title: `Se exportaron los primeros ${TOPE_EXPORTACION_V360.toLocaleString('es-AR')}`, body: `La lista tiene ${r.total.toLocaleString('es-AR')}: acotá los filtros para bajar el resto.` })
      }
    } catch (e) {
      push({ kind: 'error', title: 'No se pudo exportar la lista', body: (e as Error).message })
    } finally {
      setExportando(false)
    }
  }
  const th = (campo: OrdenListaV360, texto: string, num = true) => (
    <ThOrden campo={campo} orden={orden} onOrdenar={alternar} style={num ? thNum : thTexto}>{texto}</ThOrden>
  )

  return (
    <div style={card} ref={cajaRef}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, marginBottom: 10, flexWrap: 'wrap' }}>
        <h3 style={h3}>{titulo}</h3>
        <span style={{ fontSize: '0.78rem', color: 'var(--fg-3)' }}>
          {abiertos ? 'Cuántos asuntos tiene abiertos hoy, por tipo, y hace cuántos días empezó el más antiguo.'
                    : 'Cuántas interacciones tuvo en el período, por tipo; los abiertos y los días del más antiguo son a hoy.'}
          {q.isLoading ? '' : ` ${total.toLocaleString('es-AR')} en total.`}
        </span>
        <span style={{ marginLeft: 'auto' }}>
          <button type="button" onClick={exportar} disabled={exportando || !filas.length} style={exportBtnStyle(exportando || !filas.length)}
            title="Descarga la lista completa con los filtros y el orden actuales (se abre en Excel)">
            {exportando ? 'Exportando…' : '↓ CSV'}
          </button>
        </span>
      </div>
      {q.isLoading ? <p style={vacio}>Cargando…</p> : !filas.length ? <p style={vacio}>No hay nadie para mostrar con estos filtros.</p> : (
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.84rem' }}>
          <thead>
            <tr>
              {th('nombre', 'Nombre', false)}
              {th('localidad', 'Localidad', false)}
              {tiposVisibles.map((t) => <ThOrden key={t} campo={`${t}s` as OrdenListaV360} orden={orden} onOrdenar={alternar} style={thNum}>{LABEL_TIPO_V360[t]}</ThOrden>)}
              {!abiertos && th('total', 'Total')}
              {th('abiertos', abiertos ? 'Abiertos (total)' : 'Abiertos')}
              {th('dias', 'Días')}
            </tr>
          </thead>
          <tbody>
            {filas.map((x) => (
              <tr key={x.id} style={{ borderTop: '1px solid var(--border-primary)' }}>
                <td style={tdTexto}>
                  <button type="button" onClick={() => abrir(x)} style={linkBtn} title="Abrir la ficha en «Interacciones»">
                    {x.nombre || `#${x.id}`}
                  </button>
                </td>
                <td style={tdTexto}>{x.localidad ?? '—'}</td>
                {tiposVisibles.map((t) => <td key={t} style={tdNum}>{(x[`${t}s` as keyof FilaListaV360] as number).toLocaleString('es-AR')}</td>)}
                {!abiertos && <td style={{ ...tdNum, fontWeight: 700 }}>{x.total.toLocaleString('es-AR')}</td>}
                <td style={{ ...tdNum, color: x.abiertos ? 'var(--color-error)' : undefined }}>{x.abiertos}</td>
                <td style={tdNum}>{x.dias ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {total > POR_PAGINA && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, justifyContent: 'flex-end', marginTop: 10, fontSize: '0.8rem', color: 'var(--fg-2)' }}>
          <button type="button" style={btnOutline} disabled={pagina === 0} onClick={() => setPagina((p) => p - 1)}>Anterior</button>
          <span>Página {pagina + 1} de {paginas}</span>
          <button type="button" style={btnOutline} disabled={pagina + 1 >= paginas} onClick={() => setPagina((p) => p + 1)}>Siguiente</button>
        </div>
      )}
    </div>
  )
}

// ── Estilos (tokens del DS; mismo panel naranja que los otros tableros) ─────
const grid2: React.CSSProperties = { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(380px, 100%), 1fr))', gap: 20 }
const panel: React.CSSProperties = {
  display: 'flex', flexDirection: 'column', gap: 10,
  background: 'rgba(245, 78, 0, 0.10)', border: '2px solid var(--zaris-orange)', borderRadius: 12, padding: '8px 16px 12px',
}
const tituloPanel: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.98rem', fontWeight: 700, color: 'var(--zaris-orange)',
  margin: 0, letterSpacing: '0.02em', textTransform: 'uppercase',
}
const input: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.82rem', padding: '6px 10px',
  border: '1px solid var(--border-medium)', borderRadius: 8, background: 'var(--surface-100)', color: 'var(--fg-1)',
}
const btnOutline: React.CSSProperties = {
  ...input, cursor: 'pointer', color: 'var(--zaris-orange)', borderColor: 'var(--zaris-orange)', fontWeight: 600,
}
const labelSt: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.04em',
  color: 'var(--fg-2)', fontWeight: 700, marginBottom: 3, display: 'block',
}
function chip(activo: boolean): React.CSSProperties {
  return {
    fontFamily: 'var(--font-display)', fontSize: '0.76rem', fontWeight: 600, padding: '5px 9px', borderRadius: 6,
    cursor: 'pointer', minWidth: 30, border: `1px solid ${activo ? 'var(--zaris-orange)' : 'var(--border-medium)'}`,
    background: activo ? 'var(--zaris-orange)' : 'var(--surface-100)', color: activo ? '#fff' : 'var(--fg-2)',
  }
}
const card: React.CSSProperties = {
  background: 'var(--surface-100)', border: '1px solid var(--border-primary)', borderRadius: 12, padding: '14px 16px',
}
const h3: React.CSSProperties = { fontFamily: 'var(--font-display)', fontSize: '0.92rem', fontWeight: 600, color: 'var(--fg-1)', margin: 0 }
const vacio: React.CSSProperties = { color: 'var(--fg-3)', fontSize: '0.84rem', margin: '8px 0' }
// Tablas sin scroll horizontal (skill modulo-bi, 5ª tanda): números al mínimo, nombres absorben el resto.
const thBase: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.04em',
  color: 'var(--fg-3)', fontWeight: 600, padding: '6px 6px', borderBottom: '1px solid var(--border-medium)',
}
const thTexto: React.CSSProperties = { ...thBase, textAlign: 'left' }
const thNum: React.CSSProperties = { ...thBase, textAlign: 'right', width: '1%', whiteSpace: 'normal' }
const tdTexto: React.CSSProperties = { padding: '6px 6px', whiteSpace: 'normal', overflowWrap: 'anywhere', color: 'var(--fg-1)' }
const tdNum: React.CSSProperties = { padding: '6px 6px', textAlign: 'right', whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }
const linkBtn: React.CSSProperties = {
  background: 'none', border: 'none', padding: 0, cursor: 'pointer', textAlign: 'left',
  color: 'var(--zaris-orange)', font: 'inherit', fontWeight: 600,
}
