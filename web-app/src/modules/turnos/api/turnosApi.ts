import { api } from '../../../lib/api'
import type {
  CancelarConCausaBody,
  GuardiaAtencion,
  GuardiaAtenderBody,
  CrearTurnoBody,
  CumplirTurnoBody,
  HistoriaClinica,
  HistoriaClinicaContexto,
  HistoriaClinicaPermiso,
  ListarTurnosFiltros,
  MesaUbicacion,
  PantallaColero,
  PrestacionInput,
  ReprogramarTurnoBody,
  TipoPrestacion,
  Turno,
  TurnoAtencion,
  UbicacionTurnos,
} from '../types/turno'

// --- Prestaciones (catalogo) ---
export const listarPrestaciones = (params: { clase?: string; q?: string } = {}) =>
  api.get<TipoPrestacion[]>('/api/v1/turnos/prestaciones', { params })

export const crearPrestacion = (body: PrestacionInput) =>
  api.post<TipoPrestacion>('/api/v1/turnos/prestaciones', body)

export const editarPrestacion = (id: number, body: PrestacionInput) =>
  api.put<TipoPrestacion>(`/api/v1/turnos/prestaciones/${id}`, body)

export const eliminarPrestacion = (id: number) =>
  api.delete<void>(`/api/v1/turnos/prestaciones/${id}`)

// --- Turnos ---
/** Tope del listado: si llega justo esto, la pantalla avisa que puede haber más. */
export const LIMITE_TURNOS = 300

export const listarTurnos = (filtros: ListarTurnosFiltros = {}) =>
  api.get<Turno[]>('/api/v1/turnos', { params: { ...filtros, limit: LIMITE_TURNOS } })

export const crearTurno = (body: CrearTurnoBody) =>
  api.post<Turno>('/api/v1/turnos', body)

export const reprogramarTurno = (id_turno: number, body: ReprogramarTurnoBody) =>
  api.put<Turno>(`/api/v1/turnos/${id_turno}`, body)

export const cumplirTurno = (id_turno: number, body?: CumplirTurnoBody) =>
  api.patch<Turno>(`/api/v1/turnos/${id_turno}/cumplir`, body ?? {})

/** Con permiso de historia clínica cada llamada queda en el registro de accesos
 *  (`exportar` = los datos van a un PDF → origen 'export'). `motivo`: solo el super
 *  administrador, que ve el contenido clínico declarándolo (IT-01 F3). */
export const listarAtenciones = (id_ciudadano: number, contexto: HistoriaClinicaContexto = 'turno', exportar = false,
                                 motivo?: string) =>
  api.get<TurnoAtencion[]>('/api/v1/turnos/atenciones', {
    params: { id_ciudadano, contexto, ...(exportar ? { exportar: true } : {}), ...(motivo ? { motivo } : {}) },
  })

/* ── Historia clínica (F5) ── */
export const permisoHistoriaClinica = () =>
  api.get<HistoriaClinicaPermiso>('/api/v1/turnos/atenciones/historia/permiso')

export const obtenerHistoriaClinica = (id_ciudadano: number, contexto: HistoriaClinicaContexto, limit = 100, offset = 0,
                                       motivo?: string) =>
  api.get<HistoriaClinica>('/api/v1/turnos/atenciones/historia', {
    params: { id_ciudadano, contexto, limit, offset, ...(motivo ? { motivo } : {}) },
  })

/** Siempre con la causa elegida en el backoffice (spec §4.5); el motivo es interno. */
export const cancelarTurno = (id_turno: number, body: CancelarConCausaBody) =>
  api.patch<Turno>(`/api/v1/turnos/${id_turno}/cancelar`, body)

/** «Confirmó»: el vecino avisó por teléfono o en ventanilla (spec §4.6). 409 con texto si no se puede. */
export const confirmarTurno = (id_turno: number) =>
  api.patch<Turno>(`/api/v1/turnos/${id_turno}/confirmar`)

// --- Colero (mig 105, F3 plan ATENCION) ---

/** Llama al turno en la mesa. **Re-llamar es el MISMO endpoint**: no cambia el
 *  estado, suma una fila al log y refresca la pantalla de sala. */
export const llamarTurno = (id_turno: number, puesto?: string | null) =>
  api.patch<Turno>(`/api/v1/turnos/${id_turno}/llamar`, { puesto: puesto || null })

export const marcarAusente = (id_turno: number, observaciones?: string | null) =>
  api.patch<Turno>(`/api/v1/turnos/${id_turno}/ausente`, { observaciones: observaciones || null })

/** Pantalla de sala — PÚBLICA, sin JWT (la TV no tiene sesión). */
export const pantallaColero = (token: string) =>
  api.get<PantallaColero>(`/api/v1/turnos/publico/pantalla/${token}`)

export const obtenerTurno = (id_turno: number) =>
  api.get<Turno>(`/api/v1/turnos/${id_turno}`)

// --- Ubicaciones de atencion (F2 plan ATENCION) ---
export const listarUbicaciones = (fecha?: string) =>
  api.get<UbicacionTurnos[]>('/api/v1/turnos/ubicaciones', { params: fecha ? { fecha } : {} })

export const mesaUbicacion = (id_espacio: number, fecha?: string) =>
  api.get<MesaUbicacion>(`/api/v1/turnos/ubicaciones/${id_espacio}/mesa`, { params: fecha ? { fecha } : {} })

/* ── Guardia (mig 106, F4) — la mesa de la ubicación Guardia ─────────────── */

export const listarAtencionesGuardia = (fecha?: string, estado?: string) =>
  api.get<GuardiaAtencion[]>('/api/v1/turnos/guardia/atenciones', { params: { fecha, estado } })

/** La misma lista CON intervención y recomendaciones: pasa por el guard de historia clínica y cada
 *  paciente de la BUC queda registrado (403 sin permiso). `motivo`: el del super administrador. */
export const contenidoAtencionesGuardia = (fecha?: string, motivo?: string) =>
  api.get<GuardiaAtencion[]>('/api/v1/turnos/guardia/atenciones', { params: { fecha, contenido: true, motivo } })

export const atenderGuardia = (id_atencion: number, body: GuardiaAtenderBody) =>
  api.patch<GuardiaAtencion>(`/api/v1/turnos/guardia/atenciones/${id_atencion}/atender`, body)

export const ausenteGuardia = (id_atencion: number, observaciones?: string | null) =>
  api.patch<GuardiaAtencion>(`/api/v1/turnos/guardia/atenciones/${id_atencion}/ausente`, { observaciones: observaciones || null })
