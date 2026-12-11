import { Bar, BarChart, CartesianGrid, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ChartCard, CenterMsg, KpiCard, KpiRow } from '../components/ui'
import { Button } from '../../../ui'
import { exportarCsv, hoyISO } from '../components/exportCsv'
import { AXIS, Seccion, fmt, legendStyle, tooltipStyle } from '../components/SeccionHeader'
import { SegLabelH, TotalLabelH } from '../components/barLabels'
import { TablaAt, cardStyle, h3Style, minutos, notaStyle, num, pct } from '../components/atUtils'
import { useAtOcupacion, useAtPorAgente, useAtPorUbicacion } from '../hooks/useBi'
import { periodoEnLetras } from '../lib/periodo'
import type { AtMedidaOcupacion, AtMedidaOcupacionTotal, AtOcupacion, AtOcupacionFila, AtPorAgente, AtPorUbicacion, BiFiltros } from '../lib/types'
import { COLOR_TURNO, LABEL_TURNO } from '../lib/theme'

// Sección UBICACIONES del tablero de ATENCIÓN: ocupación por ubicación (turnos
// apilados por estado + horas atendidas) y atención por agente (turnos cuyo
// recurso es un agente: cumplidos, ausentes, espera, atenciones registradas).

const SERIES = [
  { key: 'cumplidos', name: LABEL_TURNO.cumplido, color: COLOR_TURNO.cumplido },
  { key: 'ausentes', name: LABEL_TURNO.ausente, color: COLOR_TURNO.ausente },
  { key: 'cancelados', name: LABEL_TURNO.cancelado, color: COLOR_TURNO.cancelado },
  { key: 'pendientes', name: LABEL_TURNO.pendiente, color: COLOR_TURNO.pendiente },
]

export function UbicacionesAtSection({ filtros }: { filtros: BiFiltros }) {
  const ocup = useAtOcupacion(filtros)
  const ubic = useAtPorUbicacion(filtros)
  const agentes = useAtPorAgente(filtros, 15)
  const filas = ubic.data ?? []
  const altoBarras = Math.max(260, 70 + filas.length * 38)

  return (
    <Seccion id="ubicaciones" titulo="Ubicaciones y agentes" periodo={periodoEnLetras(filtros).actual}>
      <OcupacionAgenda datos={ocup.data} cargando={ocup.isLoading} error={ocup.isError} />

      <ChartCard title="Turnos por ubicación" height={altoBarras}>
        {ubic.isLoading ? (
          <CenterMsg>Cargando…</CenterMsg>
        ) : !filas.length ? (
          <CenterMsg>Sin turnos en el período.</CenterMsg>
        ) : (
          <ResponsiveContainer>
            <BarChart data={filas} layout="vertical" margin={{ top: 4, right: 56, left: 8, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-primary)" horizontal={false} />
              <XAxis type="number" tick={AXIS} allowDecimals={false} />
              <YAxis type="category" dataKey="ubicacion" tick={AXIS} width={190} interval={0} />
              <Tooltip contentStyle={tooltipStyle} cursor={{ fill: 'rgba(245,78,0,0.06)' }} />
              <Legend wrapperStyle={legendStyle} />
              {SERIES.map((s, i) => {
                const ultima = i === SERIES.length - 1
                return (
                  <Bar key={s.key} dataKey={s.key} name={s.name} stackId="a" fill={s.color} radius={ultima ? [0, 4, 4, 0] : undefined}>
                    <LabelList dataKey={s.key} position="center" content={SegLabelH} />
                    {ultima && <LabelList dataKey="total" position="right" content={TotalLabelH} />}
                  </Bar>
                )
              })}
            </BarChart>
          </ResponsiveContainer>
        )}
      </ChartCard>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(420px, 100%), 1fr))', gap: 16 }}>
        <div style={cardStyle}>
          <h3 style={h3Style}>Ocupación por ubicación</h3>
          <p style={notaStyle}>Horas atendidas = duración de los turnos cumplidos · % Aus. = ausentes / (cumplidos + ausentes)</p>
          {ubic.isLoading ? (
            <div style={{ padding: 24 }}><CenterMsg>Cargando…</CenterMsg></div>
          ) : !filas.length ? (
            <div style={{ padding: 24 }}><CenterMsg>Sin turnos en el período.</CenterMsg></div>
          ) : (
            <TablaAt<AtPorUbicacion>
              columnas={[
                { header: 'Ubicación', texto: true, render: (r) => <><span style={{ fontWeight: 600 }}>{r.ubicacion}</span><span style={{ color: 'var(--fg-3)', fontSize: '0.72rem' }}> · {r.gestion}</span></> },
                { header: 'Otorgados', render: (r) => <strong>{fmt(r.total)}</strong> },
                { header: 'Cumplidos', color: '#1f8a65', render: (r) => fmt(r.cumplidos) },
                { header: 'Horas', render: (r) => (r.horas_atendidas == null ? '—' : `${r.horas_atendidas} h`) },
                { header: '% Aus.', color: '#c62828', render: (r) => pct(r.pct_ausentismo) },
                { header: 'Espera', color: '#2f7fd1', render: (r) => minutos(r.espera_prom_min) },
                { header: 'Atenc. reg.', render: (r) => num(r.atenciones_registradas) },
                { header: '% Autoserv.', render: (r) => pct(r.pct_autoservicio) },
              ]}
              filas={filas}
              keyOf={(r) => r.id_espacio ?? 'sin'}
              maxAlto={420}
            />
          )}
        </div>

        <div style={cardStyle}>
          <h3 style={h3Style}>Atención por agente</h3>
          <p style={notaStyle}>Turnos cuyo recurso es un agente (top 15 por otorgados) · Atenc. reg. = atenciones con intervención registrada</p>
          {agentes.isLoading ? (
            <div style={{ padding: 24 }}><CenterMsg>Cargando…</CenterMsg></div>
          ) : !agentes.data?.length ? (
            <div style={{ padding: 24 }}><CenterMsg>Sin turnos por agente en el período.</CenterMsg></div>
          ) : (
            <TablaAt<AtPorAgente>
              columnas={[
                { header: 'Agente', texto: true, render: (r) => <><span style={{ fontWeight: 600 }}>{r.agente}</span>{r.ubicaciones && <span style={{ color: 'var(--fg-3)', fontSize: '0.72rem' }}> · {r.ubicaciones}</span>}</> },
                { header: 'Otorgados', render: (r) => <strong>{fmt(r.total)}</strong> },
                { header: 'Cumplidos', color: '#1f8a65', render: (r) => fmt(r.cumplidos) },
                { header: 'Ausentes', color: '#c62828', render: (r) => fmt(r.ausentes) },
                { header: '% Aus.', color: '#c62828', render: (r) => pct(r.pct_ausentismo) },
                { header: 'Espera', color: '#2f7fd1', render: (r) => minutos(r.espera_prom_min) },
                { header: 'Atenc. reg.', render: (r) => num(r.atenciones_registradas) },
              ]}
              filas={agentes.data}
              keyOf={(r) => r.id_agente}
              maxAlto={420}
            />
          )}
        </div>
      </div>
    </Seccion>
  )
}


