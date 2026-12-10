import { useMemo, useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, Cell, LabelList, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { CenterMsg, ChartCard } from '../components/ui'
import { AXIS, Seccion, exportBtnStyle, legendStyle, tooltipStyle } from '../components/SeccionHeader'
import { Tri, cardStyle, h3Style, notaStyle, num } from '../components/atUtils'
import { exportarCsv, hoyISO, type CsvColumna } from '../components/exportCsv'
import { FichaTabla, useCabeTabla } from '../components/tablaFichas'
import { mesesEjeSerie, periodoEnLetras } from '../lib/periodo'
import { labelMes } from '../lib/theme'
import {
  COMPONENTES_DE, DESC_FAMILIA, FUENTES_DE, LABEL_COMPONENTE, LABEL_FAMILIA, LABEL_FUENTE,
  fmtKpi, useKpiEvolucion, useKpiGestiones, useKpiResumen,
  type Familia, type FamiliaNombre, type FiltrosKpi, type Fuente, type KpiGestionFila,
} from '../lib/kpi'
import { ThOrden, ordenarFilas, useOrden } from '../../../ui/orden'

// Tablero «KPI de gestión» (planes/PLAN_KPI_GESTION_DISENO.md §3): Resumen con las dos tarjetas
// grandes, Evolución de 12 meses, comparación entre Gestiones y «Cómo se calcula». Las fórmulas
// están en el servidor; acá solo se dibuja.

// Mismos tonos que las series del Ejecutivo (sin naranja: es el del brand, CLAUDE.md §4).
const COLOR_FAMILIA: Record<FamiliaNombre, string> = { eventuales: '#2f7fd1', programados: '#6a1b9a' }
const COLOR_FUENTE: Record<Fuente, string> = {
  reclamos: '#2f7fd1', tramites: '#00897b', turnos: '#6a1b9a', entradas: '#1f8a65',
}
const COLOR_CHICA = '#b0a9a0'
const FAMILIAS: FamiliaNombre[] = ['eventuales', 'programados']
const VOLUMEN_DE: Record<FamiliaNombre, string> = { eventuales: 'ingresados', programados: 'comprometidos' }
const PARCIAL_DE: Record<FamiliaNombre, string> = {
  eventuales: 'Parcial: sin encuestas o sin cierres con plazo en alguna fuente',
  programados: 'Parcial: sin encuestas o sin turnos llamados en alguna fuente',
}

const lineaLabel = { fontFamily: 'var(--font-display)', fontSize: 10, fill: 'var(--fg-3)' }
// Valor y, debajo, el peso efectivo (en entradas o sin encuestas no es el nominal).
function PctPeso({ valor, peso }: { valor: number | null; peso: number }) {
  if (valor == null) return <>—</>
  return (
    <>
      <div>{fmtKpi(valor)}%</div>
      <div style={{ fontSize: '0.68rem', color: 'var(--fg-3)', whiteSpace: 'normal' }}>peso {peso.toLocaleString('es-AR', { maximumFractionDigits: 2 })} %</div>
    </>
  )
}

function encuestasDe(fam: Familia): number {
  return Object.values(fam.fuentes).reduce((s, f) => s + (f?.componentes.satisfaccion?.den ?? 0), 0)
}

// ── 1. Resumen ──────────────────────────────────────────────────────────────────────────────────

export function ResumenKpiSection({ f }: { f: FiltrosKpi }) {
  const q = useKpiResumen(f)
  const per = periodoEnLetras(f)
  return (
    <Seccion id="resumen" titulo="Resumen" periodo={per.actual}>
      {q.isLoading ? <CenterMsg>Cargando…</CenterMsg> : q.isError ? <CenterMsg>No se pudo cargar el resumen.</CenterMsg> : q.data && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(360px, 100%), 1fr))', gap: 16 }}>
          {FAMILIAS.map((nombre) => (
            <TarjetaFamilia key={nombre} nombre={nombre} fam={q.data[nombre]}
              anterior={q.data.anterior?.[nombre] ?? null} periodoAnterior={per.anterior} />
          ))}
        </div>
      )}
    </Seccion>
  )
}

