import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  cancelarTurno,
  confirmarTurno,
  llamarTurno,
  marcarAusente,
  crearPrestacion,
  crearTurno,
  cumplirTurno,
  editarPrestacion,
  eliminarPrestacion,
  listarAtenciones,
  listarPrestaciones,
  listarTurnos,
  listarUbicaciones,
  listarAtencionesGuardia,
  contenidoAtencionesGuardia,
  atenderGuardia,
  ausenteGuardia,
  mesaUbicacion,
  obtenerHistoriaClinica,
  permisoHistoriaClinica,
  reprogramarTurno,
} from '../api/turnosApi'
import { useAuthStore } from '../../../stores/auth'
import type {
  CancelarConCausaBody,
  CrearTurnoBody,
  GuardiaAtenderBody,
  CumplirTurnoBody,
  HistoriaClinicaContexto,
  ListarTurnosFiltros,
  PrestacionInput,
  ReprogramarTurnoBody,
} from '../types/turno'

const HORA = 60 * 60 * 1000

/** Opciones de las queries de listado. `enabled: false` = búsqueda diferida
 *  (§23: la pantalla no pide nada al entrar); `version` va a la queryKey para
 *  que presionar Buscar con los mismos filtros vuelva a la red (ver
 *  `lib/busqueda.tsx`). Los prefijos de invalidación siguen matcheando. */
export interface OpcionesListado {
  enabled?: boolean
  version?: number
  /** Al reordenar, las filas anteriores siguen a la vista hasta que llega la
   *  respuesta (sin esto la tabla desaparece un instante). Solo en listados:
   *  en las colas del día mostraría el día anterior mientras carga el nuevo. */
  mantenerPrevio?: boolean
}

export function useTurnos(filtros: ListarTurnosFiltros, opts: OpcionesListado = {}) {
  return useQuery({
    queryKey: ['turnos', 'lista', filtros, opts.version ?? 0],
    queryFn: () => listarTurnos(filtros),
    staleTime: 15 * 1000,
    enabled: opts.enabled ?? true,
    placeholderData: opts.mantenerPrevio ? keepPreviousData : undefined,
  })
}

// --- Ubicaciones de atencion (F2 plan ATENCION) ---
export function useUbicaciones(fecha?: string) {
  return useQuery({
    queryKey: ['turnos', 'ubicaciones', fecha ?? 'hoy'],
    queryFn: () => listarUbicaciones(fecha),
    staleTime: 30 * 1000,
  })
}

export function useMesaUbicacion(id_espacio: number | null, fecha?: string) {
  return useQuery({
    queryKey: ['turnos', 'mesa', id_espacio, fecha ?? 'hoy'],
    queryFn: () => mesaUbicacion(id_espacio as number, fecha),
    enabled: id_espacio != null,
    staleTime: 15 * 1000,
  })
}

// --- Prestaciones ---
export function usePrestaciones(
  params: { clase?: string; q?: string } = {},
  opts: OpcionesListado = {},
) {
  return useQuery({
    queryKey: ['turnos', 'prestaciones', params, opts.version ?? 0],
    queryFn: () => listarPrestaciones(params),
    staleTime: HORA,
    enabled: opts.enabled ?? true,
  })
}

function invalidarPrest(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ['turnos', 'prestaciones'] })
}

export function useCrearPrestacion() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: PrestacionInput) => crearPrestacion(body),
    onSuccess: () => invalidarPrest(qc),
  })
}

export function useEditarPrestacion() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: PrestacionInput }) => editarPrestacion(id, body),
    onSuccess: () => invalidarPrest(qc),
  })
}

export function useEliminarPrestacion() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => eliminarPrestacion(id),
    onSuccess: () => invalidarPrest(qc),
  })
}

// --- Turnos ---
function invalidar(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ['turnos', 'lista'] })
  // La mesa y los contadores de la landing muestran los mismos turnos.
  qc.invalidateQueries({ queryKey: ['turnos', 'mesa'] })
  qc.invalidateQueries({ queryKey: ['turnos', 'ubicaciones'] })
}

export function useCrearTurno() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: CrearTurnoBody) => crearTurno(body),
    onSuccess: () => invalidar(qc),
  })
}

export function useReprogramarTurno() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id_turno, body }: { id_turno: number; body: ReprogramarTurnoBody }) =>
      reprogramarTurno(id_turno, body),
    onSuccess: () => invalidar(qc),
  })
}

export function useCumplirTurno() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id_turno, ...body }: { id_turno: number } & CumplirTurnoBody) =>
      cumplirTurno(id_turno, body),
    onSuccess: () => {
      invalidar(qc)
      qc.invalidateQueries({ queryKey: ['turnos', 'atenciones'] })
      // La historia clínica unificada (F5) también lista esta atención.
      qc.invalidateQueries({ queryKey: ['turnos', 'historia', 'ciudadano'] })
    },
  })
}

/** Historia de atenciones de un ciudadano (turnos con registra_atencion).
 *  Scopeada por nivel en el backend (mismo alcance que los turnos); el contenido
 *  clínico llega `reservado` si el usuario no pasa el guard de historia clínica. */
export function useAtencionesCiudadano(id_ciudadano: number | null, contexto: HistoriaClinicaContexto = 'turno',
                                       motivo?: string) {
  return useQuery({
    queryKey: ['turnos', 'atenciones', id_ciudadano, contexto, motivo ?? null],
    queryFn: () => listarAtenciones(id_ciudadano as number, contexto, false, motivo),
    enabled: id_ciudadano != null,
    staleTime: 15 * 1000,
  })
}

/* ── Historia clínica (F5, migs 107/107b) ──────────────────────────────── */

