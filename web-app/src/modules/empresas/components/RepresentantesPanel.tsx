import { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useAuthStore } from '../../../stores/auth'
import { useNotificationsStore } from '../../../stores/notifications'
import { Badge } from '../../../ui'
import { ThOrden, ordenarFilas, useOrden } from '../../../ui/orden'
import { CiudadanoSearch } from '../../agenda/components/CiudadanoSearch'
import { ConfirmModal } from '../../agenda/components/ConfirmModal'
import type { CiudadanoMinimo } from '../../agenda/types/agenda'
import {
  bajaRepresentante, cambiarTipoRepresentante, listarRepresentantes, revocarRepresentacion,
  validarRepresentacion, vincularRepresentante,
} from '../api/empresasApi'
import { useTiposRepresentacion } from '../hooks/useEmpresas'
import type { RepresentanteEmpresa } from '../types/empresa'

/**
 * Representantes de la empresa (trámites de empresa, mig 150): quién está vinculado, con qué tipo,
 * si tiene cuenta del portal y si su representación está validada. Representante legal y Apoderado
 * especial actúan en nombre de la empresa en el portal; el Contacto autorizado solo ve.
 * Escriben los niveles 1 a 4; valida Atención o superior con perfil de agente; revoca Supervisor o
 * Administrador (el backend es la fuente de verdad: 403/409/422).
 */
type CampoOrden = 'persona' | 'tipo' | 'cuenta' | 'validacion'
type Accion =
  | { tipo: 'vincular' }
  | { tipo: 'cambiar'; fila: RepresentanteEmpresa }
  | { tipo: 'validar'; fila: RepresentanteEmpresa }
  | { tipo: 'revocar'; fila: RepresentanteEmpresa }
  | { tipo: 'baja'; fila: RepresentanteEmpresa }

const CLAVE = (id: number) => ['buc', 'empresas', id, 'representantes']

