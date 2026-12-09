import { useState } from 'react'
import { CheckCircle, X as XIcon, QrCode } from 'lucide-react'
import { Modal } from '../components/Modal'
// Cancelar con causa y la marca de confirmación son los de Turnos: misma regla para las dos (spec §8.3).
import { CancelarConCausaModal } from '../../turnos/components/CancelarConCausaModal'
import { EstadoConfirmacion, PillDesistido } from '../../turnos/components/EstadoConfirmacion'
import { CAUSA_ETIQUETA, esDesistido, inicioLocalMs, puedeConfirmar } from '../../turnos/lib/confirmacion'
import type { CausaCancelacionBackoffice } from '../../turnos/types/turno'
import { CiudadanoSearch } from '../components/CiudadanoSearch'
import { QRDisplay } from '../components/QRDisplay'
import { Button } from '../../../ui'
import { useEventoDetalle } from '../hooks/useEventos'
import {
  useReservas, useCrearReserva, useMarcarAsistio, useCancelarReserva, useConfirmarReserva, useAcreditarQR,
} from '../hooks/useReservas'
import { useNotificationsStore } from '../../../stores/notifications'
import type { CiudadanoMinimo, OrigenReserva } from '../types/agenda'

interface Props {
  open: boolean
  onClose: () => void
  idEvento: number | null
}