function TarjetaFamilia({ nombre, fam, anterior, periodoAnterior }: {
  nombre: FamiliaNombre; fam: Familia; anterior: number | null; periodoAnterior: string | null
}) {
  const comps = COMPONENTES_DE[nombre]
  // Tabla o fichas según el ancho (regla del módulo: sin scroll horizontal).
  const { contRef, tablaRef, fichas } = useCabeTabla(fam)
  return (
    <div style={{ ...cardStyle, display: 'flex', flexDirection: 'column', gap: 12, borderTop: `4px solid ${COLOR_FAMILIA[nombre]}` }}>
      <div>
        <h3 style={{ ...h3Style, fontSize: '1.02rem' }}>KPI {LABEL_FAMILIA[nombre]}</h3>
        <p style={{ ...notaStyle, margin: 0 }}>{DESC_FAMILIA[nombre]}</p>
      </div>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, flexWrap: 'wrap' }}>
        {fam.kpi == null ? (
          <span style={{ fontFamily: 'var(--font-display)', fontSize: '1.2rem', color: 'var(--fg-3)' }}>Sin datos en el período</span>
        ) : (
          <>
            <span style={{ fontFamily: 'var(--font-display)', fontSize: '3rem', fontWeight: 700, lineHeight: 1,
              color: fam.muestra_chica ? 'var(--fg-3)' : 'var(--fg-1)' }}>
              {fmtKpi(fam.kpi)}
            </span>
            <span style={{ fontFamily: 'var(--font-display)', fontSize: '0.86rem', color: 'var(--fg-2)' }}>
              de 100
              <Tri actual={fam.kpi} anterior={anterior} />
              {periodoAnterior && <span style={{ color: 'var(--fg-3)' }}> vs {periodoAnterior}: {fmtKpi(anterior)}</span>}
            </span>
          </>
        )}
      </div>
      <div style={{ fontFamily: 'var(--font-display)', fontSize: '0.8rem', color: 'var(--fg-2)' }}>
        {num(fam.volumen)} {VOLUMEN_DE[nombre]} · {num(encuestasDe(fam))} {encuestasDe(fam) === 1 ? 'encuesta respondida' : 'encuestas respondidas'}
        {fam.parcial && <span style={avisoStyle}>{PARCIAL_DE[nombre]}</span>}
        {fam.muestra_chica && <span style={avisoStyle}>Pocos casos</span>}
      </div>
      <div ref={contRef} style={{ minWidth: 0 }}>
      {fichas ? (
        <div role="list">
          {FUENTES_DE[nombre].map((fu) => {
            const x = fam.fuentes[fu]
            return (
              <FichaTabla
                key={fu}
                nombre={<span style={{ color: x?.muestra_chica ? 'var(--fg-3)' : undefined }}>
                  {LABEL_FUENTE[fu]}<span style={{ fontSize: '0.7rem', color: 'var(--fg-3)' }}> · {num(x?.volumen ?? 0)} {VOLUMEN_DE[nombre]}</span>
                </span>}
                datos={[
                  ...comps.map((c) => {
                    const comp = x?.componentes[c]
                    return { etiqueta: LABEL_COMPONENTE[c], valor: comp ? <PctPeso valor={comp.valor} peso={comp.peso} /> : '—' }
                  }),
                  { etiqueta: 'KPI', valor: <strong>{fmtKpi(x?.kpi)}</strong> },
                ]}
              />
            )
          })}
        </div>
      ) : (
      <table ref={tablaRef} style={tablaStyle}>
        <thead>
          <tr>
            <th style={thTexto}>Fuente</th>
            {comps.map((c) => <th key={c} style={thNum}>{LABEL_COMPONENTE[c]}</th>)}
            <th style={thNum}>KPI</th>
          </tr>
        </thead>
        <tbody>
          {FUENTES_DE[nombre].map((fu) => {
            const x = fam.fuentes[fu]
            return (
              <tr key={fu} style={{ color: x?.muestra_chica ? 'var(--fg-3)' : undefined }}>
                <td style={tdTexto}>
                  {LABEL_FUENTE[fu]}
                  <div style={{ fontSize: '0.7rem', color: 'var(--fg-3)' }}>{num(x?.volumen ?? 0)} {VOLUMEN_DE[nombre]}</div>
                </td>
                {comps.map((c) => {
                  const comp = x?.componentes[c]
                  return <td key={c} style={tdNum}>{comp ? <PctPeso valor={comp.valor} peso={comp.peso} /> : '—'}</td>
                })}
                <td style={{ ...tdNum, fontWeight: 700 }}>{fmtKpi(x?.kpi)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      )}
      </div>
    </div>
  )
}

// ── 2. Evolución ────────────────────────────────────────────────────────────────────────────────

export function EvolucionKpiSection({ f }: { f: FiltrosKpi }) {
  const q = useKpiEvolucion(f)
  const [vista, setVista] = useState<'kpi' | 'fuentes'>('kpi')
  const datos = useMemo(() => {
    const por = new Map((q.data ?? []).map((x) => [x.mes, x]))
    return mesesEjeSerie([...por.keys()]).map((mes) => {
      const x = por.get(mes)
      return {
        mes, label: labelMes(mes), eventuales: x?.eventuales ?? null, programados: x?.programados ?? null,
        ...Object.fromEntries((Object.keys(COLOR_FUENTE) as Fuente[]).map((fu) => [fu, x?.fuentes[fu] ?? null])),
      }
    })
  }, [q.data])
  const series = vista === 'kpi'
    ? FAMILIAS.map((n) => ({ key: n, name: `KPI ${LABEL_FAMILIA[n]}`, color: COLOR_FAMILIA[n] }))
    : (Object.keys(COLOR_FUENTE) as Fuente[]).map((fu) => ({ key: fu, name: LABEL_FUENTE[fu], color: COLOR_FUENTE[fu] }))
  return (
    <Seccion id="evolucion" titulo="Evolución" subtitulo="Últimos 12 meses: no sigue al período elegido; sí al área y la gestión.">
      <ChartCard title="KPI por mes" nota="últimos 12 meses" height={320}
        action={<Toggle valor={vista} onCambiar={setVista} opciones={[['kpi', 'KPI'], ['fuentes', 'Por fuente']]} />}>
        {q.isLoading ? <CenterMsg>Cargando…</CenterMsg> : q.isError ? <CenterMsg>No se pudo cargar la evolución.</CenterMsg> : !datos.length ? <CenterMsg>Sin datos.</CenterMsg> : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={datos} margin={{ top: 18, right: 18, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-primary)" />
              <XAxis dataKey="label" tick={AXIS} interval={0} />
              <YAxis domain={[0, 100]} tick={AXIS} />
              <Tooltip contentStyle={tooltipStyle} formatter={(v) => fmtKpi(v as number | null)} />
              <Legend wrapperStyle={legendStyle} />
              {series.map((s) => (
                <Line key={s.key} type="monotone" dataKey={s.key} name={s.name} stroke={s.color} strokeWidth={2}
                  dot label={lineaLabel} connectNulls />
              ))}
            </LineChart>
          </ResponsiveContainer>
        )}
      </ChartCard>
    </Seccion>
  )
}

// ── 3. Gestiones ────────────────────────────────────────────────────────────────────────────────

type CampoOrden = 'gestion' | 'ev_kpi' | 'pr_kpi'

export function GestionesKpiSection({ f }: { f: FiltrosKpi }) {
  const q = useKpiGestiones(f)
  const [familia, setFamilia] = useState<FamiliaNombre>('eventuales')
  const { orden, alternar } = useOrden<CampoOrden>()
  const filas = q.data ?? []
  const barras = useMemo(() => filas
    .filter((x) => x[familia].kpi != null)
    .map((x) => ({ nombre: x.gestion, kpi: x[familia].kpi, chica: x[familia].muestra_chica }))
    .sort((a, b) => (b.kpi ?? 0) - (a.kpi ?? 0)), [filas, familia])
  const ordenadas = ordenarFilas(filas, orden, {
    gestion: (x) => x.gestion,
    ev_kpi: (x) => x.eventuales.kpi, pr_kpi: (x) => x.programados.kpi,
  })
  const exportar = () => exportarCsv(`kpi_gestion_${hoyISO()}.csv`, columnasCsv(), ordenadas)
  return (
    <Seccion id="gestiones" titulo="Gestiones" periodo={periodoEnLetras(f).actual}>
      <ChartCard title={`KPI ${LABEL_FAMILIA[familia]} por gestión`} height={Math.max(160, 70 + 30 * barras.length)}
        nota="en gris, gestiones con pocos casos"
        action={<Toggle valor={familia} onCambiar={setFamilia} opciones={FAMILIAS.map((n) => [n, LABEL_FAMILIA[n]])} />}>
        {q.isLoading ? <CenterMsg>Cargando…</CenterMsg> : q.isError ? <CenterMsg>No se pudieron cargar las gestiones.</CenterMsg> : !barras.length ? <CenterMsg>Sin datos en el período.</CenterMsg> : (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={barras} layout="vertical" margin={{ top: 4, right: 56, left: 8, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-primary)" horizontal={false} />
              <XAxis type="number" domain={[0, 100]} tick={AXIS} />
              <YAxis type="category" dataKey="nombre" width={200} tick={AXIS} interval={0} />
              <Tooltip contentStyle={tooltipStyle} formatter={(v) => fmtKpi(v as number)} />
              <Bar dataKey="kpi" name="KPI" isAnimationActive={false}>
                {barras.map((b) => <Cell key={b.nombre} fill={b.chica ? COLOR_CHICA : COLOR_FAMILIA[familia]} />)}
                <LabelList dataKey="kpi" content={EtiquetaKpi} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        )}
      </ChartCard>

      <div style={cardStyle}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', marginBottom: 8 }}>
          <h3 style={h3Style}>Comparación entre gestiones</h3>
          <button type="button" onClick={exportar} disabled={!filas.length} style={exportBtnStyle(!filas.length)}>↓ Exportar CSV</button>
        </div>
        <p style={notaStyle}>KPI de 0 a 100, con ▲▼ contra el período anterior y, debajo, sus casos. «—»: la gestión no tiene transacciones de esa familia en el período. *: parcial.</p>
        {q.isLoading ? <CenterMsg>Cargando…</CenterMsg> : q.isError ? <CenterMsg>No se pudieron cargar las gestiones.</CenterMsg> : !filas.length ? <CenterMsg>Sin datos en el período.</CenterMsg> : (
          <table style={tablaStyle}>
            <thead>
              <tr>
                <ThOrden campo="gestion" orden={orden} onOrdenar={alternar} style={thTexto}>Gestión</ThOrden>
                <ThOrden campo="ev_kpi" orden={orden} onOrdenar={alternar} style={thNum}>Eventuales</ThOrden>
                <ThOrden campo="pr_kpi" orden={orden} onOrdenar={alternar} style={thNum}>Programados</ThOrden>
              </tr>
            </thead>
            <tbody>
              {ordenadas.map((x) => (
                <tr key={x.id_gestion ?? 'sin'}>
                  <td style={tdTexto}>
                    {x.gestion}
                    {x.area && <div style={{ fontSize: '0.7rem', color: 'var(--fg-3)' }}>{x.area}</div>}
                  </td>
                  <CeldaKpi fam={x.eventuales} casos="ingresados" />
                  <CeldaKpi fam={x.programados} casos="comprometidos" />
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </Seccion>
  )
}

// KPI con su variación y, debajo, los casos de la familia.
function CeldaKpi({ fam, casos }: { fam: Familia & { ant: number | null }; casos: string }) {
  if (fam.kpi == null) return <td style={tdNum}>—</td>
  return (
    <td style={{ ...tdNum, color: fam.muestra_chica ? 'var(--fg-3)' : undefined }}
      title={fam.muestra_chica ? 'Pocos casos' : fam.parcial ? 'Parcial: falta algún componente' : undefined}>
      <div style={{ fontWeight: 700 }}>{fmtKpi(fam.kpi)}{fam.parcial ? '*' : ''}<Tri actual={fam.kpi} anterior={fam.ant} /></div>
      <div style={{ fontSize: '0.7rem', color: 'var(--fg-3)' }}>{num(fam.volumen)} {casos}</div>
    </td>
  )
}

// Etiqueta del valor a la derecha de la barra, con pastilla oscura (regla del módulo). A
// diferencia de TotalLabelH, muestra también el 0 y usa coma decimal.
function EtiquetaKpi(p: { x?: string | number; y?: string | number; width?: string | number; height?: string | number; value?: string | number }) {
  if (p.value == null || p.value === '') return null
  const x = Number(p.x ?? 0), y = Number(p.y ?? 0), w = Number(p.width ?? 0), h = Number(p.height ?? 0)
  const txt = fmtKpi(Number(p.value))
  const tx = x + w + 6
  const cy = y + h / 2
  const ancho = txt.length * 8 + 10
  return (
    <g>
      <rect x={tx - 3} y={cy - 9} width={ancho} height={17} rx={5} fill="rgba(38,37,30,0.78)" />
      <text x={tx + 2} y={cy} textAnchor="start" dominantBaseline="central"
        fontFamily="var(--font-display)" fontSize={12} fontWeight={700} fill="#f7f7f4">{txt}</text>
    </g>
  )
}

function columnasCsv(): CsvColumna<KpiGestionFila>[] {
  const out: CsvColumna<KpiGestionFila>[] = [
    { header: 'Gestión', value: (x) => x.gestion },
    { header: 'Área', value: (x) => x.area },
  ]
  for (const fam of FAMILIAS) {
    out.push(
      { header: `KPI ${LABEL_FAMILIA[fam].toLowerCase()}`, value: (x) => x[fam].kpi },
      { header: `KPI ${LABEL_FAMILIA[fam].toLowerCase()} período anterior`, value: (x) => x[fam].ant },
      { header: fam === 'eventuales' ? 'Ingresados' : 'Comprometidos', value: (x) => x[fam].volumen },
    )
    for (const fu of FUENTES_DE[fam]) {
      out.push({ header: `KPI ${LABEL_FUENTE[fu].toLowerCase()}`, value: (x) => x[fam].fuentes[fu]?.kpi })
      for (const c of COMPONENTES_DE[fam]) {
        if (fu === 'entradas' && c === 'puntualidad') continue  // las entradas no tienen puntualidad
        out.push({ header: `${LABEL_FUENTE[fu]}: ${LABEL_COMPONENTE[c].toLowerCase()} (%)`,
          value: (x) => x[fam].fuentes[fu]?.componentes[c]?.valor })
      }
    }
  }
  return out
}

// ── 4. Cómo se calcula ──────────────────────────────────────────────────────────────────────────

export function CalculoKpiSection() {
  return (
    <Seccion id="calculo" titulo="Cómo se calcula">
      <div style={{ ...cardStyle, fontSize: '0.86rem', lineHeight: 1.55, color: 'var(--fg-1)', display: 'flex', flexDirection: 'column', gap: 10 }}>
        <p style={{ margin: 0 }}>
          Cada KPI va de 0 a 100 y sirve para comparar gestiones entre sí y seguirlas en el tiempo. Toda interacción con
          un vecino de por medio se evalúa con la encuesta del cierre. Las emergencias, los relevamientos y la Guardia
          no entran.
        </p>
        <table style={{ ...tablaStyle, maxWidth: 760 }}>
          <thead>
            <tr><th style={thTexto}>KPI</th><th style={thTexto}>Componente</th><th style={thNum}>Peso</th><th style={thTexto}>Cómo se mide</th></tr>
          </thead>
          <tbody>
            {FILAS_CALCULO.map(([kpi, comp, peso, como], i) => (
              <tr key={i}><td style={tdTexto}>{kpi}</td><td style={tdTexto}>{comp}</td><td style={tdNum}>{peso}</td><td style={tdTexto}>{como}</td></tr>
            ))}
          </tbody>
        </table>
        <ul style={{ margin: 0, paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 4 }}>
          <li><strong>Eventuales</strong> (reclamos y trámites): los ingresados en el período, con las mismas cuentas que los tableros Ejecutivos. Los relevamientos no entran.</li>
          <li><strong>Programados</strong> (turnos y entradas): solo lo que ya ocurrió, por la fecha del turno o del evento.</li>
          <li><strong>Lo comprometido</strong> es lo reservado, menos lo que canceló el vecino, lo que se dio por desistido por falta de confirmación y lo cancelado sin causa registrada (datos anteriores a la confirmación). Un turno pasado que quedó sin desenlace (ni atendido ni ausente) tampoco cuenta.</li>
          <li><strong>Falla del municipio</strong>: el turno o la entrada que canceló el municipio, y las entradas de un evento que el municipio canceló.</li>
          <li>Las <strong>ausencias</strong> del vecino no cuentan en contra del municipio.</li>
          <li>Las <strong>entradas</strong> no tienen puntualidad: su 20 % se reparte entre satisfacción y cumplimiento en la misma proporción.</li>
          <li>Cada fuente calcula su KPI y el de la gestión es el promedio de sus fuentes según cuánto hace de cada una.</li>
          <li>El KPI de un área o del municipio entero es el promedio de sus gestiones según cuánto hace cada una. Los componentes que muestran sus tarjetas son los totales del área.</li>
          <li>Si a una fuente le falta un componente (por ejemplo, ninguna encuesta respondida), el KPI se calcula con los demás repartiendo su peso, y se marca como <strong>parcial</strong> (*).</li>
          <li>Con menos de 20 casos en el período, la gestión se muestra en gris como <strong>pocos casos</strong>.</li>
        </ul>
      </div>
    </Seccion>
  )
}

const FILAS_CALCULO: Array<[string, string, string, string]> = [
  ['Eventuales', 'Satisfacción', '45 %', 'Respuestas con 4 o 5 sobre el total de respuestas de la encuesta.'],
  ['Eventuales', 'Tasa de cierre', '35 %', 'Cerrados sobre ingresados en el período.'],
  ['Eventuales', 'Cumplimiento del plazo', '20 %', 'Cerrados dentro del plazo de su tipo sobre cerrados con plazo.'],
  ['Programados: turnos', 'Satisfacción', '45 %', 'Igual que arriba.'],
  ['Programados: turnos', 'Cumplimiento del municipio', '35 %', 'Lo comprometido que el municipio no canceló.'],
  ['Programados: turnos', 'Puntualidad', '20 %', 'Turnos llamados dentro de los 5 minutos de su horario, sobre los turnos llamados.'],
  ['Programados: entradas', 'Satisfacción', '56,25 %', 'Igual que arriba.'],
  ['Programados: entradas', 'Cumplimiento del municipio', '43,75 %', 'Lo comprometido que el municipio no canceló.'],
]

// ── Piezas comunes ──────────────────────────────────────────────────────────────────────────────

function Toggle<T extends string>({ valor, onCambiar, opciones }: {
  valor: T; onCambiar: (v: T) => void; opciones: Array<[T, string]>
}) {
  return (
    <div role="group" style={{ display: 'inline-flex', gap: 4 }}>
      {opciones.map(([v, l]) => (
        <button key={v} type="button" aria-pressed={valor === v} onClick={() => onCambiar(v)} style={{
          fontFamily: 'var(--font-display)', fontSize: '0.76rem', fontWeight: 600, padding: '4px 10px', borderRadius: 6,
          cursor: 'pointer', border: `1px solid ${valor === v ? 'var(--zaris-orange)' : 'var(--border-medium)'}`,
          background: valor === v ? 'var(--zaris-orange)' : 'var(--surface-100)', color: valor === v ? '#fff' : 'var(--fg-2)',
        }}>{l}</button>
      ))}
    </div>
  )
}

const avisoStyle: React.CSSProperties = {
  marginLeft: 8, padding: '1px 8px', borderRadius: 999, fontSize: '0.72rem',
  background: 'var(--surface-400)', color: 'var(--fg-2)',
}
// Tablas sin scroll horizontal (regla del módulo): numéricas al mínimo, nombres envuelven.
const tablaStyle: React.CSSProperties = {
  width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-display)', fontSize: '0.8rem', color: 'var(--fg-1)',
}
const thNum: React.CSSProperties = {
  textAlign: 'right', padding: '6px 6px', fontSize: '0.68rem', textTransform: 'uppercase', letterSpacing: '0.05em',
  color: 'var(--fg-3)', fontWeight: 700, borderBottom: '2px solid var(--zaris-orange)', width: '1%',
}
const thTexto: React.CSSProperties = { ...thNum, textAlign: 'left', width: 'auto' }
const tdNum: React.CSSProperties = {
  textAlign: 'right', padding: '6px 6px', whiteSpace: 'nowrap', borderBottom: '1px solid var(--border-primary)',
}
const tdTexto: React.CSSProperties = { ...tdNum, textAlign: 'left', whiteSpace: 'normal', overflowWrap: 'anywhere' }
