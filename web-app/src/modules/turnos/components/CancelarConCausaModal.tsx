import { useState } from 'react'
import { Modal } from '../../agenda/components/Modal'
import { Button } from '../../../ui'
import type { CausaCancelacionBackoffice } from '../types/turno'

/** Tope del motivo: el backend rechaza más de 500 caracteres (422). */
const MAX_MOTIVO = 500

const CAUSAS: { valor: CausaCancelacionBackoffice; etiqueta: string; ayuda: string }[] = [
  { valor: 'vecino', etiqueta: 'A pedido del vecino', ayuda: 'El vecino avisó que no va a ir.' },
  { valor: 'municipio', etiqueta: 'Por decisión del municipio', ayuda: 'Lo decide el municipio (por ejemplo, se suspende la atención o el evento).' },
]

interface Props {
  open: boolean
  titulo: string
  mensaje: string
  /** Texto del botón de confirmar (por defecto «Cancelar turno»). */
  etiquetaConfirmar?: string
  onConfirm: (causa: CausaCancelacionBackoffice, motivo: string | undefined) => void
  onCancel: () => void
}

/** Cancelar un turno o una entrada desde el backoffice (spec §4.5): quién lo pide es obligatorio y sin
 *  preselección (Confirmar deshabilitado hasta elegir); el motivo es opcional e interno. Se resetea al
 *  abrir y quien lo usa lo cierra al confirmar: el resultado llega por toast (CLAUDE.md §23). */
export function CancelarConCausaModal({
  open, titulo, mensaje, etiquetaConfirmar = 'Cancelar turno', onConfirm, onCancel,
}: Props) {
  const [causa, setCausa] = useState<CausaCancelacionBackoffice | null>(null)
  const [motivo, setMotivo] = useState('')

  // Vive montado con open=false: al abrir se resetea, si no lo elegido la vez anterior quedaría para la
  // próxima (§29). Se ajusta durante el render (patrón de React para estado que sigue a una prop), sin
  // un useEffect que pintaría un instante lo anterior.
  const [abiertoAntes, setAbiertoAntes] = useState(open)
  if (open !== abiertoAntes) {
    setAbiertoAntes(open)
    if (open) { setCausa(null); setMotivo('') }
  }

  function confirmar() {
    if (!causa) return
    const m = motivo.trim()
    onConfirm(causa, m ? m : undefined)
  }

  return (
    <Modal
      open={open}
      onClose={onCancel}
      title={titulo}
      width={460}
      footer={
        <>
          <Button variant="ghost" onClick={onCancel}>Volver</Button>
          <Button onClick={confirmar} disabled={causa == null}
                  title={causa == null ? 'Elegí quién pide la cancelación' : undefined}>
            {etiquetaConfirmar}
          </Button>
        </>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <p style={{ margin: 0, fontSize: 14, color: 'var(--fg-1)', lineHeight: 1.5 }}>{mensaje}</p>

        <fieldset style={fieldset}>
          <legend style={lbl}>¿Quién pide la cancelación? *</legend>
          {CAUSAS.map((c) => (
            <label key={c.valor} style={{ ...opcion, ...(causa === c.valor ? opcionActiva : {}) }}>
              <input
                type="radio"
                name="causa-cancelacion"
                value={c.valor}
                checked={causa === c.valor}
                onChange={() => setCausa(c.valor)}
                style={{ accentColor: 'var(--zaris-orange)', marginTop: 2 }}
              />
              <span style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                <span style={{ fontWeight: 600, color: 'var(--fg-1)' }}>{c.etiqueta}</span>
                <span style={{ fontSize: '0.76rem', color: 'var(--fg-3)' }}>{c.ayuda}</span>
              </span>
            </label>
          ))}
        </fieldset>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <label htmlFor="motivo-cancelacion" style={lbl}>Motivo (opcional)</label>
          <textarea
            id="motivo-cancelacion"
            value={motivo}
            onChange={(e) => setMotivo(e.target.value.slice(0, MAX_MOTIVO))}
            maxLength={MAX_MOTIVO}
            rows={3}
            style={textarea}
          />
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: '0.74rem', color: 'var(--fg-3)' }}>
            <span>Solo lo ve el personal del municipio.</span>
            <span style={{ fontFamily: 'var(--font-mono)' }}>{motivo.length}/{MAX_MOTIVO}</span>
          </div>
        </div>
      </div>
    </Modal>
  )
}

const fieldset: React.CSSProperties = {
  border: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 8,
}

const lbl: React.CSSProperties = {
  fontSize: 11, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.04em',
  color: 'var(--fg-3)', padding: 0, marginBottom: 2,
}

const opcion: React.CSSProperties = {
  display: 'flex', alignItems: 'flex-start', gap: 10, cursor: 'pointer',
  padding: '10px 12px', borderRadius: 'var(--radius-md)',
  border: '1px solid var(--border-primary)', background: 'var(--surface-100)',
  fontFamily: 'var(--font-display)', fontSize: '0.86rem',
}

const opcionActiva: React.CSSProperties = {
  borderColor: 'var(--zaris-orange)', background: 'var(--surface-300)',
}

const textarea: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: 13, padding: '8px 10px', resize: 'vertical',
  borderRadius: 'var(--radius-md)', border: '1px solid var(--border-primary)',
  background: 'var(--surface-100)', color: 'var(--fg-1)', outline: 'none',
}
