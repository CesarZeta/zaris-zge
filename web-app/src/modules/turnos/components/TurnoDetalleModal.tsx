import { useEffect, useState } from 'react'
import { Modal } from '../../agenda/components/Modal'
import { Button } from '../../../ui'
import { useAtencionesCiudadano, useConfirmarTurno, usePuedeHistoriaClinica } from '../hooks/useTurnos'
import { HistorialAtenciones, AtencionItem } from './HistorialAtenciones'
import { HistoriaClinicaPanel } from './HistoriaClinica'
import { EstadoConfirmacion, PillDesistido } from './EstadoConfirmacion'
import { CAUSA_ETIQUETA, esDesistido, inicioLocalMs, puedeConfirmar } from '../lib/confirmacion'
import { useNotificationsStore } from '../../../stores/notifications'
import type { EstadoTurno, Turno } from '../types/turno'

const ESTADO_LABEL: Record<EstadoTurno, string> = {
  reservado: 'Reservado',
  llamado: 'Llamado',
  cumplido: 'Cumplido',
  ausente: 'Ausente',
  cancelado: 'Cancelado',
}
const ESTADO_COLOR: Record<EstadoTurno, { bg: string; fg: string }> = {
  reservado: { bg: 'rgba(245,127,23,0.14)', fg: '#b35900' },
  llamado: { bg: 'rgba(245,78,0,0.16)', fg: '#f54e00' },
  cumplido: { bg: 'rgba(31,138,101,0.16)', fg: '#1f8a65' },
  ausente: { bg: 'rgba(198,40,40,0.14)', fg: '#c62828' },
  cancelado: { bg: 'rgba(198,40,40,0.12)', fg: '#c62828' },
}

type Solapa = 'turno' | 'historia' | 'clinica'

/**
 * Detalle de un turno. La única acción es «Confirmó» (spec §4.6): cierra el modal al confirmar y el
 * resultado llega por toast (CLAUDE.md §23); el resto es de lectura. Se abre al clickear un turno en la lista,
 * la agenda o atendidos. Solapas: datos del turno (+ su atención registrada si
 * la tiene), historia de atenciones del ciudadano (mig 86) y — solo si el
 * backend lo permite (`/permiso`, F5) — la historia clínica unificada, que
 * carga recién al clickear la solapa (cada lectura queda registrada).
 */
