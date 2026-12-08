import { COLOR_DESISTIDO, ESTADOS_VIGENTES, faltaMenosDe24h, fechaHoraCorta } from '../lib/confirmacion'

/* Marca de confirmación de un turno o una entrada y pill «Desistido» (spec §8.3, mig 149). Las reglas
   (desistido, cuándo ofrecer «Confirmó») están en `lib/confirmacion.ts`. */

/** Pill «Desistido» / «Desistida»: gris neutro, no el rojo de cancelado. */
export function PillDesistido({ femenino = false }: { femenino?: boolean }) {
  return (
    <span
      title={femenino ? 'Cancelada porque el vecino no la confirmó a tiempo'
                      : 'Cancelado porque el vecino no lo confirmó a tiempo'}
      style={{
        background: COLOR_DESISTIDO.bg, color: COLOR_DESISTIDO.fg, fontSize: '0.72rem', fontWeight: 600,
        padding: '2px 9px', borderRadius: 999, whiteSpace: 'nowrap',
      }}
    >{femenino ? 'Desistida' : 'Desistido'}</span>
  )
}

interface Props {
  confirmado_en: string | null | undefined
  confirmacion_pedida_en: string | null | undefined
  vence_confirmacion: string | null | undefined
  pide_confirmacion: boolean | null | undefined
  estado: string | null | undefined
  /** Inicio en ms (`inicioLocalMs`): sin pedido y a menos de 24 h ya no se pide → «No requiere». */
  inicioMs?: number | null
  /** Reserva de una entrada: «Confirmada». */
  femenino?: boolean
}

/** «Confirmado» · «Pendiente (vence dd/mm hh:mm)» · «No requiere» · «Se pide 48 h antes» · nada si no
 *  está vigente (cancelado, cumplido, ausente…). */
export function EstadoConfirmacion({
  confirmado_en, confirmacion_pedida_en, vence_confirmacion, pide_confirmacion, estado, inicioMs, femenino = false,
}: Props) {
  if (!estado || !ESTADOS_VIGENTES.has(estado)) return null

  if (confirmado_en) {
    return (
      <span style={{ ...pill, background: 'var(--surface-400)', color: 'var(--color-success)' }}
            title={`Confirmó el ${fechaHoraCorta(confirmado_en)}`}>
        {femenino ? 'Confirmada' : 'Confirmado'}
      </span>
    )
  }
  if (vence_confirmacion) {
    return (
      <span style={{ ...pill, background: 'var(--surface-400)', color: 'var(--zaris-orange)' }}
            title={confirmacion_pedida_en ? `Se le pidió el ${fechaHoraCorta(confirmacion_pedida_en)}` : undefined}>
        Pendiente (vence {fechaHoraCorta(vence_confirmacion)})
      </span>
    )
  }
  if (pide_confirmacion === false || (!confirmacion_pedida_en && faltaMenosDe24h(inicioMs))) {
    return (
      <span style={tenue}
            title={pide_confirmacion === false
              ? 'La cuenta del vecino no está activada: no se le pide confirmación'
              : 'Falta menos de un día: ya no se pide confirmación'}>
        No requiere
      </span>
    )
  }
  if (pide_confirmacion) return <span style={tenue}>Se pide 48 h antes</span>
  return null
}

const pill: React.CSSProperties = {
  fontSize: '0.72rem', fontWeight: 600, padding: '2px 9px', borderRadius: 999, whiteSpace: 'nowrap',
  display: 'inline-block',
}

const tenue: React.CSSProperties = {
  fontSize: '0.74rem', color: 'var(--fg-3)', whiteSpace: 'nowrap',
}