/** Capacidad para ver historias clínicas: misma función que el guard del backend.
 *  UNICA fuente para mostrar/ocultar el botón — NUNCA decidir por nivel/subárea local (§30).
 *  Nivel 5 ni pregunta. Cache 5 min por usuario; sin retry (un 403/500 = no se muestra). */
export function useHistoriaClinicaPermiso() {
  const idUsuario = useAuthStore((s) => s.user?.id_usuario ?? null)
  const nivel = useAuthStore((s) => s.user?.nivel_acceso ?? 9)
  return useQuery({
    queryKey: ['turnos', 'historia', 'permiso', idUsuario],
    queryFn: permisoHistoriaClinica,
    enabled: idUsuario != null && nivel <= 4,
    staleTime: 5 * 60 * 1000,
    retry: false,
  })
}
/** El super administrador (IT-01 F3) recibe `requiere_motivo`: ve el botón y el panel le pide
 *  el motivo antes de cargar nada. */
export function usePuedeHistoriaClinica(): boolean {
  const d = useHistoriaClinicaPermiso().data
  return d?.puede === true || d?.motivo === 'requiere_motivo'
}

/** Historia clínica de un ciudadano. Lazy (el panel monta solo en solapa/details/modal
 *  visible). El id va en la key: nunca se muestra la HC de otro. Sin placeholderData.
 *  gcTime corto: dato sensible, no vive en memoria más de 1 min sin uso. Sin retry
 *  (un 403 no se reintenta) ni refetch por foco (cada lectura queda registrada).
 *  `limit` va en la key (6º elemento): "Ver más" sube el límite y eso ES una lectura
 *  nueva (queda registrada); el prefijo de invalidación no cambia. `motivo` (7º): el del
 *  super administrador (IT-01 F3). */
export function useHistoriaClinica(
  id_ciudadano: number | null,
  contexto: HistoriaClinicaContexto,
  enabled = true,
  limit = 100,
  motivo?: string,
) {
  return useQuery({
    queryKey: ['turnos', 'historia', 'ciudadano', id_ciudadano, contexto, limit, motivo ?? null],
    queryFn: () => obtenerHistoriaClinica(id_ciudadano as number, contexto, limit, 0, motivo),
    enabled: enabled && id_ciudadano != null,
    staleTime: 30 * 1000,
    gcTime: 60 * 1000,
    refetchOnWindowFocus: false,
    retry: false,
  })
}

export function useCancelarTurno() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id_turno, ...body }: { id_turno: number } & CancelarConCausaBody) =>
      cancelarTurno(id_turno, body),
    onSuccess: () => invalidar(qc),
  })
}

/** «Confirmó» (spec §4.6): invalida lo mismo que cancelar (listado, mesa y contadores). */
export function useConfirmarTurno() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id_turno: number) => confirmarTurno(id_turno),
    onSuccess: () => invalidar(qc),
  })
}

/* ── Colero (mig 105, F3) ─────────────────────────────────────────────── */

/** Llamar / re-llamar. Es el mismo endpoint: re-llamar no cambia el estado,
 *  suma una fila al log y refresca la pantalla de sala. */
export function useLlamarTurno() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id_turno, puesto }: { id_turno: number; puesto?: string | null }) =>
      llamarTurno(id_turno, puesto),
    onSuccess: () => invalidar(qc),
  })
}

export function useMarcarAusente() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id_turno, observaciones }: { id_turno: number; observaciones?: string | null }) =>
      marcarAusente(id_turno, observaciones),
    onSuccess: () => invalidar(qc),
  })
}

/* ── Guardia (mig 106, F4) ───────────────────────────────────────────────── */

/** Derivaciones del COM a la Guardia: pendientes (todas) + cerradas del día.
 *  Polling 30 s: las derivaciones llegan desde otro puesto (el COM), como en
 *  el tablero de Emergencias. La Mesa carga sola (regla §23: selección hecha). */
export function useAtencionesGuardia(fecha?: string, opts: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: ['turnos', 'guardia', fecha ?? 'hoy'],
    queryFn: () => listarAtencionesGuardia(fecha),
    staleTime: 10 * 1000,
    refetchInterval: 30 * 1000,
    enabled: opts.enabled ?? true,
  })
}

/** Contenido clínico de las cerradas del día (intervención/recomendaciones). Se pide al abrir
 *  «Cerradas en el día» y NO se refresca solo: cada lectura queda en el registro de accesos de
 *  la historia clínica. Mismo criterio de cache que useHistoriaClinica. */
export function useContenidoGuardia(fecha: string | undefined, enabled: boolean, motivo?: string) {
  return useQuery({
    queryKey: ['turnos', 'guardia', 'contenido', fecha ?? 'hoy', motivo ?? null],
    queryFn: () => contenidoAtencionesGuardia(fecha, motivo),
    enabled,
    staleTime: 30 * 1000,
    gcTime: 60 * 1000,
    refetchOnWindowFocus: false,
    retry: false,
  })
}

function invalidarGuardia(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ['turnos', 'guardia'] })
  // La landing muestra el contador de derivaciones pendientes.
  qc.invalidateQueries({ queryKey: ['turnos', 'ubicaciones'] })
  // Una atención cerrada en la Guardia pasa a la historia clínica (F5).
  qc.invalidateQueries({ queryKey: ['turnos', 'historia', 'ciudadano'] })
}

export function useAtenderGuardia() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id_atencion, ...body }: { id_atencion: number } & GuardiaAtenderBody) =>
      atenderGuardia(id_atencion, body),
    onSuccess: () => invalidarGuardia(qc),
  })
}

export function useAusenteGuardia() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id_atencion, observaciones }: { id_atencion: number; observaciones?: string | null }) =>
      ausenteGuardia(id_atencion, observaciones),
    onSuccess: () => invalidarGuardia(qc),
  })
}
