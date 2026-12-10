import {
  Bar, BarChart, CartesianGrid, Cell, Label, LabelList, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { ChartCard, CenterMsg } from '../components/ui'
import { AXIS, DonaCentro, legendStyle, pieLabel, tooltipStyle, totalDe } from '../components/SeccionHeader'
import { SegLabel, SegLabelH, TotalLabel, TotalLabelH } from '../components/barLabels'
import { exportarCsv, hoyISO } from '../components/exportCsv'
import { PALETA_CATEGORICA } from '../lib/theme'
import {
  LABEL_CANAL_TR, LABEL_INICIADOR, LABEL_SITUACION, etiqueta, trApi, type FiltrosTr, type UniversoTr,
} from '../lib/tramites'

// Piezas de gráfico de los tableros de trámites, con las reglas del módulo (etiqueta de total,
// pastilla oscura, total en el centro de las donas). Se usan solo acá, para no tocar los de reclamos.

export const grid: React.CSSProperties = { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))', gap: 16 }

export interface Serie { key: string; name: string; color: string }

/** Dona con el total al centro. `data` = [{nombre, total, color?}]. */
export function Dona({ title, data, cargando, vacio = 'Sin datos.', nota, height = 300 }: {
  title: string
  data: Array<{ nombre: string; total: number; color?: string }>
  cargando?: boolean
  vacio?: string
  nota?: string
  height?: number
}) {
  const filas = data.filter((d) => d.total > 0)
  return (
    <ChartCard title={title} nota={nota} height={height}>
      {cargando ? <CenterMsg>Cargando…</CenterMsg> : !filas.length ? <CenterMsg>{vacio}</CenterMsg> : (
        <ResponsiveContainer>
          <PieChart>
            <Pie data={filas} dataKey="total" nameKey="nombre" innerRadius="50%" outerRadius="78%" paddingAngle={2} label={pieLabel} labelLine={false}>
              <Label content={DonaCentro} position="center" value={totalDe(filas)} />
              {filas.map((d, i) => <Cell key={d.nombre} fill={d.color ?? PALETA_CATEGORICA[i % PALETA_CATEGORICA.length]} />)}
            </Pie>
            <Tooltip contentStyle={tooltipStyle} />
            <Legend wrapperStyle={legendStyle} />
          </PieChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}

/** Barras horizontales apiladas por categoría, con valor en el segmento y total al final. */
export function BarrasH<T extends Record<string, unknown>>({ title, data, categoria, series, cargando, nota, ancho = 190 }: {
  title: string
  data: T[]
  categoria: keyof T & string
  series: Serie[]
  cargando?: boolean
  nota?: string
  ancho?: number
}) {
  const filas = data.map((d) => ({ ...d, _total: series.reduce((a, s) => a + (Number(d[s.key]) || 0), 0) }))
  return (
    <ChartCard title={title} nota={nota} height={Math.max(160, filas.length * 40 + 70)}>
      {cargando ? <CenterMsg>Cargando…</CenterMsg> : !filas.length ? <CenterMsg>Sin datos.</CenterMsg> : (
        <ResponsiveContainer>
          <BarChart data={filas} layout="vertical" margin={{ left: 12, right: 36 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border-primary)" horizontal={false} />
            <XAxis type="number" tick={AXIS} allowDecimals={false} />
            <YAxis type="category" dataKey={categoria} tick={AXIS} width={ancho} />
            <Tooltip contentStyle={tooltipStyle} />
            {series.length > 1 && <Legend wrapperStyle={legendStyle} />}
            {series.map((s, i) => (
              <Bar key={s.key} dataKey={s.key} name={s.name} stackId="a" fill={s.color} radius={i === series.length - 1 ? [0, 4, 4, 0] : undefined}>
                {series.length > 1 && <LabelList dataKey={s.key} content={SegLabelH} />}
                {i === series.length - 1 && <LabelList dataKey="_total" position="right" content={TotalLabelH} />}
              </Bar>
            ))}
          </BarChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}

/** Barras verticales apiladas por categoría (meses, tramos), con total arriba. */
export function BarrasV<T extends Record<string, unknown>>({ title, data, categoria, series, cargando, nota, height = 280, colorDe }: {
  title: string
  data: T[]
  categoria: keyof T & string
  series: Serie[]
  cargando?: boolean
  nota?: string
  height?: number
  /** Una sola serie con un color por barra (tramos). */
  colorDe?: (fila: T) => string
}) {
  const filas = data.map((d) => ({ ...d, _total: series.reduce((a, s) => a + (Number(d[s.key]) || 0), 0) }))
  return (
    <ChartCard title={title} nota={nota} height={height}>
      {cargando ? <CenterMsg>Cargando…</CenterMsg> : !filas.length ? <CenterMsg>Sin datos.</CenterMsg> : (
        <ResponsiveContainer>
          <BarChart data={filas} margin={{ top: 24, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border-primary)" vertical={false} />
            <XAxis dataKey={categoria} tick={AXIS} interval={0} />
            <YAxis tick={AXIS} allowDecimals={false} />
            <Tooltip contentStyle={tooltipStyle} />
            {series.length > 1 && <Legend wrapperStyle={legendStyle} />}
            {series.map((s, i) => (
              <Bar key={s.key} dataKey={s.key} name={s.name} stackId="a" fill={s.color} radius={i === series.length - 1 ? [4, 4, 0, 0] : undefined}>
                {colorDe && filas.map((fila, j) => <Cell key={j} fill={colorDe(fila)} />)}
                {series.length > 1 && <LabelList dataKey={s.key} position="center" content={SegLabel} />}
                {i === series.length - 1 && <LabelList dataKey="_total" position="top" content={TotalLabel} />}
              </Bar>
            ))}
          </BarChart>
        </ResponsiveContainer>
      )}
    </ChartCard>
  )
}

/** CSV de los expedientes filtrados (sin datos de la persona). */
export async function exportarExpedientes(universo: UniversoTr, f: FiltrosTr, nombre: string) {
  const filas = await trApi.detalle(universo, f)
  exportarCsv(`${nombre}_${hoyISO()}.csv`, [
    { header: 'N° de expediente', value: (d) => d.numero },
    { header: 'Tipo', value: (d) => d.tipo },
    { header: 'Gestión', value: (d) => d.gestion },
    { header: 'Área', value: (d) => d.area },
    { header: 'Situación', value: (d) => etiqueta(LABEL_SITUACION, d.situacion) },
    { header: 'Estado', value: (d) => d.estado },
    { header: 'Iniciador', value: (d) => etiqueta(LABEL_INICIADOR, d.iniciador) },
    { header: 'Canal', value: (d) => etiqueta(LABEL_CANAL_TR, d.canal) },
    { header: 'Fecha de alta', value: (d) => d.fecha_alta },
    { header: 'Fecha de cierre', value: (d) => d.fecha_cierre },
    { header: 'Días (cierre o demora)', value: (d) => d.dias },
    { header: 'Plazo (días)', value: (d) => d.sla_dias },
    { header: 'Dentro del plazo', value: (d) => (d.dentro_sla == null ? '' : d.dentro_sla ? 'Sí' : 'No') },
    { header: 'Vencido', value: (d) => (d.vencido ? 'Sí' : 'No') },
    { header: 'Gestión actual', value: (d) => d.gestion_actual },
  ], filas)
}
