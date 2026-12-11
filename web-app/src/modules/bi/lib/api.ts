import { api } from '../../../lib/api'
import type { ApiResponseWithHeaders } from '../../../lib/api'
import type {
  AreaCatalogo,
  BiFiltros,
  BiResumen,
  Comparativo,
  EvolucionDiasItem,
  HistogramaDinamico,
  ItemTemporal,
  MiArea,
  PendienteDetalle,
  PendienteGeo,
  PendientePorTipoItem,
  PendientesResumen,
  PorAreaItem,
  PorCanalItem,
  PorEstadoItem,
  ReclamoDetalle,
  ResueltoDetalle,
  SlaResumen,
  SubreclamoDetalle,
  SubreclamoPorTipoItem,
  SubreclamosResumen,
  TiemposMensualItem,
  TiemposPorTipoItem,
  TipoReclamoCatalogo,
  EjAltasCierresItem,
  EjEvolucionItem,
  EjGeoPunto,
  EjLocalidadCatalogo,
  EjSubareaCatalogo,
  EjMatriz,
  EjPorLocalidadItem,
  EjSatCierreItem,
  EjScore,
  EjTopTipo,
  AtEspera,
  AtEventos,
  AtEvolucionItem,
  AtGuardia,
  AtGuardiaDetalle,
  AtMatriz,
  AtPorAgente,
  AtPorUbicacion,
  AtOcupacion,
  AtPrestacionCatalogo,
  AtScore,
  AtTurnoDetalle,
  AtUbicacionCatalogo,
} from './types'

// Endpoints de agregación. Router con guard JWT (§39); la UI gatea nivel <= 2.
const BASE = '/api/v1/bi'

// Filtros globales → query params. `tipo_nombre` es solo UI, no viaja.
// `meses` viaja como '1,3,12'.
function qp(f: BiFiltros) {
  return {
    desde: f.desde, hasta: f.hasta,
    anio: f.anio, meses: f.meses?.length ? f.meses.join(',') : undefined,
    id_area: f.id_area, id_subarea: f.id_subarea, prioridad: f.prioridad,
    estado: f.estado, id_tipo_reclamo: f.id_tipo_reclamo, canal: f.canal,
    id_localidad: f.id_localidad,
    id_espacio_ubicacion: f.id_espacio_ubicacion, id_tipo_prestacion: f.id_tipo_prestacion,
    // Solo viaja si no es el valor por defecto: el tablero de Atención no lo conoce.
    clase: f.clase === 'relevamientos' ? f.clase : undefined,
  }
}
// Sin el rango de fechas (drill a un mes concreto). Los chips de año/meses sí
// viajan: el mes drillado siempre está dentro de ellos.
function qpSinFechas(f: BiFiltros) {
  return {
    anio: f.anio, meses: f.meses?.length ? f.meses.join(',') : undefined,
    id_area: f.id_area, id_subarea: f.id_subarea, prioridad: f.prioridad,
    estado: f.estado, id_tipo_reclamo: f.id_tipo_reclamo, canal: f.canal,
    id_localidad: f.id_localidad,
    id_espacio_ubicacion: f.id_espacio_ubicacion, id_tipo_prestacion: f.id_tipo_prestacion,
    // Solo viaja si no es el valor por defecto: el tablero de Atención no lo conoce.
    clase: f.clase === 'relevamientos' ? f.clase : undefined,
  }
}

