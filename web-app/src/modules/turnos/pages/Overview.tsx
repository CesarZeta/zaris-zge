import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CalendarDays, Download, Plus, RefreshCw, Search } from 'lucide-react'
import { useTurnos, useCumplirTurno, useCancelarTurno, useConfirmarTurno } from '../hooks/useTurnos'
import { TurnoFormModal } from '../components/TurnoFormModal'
import { CumplirTurnoModal } from '../components/CumplirTurnoModal'
import { TurnoDetalleModal } from '../components/TurnoDetalleModal'
import { CancelarConCausaModal } from '../components/CancelarConCausaModal'
import { EstadoConfirmacion, PillDesistido } from '../components/EstadoConfirmacion'
import { COLOR_DESISTIDO, esDesistido, estadoVisibleTurno, inicioLocalMs, puedeConfirmar } from '../lib/confirmacion'
import { useNotificationsStore } from '../../../stores/notifications'
import { useTurnoFiltros, TurnoFiltrosBar } from '../lib/turnoFiltros'
import { AvisoBuscar, useBusquedaDiferida } from '../../../ui/busqueda'
import { ThOrden, useOrden } from '../../../ui/orden'
import { exportarTurnosPdf, type TurnoPdfRow } from '../lib/exportPdf'
import { useUbicacionTurnosStore } from '../stores/ubicacionTurnos'
import { LIMITE_TURNOS } from '../api/turnosApi'
import type {
  CausaCancelacion, CausaCancelacionBackoffice, CumplirTurnoBody, EstadoTurno, OrdenTurnos, Turno,
} from '../types/turno'

/** «desistido» no es un estado del backend: es `cancelado` con causa `sin_confirmar`. `GET /turnos` no
 *  filtra por causa, así que viaja `estado=cancelado` y la distinción se hace sobre lo cargado (§23). */
type FiltroEstado = EstadoTurno | 'desistido' | ''

const ESTADO_COLOR: Record<EstadoTurno, { bg: string; fg: string }> = {
  reservado: { bg: 'rgba(245,127,23,0.14)', fg: '#b35900' },
  llamado: { bg: 'rgba(245,78,0,0.16)', fg: '#f54e00' },
  cumplido: { bg: 'rgba(31,138,101,0.16)', fg: '#1f8a65' },
  ausente: { bg: 'rgba(198,40,40,0.14)', fg: '#c62828' },
  cancelado: { bg: 'rgba(198,40,40,0.12)', fg: '#c62828' },
}