export function RepresentantesPanel({ idEmpresa }: { idEmpresa: number }) {
  const hasPermission = useAuthStore((s) => s.hasPermission)
  const push = useNotificationsStore((s) => s.push)
  const qc = useQueryClient()
  const q = useQuery({ queryKey: CLAVE(idEmpresa), queryFn: () => listarRepresentantes(idEmpresa) })
  const { orden, alternar } = useOrden<CampoOrden>()
  const [accion, setAccion] = useState<Accion | null>(null)

  const escribe = hasPermission(4)
  const valida = hasPermission(3)
  const revoca = hasPermission(2)

  function refrescar() {
    void qc.invalidateQueries({ queryKey: CLAVE(idEmpresa) })
  }

  /** Cierra al confirmar; el resultado llega por toast (CLAUDE.md §23). */
  function ejecutar(p: Promise<unknown>, ok: string, error: string) {
    setAccion(null)
    p.then(() => push({ kind: 'success', title: ok }))
      .catch((e: unknown) => push({ kind: 'error', title: error, body: e instanceof Error ? e.message : undefined }))
      .finally(refrescar)
  }

  const filas = ordenarFilas(q.data ?? [], orden, {
    persona: (f) => `${f.apellido ?? ''} ${f.nombre ?? ''}`,
    tipo: (f) => f.tipo_representacion,
    cuenta: (f) => (f.tiene_cuenta ? 1 : 0),
    validacion: (f) => f.validacion?.fecha ?? null,
  })

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginTop: 20 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
        <span style={etiqueta}>Representantes</span>
        {escribe && (
          <button type="button" style={btnSec} onClick={() => setAccion({ tipo: 'vincular' })}>Vincular persona</button>
        )}
      </div>
      <p style={ayuda}>
        Representante legal y Apoderado especial inician y responden los trámites de la empresa en el portal;
        el Contacto autorizado solo los ve.
      </p>
      {q.isLoading ? <p style={ayuda}>Cargando…</p>
        : q.isError ? <p style={{ ...ayuda, color: 'var(--color-error)' }}>No se pudieron cargar los representantes.</p>
        : filas.length === 0 ? <p style={ayuda}>La empresa no tiene representantes vinculados.</p>
        : (
          <div style={{ overflowX: 'auto' }}>
            <table style={tabla}>
              <thead>
                <tr>
                  <ThOrden campo="persona" orden={orden} onOrdenar={alternar} style={th}>Persona</ThOrden>
                  <ThOrden campo="tipo" orden={orden} onOrdenar={alternar} style={th}>Representación</ThOrden>
                  <ThOrden campo="cuenta" orden={orden} onOrdenar={alternar} style={th}>Cuenta del portal</ThOrden>
                  <ThOrden campo="validacion" orden={orden} onOrdenar={alternar} style={th}>Validación</ThOrden>
                  <th style={th} />
                </tr>
              </thead>
              <tbody>
                {filas.map((f) => (
                  <tr key={f.id}>
                    <td style={td}>
                      <strong>{f.apellido}, {f.nombre}</strong>
                      {f.doc_nro && <span style={mono}> DNI {f.doc_nro}</span>}
                    </td>
                    <td style={td}>
                      {f.tipo_representacion}
                      <div style={{ ...ayuda, margin: 0 }}>{f.puede_actuar ? 'Actúa por la empresa' : 'Solo ve'}</div>
                    </td>
                    <td style={td}>
                      <Badge kind={f.tiene_cuenta ? 'success' : 'neutral'}>{f.tiene_cuenta ? 'Sí' : 'No'}</Badge>
                    </td>
                    <td style={td}>
                      {f.validacion
                        ? `Validada el ${fecha(f.validacion.fecha)}${f.validacion.agente_nombre ? ` por ${f.validacion.agente_nombre}` : ''} (${f.validacion.documento_presentado})`
                        : 'Sin validar'}
                    </td>
                    <td style={{ ...td, whiteSpace: 'nowrap' }}>
                      {!f.validacion && valida && (
                        <button type="button" style={linkBtn} onClick={() => setAccion({ tipo: 'validar', fila: f })}>Validar</button>
                      )}
                      {f.validacion && revoca && (
                        <button type="button" style={linkBtn} onClick={() => setAccion({ tipo: 'revocar', fila: f })}>Revocar</button>
                      )}
                      {escribe && (
                        <button type="button" style={linkBtn} onClick={() => setAccion({ tipo: 'cambiar', fila: f })}>Cambiar tipo</button>
                      )}
                      {escribe && (
                        <button type="button" style={linkBtn} onClick={() => setAccion({ tipo: 'baja', fila: f })}>Dar de baja</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

      {accion?.tipo === 'vincular' && (
        <ModalVincular
          onCerrar={() => setAccion(null)}
          onConfirmar={(c, idTipo) => ejecutar(
            vincularRepresentante({ id_empresa: idEmpresa, id_ciudadano: c.id_ciudadano, id_tipo_representacion: idTipo }),
            'Persona vinculada', 'No se pudo vincular a la persona')}
        />
      )}
      {accion?.tipo === 'cambiar' && (
        <ModalTipo
          fila={accion.fila}
          onCerrar={() => setAccion(null)}
          onConfirmar={(idTipo) => ejecutar(cambiarTipoRepresentante(accion.fila.id, idTipo),
            'Tipo de representación cambiado', 'No se pudo cambiar el tipo')}
        />
      )}
      {(accion?.tipo === 'validar' || accion?.tipo === 'revocar') && (
        <ModalTexto
          modo={accion.tipo}
          fila={accion.fila}
          onCerrar={() => setAccion(null)}
          onConfirmar={(texto, observacion) => accion.tipo === 'validar'
            ? ejecutar(validarRepresentacion(accion.fila.id, { documento_presentado: texto, observacion: observacion || undefined }),
              'Representación validada', 'No se pudo validar la representación')
            : ejecutar(revocarRepresentacion(accion.fila.id, texto), 'Validación revocada', 'No se pudo revocar la validación')}
        />
      )}
      <ConfirmModal
        open={accion?.tipo === 'baja'}
        title="Dar de baja la vinculación"
        message={accion?.tipo === 'baja'
          ? `${accion.fila.apellido}, ${accion.fila.nombre} deja de representar a la empresa: ya no va a ver ni actuar en sus trámites desde el portal.`
          : ''}
        confirmLabel="Dar de baja"
        danger
        onCancel={() => setAccion(null)}
        onConfirm={() => { if (accion?.tipo === 'baja') ejecutar(bajaRepresentante(accion.fila.id), 'Vinculación dada de baja', 'No se pudo dar de baja la vinculación') }}
      />
    </div>
  )
}

function SelectTipo({ valor, onChange }: { valor: number | ''; onChange: (v: number) => void }) {
  const tipos = useTiposRepresentacion()
  return (
    <select value={valor} onChange={(e) => onChange(Number(e.target.value))} style={campo}>
      <option value="" disabled>Elegí un tipo</option>
      {(tipos.data ?? []).map((t) => <option key={t.id} value={t.id}>{t.tipo}</option>)}
    </select>
  )
}

function ModalVincular({ onCerrar, onConfirmar }: {
  onCerrar: () => void
  onConfirmar: (c: CiudadanoMinimo, idTipo: number) => void
}) {
  const [persona, setPersona] = useState<CiudadanoMinimo | null>(null)
  const [tipo, setTipo] = useState<number | ''>('')
  const valido = persona !== null && tipo !== ''
  return (
    <Caja titulo="Vincular a una persona" onCerrar={onCerrar}>
      <p style={ayuda}>La persona necesita cuenta del portal del vecino: si no la tiene, se completa en la misma ventana.</p>
      <label style={label}>Persona</label>
      {persona ? (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
          <span><strong>{persona.apellido}, {persona.nombre}</strong> <span style={mono}>DNI {persona.doc_nro}</span></span>
          <button type="button" style={linkBtn} onClick={() => setPersona(null)}>Cambiar</button>
        </div>
      ) : (
        <CiudadanoSearch exigirCuenta onSelect={setPersona} placeholder="Buscar por DNI, CUIL, teléfono o nombre..." />
      )}
      <label style={label}>Tipo de representación</label>
      <SelectTipo valor={tipo} onChange={setTipo} />
      <Botones valido={valido} etiqueta="Vincular" onCerrar={onCerrar}
        onConfirmar={() => { if (persona && tipo !== '') onConfirmar(persona, tipo) }} />
    </Caja>
  )
}

function ModalTipo({ fila, onCerrar, onConfirmar }: {
  fila: RepresentanteEmpresa
  onCerrar: () => void
  onConfirmar: (idTipo: number) => void
}) {
  const [tipo, setTipo] = useState<number | ''>(fila.id_tipo_representacion)
  const valido = tipo !== '' && tipo !== fila.id_tipo_representacion
  return (
    <Caja titulo={`Cambiar el tipo de ${fila.apellido}, ${fila.nombre}`} onCerrar={onCerrar}>
      {fila.validacion && (
        <p style={ayuda}>La validación actual corresponde al tipo anterior: después del cambio hay que validar de nuevo.</p>
      )}
      <label style={label}>Tipo de representación</label>
      <SelectTipo valor={tipo} onChange={setTipo} />
      <Botones valido={valido} etiqueta="Cambiar tipo" onCerrar={onCerrar}
        onConfirmar={() => { if (tipo !== '') onConfirmar(tipo) }} />
    </Caja>
  )
}

function ModalTexto({ modo, fila, onCerrar, onConfirmar }: {
  modo: 'validar' | 'revocar'
  fila: RepresentanteEmpresa
  onCerrar: () => void
  onConfirmar: (texto: string, observacion: string) => void
}) {
  const [texto, setTexto] = useState(modo === 'validar' ? 'Estatuto' : '')
  const [observacion, setObservacion] = useState('')
  useEffect(() => { setTexto(modo === 'validar' ? 'Estatuto' : ''); setObservacion('') }, [modo, fila.id])
  const t = texto.trim()
  const valido = modo === 'validar' ? t.length >= 2 && t.length <= 40 : t.length >= 5
  return (
    <Caja titulo={modo === 'validar' ? 'Validar la representación' : 'Revocar la validación'} onCerrar={onCerrar}>
      <p style={ayuda}>
        {fila.apellido}, {fila.nombre} · {fila.tipo_representacion}.{' '}
        {modo === 'validar' && 'Validá solo con el estatuto o el poder a la vista.'}
      </p>
      <label style={label}>{modo === 'validar' ? 'Documento que presentó' : 'Motivo'}</label>
      {modo === 'validar'
        ? <input value={texto} maxLength={40} onChange={(e) => setTexto(e.target.value)} style={campo} />
        : <textarea value={texto} maxLength={500} rows={3} onChange={(e) => setTexto(e.target.value)} style={campo} />}
      {modo === 'validar' && (
        <>
          <label style={label}>Observación (opcional)</label>
          <textarea value={observacion} maxLength={500} rows={2} onChange={(e) => setObservacion(e.target.value)} style={campo} />
        </>
      )}
      <Botones valido={valido} etiqueta={modo === 'validar' ? 'Validar' : 'Revocar validación'} onCerrar={onCerrar}
        onConfirmar={() => onConfirmar(t, observacion.trim())} />
    </Caja>
  )
}

/** Cierre seguro: el clic afuera cierra solo si empezó y terminó sobre el fondo (§23). */
function Caja({ titulo, onCerrar, children }: { titulo: string; onCerrar: () => void; children: React.ReactNode }) {
  const [abajo, setAbajo] = useState(false)
  return (
    <div style={overlay}
      onMouseDown={(e) => setAbajo(e.target === e.currentTarget)}
      onMouseUp={(e) => { if (abajo && e.target === e.currentTarget) onCerrar(); setAbajo(false) }}>
      <div style={caja} role="dialog" aria-modal="true">
        <h2 style={tituloSt}>{titulo}</h2>
        {children}
      </div>
    </div>
  )
}

function Botones({ valido, etiqueta: texto, onCerrar, onConfirmar }: {
  valido: boolean; etiqueta: string; onCerrar: () => void; onConfirmar: () => void
}) {
  return (
    <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 14 }}>
      <button type="button" onClick={onCerrar} style={btnSec}>Volver</button>
      <button type="button" disabled={!valido} onClick={onConfirmar}
        style={{ ...btnPrim, opacity: valido ? 1 : 0.45, cursor: valido ? 'pointer' : 'not-allowed' }}>
        {texto}
      </button>
    </div>
  )
}

function fecha(iso: string): string {
  return new Date(iso).toLocaleDateString('es-AR', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

const etiqueta: React.CSSProperties = {
  fontSize: 'var(--size-caption)', fontWeight: 700, color: 'var(--fg-3)', textTransform: 'uppercase', letterSpacing: '0.06em',
}
const ayuda: React.CSSProperties = { margin: 0, fontSize: 13, color: 'var(--fg-2)', fontFamily: 'var(--font-display)' }
const mono: React.CSSProperties = { color: 'var(--fg-3)', fontFamily: 'var(--font-mono)', fontSize: 12 }
const tabla: React.CSSProperties = { width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-display)', fontSize: 13 }
const th: React.CSSProperties = {
  textAlign: 'left', padding: '8px 10px', borderBottom: '1px solid var(--border-primary)', color: 'var(--fg-3)',
  fontSize: 'var(--size-caption)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.04em',
}
const td: React.CSSProperties = { padding: '8px 10px', borderBottom: '1px solid var(--border-primary)', color: 'var(--fg-1)', verticalAlign: 'top' }
const linkBtn: React.CSSProperties = {
  background: 'transparent', border: 'none', padding: '2px 6px', cursor: 'pointer', fontFamily: 'var(--font-display)',
  fontSize: 'var(--size-caption)', fontWeight: 600, color: 'var(--zaris-orange)', textDecoration: 'underline',
}
const overlay: React.CSSProperties = {
  position: 'fixed', inset: 0, background: 'rgba(38,37,30,.5)', display: 'flex', alignItems: 'center',
  justifyContent: 'center', zIndex: 1000,
}
const caja: React.CSSProperties = {
  background: 'var(--surface-100)', borderRadius: 'var(--radius-xl)', width: '100%', maxWidth: 480,
  boxShadow: 'var(--shadow-card)', padding: 20, display: 'flex', flexDirection: 'column', gap: 6,
}
const tituloSt: React.CSSProperties = { margin: '0 0 6px', fontSize: 16, fontWeight: 600, fontFamily: 'var(--font-display)', color: 'var(--fg-1)' }
const label: React.CSSProperties = {
  fontSize: 12, fontWeight: 500, color: 'var(--fg-3)', fontFamily: 'var(--font-display)', textTransform: 'uppercase',
  letterSpacing: '0.04em', marginTop: 6,
}
const campo: React.CSSProperties = {
  width: '100%', padding: '8px 12px', border: '1px solid var(--border-primary)', borderRadius: 'var(--radius-lg)',
  background: 'transparent', fontFamily: 'var(--font-display)', fontSize: 13, color: 'var(--fg-1)', boxSizing: 'border-box',
}
const btnSec: React.CSSProperties = {
  padding: '8px 14px', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border-primary)', background: 'transparent',
  color: 'var(--fg-2)', cursor: 'pointer', fontFamily: 'var(--font-display)', fontSize: 13,
}
const btnPrim: React.CSSProperties = {
  padding: '9px 16px', borderRadius: 'var(--radius-lg)', border: 'none', background: 'var(--zaris-orange)',
  color: 'white', fontFamily: 'var(--font-display)', fontSize: 13, fontWeight: 500,
}