// ── Ocupación de la agenda (spec 2026-12-11-ocupacion-agenda-atencion-design.md) ──────────────
// Dos medidas separadas (decisión de César): lo que ya pasó (hasta ayer) y la agenda tomada de hoy en
// adelante. Disponible = horario de los agentes y espacios que dan turnos en la ubicación, menos feriados
// y novedades (el mismo cálculo que la Mesa del día).

const fechaCorta = (iso: string) => {
  const [a, m, d] = iso.split('-')
  return `${d}/${m}/${a.slice(2)}`
}
const horas = (v: number) => `${v.toLocaleString('es-AR')} h`
const porc = (v: number | null) => (v == null ? '—' : `${v.toLocaleString('es-AR')}%`)

function textoMedida(m: AtMedidaOcupacion) {
  return `${horas(m.reservado_h)} de ${horas(m.disponible_h)}`
}

function kpisMedida(m: AtMedidaOcupacionTotal | null, nombre: string, sinDias: string) {
  if (!m) {
    return [
      <KpiCard key={`${nombre}-pct`} label={nombre} value="—" sub={sinDias} />,
      <KpiCard key={`${nombre}-lib`} label={`Horas libres (${nombre === 'Ocupación' ? 'ya pasó' : 'desde hoy'})`} value="—" sub={sinDias} />,
    ]
  }
  const rango = m.desde === m.hasta ? fechaCorta(m.desde) : `${fechaCorta(m.desde)} al ${fechaCorta(m.hasta)}`
  return [
    <KpiCard key={`${nombre}-pct`} label={nombre} value={porc(m.pct)}
             sub={m.pct == null ? `Sin horario cargado · ${rango}` : `${textoMedida(m)} · ${rango}`} />,
    <KpiCard key={`${nombre}-lib`} label={`Horas libres (${nombre === 'Ocupación' ? 'ya pasó' : 'desde hoy'})`}
             value={horas(m.libres_h)} sub={rango} />,
  ]
}