export function Overview() {
  const push = useNotificationsStore((s) => s.push)
  const navigate = useNavigate()
  // Búsqueda diferida (§23): estado/desde/hasta viajan al backend recién al
  // presionar Buscar; el texto y los selects derivados filtran lo cargado.
  const busqueda = useBusquedaDiferida<{ estado: FiltroEstado; desde: string; hasta: string }>({
    estado: '', desde: '', hasta: '',
  })
  const { estado: fEstado, desde: fDesde, hasta: fHasta } = busqueda.borrador
  const setFEstado = (v: FiltroEstado) => busqueda.setBorrador({ ...busqueda.borrador, estado: v })
  const setFDesde = (v: string) => busqueda.setBorrador({ ...busqueda.borrador, desde: v })
  const setFHasta = (v: string) => busqueda.setBorrador({ ...busqueda.borrador, hasta: v })
  const [fTexto, setFTexto] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [editTurno, setEditTurno] = useState<Turno | null>(null)
  const [confirmCumplir, setConfirmCumplir] = useState<Turno | null>(null)
  const [confirmCancelar, setConfirmCancelar] = useState<Turno | null>(null)
  const [detalle, setDetalle] = useState<Turno | null>(null)

  // Contexto ubicación-primero (F2): si hay ubicación elegida, el listado
  // muestra solo sus turnos (el filtro lo aplica el backend).
  const ubicacion = useUbicacionTurnosStore((s) => s.ubicacion)
  // Orden por columna (§23): lo resuelve el backend (el listado tiene tope);
  // tras la primera búsqueda, cambiarlo vuelve a pedir.
  const { orden, alternar } = useOrden<OrdenTurnos>()
  const estadoAplicado: FiltroEstado = busqueda.aplicado?.estado ?? ''
  const { data, isLoading, isError, error, refetch, isFetching } = useTurnos({
    estado: estadoAplicado === 'desistido' ? 'cancelado' : (estadoAplicado || undefined),
    fecha_desde: busqueda.aplicado?.desde || undefined,
    fecha_hasta: busqueda.aplicado?.hasta || undefined,
    id_espacio_ubicacion: ubicacion?.id_espacio,
    orden: orden?.campo,
    dir: orden?.dir,
  }, { enabled: busqueda.buscado, version: busqueda.version, mantenerPrevio: true })
  const cumplir = useCumplirTurno()
  const cancelar = useCancelarTurno()
  const confirmar = useConfirmarTurno()

  const turnos = data ?? []
  const { filtros, setFiltros, opciones, filtrar, hayActivos, limpiar } = useTurnoFiltros(turnos)

  const filtrados = useMemo(() => {
    let res = filtrar(turnos)
    if (estadoAplicado === 'desistido') res = res.filter((t) => esDesistido(t.estado, t.causa_cancelacion))
    else if (estadoAplicado === 'cancelado') res = res.filter((t) => !esDesistido(t.estado, t.causa_cancelacion))
    const txt = fTexto.trim().toLowerCase()
    if (txt) {
      res = res.filter((t) =>
        [t.ciudadano_nombre, t.ciudadano_dni, t.recurso_nombre, t.agente_nombre, t.prestacion_nombre, t.observaciones]
          .filter(Boolean)
          .join(' ')
          .toLowerCase()
          .includes(txt),
      )
    }
    return res
  }, [turnos, fTexto, filtrar, estadoAplicado])

  const counts = useMemo(() => {
    const c = { reservado: 0, llamado: 0, cumplido: 0, ausente: 0, cancelado: 0, desistido: 0 }
    turnos.forEach((t) => {
      if (esDesistido(t.estado, t.causa_cancelacion)) c.desistido += 1
      else c[t.estado] += 1
    })
    return c
  }, [turnos])

  async function doCumplir(t: Turno, body: CumplirTurnoBody) {
    setConfirmCumplir(null)
    try {
      await cumplir.mutateAsync({ id_turno: t.id_turno, ...body })
      push({
        kind: 'success',
        title: body.intervencion ? 'Atención registrada y turno cumplido' : 'Turno marcado como cumplido',
      })
    } catch (e) {
      push({ kind: 'error', title: 'No se pudo cumplir', body: (e as Error).message })
    }
  }

  function doExport() {
    if (filtrados.length === 0) {
      push({ kind: 'error', title: 'No hay turnos para exportar' })
      return
    }
    const rows: TurnoPdfRow[] = filtrados.map((t) => ({
      fecha: t.fecha,
      hora: `${t.hora_inicio.slice(0, 5)}-${t.hora_fin.slice(0, 5)}`,
      ciudadano: t.ciudadano_nombre ?? '',
      dni: t.ciudadano_dni ?? '',
      atiende: t.recurso_nombre ?? t.agente_nombre ?? '',
      prestacion: t.prestacion_nombre ?? '',
      estado: estadoVisibleTurno(t),
      observaciones: t.observaciones ?? '',
    }))
    exportarTurnosPdf(rows, { titulo: 'Turnos', conEstado: true, desde: fDesde, hasta: fHasta })
  }

  async function doCancelar(t: Turno, causa: CausaCancelacionBackoffice, motivo: string | undefined) {
    setConfirmCancelar(null)
    try {
      await cancelar.mutateAsync({ id_turno: t.id_turno, causa, motivo })
      push({ kind: 'success', title: 'Turno cancelado' })
    } catch (e) {
      push({ kind: 'error', title: 'No se pudo cancelar', body: (e as Error).message })
    }
  }

  async function doConfirmar(t: Turno) {
    try {
      await confirmar.mutateAsync(t.id_turno)
      push({ kind: 'success', title: 'Turno confirmado', body: t.ciudadano_nombre ?? undefined })
    } catch (e) {
      push({ kind: 'error', title: 'No se pudo confirmar', body: (e as Error).message })
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div>
        <h1 style={titulo}>turnos</h1>
        <p style={{ margin: '6px 0 0', color: 'var(--fg-3)', fontSize: 'var(--size-btn)' }}>
          gestión de turnos. Cada turno cumple una prestación (que define el recurso y la duración).
        </p>
      </div>

      {/* Toolbar: es un form para que Enter en cualquier filtro dispare Buscar. */}
      <form style={toolbar} onSubmit={(e) => { e.preventDefault(); busqueda.buscar() }}>
        <div style={field}>
          <label style={lbl}>Buscar</label>
          <input
            type="text"
            value={fTexto}
            onChange={(e) => setFTexto(e.target.value)}
            placeholder="Ciudadano, DNI, agente o servicio"
            style={{ ...inp, minWidth: 220 }}
          />
        </div>
        <div style={field}>
          <label style={lbl}>Estado</label>
          <select value={fEstado} onChange={(e) => setFEstado(e.target.value as FiltroEstado)} style={inp}>
            <option value="">Todos</option>
            <option value="reservado">Reservado</option>
            <option value="llamado">Llamado</option>
            <option value="cumplido">Cumplido</option>
            <option value="ausente">Ausente</option>
            <option value="cancelado">Cancelado</option>
            <option value="desistido">Desistido</option>
          </select>
        </div>
        <div style={field}>
          <label style={lbl}>Desde</label>
          <input type="date" value={fDesde} onChange={(e) => setFDesde(e.target.value)} style={inp} />
        </div>
        <div style={field}>
          <label style={lbl}>Hasta</label>
          <input type="date" value={fHasta} onChange={(e) => setFHasta(e.target.value)} style={inp} />
        </div>
        <TurnoFiltrosBar opciones={opciones} filtros={filtros} setFiltros={setFiltros} />
        {hayActivos && (
          <button type="button" onClick={limpiar} style={{ ...btnGhost, alignSelf: 'flex-end' }} title="Limpiar filtros de prestación, recurso y ciudadano">
            Limpiar
          </button>
        )}
        <div style={{ marginLeft: 'auto', display: 'flex', gap: 8, alignItems: 'flex-end' }}>
          <button type="submit" style={btnPrimary} title="Traer los turnos con los filtros elegidos">
            <Search size={14} strokeWidth={1.5} /> Buscar
          </button>
          <button type="button" onClick={() => refetch()} style={btnGhost} title="Refrescar" disabled={!busqueda.buscado}>
            <RefreshCw size={14} strokeWidth={1.5} style={{ animation: isFetching ? 'spin 1s linear infinite' : undefined }} />
          </button>
          <button type="button" onClick={() => navigate('/turnos/agenda')} style={btnGhost} title="Ver los turnos en la agenda (día/semana)">
            <CalendarDays size={14} strokeWidth={1.5} /> Ver en agenda
          </button>
          <button type="button" onClick={doExport} style={btnGhost} title="Exportar a PDF los turnos visibles (según filtros)" disabled={!busqueda.buscado}>
            <Download size={14} strokeWidth={1.5} /> Exportar PDF
          </button>
          <button type="button" onClick={() => { setEditTurno(null); setModalOpen(true) }} style={btnGhost}>
            <Plus size={14} strokeWidth={1.5} /> Nuevo turno
          </button>
        </div>
      </form>

      {/* Chips de conteo (de lo que trajo la última búsqueda) */}
      {busqueda.buscado && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <Chip label="Reservados" value={counts.reservado} color={ESTADO_COLOR.reservado} />
          <Chip label="Llamados" value={counts.llamado} color={ESTADO_COLOR.llamado} />
          <Chip label="Cumplidos" value={counts.cumplido} color={ESTADO_COLOR.cumplido} />
          <Chip label="Ausentes" value={counts.ausente} color={ESTADO_COLOR.ausente} />
          <Chip label="Cancelados" value={counts.cancelado} color={ESTADO_COLOR.cancelado} />
          <Chip label="Desistidos" value={counts.desistido} color={COLOR_DESISTIDO} />
        </div>
      )}
      {busqueda.buscado && turnos.length >= LIMITE_TURNOS && (
        <div style={avisoTope}>
          Se muestran los primeros {LIMITE_TURNOS} turnos ({orden ? 'según el orden elegido' : 'los más recientes'}):
          acotá por fechas o estado para ver el resto.
        </div>
      )}

      {/* Link publico de autoservicio */}
      <LinkAutoservicio />

      {isError && <div style={errorBanner}>{(error as Error)?.message ?? 'Error al cargar turnos'}</div>}

      {!busqueda.buscado && (
        <AvisoBuscar texto="Elegí estado y fechas (o dejá Todos) y presioná Buscar para ver los turnos." />
      )}

      {/* Tabla: recién después de la primera búsqueda */}
      {busqueda.buscado && <div style={card}>
        <table style={table}>
          <thead>
            <tr>
              <ThOrden campo="fecha" orden={orden} onOrdenar={alternar} style={th}>Fecha / Hora</ThOrden>
              <ThOrden campo="ciudadano" orden={orden} onOrdenar={alternar} style={th}>Ciudadano</ThOrden>
              <ThOrden campo="atiende" orden={orden} onOrdenar={alternar} style={th}>Atiende</ThOrden>
              <ThOrden campo="prestacion" orden={orden} onOrdenar={alternar} style={th}>Prestación</ThOrden>
              <ThOrden campo="estado" orden={orden} onOrdenar={alternar} style={th}>Estado</ThOrden>
              <th style={th}>Confirmación</th>
              <th style={th}>Observaciones</th>
              <th style={{ ...th, textAlign: 'right' }}>Acciones</th>
            </tr>
          </thead>
          <tbody>
            {isLoading && <tr><td colSpan={8} style={empty}>Cargando…</td></tr>}
            {!isLoading && !isError && filtrados.length === 0 && (
              <tr><td colSpan={8} style={empty}>No hay turnos para los filtros seleccionados.</td></tr>
            )}
            {filtrados.map((t) => (
              <tr
                key={t.id_turno}
                onClick={() => setDetalle(t)}
                style={{ cursor: 'pointer' }}
                title="Ver detalle del turno"
              >
                <td style={td}>
                  <div style={mono}>{t.fecha}</div>
                  <div style={{ ...mono, fontSize: '0.74rem', color: 'var(--fg-3)' }}>
                    {t.hora_inicio.slice(0, 5)}–{t.hora_fin.slice(0, 5)}
                  </div>
                </td>
                <td style={td}>
                  {t.ciudadano_nombre ?? '—'}
                  {t.ciudadano_dni && <div style={{ fontSize: '0.72rem', color: 'var(--fg-3)' }}>DNI {t.ciudadano_dni}</div>}
                </td>
                <td style={td}>
                  {t.recurso_nombre ?? t.agente_nombre ?? '—'}
                  <div style={{ fontSize: '0.7rem', color: 'var(--fg-3)' }}>
                    {t.id_espacio != null ? 'Lugar de atención' : 'Agente'}
                  </div>
                </td>
                <td style={td}>{t.prestacion_nombre ?? '—'}</td>
                <td style={td}><EstadoBadge estado={t.estado} causa={t.causa_cancelacion} /></td>
                <td style={td}>
                  <EstadoConfirmacion {...t} inicioMs={inicioLocalMs(t.fecha, t.hora_inicio)} />
                </td>
                <td style={{ ...td, maxWidth: 200, color: 'var(--fg-3)' }}>{t.observaciones ?? ''}</td>
                <td style={{ ...td, textAlign: 'right', whiteSpace: 'nowrap' }} onClick={(e) => e.stopPropagation()}>
                  {puedeConfirmar(t.estado, t.confirmado_en, inicioLocalMs(t.fecha, t.hora_inicio)) && (
                    <button
                      onClick={() => doConfirmar(t)}
                      disabled={confirmar.isPending && confirmar.variables === t.id_turno}
                      style={{ ...btnGhostSm, marginRight: 4 }}
                      title="El vecino avisó (por teléfono o en ventanilla) que va a ir"
                    >Confirmó</button>
                  )}
                  {t.estado === 'reservado' ? (
                    <>
                      <button onClick={() => { setEditTurno(t); setModalOpen(true) }} style={btnGhostSm}>Reprogramar</button>
                      <button onClick={() => setConfirmCumplir(t)} style={{ ...btnSuccessSm, marginLeft: 4 }}>Cumplir</button>
                      <button onClick={() => setConfirmCancelar(t)} style={{ ...btnDangerSm, marginLeft: 4 }}>Cancelar</button>
                    </>
                  ) : !puedeConfirmar(t.estado, t.confirmado_en, inicioLocalMs(t.fecha, t.hora_inicio)) && (
                    <span style={{ color: 'var(--fg-3)', fontSize: '0.78rem' }}>—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>}

      <TurnoFormModal open={modalOpen} onClose={() => setModalOpen(false)} turno={editTurno} />
      <TurnoDetalleModal turno={detalle} onClose={() => setDetalle(null)} />
      <CumplirTurnoModal
        turno={confirmCumplir}
        onConfirm={(body) => confirmCumplir && doCumplir(confirmCumplir, body)}
        onCancel={() => setConfirmCumplir(null)}
      />
      <CancelarConCausaModal
        open={confirmCancelar != null}
        titulo="Cancelar turno"
        mensaje={`¿Cancelar el turno de ${confirmCancelar?.ciudadano_nombre ?? ''}? Libera el bloque en la agenda del agente.`}
        onConfirm={(causa, motivo) => confirmCancelar && doCancelar(confirmCancelar, causa, motivo)}
        onCancel={() => setConfirmCancelar(null)}
      />
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  )
}

function LinkAutoservicio() {
  const push = useNotificationsStore((s) => s.push)
  // Turnos autoservicio no tiene token de entrada (el ciudadano arranca
  // en el portal). El link es fijo: la página pública que lleva al portal del vecino.
  const url = `${window.location.origin}${window.location.pathname}#/turnos-autoservicio`
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap',
      background: 'var(--surface-100)', border: '1px solid var(--border-primary)',
      borderRadius: 12, padding: '12px 16px',
    }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
        <span style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--fg-2)' }}>
          Turnos desde el portal del vecino
        </span>
        <span style={{ fontSize: '0.74rem', color: 'var(--fg-3)' }}>
          Compartí este link: lleva al portal del vecino, donde se saca el turno con la cuenta.
        </span>
      </div>
      <code style={{
        marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.74rem',
        color: 'var(--fg-2)', background: 'var(--surface-300)',
        padding: '4px 8px', borderRadius: 6, maxWidth: 360,
        overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
      }}>{url}</code>
      <button
        style={btnGhostSm}
        onClick={() => {
          navigator.clipboard?.writeText(url)
            .then(() => push({ kind: 'success', title: 'Link copiado' }))
            .catch(() => push({ kind: 'error', title: 'No se pudo copiar' }))
        }}
      >
        Copiar link
      </button>
    </div>
  )
}

function EstadoBadge({ estado, causa }: { estado: EstadoTurno; causa: CausaCancelacion | null }) {
  if (esDesistido(estado, causa)) return <PillDesistido />
  const c = ESTADO_COLOR[estado]
  return (
    <span style={{
      background: c.bg, color: c.fg, fontSize: '0.72rem', fontWeight: 600,
      padding: '2px 9px', borderRadius: 999, textTransform: 'capitalize',
    }}>{estado}</span>
  )
}

function Chip({ label, value, color }: { label: string; value: number; color: { bg: string; fg: string } }) {
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 6,
      background: color.bg, color: color.fg,
      padding: '5px 12px', borderRadius: 8, fontSize: '0.78rem', fontWeight: 500,
    }}>
      {label}<strong style={{ fontSize: '0.86rem' }}>{value}</strong>
    </div>
  )
}