export function ReservaModal({ open, onClose, idEvento }: Props) {
  const push = useNotificationsStore((s) => s.push)
  const detalle = useEventoDetalle(open ? idEvento : null)
  const reservas = useReservas(open ? idEvento : null)
  const crear = useCrearReserva(idEvento ?? 0)
  const asistio = useMarcarAsistio()
  const cancelar = useCancelarReserva()
  const confirmar = useConfirmarReserva()
  const acreditarQR = useAcreditarQR()
  const [cid, setCid] = useState<CiudadanoMinimo | null>(null)
  const [origen, setOrigen] = useState<OrigenReserva>('backoffice')
  const [qr, setQr] = useState<string | null>(null)
  const [confirmCancelId, setConfirmCancelId] = useState<number | null>(null)
  const [qrExpandedId, setQrExpandedId] = useState<number | null>(null)
  const [qrAcreditar, setQrAcreditar] = useState('')

  async function onAcreditarQR() {
    const codigo = qrAcreditar.trim()
    if (!codigo) return
    try {
      const r = await acreditarQR.mutateAsync(codigo)
      push({ kind: 'success', title: 'Asistencia acreditada', body: `${r.ciudadano_apellido}, ${r.ciudadano_nombre}` })
      setQrAcreditar('')
    } catch (e) {
      push({ kind: 'error', title: 'No se pudo acreditar', body: (e as Error).message })
    }
  }

  async function onCrear() {
    if (!idEvento || !cid) return
    try {
      const r = await crear.mutateAsync({ id_ciudadano: cid.id_ciudadano, origen })
      push({ kind: 'success', title: 'Reserva creada' })
      setQr(r.qr_codigo ?? null)
      setCid(null)
    } catch (e) {
      push({ kind: 'error', title: 'No se pudo reservar', body: (e as Error).message })
    }
  }

  async function onAsistio(id: number) {
    try {
      await asistio.mutateAsync(id)
      push({ kind: 'success', title: 'Asistencia marcada' })
    } catch (e) {
      push({ kind: 'error', title: 'No se pudo marcar asistencia', body: (e as Error).message })
    }
  }

  async function doCancelar(id: number, causa: CausaCancelacionBackoffice, motivo: string | undefined) {
    setConfirmCancelId(null)
    try {
      await cancelar.mutateAsync({ idReserva: id, causa, motivo })
      push({ kind: 'success', title: 'Reserva cancelada' })
    } catch (e) {
      push({ kind: 'error', title: 'No se pudo cancelar', body: (e as Error).message })
    }
  }

  async function doConfirmar(id: number) {
    try {
      await confirmar.mutateAsync(id)
      push({ kind: 'success', title: 'Reserva confirmada' })
    } catch (e) {
      // 403 (otra gestión) o 409 (cancelada, evento empezado…): el backend manda el texto.
      push({ kind: 'error', title: 'No se pudo confirmar', body: (e as Error).message })
    }
  }

  // Reglas de UI derivadas del detalle del evento:
  //  - cupo lleno → no se puede reservar (el backend igual lo rechaza, esto es UX).
  //  - tipo_qr 'ninguno' → el evento no usa QR, no mostramos la sección de acreditar.
  const cupoDisponible = detalle.data?.cupo_disponible ?? null
  const cupoLleno = cupoDisponible !== null && cupoDisponible <= 0
  const usaQR = detalle.data ? detalle.data.tipo_qr !== 'ninguno' : false
  const puedeReservar = !!cid && !cupoLleno && !crear.isPending
  // Inicio del evento: con menos de 24 h y sin pedido ya no se pide confirmación («No requiere»).
  const inicioEventoMs = inicioLocalMs(detalle.data?.fecha, detalle.data?.hora_inicio)
  // La confirmación solo corre con el evento vigente: suspendido (cancelado) o finalizado, el backend la
  // rechaza (409) y el proceso no la pide. Mientras el detalle no cargó tampoco se ofrece «Confirmó» ni
  // se muestra «Pendiente»; lo ya confirmado se sigue viendo (es un hecho, no una acción).
  const eventoVigente = !!detalle.data && detalle.data.activo !== false
    && !['cancelado', 'finalizado'].includes(detalle.data.estado_codigo ?? '')

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Reservas · evento #${idEvento ?? ''}`}
      width={680}
      footer={<Button variant="ghost" onClick={onClose}>Cerrar</Button>}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 14, fontSize: 12, fontFamily: 'var(--font-mono)', color: 'var(--fg-3)' }}>
        <span>capacidad: {detalle.data?.capacidad_ciudadanos ?? '?'}</span>
        <span>reservas activas: {detalle.data?.reservas_activas ?? '?'}</span>
        <span><strong style={{ color: 'var(--fg-1)' }}>cupo disponible: {detalle.data?.cupo_disponible ?? '?'}</strong></span>
      </div>

      <div style={{ padding: 12, background: 'var(--surface-200)', borderRadius: 'var(--radius-md)', marginBottom: 16 }}>
        <h3 style={{ margin: '0 0 8px', fontSize: 13, fontWeight: 500, color: 'var(--fg-1)' }}>Nueva reserva</h3>
        <CiudadanoSearch exigirCuenta onSelect={(c) => setCid(c)} />
        {cid && (
          <div style={{ marginTop: 6, fontSize: 13, color: 'var(--fg-2)' }}>
            Seleccionado: <strong>{cid.apellido}, {cid.nombre}</strong>
            {cid.doc_nro && <span style={{ color: 'var(--fg-3)' }}> · DNI {cid.doc_nro}</span>}
          </div>
        )}
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginTop: 10 }}>
          <label style={{ fontSize: 12, color: 'var(--fg-3)' }}>origen</label>
          <select value={origen} onChange={(e) => setOrigen(e.target.value as OrigenReserva)} style={inp}>
            <option value="backoffice">backoffice</option>
            <option value="autoservicio">autoservicio</option>
          </select>
          <Button
            variant="accent"
            onClick={onCrear}
            disabled={!puedeReservar}
            style={{ marginLeft: 'auto' }}
            title={cupoLleno ? 'El evento no tiene cupo disponible' : (!cid ? 'Elegí un ciudadano' : undefined)}
          >
            Reservar
          </Button>
        </div>
        {cupoLleno && (
          <div style={{ marginTop: 8, fontSize: 12, color: 'var(--color-error)' }}>
            Este evento no tiene cupo disponible. No se pueden crear más reservas hasta que se cancele alguna.
          </div>
        )}
        {qr && (
          <div style={{ marginTop: 10, display: 'flex', alignItems: 'center', gap: 12 }}>
            <QRDisplay value={qr} size={120} />
            <div style={{ fontSize: 12, color: 'var(--fg-3)' }}>
              Mostrar este código al ingresar al evento para acreditar la reserva.
            </div>
          </div>
        )}
      </div>

      {usaQR && (
        <div style={{ padding: 12, background: 'var(--surface-200)', borderRadius: 'var(--radius-md)', marginBottom: 16 }}>
          <h3 style={{ margin: '0 0 8px', fontSize: 13, fontWeight: 500, color: 'var(--fg-1)', display: 'flex', alignItems: 'center', gap: 6 }}>
            <QrCode size={14} strokeWidth={1.5} /> Acreditar por QR
          </h3>
          <div style={{ fontSize: 12, color: 'var(--fg-3)', marginBottom: 8 }}>
            Escane&aacute; el QR del ciudadano con el lector (o peg&aacute; el c&oacute;digo) y se marca la asistencia.
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <input
              value={qrAcreditar}
              onChange={(e) => setQrAcreditar(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') onAcreditarQR() }}
              placeholder="EVT…-RES…-…"
              style={{ ...inp, flex: 1, fontFamily: 'var(--font-mono)' }}
              autoComplete="off"
            />
            <Button variant="accent" onClick={onAcreditarQR} disabled={!qrAcreditar.trim() || acreditarQR.isPending}>
              {acreditarQR.isPending ? 'Acreditando…' : 'Acreditar'}
            </Button>
          </div>
        </div>
      )}

      <h3 style={{ margin: '0 0 8px', fontSize: 13, fontWeight: 500, color: 'var(--fg-1)' }}>Reservas activas</h3>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        {(reservas.data ?? []).length === 0 && (
          <div style={{ padding: 16, textAlign: 'center', color: 'var(--fg-3)', fontSize: 13 }}>Sin reservas</div>
        )}
        {(reservas.data ?? []).map((r) => (
          <div key={r.id_evento_reserva} style={{
            display: 'flex', flexDirection: 'column', gap: 8,
            padding: '8px 10px', background: 'var(--surface-200)', borderRadius: 'var(--radius-md)',
            opacity: r.estado_codigo === 'cancelada' ? 0.55 : 1,
          }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div>
                <div style={{ fontSize: 13, display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                  <strong>{r.ciudadano_apellido}, {r.ciudadano_nombre}</strong>
                  {esDesistido(r.estado_codigo, r.causa_cancelacion) ? <PillDesistido femenino /> : (
                    <span style={{ color: 'var(--fg-3)', fontFamily: 'var(--font-mono)', fontSize: 11 }}>· {r.estado_codigo}</span>
                  )}
                  {(eventoVigente || r.confirmado_en) && (
                    <EstadoConfirmacion {...r} estado={r.estado_codigo} inicioMs={inicioEventoMs} femenino />
                  )}
                </div>
                {r.estado_codigo === 'cancelada' && (r.causa_cancelacion || r.motivo_cancelacion) && (
                  <div style={{ fontSize: 11, color: 'var(--fg-3)' }}>
                    {r.causa_cancelacion ? CAUSA_ETIQUETA.reserva[r.causa_cancelacion] : 'Sin dato de quién la canceló'}
                    {r.motivo_cancelacion && <> · {r.motivo_cancelacion}</>}
                  </div>
                )}
                {r.qr_codigo && (
                  <div style={{ fontSize: 11, color: 'var(--fg-3)', fontFamily: 'var(--font-mono)' }}>{r.qr_codigo}</div>
                )}
              </div>
              <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                {eventoVigente && puedeConfirmar(r.estado_codigo, r.confirmado_en, inicioEventoMs) && (
                  <button
                    onClick={() => doConfirmar(r.id_evento_reserva)}
                    disabled={confirmar.isPending && confirmar.variables === r.id_evento_reserva}
                    style={btnConfirmo}
                    title="El vecino avisó (por teléfono o en ventanilla) que va a ir"
                  >Confirmó</button>
                )}
                {r.qr_codigo && r.estado_codigo !== 'cancelada' && (
                  <button
                    onClick={() => setQrExpandedId((cur) => cur === r.id_evento_reserva ? null : r.id_evento_reserva)}
                    aria-label={qrExpandedId === r.id_evento_reserva ? 'Ocultar QR' : 'Ver QR'}
                    style={iconBtn}
                  >
                    <QrCode size={14} strokeWidth={1.5} />
                  </button>
                )}
                {r.estado_codigo !== 'asistio' && r.estado_codigo !== 'cancelada' && (
                  <button onClick={() => onAsistio(r.id_evento_reserva)} aria-label="Marcar asistencia" style={iconBtn}>
                    <CheckCircle size={14} strokeWidth={1.5} />
                  </button>
                )}
                {r.estado_codigo !== 'cancelada' && (
                  <button onClick={() => setConfirmCancelId(r.id_evento_reserva)} aria-label="Cancelar reserva" style={iconBtn}>
                    <XIcon size={14} strokeWidth={1.5} />
                  </button>
                )}
              </div>
            </div>
            {qrExpandedId === r.id_evento_reserva && r.qr_codigo && (
              <div style={{ display: 'flex', justifyContent: 'center', paddingTop: 4 }}>
                <QRDisplay value={r.qr_codigo} size={140} showText={false} />
              </div>
            )}
          </div>
        ))}
      </div>
      <CancelarConCausaModal
        open={confirmCancelId != null}
        titulo="Cancelar reserva"
        mensaje="¿Cancelar esta reserva? Libera el cupo del evento."
        etiquetaConfirmar="Cancelar reserva"
        onConfirm={(causa, motivo) => confirmCancelId != null && doCancelar(confirmCancelId, causa, motivo)}
        onCancel={() => setConfirmCancelId(null)}
      />
    </Modal>
  )
}

const inp: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: 13,
  padding: '6px 10px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border-primary)',
  background: 'var(--surface-100)', outline: 'none',
}

const btnConfirmo: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.76rem', fontWeight: 500, cursor: 'pointer',
  padding: '4px 9px', borderRadius: 8, background: 'transparent', color: 'var(--fg-2)',
  border: '1px solid var(--border-medium)',
}

const iconBtn: React.CSSProperties = {
  background: 'transparent', border: 'none', cursor: 'pointer',
  color: 'var(--fg-2)', padding: 6, borderRadius: 'var(--radius-md)',
}