function celda(m: AtMedidaOcupacion | null) {
  if (!m) return '—'
  return (
    <>
      <strong>{porc(m.pct)}</strong>
      <div style={{ color: 'var(--fg-3)', fontSize: '0.72rem', whiteSpace: 'nowrap' }}>{textoMedida(m)}</div>
    </>
  )
}

function OcupacionAgenda({ datos, cargando, error }: { datos?: AtOcupacion; cargando: boolean; error: boolean }) {
  const filas = datos?.por_ubicacion ?? []
  const hayPasado = !!datos?.pasado
  const hayFuturo = !!datos?.futuro
  const sobrePasa = filas.some((f) => (f.pasado?.pct ?? 0) > 100 || (f.futuro?.pct ?? 0) > 100)

  const exportar = () => {
    exportarCsv<AtOcupacionFila>(`atencion_ocupacion_${hoyISO()}.csv`, [
      { header: 'Ubicación', value: (f) => f.ubicacion },
      { header: 'Gestión', value: (f) => f.gestion },
      ...(hayPasado ? [
        { header: 'Ya pasó: disponible (h)', value: (f: AtOcupacionFila) => f.pasado?.disponible_h ?? '' },
        { header: 'Ya pasó: reservado (h)', value: (f: AtOcupacionFila) => f.pasado?.reservado_h ?? '' },
        { header: 'Ya pasó: ocupación (%)', value: (f: AtOcupacionFila) => f.pasado?.pct ?? '' },
        { header: 'Ya pasó: libres (h)', value: (f: AtOcupacionFila) => f.pasado?.libres_h ?? '' },
      ] : []),
      ...(hayFuturo ? [
        { header: 'Desde hoy: disponible (h)', value: (f: AtOcupacionFila) => f.futuro?.disponible_h ?? '' },
        { header: 'Desde hoy: reservado (h)', value: (f: AtOcupacionFila) => f.futuro?.reservado_h ?? '' },
        { header: 'Desde hoy: tomada (%)', value: (f: AtOcupacionFila) => f.futuro?.pct ?? '' },
        { header: 'Desde hoy: libres (h)', value: (f: AtOcupacionFila) => f.futuro?.libres_h ?? '' },
      ] : []),
    ], filas)
  }

  return (
    <>
      <KpiRow n={4}>
        {kpisMedida(datos?.pasado ?? null, 'Ocupación', 'El período no tiene días pasados')}
        {kpisMedida(datos?.futuro ?? null, 'Agenda tomada', 'El período ya terminó')}
      </KpiRow>

      <div style={cardStyle} data-ocupacion-agenda>
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
          <h3 style={h3Style}>Ocupación de la agenda</h3>
          <Button type="button" onClick={exportar} disabled={!filas.length}>↓ CSV</Button>
        </div>
        <p style={notaStyle}>
          Horas de turnos no cancelados (el ausente ocupó su lugar) sobre las horas disponibles de los agentes y
          espacios que dan turnos en cada ubicación, menos feriados y novedades. «Ya pasó» llega hasta ayer;
          «Desde hoy» incluye hoy.
          {datos?.sin_periodo && ' Sin período elegido: los últimos 365 días y los próximos 30.'}
          {sobrePasa && ' Más de 100 %: se dieron turnos fuera del horario cargado.'}
        </p>
        {cargando ? (
          <div style={{ padding: 24 }}><CenterMsg>Cargando…</CenterMsg></div>
        ) : error ? (
          <div style={{ padding: 24 }}><CenterMsg>No se pudo calcular la ocupación.</CenterMsg></div>
        ) : !filas.length ? (
          <div style={{ padding: 24 }}><CenterMsg>Sin agenda ni turnos en el período.</CenterMsg></div>
        ) : (
          <TablaAt<AtOcupacionFila>
            columnas={[
              { header: 'Ubicación', texto: true, render: (r) => <><span style={{ fontWeight: 600 }}>{r.ubicacion}</span><span style={{ color: 'var(--fg-3)', fontSize: '0.72rem' }}> · {r.gestion}</span></> },
              ...(hayPasado ? [
                { header: 'Ya pasó', render: (r: AtOcupacionFila) => celda(r.pasado) },
                { header: 'Libres', render: (r: AtOcupacionFila) => (r.pasado ? horas(r.pasado.libres_h) : '—') },
              ] : []),
              ...(hayFuturo ? [
                { header: 'Desde hoy', render: (r: AtOcupacionFila) => celda(r.futuro) },
                { header: 'Libres', render: (r: AtOcupacionFila) => (r.futuro ? horas(r.futuro.libres_h) : '—') },
              ] : []),
            ]}
            filas={filas}
            keyOf={(r) => r.id_espacio}
            maxAlto={420}
          />
        )}
      </div>
    </>
  )
}