export function TurnoDetalleModal({ turno, onClose }: { turno: Turno | null; onClose: () => void }) {
  const [solapa, setSolapa] = useState<Solapa>('turno')
  const puedeHC = usePuedeHistoriaClinica()
  const push = useNotificationsStore((s) => s.push)
  const confirmar = useConfirmarTurno()

  useEffect(() => {
    if (turno) setSolapa('turno')
  }, [turno])

  // La atención de ESTE turno se busca dentro de la historia del ciudadano
  // (mismo endpoint scopeado; sin backend extra).
  const atenciones = useAtencionesCiudadano(turno?.id_ciudadano ?? null)
  const atencionDelTurno = (atenciones.data ?? []).find((a) => a.id_turno === turno?.id_turno) ?? null

  if (!turno) return null
  const c = ESTADO_COLOR[turno.estado]
  const inicioMs = inicioLocalMs(turno.fecha, turno.hora_inicio)
  const ofrecerConfirmo = puedeConfirmar(turno.estado, turno.confirmado_en, inicioMs)

  async function doConfirmar(t: Turno) {
    onClose()
    try {
      await confirmar.mutateAsync(t.id_turno)
      push({ kind: 'success', title: 'Turno confirmado', body: t.ciudadano_nombre ?? undefined })
    } catch (e) {
      push({ kind: 'error', title: 'No se pudo confirmar', body: (e as Error).message })
    }
  }

  return (
    <Modal
      open={turno != null}
      onClose={onClose}
      title={`Turno · ${turno.fecha} ${turno.hora_inicio.slice(0, 5)}`}
      width={solapa === 'clinica' ? 720 : 640}
      footer={
        <>
          {ofrecerConfirmo && (
            <Button variant="accent" onClick={() => doConfirmar(turno)}
                    title="El vecino avisó (por teléfono o en ventanilla) que va a ir">
              Confirmó
            </Button>
          )}
          <Button variant="ghost" onClick={onClose}>Cerrar</Button>
        </>
      }
    >
      {/* Solapas */}
      <div style={{ display: 'flex', gap: 6, marginBottom: 14, flexWrap: 'wrap' }}>
        <button onClick={() => setSolapa('turno')} style={tabBtn(solapa === 'turno')}>Turno</button>
        <button onClick={() => setSolapa('historia')} style={tabBtn(solapa === 'historia')}>
          Historia de atenciones{atenciones.data ? ` (${atenciones.data.length})` : ''}
        </button>
        {puedeHC && (
          <button onClick={() => setSolapa('clinica')} style={tabBtn(solapa === 'clinica')}>Historia clínica</button>
        )}
      </div>

      {solapa === 'clinica' ? (
        <HistoriaClinicaPanel idCiudadano={turno.id_ciudadano} contexto="turno" maxAlto={380} />
      ) : solapa === 'turno' ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={grid2}>
            <Dato label="Estado">
              {esDesistido(turno.estado, turno.causa_cancelacion) ? <PillDesistido /> : (
                <span style={{ background: c.bg, color: c.fg, fontSize: '0.74rem', fontWeight: 600, padding: '2px 10px', borderRadius: 999 }}>
                  {ESTADO_LABEL[turno.estado]}
                </span>
              )}
            </Dato>
            <Dato label="Fecha y hora">
              <span style={mono}>{turno.fecha} · {turno.hora_inicio.slice(0, 5)}–{turno.hora_fin.slice(0, 5)}</span>
            </Dato>
            <Dato label="Ciudadano">
              {turno.ciudadano_nombre ?? '—'}
              {turno.ciudadano_dni && <span style={meta}> · DNI {turno.ciudadano_dni}</span>}
            </Dato>
            <Dato label="Atiende">
              {turno.recurso_nombre ?? turno.agente_nombre ?? '—'}
              <span style={meta}> · {turno.id_espacio != null ? 'Lugar de atención' : 'Agente'}</span>
            </Dato>
            <Dato label="Prestación">{turno.prestacion_nombre ?? '—'}</Dato>
            {(turno.estado === 'reservado' || turno.estado === 'llamado') && (
              <Dato label="Confirmación">
                <EstadoConfirmacion {...turno} inicioMs={inicioMs} />
              </Dato>
            )}
            {turno.estado === 'cancelado' && (
              <Dato label="Cancelado">
                {turno.causa_cancelacion ? CAUSA_ETIQUETA.turno[turno.causa_cancelacion] : <span style={meta}>Sin dato de quién lo canceló</span>}
              </Dato>
            )}
            {turno.registra_atencion && (
              <Dato label="Tipo">
                <span style={{ background: 'rgba(245,78,0,0.12)', color: 'var(--zaris-orange)', fontSize: '0.74rem', fontWeight: 600, padding: '2px 10px', borderRadius: 999 }}>
                  Registra historia de atención
                </span>
              </Dato>
            )}
          </div>

          {turno.estado === 'cancelado' && turno.motivo_cancelacion && (
            <Dato label="Motivo de la cancelación">
              <span style={{ whiteSpace: 'pre-wrap', color: 'var(--fg-2)', fontSize: 13 }}>{turno.motivo_cancelacion}</span>
              <div style={meta}>Solo lo ve el personal del municipio.</div>
            </Dato>
          )}

          {turno.observaciones && (
            <Dato label="Observaciones">
              <span style={{ whiteSpace: 'pre-wrap', color: 'var(--fg-2)', fontSize: 13 }}>{turno.observaciones}</span>
            </Dato>
          )}

          {/* Atención registrada de este turno (si existe) */}
          {atencionDelTurno && (
            <div>
              <div style={seccionLbl}>Atención registrada en este turno</div>
              <AtencionItem a={atencionDelTurno} resaltada />
            </div>
          )}
          {!atencionDelTurno && turno.registra_atencion && turno.estado === 'cumplido' && !atenciones.isLoading && (
            <div style={{ ...meta, fontStyle: 'italic' }}>
              Este turno no tiene una atención registrada (o no está dentro de tu alcance de consulta).
            </div>
          )}
        </div>
      ) : (
        <HistorialAtenciones
          idCiudadano={turno.id_ciudadano}
          titulo={`Historia de atenciones de ${turno.ciudadano_nombre ?? 'ciudadano'}`}
          resaltarTurno={turno.id_turno}
          maxAlto={340}
        />
      )}
    </Modal>
  )
}

function Dato({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div style={seccionLbl}>{label}</div>
      <div style={{ fontSize: 13.5, color: 'var(--fg-1)' }}>{children}</div>
    </div>
  )
}

function tabBtn(active: boolean): React.CSSProperties {
  return {
    fontFamily: 'var(--font-display)', fontSize: 12.5, cursor: 'pointer',
    padding: '6px 14px', borderRadius: 8, fontWeight: active ? 600 : 400,
    border: '1px solid ' + (active ? 'var(--zaris-orange)' : 'var(--border-medium)'),
    background: active ? 'rgba(245,78,0,0.08)' : 'transparent',
    color: active ? 'var(--zaris-orange)' : 'var(--fg-2)',
  }
}

const grid2: React.CSSProperties = {
  display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px 16px',
}
const seccionLbl: React.CSSProperties = {
  fontSize: 11, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.04em',
  color: 'var(--fg-3)', marginBottom: 4,
}
const mono: React.CSSProperties = { fontFamily: 'var(--font-mono)', fontSize: 12.5, color: 'var(--fg-1)' }
const meta: React.CSSProperties = { fontSize: 12, color: 'var(--fg-3)' }