export const biApi = {
  resumen: (f: BiFiltros = {}) =>
    api.get<BiResumen>(`${BASE}/resumen`, { params: qp(f) }),

  porEstado: (f: BiFiltros = {}) =>
    api.get<PorEstadoItem[]>(`${BASE}/por-estado`, { params: qp(f) }),

  porCanal: (f: BiFiltros = {}) =>
    api.get<PorCanalItem[]>(`${BASE}/por-canal`, { params: qp(f) }),

  porArea: (f: BiFiltros = {}) =>
    api.get<PorAreaItem[]>(`${BASE}/por-area`, { params: qp(f) }),

  mensual: (f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/mensual`, { params: qp(f) }),

  // Serie diaria. Si `mes` viene, acota a ese mes (drill-down); sino usa el rango
  // desde/hasta del filtro global (modo "Día").
  diario: (mes: string | null, f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/diario`, {
      params: mes ? { mes, ...qpSinFechas(f) } : qp(f),
    }),

  // Histograma apilado por TIPO de reclamo (top 6 + Otros), toggle del Resumen.
  mensualPorTipo: (f: BiFiltros = {}) =>
    api.get<HistogramaDinamico>(`${BASE}/mensual-por-tipo`, { params: qp(f) }),

  diarioPorTipo: (mes: string | null, f: BiFiltros = {}) =>
    api.get<HistogramaDinamico>(`${BASE}/diario-por-tipo`, {
      params: mes ? { mes, ...qpSinFechas(f) } : qp(f),
    }),

  // Export del universo filtrado (sección Resumen).
  reclamosDetalle: (f: BiFiltros = {}, limit = 50, offset = 0) =>
    api.getWithHeaders<ReclamoDetalle[]>(`${BASE}/reclamos-detalle`, { params: { ...qp(f), limit, offset } }),

  // KPIs comparativos (total · promedio mensual 12m · mismo período año anterior).
  comparativo: (seccion: 'resumen' | 'respuesta' | 'pendientes' | 'subreclamos', f: BiFiltros = {}) =>
    api.get<Comparativo>(`${BASE}/comparativo`, { params: { seccion, ...qp(f) } }),

  catalogoAreas: () =>
    api.get<AreaCatalogo[]>(`${BASE}/catalogo/areas`),

  miArea: () =>
    api.get<MiArea>(`${BASE}/mi-area`),

  // Buscador del filtro "Tipo de reclamo" (catálogo de Reclamos, JWT).
  buscarTipos: (q: string, id_area?: number) =>
    api.get<TipoReclamoCatalogo[]>('/api/v1/reclamos/catalogo/tipos', { params: { q, id_area, limit: 20 } }),

  // ── Fase 2: Resueltos / SLA ──────────────────────────────────────────────
  slaResumen: (f: BiFiltros = {}) =>
    api.get<SlaResumen>(`${BASE}/sla-resumen`, { params: qpSinFechas(f) }),

  tiemposMensual: (f: BiFiltros = {}) =>
    api.get<TiemposMensualItem[]>(`${BASE}/tiempos-mensual`, { params: qp(f) }),

  tiemposPorTipo: (f: BiFiltros = {}, limit = 10) =>
    api.get<TiemposPorTipoItem[]>(`${BASE}/tiempos-por-tipo`, { params: { ...qp(f), limit } }),

  evolucionDias: (f: BiFiltros = {}) =>
    api.get<EvolucionDiasItem[]>(`${BASE}/evolucion-dias`, { params: qp(f) }),

  resueltosDetalle: (f: BiFiltros = {}, limit = 50, offset = 0) =>
    api.getWithHeaders<ResueltoDetalle[]>(`${BASE}/resueltos-detalle`, { params: { ...qp(f), limit, offset } }),

  // ── Fase 3: Pendientes ───────────────────────────────────────────────────
  pendientesResumen: (f: BiFiltros = {}) =>
    api.get<PendientesResumen>(`${BASE}/pendientes-resumen`, { params: qp(f) }),

  pendientesPorTipo: (f: BiFiltros = {}, limit = 10) =>
    api.get<PendientePorTipoItem[]>(`${BASE}/pendientes-por-tipo`, { params: { ...qp(f), limit } }),

  // Histograma temporal de pendientes (desglose por estado). Shape compatible con ItemTemporal.
  pendientesMensual: (f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/pendientes-mensual`, { params: qp(f) }),

  pendientesDiario: (mes: string | null, f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/pendientes-diario`, {
      params: mes ? { mes, ...qpSinFechas(f) } : qp(f),
    }),

  pendientesDetalle: (f: BiFiltros = {}, limit = 50, offset = 0) =>
    api.getWithHeaders<PendienteDetalle[]>(`${BASE}/pendientes-detalle`, { params: { ...qp(f), limit, offset } }),

  pendientesGeo: (f: BiFiltros = {}) =>
    api.get<PendienteGeo[]>(`${BASE}/pendientes-geo`, { params: qp(f) }),

  // ── Fase 4: Subreclamos ──────────────────────────────────────────────────
  subreclamosResumen: (f: BiFiltros = {}) =>
    api.get<SubreclamosResumen>(`${BASE}/subreclamos-resumen`, { params: qp(f) }),

  subreclamosMensual: (f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/subreclamos-mensual`, { params: qp(f) }),

  subreclamosDiario: (mes: string | null, f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/subreclamos-diario`, {
      params: mes ? { mes, ...qpSinFechas(f) } : qp(f),
    }),

  subreclamosPorTipo: (f: BiFiltros = {}, limit = 10) =>
    api.get<SubreclamoPorTipoItem[]>(`${BASE}/subreclamos-por-tipo`, { params: { ...qp(f), limit } }),

  subreclamosDetalle: (f: BiFiltros = {}, limit = 50, offset = 0) =>
    api.getWithHeaders<SubreclamoDetalle[]>(`${BASE}/subreclamos-detalle`, { params: { ...qp(f), limit, offset } }),

  // ── Ejecutivo ("Análisis de demanda ciudadana", 2026-08-30) ──────────────
  ejScore: (f: BiFiltros = {}) =>
    api.get<EjScore>(`${BASE}/ejecutivo/score`, { params: qp(f) }),

  ejMatriz: (f: BiFiltros = {}) =>
    api.get<EjMatriz>(`${BASE}/ejecutivo/matriz`, { params: qp(f) }),

  ejTopTipos: (f: BiFiltros = {}, orden: 'cantidad' | 'demora' = 'cantidad', limit = 10) =>
    api.get<EjTopTipo[]>(`${BASE}/ejecutivo/top-tipos`, { params: { ...qp(f), orden, limit } }),

  ejAltasCierres: (f: BiFiltros = {}) =>
    api.get<EjAltasCierresItem[]>(`${BASE}/ejecutivo/altas-cierres`, { params: qp(f) }),

  ejEvolucion: (f: BiFiltros = {}) =>
    api.get<EjEvolucionItem[]>(`${BASE}/ejecutivo/evolucion-indicadores`, { params: qp(f) }),

  ejCierresPorEstado: (f: BiFiltros = {}) =>
    api.get<PorEstadoItem[]>(`${BASE}/ejecutivo/cierres-por-estado`, { params: qp(f) }),

  // Serie mensual apilada por dimensión (shape {series, items} de HistogramaTemporal).
  ejHistorico: (dim: 'subarea' | 'canal' | 'localidad', f: BiFiltros = {}) =>
    api.get<HistogramaDinamico>(`${BASE}/ejecutivo/historico`, { params: { ...qp(f), dim } }),

  ejPorLocalidad: (f: BiFiltros = {}) =>
    api.get<EjPorLocalidadItem[]>(`${BASE}/ejecutivo/por-localidad`, { params: qp(f) }),

  ejSatCierre: (por: 'subarea' | 'localidad', f: BiFiltros = {}) =>
    api.get<EjSatCierreItem[]>(`${BASE}/ejecutivo/sat-cierre`, { params: { ...qp(f), por } }),

  ejGeo: (f: BiFiltros = {}) =>
    api.get<EjGeoPunto[]>(`${BASE}/ejecutivo/geo`, { params: qp(f) }),

  ejCatalogoLocalidades: () =>
    api.get<EjLocalidadCatalogo[]>(`${BASE}/ejecutivo/catalogo/localidades`),

  ejCatalogoSubareas: (id_area?: number) =>
    api.get<EjSubareaCatalogo[]>(`${BASE}/ejecutivo/catalogo/subareas`, { params: { id_area } }),

  // ── Atención ("BI de atención por gestión", F6 2026-09-19) ────────────────
  // Router /api/v1/bi/atencion/*: turnos + llamados + Guardia + eventos.
  atScore: (f: BiFiltros = {}) =>
    api.get<AtScore>(`${BASE}/atencion/score`, { params: qp(f) }),

  atMatriz: (f: BiFiltros = {}) =>
    api.get<AtMatriz>(`${BASE}/atencion/matriz`, { params: qp(f) }),

  atMensual: (f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/atencion/mensual`, { params: qp(f) }),

  atDiario: (mes: string | null, f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/atencion/diario`, { params: mes ? { mes, ...qpSinFechas(f) } : qp(f) }),

  atEvolucion: (f: BiFiltros = {}) =>
    api.get<AtEvolucionItem[]>(`${BASE}/atencion/evolucion`, { params: qp(f) }),

  atPorUbicacion: (f: BiFiltros = {}) =>
    api.get<AtPorUbicacion[]>(`${BASE}/atencion/por-ubicacion`, { params: qp(f) }),

  atOcupacion: (f: BiFiltros = {}) =>
    api.get<AtOcupacion>(`${BASE}/atencion/ocupacion`, { params: qp(f) }),

  atPorAgente: (f: BiFiltros = {}, limit = 15) =>
    api.get<AtPorAgente[]>(`${BASE}/atencion/por-agente`, { params: { ...qp(f), limit } }),

  atEspera: (f: BiFiltros = {}) =>
    api.get<AtEspera>(`${BASE}/atencion/espera`, { params: qp(f) }),

  atGuardia: (f: BiFiltros = {}) =>
    api.get<AtGuardia>(`${BASE}/atencion/guardia`, { params: qp(f) }),

  atGuardiaMensual: (f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/atencion/guardia/mensual`, { params: qp(f) }),

  atGuardiaDiario: (mes: string | null, f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/atencion/guardia/diario`, { params: mes ? { mes, ...qpSinFechas(f) } : qp(f) }),

  atEventos: (f: BiFiltros = {}, limit = 20) =>
    api.get<AtEventos>(`${BASE}/atencion/eventos`, { params: { ...qp(f), limit } }),

  atEventosMensual: (f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/atencion/eventos/mensual`, { params: qp(f) }),

  atEventosDiario: (mes: string | null, f: BiFiltros = {}) =>
    api.get<ItemTemporal[]>(`${BASE}/atencion/eventos/diario`, { params: mes ? { mes, ...qpSinFechas(f) } : qp(f) }),

  // Exportaciones (sin datos personales del vecino).
  atTurnosDetalle: (f: BiFiltros = {}, limit = 50, offset = 0) =>
    api.getWithHeaders<AtTurnoDetalle[]>(`${BASE}/atencion/turnos-detalle`, { params: { ...qp(f), limit, offset } }),

  atGuardiaDetalle: (f: BiFiltros = {}, limit = 50, offset = 0) =>
    api.getWithHeaders<AtGuardiaDetalle[]>(`${BASE}/atencion/guardia-detalle`, { params: { ...qp(f), limit, offset } }),

  atCatalogoGestiones: () =>
    api.get<AreaCatalogo[]>(`${BASE}/atencion/catalogo/gestiones`),

  atCatalogoUbicaciones: (id_area?: number) =>
    api.get<AtUbicacionCatalogo[]>(`${BASE}/atencion/catalogo/ubicaciones`, { params: { id_area } }),

  atCatalogoPrestaciones: (id_area?: number, id_espacio_ubicacion?: number) =>
    api.get<AtPrestacionCatalogo[]>(`${BASE}/atencion/catalogo/prestaciones`, { params: { id_area, id_espacio_ubicacion } }),
}

export type { ApiResponseWithHeaders }
