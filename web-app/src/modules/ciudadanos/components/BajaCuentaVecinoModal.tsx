import { useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Modal } from '../../agenda/components/Modal'
import { Button } from '../../../ui'
import { useNotificationsStore } from '../../../stores/notifications'
import { bajaCuentaVecino, previaBajaCuentaVecino } from '../api/ciudadanosApi'
import type { AbiertoVecino } from '../types/ciudadano'

/**
 * Baja de la cuenta del portal a pedido del vecino (ventanilla, nota), solo administradores (Ley 25.326,
 * mig 152). Muestra lo que tiene en curso y qué le pasa, pide el motivo y cierra al confirmar: el resultado
 * llega por aviso (CLAUDE.md §23). Nada se borra: la ficha y sus registros quedan.
 */
export function BajaCuentaVecinoModal({ idCiudadano, open, onClose }: {
  idCiudadano: number
  open: boolean
  onClose: () => void
}) {
  const qc = useQueryClient()
  const push = useNotificationsStore((s) => s.push)
  const [motivo, setMotivo] = useState('')
  const [abierto, setAbierto] = useState<AbiertoVecino | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    setMotivo('')
    setAbierto(null)
    setError(null)
    let vigente = true
    previaBajaCuentaVecino(idCiudadano)
      .then((a) => { if (vigente) setAbierto(a) })
      .catch((e: Error) => { if (vigente) setError(e.message) })
    return () => { vigente = false }
  }, [open, idCiudadano])

  const motivoOk = motivo.trim().length >= 5

  function confirmar() {
    if (!motivoOk) return
    const m = motivo.trim()
    onClose()
    bajaCuentaVecino(idCiudadano, m)
      .then((r) => {
        const n = r.cancelados.turnos.length + r.cancelados.entradas.length
        push({
          kind: 'success',
          title: 'Cuenta del portal dada de baja',
          body: n === 1 ? 'Se canceló 1 reserva. Le avisamos por correo.'
            : n > 1 ? `Se cancelaron ${n} reservas. Le avisamos por correo.` : 'Le avisamos por correo.',
        })
      })
      .catch((e: Error) => push({ kind: 'error', title: 'No se pudo dar de baja', body: e.message }))
      .finally(() => { void qc.invalidateQueries({ queryKey: ['buc', 'ciudadanos', idCiudadano, 'cuentas'] }) })
  }

  const fecha = (f: string) => new Date(`${f}T00:00:00`).toLocaleDateString('es-AR')

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Dar de baja la cuenta del portal"
      width={600}
      footer={
        <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
          <Button type="button" variant="ghost" onClick={onClose}>Cancelar</Button>
          <Button type="button" variant="accent" onClick={confirmar} disabled={!motivoOk || !abierto}
                  style={{ background: 'var(--color-error)', borderColor: 'var(--color-error)' }}>
            Dar de baja
          </Button>
        </div>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14, fontSize: 'var(--size-ui)', color: 'var(--fg-1)' }}>
        <p style={{ margin: 0 }}>
          Hacelo solo si el vecino lo pidió. La cuenta del portal se cierra, no le escribimos más y puede
          volver cuando quiera. La ficha y todos sus registros se conservan.
        </p>
        {error && <p style={{ margin: 0, color: 'var(--color-error)' }}>{error}</p>}
        {!abierto && !error && <p style={{ margin: 0, color: 'var(--fg-3)' }}>Consultando lo que tiene en curso…</p>}
        {abierto && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <Grupo titulo="Turnos y entradas" destino="Se cancelan, para que el lugar quede libre"
                   items={[
                     ...abierto.turnos.map((t) => `Turno ${t.prestacion ?? ''} · ${fecha(t.fecha)} ${t.hora_inicio.slice(0, 5)}`),
                     ...abierto.entradas.map((e) => `Entrada ${e.evento} · ${fecha(e.fecha)}`),
                   ]} />
            <Grupo titulo="Reclamos" destino="Siguen su curso, sin avisos"
                   items={abierto.reclamos.map((r) => `${r.nro_reclamo ?? `#${r.id_reclamo}`} · ${r.estado}`)} />
            <Grupo titulo="Trámites" destino="Siguen su curso, sin avisos"
                   items={abierto.tramites.map((t) => `${t.numero_expediente}${t.estado ? ` · ${t.estado}` : ''}`)} />
            <Grupo titulo="Empresas que representa" destino="Quedan como están"
                   items={abierto.empresas.map((e) => e.nombre)} />
          </div>
        )}
        <label style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <span style={{ fontWeight: 600 }}>Motivo (obligatorio)</span>
          <textarea
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
            maxLength={500}
            rows={3}
            placeholder="Por ejemplo: pedido en ventanilla, nota N.º…"
            style={{
              fontFamily: 'var(--font-display)', fontSize: 'var(--size-ui)', padding: 8, resize: 'vertical',
              border: '1px solid var(--border-medium)', borderRadius: 'var(--radius-sm)', background: 'var(--surface-100)',
              color: 'var(--fg-1)',
            }}
          />
          <span style={{ fontSize: 'var(--size-caption)', color: 'var(--fg-3)' }}>
            Mínimo 5 caracteres. Queda registrado con tu usuario.
          </span>
        </label>
      </div>
    </Modal>
  )
}

function Grupo({ titulo, destino, items }: { titulo: string; destino: string; items: string[] }) {
  if (!items.length) return null
  return (
    <div style={{ border: '1px solid var(--border-primary)', borderRadius: 'var(--radius-sm)', padding: '8px 10px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}>
        <strong>{titulo} ({items.length})</strong>
        <span style={{ color: 'var(--fg-3)' }}>{destino}</span>
      </div>
      <ul style={{ margin: '6px 0 0', paddingLeft: 18, color: 'var(--fg-2)' }}>
        {items.slice(0, 8).map((i) => <li key={i}>{i}</li>)}
        {items.length > 8 && <li>y {items.length - 8} más</li>}
      </ul>
    </div>
  )
}
