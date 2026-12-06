import { useState } from 'react'
import { HistogramaTemporal } from '../components/HistogramaTemporal'
import { KpiCard, KpiRow } from '../components/ui'
import { KpisComparativos, Seccion, fmt } from '../components/SeccionHeader'
import { TablaAt, cardStyle, h3Style, notaStyle, pct } from '../components/atUtils'
import { periodoEnLetras } from '../lib/periodo'
import { COLOR_TRAMO_0_3, COLOR_TRAMO_4_7, COLOR_TRAMO_MAS7, labelMes } from '../lib/theme'
import type { BiFiltros } from '../lib/types'
import {
  COLOR_SITUACION, LABEL_CANAL_TR, LABEL_INICIADOR, LABEL_SITUACION, etiqueta, trApi, trKey,
  useTrCircuito, useTrComparativo, useTrPendientes, useTrRespuesta, useTrResumen,
  type FiltrosTr, type UniversoTr,
} from '../lib/tramites'
import { BarrasH, BarrasV, Dona, exportarExpedientes, grid } from './trUtils'

// Secciones del tablero «Trámites — Operativo» (spec 2026-12-06 §5): misma estructura que el
// Operativo de reclamos (KPIs comparativos en una fila, gráficos con totales, exportar).

const C_CURSO = '#29b6f6'
const C_TERMINADO = '#1f8a65'
const C_VENCIDO = '#cf2d56'
const dias = (v: number | null | undefined) => (v == null ? '—' : `${v} d`)

function useExport(universo: UniversoTr, f: FiltrosTr, nombre: string) {
  const [exportando, setExportando] = useState(false)
  const exportar = async () => {
    setExportando(true)
    try { await exportarExpedientes(universo, f, nombre) } finally { setExportando(false) }
  }
  return { exportando, exportar }
}

export function ResumenTrSection({ f }: { f: FiltrosTr }) {
  const r = useTrResumen(f)
  const comp = useTrComparativo('resumen', f)
  const ex = useExport('todos', f, 'tramites')
  const d = r.data
  return (
    <Seccion id="resumen" titulo="Resumen" periodo={periodoEnLetras(f).actual} onExport={ex.exportar}
      exportando={ex.exportando} exportDisabled={!d?.iniciados} exportLabel="Exportar expedientes filtrados">
      <KpiRow n={6}>
        <KpiCard label="Trámites iniciados" value={fmt(d?.iniciados)} sub={comp.data?.periodo_actual ?? 'período filtrado'} />
        <KpisComparativos c={comp.data} etiqueta="trámites" />
        <KpiCard label="Terminados" value={fmt(d?.terminados)} accent={C_TERMINADO} />
        <KpiCard label="En curso" value={fmt(d?.en_curso)} accent={C_CURSO} sub={d ? `esperando al vecino: ${fmt(d.espera_vecino)}` : undefined} />
        <KpiCard label="% Dentro del plazo" value={pct(d?.pct_sla)} accent="var(--zaris-orange)" sub="de los terminados" />
      </KpiRow>
      <HistogramaTemporal
        tituloBase="Trámites iniciados"
        cacheKey={`tr-resumen-${trKey(f)}`}
        filtros={f as BiFiltros}
        series={[
          { key: 'terminados', name: 'Terminados', color: C_TERMINADO },
          { key: 'en_curso', name: 'En curso', color: C_CURSO },
        ]}
        fetchMensual={() => trApi.mensual(f)}
        fetchDiario={(mes) => trApi.diario(mes, f)}
        alterno={{ labelBase: 'Situación', label: 'Tipo', fetchMensual: () => trApi.mensualPorTipo(f), fetchDiario: (mes) => trApi.diarioPorTipo(mes, f) }}
      />
      <div style={grid}>
        <Dona title="Composición por situación" cargando={r.isLoading}
          data={(d?.por_situacion ?? []).map((x) => ({ nombre: etiqueta(LABEL_SITUACION, x.situacion), total: x.total, color: COLOR_SITUACION[x.situacion] }))} />
        <Dona title="Quién lo inició" cargando={r.isLoading}
          data={(d?.por_iniciador ?? []).map((x) => ({ nombre: etiqueta(LABEL_INICIADOR, x.iniciador), total: x.total }))} />
        <Dona title="Canal de inicio" cargando={r.isLoading}
          data={(d?.por_canal ?? []).map((x) => ({ nombre: etiqueta(LABEL_CANAL_TR, x.canal), total: x.total }))} />
      </div>
      <BarrasH title="Trámites por gestión" data={d?.por_gestion ?? []} categoria="gestion" cargando={r.isLoading}
        series={[{ key: 'terminados', name: 'Terminados', color: C_TERMINADO }, { key: 'en_curso', name: 'En curso', color: C_CURSO }]} />
    </Seccion>
  )
}