const titulo: React.CSSProperties = {
  margin: 0, fontFamily: 'var(--font-display)', fontSize: 'var(--size-section)',
  fontWeight: 400, letterSpacing: 'var(--track-section)', color: 'var(--fg-1)',
}

const toolbar: React.CSSProperties = {
  display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'flex-end',
  background: 'var(--surface-100)', border: '1px solid var(--border-primary)',
  borderRadius: 12, padding: 14,
}

const field: React.CSSProperties = { display: 'flex', flexDirection: 'column', gap: 4 }

const lbl: React.CSSProperties = {
  fontSize: 11, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.04em', color: 'var(--fg-3)',
}

const inp: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: 13, padding: '6px 10px',
  borderRadius: 'var(--radius-md)', border: '1px solid var(--border-primary)',
  background: 'var(--surface-100)', outline: 'none',
}

const btnBase: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.82rem', cursor: 'pointer',
  borderRadius: 8, padding: '7px 12px', border: '1px solid transparent', fontWeight: 500,
  display: 'inline-flex', alignItems: 'center', gap: 6,
}

const btnPrimary: React.CSSProperties = {
  ...btnBase, background: 'var(--zaris-orange)', color: 'white', borderColor: 'var(--zaris-orange)',
}

const btnGhost: React.CSSProperties = {
  ...btnBase, background: 'transparent', color: 'var(--fg-2)', border: '1px solid var(--border-medium)',
}

