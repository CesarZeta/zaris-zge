import { useMemo, useState, type ReactNode } from 'react'
import {
  Bar, BarChart, CartesianGrid, LabelList, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { ChartCard, CenterMsg, KpiCard, KpiRow } from '../components/ui'
import { AXIS, Seccion, fmt, legendStyle, tooltipStyle } from '../components/SeccionHeader'
import { SegLabel, TotalLabel } from '../components/barLabels'
import { Tri, TablaAt, cardStyle, h3Style, notaStyle, pct, varTxt } from '../components/atUtils'
import { exportarCsv, hoyISO } from '../components/exportCsv'
import { FichaTabla, useCabeTabla } from '../components/tablaFichas'
import { mesesEjeSerie, periodoEnLetras, ultimos12MesesRango } from '../lib/periodo'
import { PALETA_CATEGORICA, labelMes } from '../lib/theme'
import type { EjFilaBase, EjSatCierreItem, EjTopTipo } from '../lib/types'
import {
  COLOR_SITUACION, LABEL_CANAL_TR, LABEL_INICIADOR, LABEL_SITUACION, etiqueta,
  useTrAltasCierres, useTrCierres, useTrEvolucion, useTrHistorico, useTrMatriz, useTrResumen, useTrSatCierre,
  useTrScore, useTrTopTipos, type FiltrosTr,
} from '../lib/tramites'
import { Dona, grid } from './trUtils'

// Secciones del tablero «Trámites — Ejecutivo» (spec 2026-12-06 §6): copia del Ejecutivo de
// reclamos con el desglose por GESTIÓN y TIPO, «Cierres por resultado» en lugar de Cumplido vs
// Auditado y barras por gestión y tipo en lugar de localidad y mapas.

const NIVEL_LABEL: Record<number, string> = { 1: 'Muy insatisfecho', 2: 'Insatisfecho', 3: 'Neutro', 4: 'Satisfecho', 5: 'Muy satisfecho' }
const NIVEL_COLOR: Record<number, string> = { 1: '#c62828', 2: '#cf2d56', 3: '#f57f17', 4: '#00897b', 5: '#1f8a65' }
const C_CIERRE = '#2f7fd1'
const C_SLA = '#1f8a65'
const C_SAT = '#6a1b9a'
const dias = (v: number | null | undefined) => (v == null ? '—' : `${v} d`)
// Demanda: bajar es verde, subir es rojo (mismo criterio que el Ejecutivo de reclamos).
const varColor = (v: number | null | undefined) => (v == null ? 'var(--fg-3)' : v <= 0 ? '#1f8a65' : '#cf2d56')
const lineaLabel = { fontFamily: 'var(--font-display)', fontSize: 10, fill: 'var(--fg-3)' }

function useFiltros12m(f: FiltrosTr): FiltrosTr {
  return useMemo(() => ({ ...f, anio: undefined, meses: undefined, ...ultimos12MesesRango() }), [f])
}

// ── 1. Resumen ───────────────────────────────────────────────────────────────
export function ResumenEjTrSection({ f }: { f: FiltrosTr }) {
  const score = useTrScore(f)
  const matriz = useTrMatriz(f)
  const cierres = useTrCierres(f)
  const [abiertas, setAbiertas] = useState<Set<number | null>>(new Set())
  // Tabla o fichas según el ancho (regla del módulo: sin scroll horizontal).
  const { contRef, tablaRef, fichas } = useCabeTabla(matriz.data)
  const s = score.data
  const periodo = periodoEnLetras(f)
  const toggle = (id: number | null) => setAbiertas((prev) => {
    const n = new Set(prev)
    if (n.has(id)) n.delete(id)
    else n.add(id)
    return n
  })
  const exportar = () => {
    if (!matriz.data) return
    const filas = matriz.data.filas.flatMap((x) => [
      { nivel: 'Gestión', nombre: x.subarea, ...x },
      ...x.tipos.map((t) => ({ nivel: 'Tipo', nombre: `${x.subarea} › ${t.tipo}`, ...t })),
    ])
    exportarCsv(`tramites_matriz_${hoyISO()}.csv`, [
      { header: 'Nivel', value: (d) => d.nivel },
      { header: 'Gestión / Tipo', value: (d) => d.nombre },
      { header: 'Total', value: (d) => d.total },
      { header: '% Var', value: (d) => d.var_pct ?? '' },
      { header: 'Prom. días', value: (d) => d.prom_dias ?? '' },
      { header: '% Cierre', value: (d) => d.pct_cierre ?? '' },
      { header: '% Dentro del plazo', value: (d) => d.pct_sla ?? '' },
      { header: '% Satisfacción', value: (d) => d.pct_sat ?? '' },
    ], filas)
  }
  return (
    <Seccion id="resumen" titulo="Resumen" periodo={periodo.actual} onExport={exportar}
      exportDisabled={!matriz.data?.filas.length} exportLabel="Exportar matriz (CSV)">
      <KpiRow n={6}>
        <KpiCard label="Trámites del período" value={fmt(s?.total)}
          sub={s?.total_anterior != null && periodo.anterior ? `${periodo.anterior}: ${fmt(s.total_anterior)}` : 'período filtrado'} />
        <KpiCard label="Variación vs anterior" value={<span style={{ color: varColor(s?.var_pct) }}>{varTxt(s?.var_pct)}</span>}
          sub={periodo.anterior ? (s?.var_pct != null ? `vs ${periodo.anterior}` : `sin datos en ${periodo.anterior}`) : 'sin período comparable'} />
        <KpiCard label="Prom. días de cierre" value={dias(s?.prom_dias)} />
        <KpiCard label="% Cierre" value={pct(s?.pct_cierre)} accent={C_CIERRE} sub="terminados / iniciados" />
        <KpiCard label="% Dentro del plazo" value={pct(s?.pct_sla)} accent={C_SLA} sub="cierres dentro del plazo del tipo" />
        <KpiCard label="% Satisfacción" value={pct(s?.pct_sat)} accent={C_SAT}
          sub={s ? `respuesta ${pct(s.tasa_respuesta)} · ${fmt(s.encuestas_respondidas)}/${fmt(s.encuestas_enviadas)} encuestas` : undefined} />
      </KpiRow>
      <div style={cardStyle}>
        <h3 style={h3Style}>Indicadores por gestión y tipo de trámite</h3>
        <p style={notaStyle}>▲▼ variación de cada indicador vs {periodo.anterior ?? 'el período anterior'} (verde mejora, rojo empeora) · ■ sin variación o sin dato previo</p>
        {matriz.isLoading ? <CenterMsg>Cargando…</CenterMsg> : !matriz.data?.filas.length ? <CenterMsg>Sin datos para el filtro elegido.</CenterMsg> : (
          <div ref={contRef} style={{ minWidth: 0 }}>
          {fichas ? (
            <div role="list">
              {matriz.data.filas.map((x) => (
                <FichasGrupo key={x.id_subarea ?? 'sin'} abierta={abiertas.has(x.id_subarea)} onToggle={() => toggle(x.id_subarea)}
                  nombre={x.subarea} fila={x} tipos={x.tipos} />
              ))}
              <FichaTabla nombre={<strong>Total</strong>} datos={datosFicha(matriz.data.total)} fondo="var(--surface-400)" />
            </div>
          ) : (
          <table ref={tablaRef} style={tableStyle}>
            <thead>
              <tr>
                <th style={{ ...thStyle, textAlign: 'left', width: 'auto' }}>Gestión / tipo</th>
                {METRICAS.map((m) => <th key={m.etiqueta} style={thStyle}>{m.etiqueta}</th>)}
              </tr>
            </thead>
            <tbody>
              {matriz.data.filas.map((x) => (
                <FilaGrupo key={x.id_subarea ?? 'sin'} abierta={abiertas.has(x.id_subarea)} onToggle={() => toggle(x.id_subarea)}
                  nombre={x.subarea} fila={x} tipos={x.tipos} />
              ))}
              <tr style={{ background: 'var(--surface-400)' }}>
                <td style={{ ...tdNombreStyle, fontWeight: 700 }}>Total</td>
                <Celdas fila={matriz.data.total} bold />
              </tr>
            </tbody>
          </table>
          )}
          </div>
        )}
      </div>
      <div style={grid}>
        <Dona title="Niveles de satisfacción" cargando={score.isLoading} vacio="Sin respuestas de encuestas en el período."
          nota={`sobre ${fmt(s?.encuestas_respondidas)} encuestas respondidas`}
          data={(s?.niveles ?? []).map((n) => ({ nombre: NIVEL_LABEL[n.clasificacion] ?? `Nivel ${n.clasificacion}`, total: n.total, color: NIVEL_COLOR[n.clasificacion] }))} />
        <Dona title="Cierres por resultado" cargando={cierres.isLoading} vacio="Sin cierres en el período."
          data={(cierres.data ?? []).map((c) => ({ nombre: etiqueta(LABEL_SITUACION, c.resultado), total: c.total, color: COLOR_SITUACION[c.resultado] }))} />
      </div>
    </Seccion>
  )
}

// Las seis cifras de cada fila, en un solo lugar: las usan la tabla y las fichas.
const METRICAS: { etiqueta: string; color?: (f: EjFilaBase) => string; valor: (f: EjFilaBase) => ReactNode }[] = [
  { etiqueta: 'Total', valor: (x) => fmt(x.total) },
  { etiqueta: '% Var', color: (x) => varColor(x.var_pct), valor: (x) => varTxt(x.var_pct) },
  { etiqueta: 'Prom. días', valor: (x) => <>{x.prom_dias ?? '—'}<Tri actual={x.prom_dias} anterior={x.ant?.prom_dias} invertir /></> },
  { etiqueta: '% Cierre', color: () => C_CIERRE, valor: (x) => <>{pct(x.pct_cierre)}<Tri actual={x.pct_cierre} anterior={x.ant?.pct_cierre} /></> },
  { etiqueta: '% Plazo', color: () => C_SLA, valor: (x) => <>{pct(x.pct_sla)}<Tri actual={x.pct_sla} anterior={x.ant?.pct_sla} /></> },
  { etiqueta: '% Sat', color: () => C_SAT, valor: (x) => <>{pct(x.pct_sat)}<Tri actual={x.pct_sat} anterior={x.ant?.pct_sat} /></> },
]

function Celdas({ fila, bold }: { fila: EjFilaBase; bold?: boolean }) {
  const w = bold ? 700 : 500
  return (
    <>
      {METRICAS.map((m) => (
        <td key={m.etiqueta} style={{ ...tdStyle, color: m.color?.(fila), fontWeight: w }}>{m.valor(fila)}</td>
      ))}
    </>
  )
}

const datosFicha = (fila: EjFilaBase) =>
  METRICAS.map((m) => ({ etiqueta: m.etiqueta, valor: m.valor(fila), color: m.color?.(fila) }))

type TipoTrFila = EjFilaBase & { id_tipo: number | null; tipo: string }

function BotonGrupo({ abierta, onToggle, nombre, tipos }: {
  abierta: boolean; onToggle: () => void; nombre: string; tipos: TipoTrFila[]
}) {
  return (
    <button type="button" onClick={onToggle} style={expandBtnStyle} aria-expanded={abierta}>
      <span aria-hidden="true" style={{ display: 'inline-block', width: 14, flex: 'none' }}>{abierta ? '▾' : '▸'}</span>
      <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>
        <span style={{ fontWeight: 600 }}>{nombre}</span>
        <span style={{ color: 'var(--fg-3)', fontSize: '0.72rem' }}> ({tipos.length} {tipos.length === 1 ? 'tipo' : 'tipos'})</span>
      </span>
    </button>
  )
}

// Modo angosto: la misma matriz como fichas (gestión con sus cifras y, al
// desplegarla, una ficha por tipo con sangría).
function FichasGrupo({ abierta, onToggle, nombre, fila, tipos }: {
  abierta: boolean; onToggle: () => void; nombre: string; fila: EjFilaBase; tipos: TipoTrFila[]
}) {
  return (
    <>
      <FichaTabla nombre={<BotonGrupo abierta={abierta} onToggle={onToggle} nombre={nombre} tipos={tipos} />} datos={datosFicha(fila)} />
      {abierta && tipos.map((t) => (
        <FichaTabla key={t.id_tipo ?? 'sin'} nombre={<span style={{ color: 'var(--fg-2)' }}>{t.tipo}</span>} datos={datosFicha(t)} sangria />
      ))}
    </>
  )
}

function FilaGrupo({ abierta, onToggle, nombre, fila, tipos }: {
  abierta: boolean; onToggle: () => void; nombre: string; fila: EjFilaBase
  tipos: TipoTrFila[]
}) {
  return (
    <>
      <tr>
        <td style={tdNombreStyle}>
          <BotonGrupo abierta={abierta} onToggle={onToggle} nombre={nombre} tipos={tipos} />
        </td>
        <Celdas fila={fila} />
      </tr>
      {abierta && tipos.map((t) => (
        <tr key={t.id_tipo ?? 'sin'} style={{ background: 'var(--surface-100)' }}>
          <td style={{ ...tdNombreStyle, paddingLeft: 34, color: 'var(--fg-2)' }}>{t.tipo}</td>
          <Celdas fila={t} />
        </tr>
      ))}
    </>
  )
}

// ── 2. Evolución (últimos 12 meses) ──────────────────────────────────────────
export function EvolucionEjTrSection({ f }: { f: FiltrosTr }) {
  const f12 = useFiltros12m(f)
  const ac = useTrAltasCierres(f12)
  const ev = useTrEvolucion(f12)
  const ac12 = useMemo(() => {
    const por = new Map((ac.data ?? []).map((x) => [x.mes, x]))
    return mesesEjeSerie([...por.keys()]).map((mes) => por.get(mes) ?? { mes, altas: 0, cierres: 0 })
  }, [ac.data])
  const ev12 = useMemo(() => {
    const por = new Map((ev.data ?? []).map((x) => [x.mes, x]))
    return mesesEjeSerie([...por.keys()]).map((mes) => por.get(mes) ?? { mes, total: 0, pct_cierre: null, pct_sla: null, pct_sat: null })
  }, [ev.data])
  return (
    <Seccion id="evolucion" titulo="Evolución" periodo={periodoEnLetras(f).actual}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(340px, 100%), 1fr))', gap: 16 }}>
        <ChartCard title="Trámites iniciados vs. terminados por mes" nota="últimos 12 meses" height={300}>
          {ac.isLoading ? <CenterMsg>Cargando…</CenterMsg> : !ac12.length ? <CenterMsg>Sin datos.</CenterMsg> : (
            <ResponsiveContainer>
              <LineChart data={ac12} margin={{ top: 18, right: 18, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-primary)" />
                <XAxis dataKey="mes" tick={AXIS} tickFormatter={labelMes} interval={0} />
                <YAxis tick={AXIS} allowDecimals={false} />
                <Tooltip contentStyle={tooltipStyle} labelFormatter={(m) => labelMes(String(m))} />
                <Legend wrapperStyle={legendStyle} />
                <Line type="monotone" dataKey="altas" name="Iniciados" stroke={C_CIERRE} strokeWidth={2} dot label={lineaLabel} />
                <Line type="monotone" dataKey="cierres" name="Terminados" stroke={C_SLA} strokeWidth={2} dot label={lineaLabel} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </ChartCard>
        <ChartCard title="Evolución de indicadores (%)" nota="últimos 12 meses" height={300}>
          {ev.isLoading ? <CenterMsg>Cargando…</CenterMsg> : !ev12.length ? <CenterMsg>Sin datos.</CenterMsg> : (
            <ResponsiveContainer>
              <LineChart data={ev12} margin={{ top: 18, right: 18, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-primary)" />
                <XAxis dataKey="mes" tick={AXIS} tickFormatter={labelMes} interval={0} />
                <YAxis tick={AXIS} domain={[0, 100]} />
                <Tooltip contentStyle={tooltipStyle} labelFormatter={(m) => labelMes(String(m))} />
                <Legend wrapperStyle={legendStyle} />
                <Line type="monotone" dataKey="pct_cierre" name="% Cierre" stroke={C_CIERRE} strokeWidth={2} dot label={lineaLabel} connectNulls />
                <Line type="monotone" dataKey="pct_sla" name="% Dentro del plazo" stroke={C_SLA} strokeWidth={2} dot label={lineaLabel} connectNulls />
                <Line type="monotone" dataKey="pct_sat" name="% Satisfacción" stroke={C_SAT} strokeWidth={2} dot label={lineaLabel} connectNulls />
              </LineChart>
            </ResponsiveContainer>
          )}
        </ChartCard>
      </div>
    </Seccion>
  )
}

// ── 3. Histórico (últimos 12 meses por gestión, iniciador y canal) ───────────
function Apilado({ titulo, f, dim, nombres }: { titulo: string; f: FiltrosTr; dim: 'gestion' | 'iniciador' | 'canal'; nombres?: Record<string, string> }) {
  const h = useTrHistorico(dim, f)
  const datos = useMemo(() => {
    const por = new Map((h.data?.items ?? []).map((x) => [x.mes as string, x]))
    return mesesEjeSerie([...por.keys()]).map((mes) => ({ ...(por.get(mes) ?? { total: 0 }), mes, label: labelMes(mes) }))
  }, [h.data])
  const series = h.data?.series ?? []
  return (
    <ChartCard title={titulo} nota="últimos 12 meses" height={300}>
      {h.isLoading ? <CenterMsg>Cargando…</CenterMsg> : !datos.length ? <CenterMsg>Sin datos.</CenterMsg> : (
        <ResponsiveContainer>
          <BarChart data={datos} margin={{ top: 24, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border-primary)" vertical={false} />
            <XAxis dataKey="label" tick={AXIS} interval={0} />
            <YAxis tick={AXIS} allowDecimals={false} />
            <Tooltip contentStyle={tooltipStyle} />
            <Legend wrapperStyle={legendStyle} />
            {series.map((s, i) => (
              <Bar key={s.key} dataKey={s.key} name={nombres?.[s.name] ?? s.name} stackId="a"
                fill={s.key === 'otros' ? '#b0a9a0' : PALETA_CATEGORICA[i % PALETA_CATEGORICA.length]}>
                <LabelList dataKey={s.key} position="center" content={SegLabel} />
                {i === series.length - 1 && <LabelList dataKey="total" position="top" content={TotalLabel} />}
              </Bar>
            ))}
          </BarChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}

export function HistoricoEjTrSection({ f }: { f: FiltrosTr }) {
  const f12 = useFiltros12m(f)
  const r = useTrResumen(f)
  return (
    <Seccion id="historico" titulo="Histórico" periodo={periodoEnLetras(f).actual}>
      <Apilado titulo="Trámites por gestión" f={f12} dim="gestion" />
      <div style={grid}>
        <Apilado titulo="Trámites por iniciador" f={f12} dim="iniciador" nombres={LABEL_INICIADOR} />
        <Apilado titulo="Trámites por canal" f={f12} dim="canal" nombres={LABEL_CANAL_TR} />
      </div>
      <div style={grid}>
        <Dona title="Gestión" nota="período filtrado" cargando={r.isLoading}
          data={(r.data?.por_gestion ?? []).map((x) => ({ nombre: x.gestion, total: x.total }))} />
        <Dona title="Iniciador" nota="período filtrado" cargando={r.isLoading}
          data={(r.data?.por_iniciador ?? []).map((x) => ({ nombre: etiqueta(LABEL_INICIADOR, x.iniciador), total: x.total }))} />
        <Dona title="Canal" nota="período filtrado" cargando={r.isLoading}
          data={(r.data?.por_canal ?? []).map((x) => ({ nombre: etiqueta(LABEL_CANAL_TR, x.canal), total: x.total }))} />
      </div>
    </Seccion>
  )
}

// ── 4. Mayores (top 10 por cantidad y por demora) ────────────────────────────
function TablaTop({ titulo, nota, datos, cargando }: { titulo: string; nota: string; datos: EjTopTipo[]; cargando: boolean }) {
  return (
    <div style={cardStyle}>
      <h3 style={h3Style}>{titulo}</h3>
      <p style={notaStyle}>{nota}</p>
      {cargando ? <CenterMsg>Cargando…</CenterMsg> : !datos.length ? <CenterMsg>Sin datos.</CenterMsg> : (
        <TablaAt filas={datos} keyOf={(x) => x.id_tipo ?? x.tipo} columnas={[
          { header: 'Tipo', texto: true, render: (x) => x.tipo },
          { header: 'Gestión', texto: true, render: (x) => x.subarea },
          { header: 'Total', render: (x) => fmt(x.total) },
          { header: '% Var', render: (x) => <span style={{ color: varColor(x.var_pct) }}>{varTxt(x.var_pct)}</span> },
          { header: 'Prom. días', render: (x) => dias(x.prom_dias) },
          { header: '% Plazo', render: (x) => pct(x.pct_sla), color: C_SLA },
        ]} />
      )}
    </div>
  )
}

export function MayoresEjTrSection({ f }: { f: FiltrosTr }) {
  const cant = useTrTopTipos('cantidad', f)
  const dem = useTrTopTipos('demora', f)
  return (
    <Seccion id="mayores" titulo="Mayores" periodo={periodoEnLetras(f).actual}>
      <div style={grid}>
        <TablaTop titulo="Tipos con más trámites" nota="Los 10 tipos con más trámites iniciados en el período." datos={cant.data ?? []} cargando={cant.isLoading} />
        <TablaTop titulo="Tipos con más demora" nota="Los 10 tipos con más días promedio de cierre." datos={dem.data ?? []} cargando={dem.isLoading} />
      </div>
    </Seccion>
  )
}

// ── 5. Satisfacción vs cierre ────────────────────────────────────────────────
function SatCierre({ titulo, datos, cargando }: { titulo: string; datos: EjSatCierreItem[]; cargando: boolean }) {
  // Filas con los dos indicadores en cero o vacíos no se muestran (regla del Ejecutivo de reclamos).
  const filas = datos.filter((x) => (x.pct_cierre ?? 0) > 0 || (x.pct_sat ?? 0) > 0)
  const fmtPct = (v: unknown) => (typeof v === 'number' && v > 0 ? `${v}%` : '')
  return (
    <ChartCard title={titulo} height={Math.max(200, filas.length * 46 + 70)}>
      {cargando ? <CenterMsg>Cargando…</CenterMsg> : !filas.length ? <CenterMsg>Sin datos.</CenterMsg> : (
        <ResponsiveContainer>
          <BarChart data={filas} layout="vertical" margin={{ left: 12, right: 40 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border-primary)" horizontal={false} />
            <XAxis type="number" domain={[0, 100]} tick={AXIS} />
            <YAxis type="category" dataKey="nombre" tick={AXIS} width={200} />
            <Tooltip contentStyle={tooltipStyle} />
            <Legend wrapperStyle={legendStyle} />
            <Bar dataKey="pct_sat" name="% Satisfacción" fill={C_SAT}>
              <LabelList dataKey="pct_sat" position="right" formatter={fmtPct} style={{ fontFamily: 'var(--font-display)', fontSize: 11, fill: 'var(--fg-2)' }} />
            </Bar>
            <Bar dataKey="pct_cierre" name="% Cierre" fill={C_CIERRE}>
              <LabelList dataKey="pct_cierre" position="right" formatter={fmtPct} style={{ fontFamily: 'var(--font-display)', fontSize: 11, fill: 'var(--fg-2)' }} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}

export function SatisfaccionEjTrSection({ f }: { f: FiltrosTr }) {
  const g = useTrSatCierre('gestion', f)
  const t = useTrSatCierre('tipo', f)
  return (
    <Seccion id="satisfaccion" titulo="Satisfacción" periodo={periodoEnLetras(f).actual}
      subtitulo="La encuesta llega al vecino que inició el trámite cuando termina aprobado o rechazado; empresas y áreas internas no la reciben.">
      <div style={grid}>
        <SatCierre titulo="Satisfacción vs. cierre por gestión" datos={g.data ?? []} cargando={g.isLoading} />
        <SatCierre titulo="Satisfacción vs. cierre por tipo de trámite" datos={t.data ?? []} cargando={t.isLoading} />
      </div>
    </Seccion>
  )
}

// Tabla de la matriz sin scroll horizontal (números al mínimo, nombres envuelven).
const tableStyle: React.CSSProperties = { width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-display)', fontSize: '0.8rem', color: 'var(--fg-1)' }
const thStyle: React.CSSProperties = {
  textAlign: 'right', padding: '6px 10px', fontSize: '0.68rem', textTransform: 'uppercase', letterSpacing: '0.05em',
  color: 'var(--fg-3)', fontWeight: 700, borderBottom: '2px solid var(--zaris-orange)', whiteSpace: 'nowrap', width: '1%',
}
const tdStyle: React.CSSProperties = { textAlign: 'right', padding: '6px 10px', whiteSpace: 'nowrap', borderBottom: '1px solid var(--border-primary)' }
const tdNombreStyle: React.CSSProperties = { ...tdStyle, textAlign: 'left', whiteSpace: 'normal', overflowWrap: 'anywhere' }
const expandBtnStyle: React.CSSProperties = {
  display: 'inline-flex', alignItems: 'baseline', gap: 4, background: 'none', border: 'none', cursor: 'pointer', padding: 0,
  fontFamily: 'var(--font-display)', fontSize: '0.8rem', color: 'var(--fg-1)', textAlign: 'left',
}
