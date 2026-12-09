import type { CausaCancelacion } from '../types/turno'

/* Reglas de pantalla de la confirmación de turnos y entradas (spec §8.3, mig 149), compartidas por Turnos
   y Agenda/Entradas: el «Desistido» (cancelado sin confirmar) y cuándo ofrecer «Confirmó». Los
   componentes que las muestran viven en `components/EstadoConfirmacion.tsx`. */

/** Estados en los que el turno o la reserva siguen en pie (se pueden confirmar o cancelar). */
export const ESTADOS_VIGENTES = new Set(['reservado', 'llamado', 'reservada'])

const FORMATO_CORTO = new Intl.DateTimeFormat('es-AR', {
  timeZone: 'America/Argentina/Buenos_Aires',
  day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false,
})

/** «dd/mm hh:mm» en la hora del municipio. */
export function fechaHoraCorta(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const p = Object.fromEntries(FORMATO_CORTO.formatToParts(d).map((x) => [x.type, x.value]))
  return `${p.day}/${p.month} ${p.hour}:${p.minute}`
}

/** Inicio de un turno o un evento (`fecha` + `hora_inicio`, hora local del municipio, UTC−3 fijo como
 *  `app/utils/fechas.py`) en milisegundos. null si falta algún dato. */
export function inicioLocalMs(fecha: string | null | undefined, hora: string | null | undefined): number | null {
  if (!fecha || !hora) return null
  const ms = Date.parse(`${fecha}T${hora.slice(0, 5)}:00-03:00`)
  return Number.isNaN(ms) ? null : ms
}

/** Falta menos de 24 h para el inicio: si todavía no se pidió confirmación, ya no se va a pedir. */
export function faltaMenosDe24h(inicioMs: number | null | undefined): boolean {
  return inicioMs != null && inicioMs - Date.now() < 24 * 3600 * 1000
}

/** Cancelado por falta de confirmación: la pantalla lo muestra «Desistido» / «Desistida». */
export function esDesistido(estado: string | null | undefined, causa: CausaCancelacion | null | undefined): boolean {
  return (estado === 'cancelado' || estado === 'cancelada') && causa === 'sin_confirmar'
}

/** Estado de un turno como lo muestra la pantalla (PDF, textos): «desistido» en lugar de «cancelado»
 *  cuando la causa es la falta de confirmación. */
export function estadoVisibleTurno(t: { estado: string; causa_cancelacion: CausaCancelacion | null }): string {
  return esDesistido(t.estado, t.causa_cancelacion) ? 'desistido' : t.estado
}

/** Ofrecer «Confirmó»: vigente, sin confirmar y antes del inicio (después el backend responde 409). */
export function puedeConfirmar(
  estado: string | null | undefined, confirmado_en: string | null | undefined, inicioMs: number | null,
): boolean {
  if (!estado || !ESTADOS_VIGENTES.has(estado) || confirmado_en) return false
  return inicioMs == null || inicioMs > Date.now()
}

/** Quién canceló, en palabras, por clase: el turno (masculino) o la reserva de una entrada (femenino). */
export const CAUSA_ETIQUETA: Record<'turno' | 'reserva', Record<CausaCancelacion, string>> = {
  turno: {
    vecino: 'A pedido del vecino',
    municipio: 'Por decisión del municipio',
    sin_confirmar: 'No lo confirmó a tiempo',
  },
  reserva: {
    vecino: 'A pedido del vecino',
    municipio: 'Por decisión del municipio',
    sin_confirmar: 'No la confirmó a tiempo',
  },
}

/** Gris neutro del «Desistido»: no es el rojo de cancelado. */
export const COLOR_DESISTIDO = { bg: 'var(--surface-400)', fg: 'var(--fg-2)' }