const btnSmBase: React.CSSProperties = {
  ...btnBase, fontSize: '0.76rem', padding: '4px 9px',
}

const btnGhostSm: React.CSSProperties = {
  ...btnSmBase, background: 'transparent', color: 'var(--fg-2)', border: '1px solid var(--border-medium)',
}

const btnSuccessSm: React.CSSProperties = {
  ...btnSmBase, background: '#1f8a65', color: 'white', borderColor: '#1f8a65',
}

const btnDangerSm: React.CSSProperties = {
  ...btnSmBase, background: 'transparent', color: 'var(--color-error)', borderColor: 'var(--color-error)',
}

const card: React.CSSProperties = {
  background: 'var(--surface-100)', border: '1px solid var(--border-primary)',
  borderRadius: 12, overflowX: 'auto',
}

const table: React.CSSProperties = {
  width: '100%', borderCollapse: 'separate', borderSpacing: 0,
  fontSize: '0.84rem', minWidth: 1000,
}

const th: React.CSSProperties = {
  textAlign: 'left', fontWeight: 600, fontSize: '0.72rem',
  textTransform: 'uppercase', letterSpacing: '0.04em', color: 'var(--fg-3)',
  padding: '9px 12px', borderBottom: '1px solid var(--border-primary)',
  background: 'var(--surface-300)', whiteSpace: 'nowrap',
}

const td: React.CSSProperties = {
  padding: '10px 12px', borderBottom: '1px solid var(--border-primary)',
  verticalAlign: 'middle', background: 'var(--surface-100)',
}

const mono: React.CSSProperties = {
  fontFamily: 'var(--font-mono)', fontSize: '0.8rem', color: 'var(--fg-2)', whiteSpace: 'nowrap',
}

const empty: React.CSSProperties = {
  padding: 36, textAlign: 'center', color: 'var(--fg-3)', fontSize: '0.88rem',
}

const errorBanner: React.CSSProperties = {
  background: '#ffebee', border: '1px solid #ffcdd2', borderLeft: '4px solid var(--color-error)',
  borderRadius: 8, padding: '12px 16px', color: '#c62828', fontSize: '0.86rem',
}
const avisoTope: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.78rem', color: 'var(--fg-3)',
}