export function RespuestaTrSection({ f }: { f: FiltrosTr }) {
  const r = useTrRespuesta(f)
  const comp = useTrComparativo('respuesta', f)
  const ex = useExport('terminados', f, 'tramites_terminados')
  const d = r.data
  const tramos = d ? [
    { tramo: 'Hasta 3 días', n: d.tramos.t0_3, color: COLOR_TRAMO_0_3 },
    { tramo: '4 a 7 días', n: d.tramos.t4_7, color: COLOR_TRAMO_4_7 },
    { tramo: 'Más de 7 días', n: d.tramos.tmas7, color: COLOR_TRAMO_MAS7 },
  ] : []
  return (
    <Seccion id="respuesta" titulo="Respuesta" subtitulo="Trámites terminados en el período, por fecha de cierre."
      periodo={periodoEnLetras(f).actual} onExport={ex.exportar} exportando={ex.exportando}
      exportDisabled={!d?.terminados} exportLabel="Exportar expedientes terminados">
      <KpiRow n={6}>
        <KpiCard label="Terminados" value={fmt(d?.terminados)} accent={C_TERMINADO} sub={comp.data?.periodo_actual ?? 'período filtrado'} />
        <KpisComparativos c={comp.data} etiqueta="terminados" positivoEsBueno />
        <KpiCard label="Prom. días de cierre" value={dias(d?.prom_dias)} />
        <KpiCard label="% Dentro del plazo" value={pct(d?.pct_sla)} accent="var(--zaris-orange)" sub="plazo del tipo o del municipio" />
        <KpiCard label="% Aprobados" value={pct(d?.pct_aprobados)} accent={C_TERMINADO} sub="de los terminados" />
      </KpiRow>
      <div style={grid}>
        <BarrasV title="Días hasta el cierre" data={tramos} categoria="tramo" colorDe={(t) => t.color}
          cargando={r.isLoading} series={[{ key: 'n', name: 'Trámites', color: COLOR_TRAMO_0_3 }]} />
        <Dona title="Resultado" cargando={r.isLoading}
          data={(d?.por_resultado ?? []).map((x) => ({ nombre: etiqueta(LABEL_SITUACION, x.resultado), total: x.total, color: COLOR_SITUACION[x.resultado] }))} />
      </div>
      <BarrasV title="Terminados por mes" data={(d?.mensual ?? []).map((m) => ({ ...m, label: labelMes(m.mes) }))} categoria="label"
        cargando={r.isLoading} series={[{ key: 'terminados', name: 'Terminados', color: C_TERMINADO }]} />
      <div style={cardStyle}>
        <h3 style={h3Style}>Tiempos por tipo de trámite</h3>
        <p style={notaStyle}>Los 15 tipos con más trámites terminados en el período.</p>
        <TablaAt filas={d?.por_tipo ?? []} keyOf={(x) => x.tipo} columnas={[
          { header: 'Tipo', texto: true, render: (x) => x.tipo },
          { header: 'Terminados', render: (x) => fmt(x.terminados) },
          { header: 'Prom. días', render: (x) => dias(x.prom_dias) },
          { header: '% Dentro del plazo', render: (x) => pct(x.pct_sla), color: '#1f8a65' },
        ]} />
      </div>
    </Seccion>
  )
}

export function PendientesTrSection({ f }: { f: FiltrosTr }) {
  const r = useTrPendientes(f)
  const comp = useTrComparativo('pendientes', f)
  const ex = useExport('pendientes', f, 'tramites_pendientes')
  const d = r.data
  const tramos = d ? [
    { tramo: 'Hasta 3 días', n: d.tramos.t0_3, color: COLOR_TRAMO_0_3 },
    { tramo: '4 a 7 días', n: d.tramos.t4_7, color: COLOR_TRAMO_4_7 },
    { tramo: 'Más de 7 días', n: d.tramos.tmas7, color: COLOR_TRAMO_MAS7 },
  ] : []
  return (
    <Seccion id="pendientes" titulo="Pendientes" subtitulo="Trámites ingresados en el período que siguen abiertos hoy."
      periodo={periodoEnLetras(f).actual} onExport={ex.exportar} exportando={ex.exportando}
      exportDisabled={!d?.abiertos} exportLabel="Exportar expedientes pendientes">
      <KpiRow n={6}>
        <KpiCard label="Pendientes" value={fmt(d?.abiertos)} accent={C_CURSO} sub={d ? `demora promedio: ${dias(d.prom_dias)}` : 'abiertos hoy'} />
        <KpisComparativos c={comp.data} etiqueta="ingresados aún abiertos" />
        <KpiCard label="Fuera del plazo" value={fmt(d?.vencidos)} accent={C_VENCIDO} />
        <KpiCard label="Esperando al vecino" value={fmt(d?.espera_vecino)} accent="#fbc02d" sub="documentación o respuesta" />
        <KpiCard label="Sin tomar" value={fmt(d?.sin_tomar)} sub="nadie lo está trabajando" />
      </KpiRow>
      <div style={grid}>
        <BarrasV title="Demora desde el ingreso" data={tramos} categoria="tramo" colorDe={(t) => t.color}
          cargando={r.isLoading} series={[{ key: 'n', name: 'Trámites', color: COLOR_TRAMO_0_3 }]} />
        <BarrasV title="Pendientes por mes de ingreso" data={(d?.por_mes_alta ?? []).map((m) => ({ ...m, dentro: m.total - m.vencidos, label: labelMes(m.mes) }))}
          categoria="label" cargando={r.isLoading}
          series={[{ key: 'dentro', name: 'Dentro del plazo', color: C_CURSO }, { key: 'vencidos', name: 'Fuera del plazo', color: C_VENCIDO }]} />
      </div>
      <div style={grid}>
        <BarrasH title="Pendientes por tipo" data={(d?.por_tipo ?? []).map((x) => ({ ...x, dentro: x.total - x.vencidos }))} categoria="tipo"
          cargando={r.isLoading} series={[{ key: 'dentro', name: 'Dentro del plazo', color: C_CURSO }, { key: 'vencidos', name: 'Fuera del plazo', color: C_VENCIDO }]} />
        <BarrasH title="Dónde están hoy" nota="gestión que lo tiene" data={d?.por_gestion_actual ?? []} categoria="gestion"
          cargando={r.isLoading} series={[{ key: 'total', name: 'Pendientes', color: C_CURSO }]} />
      </div>
    </Seccion>
  )
}

export function CircuitoTrSection({ f }: { f: FiltrosTr }) {
  const r = useTrCircuito(f)
  const comp = useTrComparativo('circuito', f)
  const ex = useExport('todos', f, 'tramites')
  const d = r.data
  const abiertos = d ? Math.max(0, d.pedidos.enviados - d.pedidos.respondidos - d.pedidos.cancelados) : 0
  return (
    <Seccion id="circuito" titulo="Circuito" subtitulo="Pases entre gestiones, visados, pedidos al vecino y devoluciones a subsanar de los trámites ingresados en el período."
      periodo={periodoEnLetras(f).actual} onExport={ex.exportar} exportando={ex.exportando}
      exportDisabled={!d?.iniciados} exportLabel="Exportar expedientes filtrados">
      <KpiRow n={6}>
        <KpiCard label="Con movimiento de circuito" value={fmt(d?.con_circuito)} sub={d ? `de ${fmt(d.iniciados)} iniciados` : undefined} />
        <KpisComparativos c={comp.data} etiqueta="trámites con circuito" />
        <KpiCard label="Pases" value={fmt(d?.pases)} sub={d ? `devoluciones a subsanar: ${fmt(d.devoluciones)}` : undefined} />
        <KpiCard label="Visados" value={fmt(d ? d.visados.aprobados + d.visados.rechazados + d.visados.pendientes : undefined)}
          sub={d ? `${fmt(d.visados.rechazados)} rechazados` : undefined} />
        <KpiCard label="Pedidos al vecino" value={fmt(d?.pedidos.enviados)}
          sub={d ? `respondidos: ${fmt(d.pedidos.respondidos)}${d.pedidos.prom_horas_respuesta != null ? ` · ${d.pedidos.prom_horas_respuesta} h prom.` : ''}` : undefined} />
      </KpiRow>
      <div style={grid}>
        <Dona title="Visados" cargando={r.isLoading} vacio="Sin visados en el período." data={d ? [
          { nombre: 'Aprobados', total: d.visados.aprobados, color: '#1f8a65' },
          { nombre: 'Rechazados', total: d.visados.rechazados, color: '#cf2d56' },
          { nombre: 'Pendientes', total: d.visados.pendientes, color: '#fbc02d' },
        ] : []} />
        <Dona title="Pedidos al vecino" cargando={r.isLoading} vacio="Sin pedidos al vecino en el período." data={d ? [
          { nombre: 'Respondidos', total: d.pedidos.respondidos, color: '#1f8a65' },
          { nombre: 'Sin respuesta', total: abiertos, color: '#fbc02d' },
          { nombre: 'Cancelados', total: d.pedidos.cancelados, color: '#9e9e9e' },
        ] : []} />
      </div>
      <BarrasH title="Circuito por tipo de trámite" data={d?.por_tipo ?? []} categoria="tipo" cargando={r.isLoading} series={[
        { key: 'pases', name: 'Pases', color: '#2f7fd1' },
        { key: 'visados', name: 'Visados', color: '#6a1b9a' },
        { key: 'pedidos', name: 'Pedidos al vecino', color: '#fbc02d' },
        { key: 'devoluciones', name: 'Devoluciones', color: '#8d6e63' },
      ]} />
    </Seccion>
  )
}
