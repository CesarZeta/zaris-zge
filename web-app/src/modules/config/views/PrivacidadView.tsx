import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNotificationsStore } from '../../../stores/notifications'
import { Modal } from '../../agenda/components/Modal'
import {
  guardarPrivacidad, leerPrivacidad, verVersionPrivacidad, type PrivacidadVersion,
} from '../api/configApi'

/**
 * Aviso de privacidad del municipio (Ley 25.326 art. 6, mig 152). Lo ven los vecinos al registrarse y en la
 * página «Cómo usamos tus datos» del portal. El responsable de los datos es el municipio: ZARIS trae un texto
 * modelo y el área legal lo revisa. Guardar crea una versión nueva; las anteriores quedan para consulta.
 * {municipio} se reemplaza por el nombre del municipio al mostrarlo.
 */
const MARCADOR = '{municipio}'

export function PrivacidadView() {
  const qc = useQueryClient()
  const push = useNotificationsStore((s) => s.push)
  const estado = useQuery({ queryKey: ['config', 'privacidad'], queryFn: leerPrivacidad })
  const [resumen, setResumen] = useState('')
  const [texto, setTexto] = useState('')
  const [viendo, setViendo] = useState<PrivacidadVersion | null>(null)

  useEffect(() => {
    if (!estado.data) return
    setResumen(estado.data.vigente.resumen)
    setTexto(estado.data.vigente.texto)
  }, [estado.data])

  const guardar = useMutation({
    mutationFn: () => guardarPrivacidad({ resumen: resumen.trim(), texto: texto.trim() }),
    onSuccess: (d) => {
      qc.setQueryData(['config', 'privacidad'], d)
      push({ kind: 'success', title: 'Aviso de privacidad guardado', body: 'Es la versión vigente desde ahora.' })
    },
    onError: (e: Error) => push({ kind: 'error', title: 'No se pudo guardar', body: e.message }),
  })

  if (estado.isLoading) return <div style={{ color: 'var(--fg-3)', fontSize: '0.86rem' }}>Cargando el aviso de privacidad…</div>
  if (estado.isError || !estado.data) {
    return <div style={{ color: 'var(--color-error)', fontSize: '0.86rem' }}>Error: {(estado.error as Error)?.message}</div>
  }
  const d = estado.data
  const nombre = d.municipio_nombre || 'el municipio'
  const cambiado = resumen.trim() !== d.vigente.resumen.trim() || texto.trim() !== d.vigente.texto.trim()
  const largosOk = resumen.trim().length >= 20 && resumen.trim().length <= 600
    && texto.trim().length >= 100 && texto.trim().length <= 20000
  const faltaCompletar = (resumen + texto).includes('[completar')
  const fecha = (f: string | null) => (f ? new Date(f).toLocaleString('es-AR', { dateStyle: 'short', timeStyle: 'short' }) : '')

  return (
    <div style={wrap}>
      <div style={titulo}>Aviso de privacidad (Ley 25.326)</div>
      <span style={hint}>
        Lo ven los vecinos al registrarse en el portal y en la página «Cómo usamos tus datos». El responsable de
        los datos es el municipio: hacé revisar el texto por el área legal. {MARCADOR} se reemplaza por
        «{nombre}». Guardar crea una versión nueva; las anteriores quedan registradas.
      </span>
      {d.vigente.id_version === null && (
        <div style={aviso('warn')}>El municipio todavía no tiene versión propia: se muestra el texto modelo de ZARIS.</div>
      )}
      {faltaCompletar && (
        <div style={aviso('warn')}>El texto tiene datos por completar (entre corchetes), por ejemplo el domicilio legal de la Municipalidad.</div>
      )}

      <label style={label}>Resumen (registro y correo de bienvenida)</label>
      <textarea value={resumen} onChange={(e) => setResumen(e.target.value)} rows={3} maxLength={600} style={area} />
      <span style={hint}>{resumen.trim().length} / 600 caracteres (mínimo 20).</span>

      <label style={label}>Texto completo</label>
      <textarea value={texto} onChange={(e) => setTexto(e.target.value)} rows={14} maxLength={20000} style={area} />
      <span style={hint}>{texto.trim().length} / 20.000 caracteres (mínimo 100). Separá los párrafos con una línea en blanco.</span>

      <details style={{ marginTop: 4 }}>
        <summary style={{ cursor: 'pointer', fontSize: '0.86rem', fontWeight: 600 }}>Vista previa</summary>
        <div style={preview}>
          <p style={{ fontWeight: 600, margin: '0 0 8px' }}>{resumen.split(MARCADOR).join(nombre)}</p>
          {texto.split(MARCADOR).join(nombre).split(/\n\s*\n/).map((p, i) => <p key={i} style={{ margin: '0 0 8px' }}>{p}</p>)}
        </div>
      </details>

      <div style={{ display: 'flex', gap: 10, marginTop: 6 }}>
        <button type="button" onClick={() => guardar.mutate()} disabled={!cambiado || !largosOk || guardar.isPending}
                style={btn(!cambiado || !largosOk || guardar.isPending)}>
          {guardar.isPending ? 'Guardando…' : 'Guardar como versión nueva'}
        </button>
        {cambiado && (
          <button type="button" onClick={() => { setResumen(d.vigente.resumen); setTexto(d.vigente.texto) }} style={btnGhost}>
            Descartar
          </button>
        )}
      </div>

      {d.versiones.length > 0 && (
        <div style={{ marginTop: 10 }}>
          <div style={label}>Versiones</div>
          <ul style={{ margin: '6px 0 0', paddingLeft: 18, fontSize: '0.84rem', color: 'var(--fg-2)' }}>
            {d.versiones.map((v, i) => (
              <li key={v.id_version} style={{ marginBottom: 4 }}>
                {fecha(v.fecha_alta)}{v.usuario ? ` · ${v.usuario}` : ''}{i === 0 ? ' · vigente' : ''}{' '}
                <button type="button" style={linkBtn}
                        onClick={() => { void verVersionPrivacidad(v.id_version).then(setViendo).catch((e: Error) => push({ kind: 'error', title: 'No se pudo abrir', body: e.message })) }}>
                  Ver
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      <Modal open={viendo !== null} onClose={() => setViendo(null)} title={`Versión del ${fecha(viendo?.vigente_desde ?? null)}`} width={640}>
        {viendo && (
          <div style={{ fontSize: '0.86rem', color: 'var(--fg-1)' }}>
            <p style={{ fontWeight: 600 }}>{viendo.resumen}</p>
            {viendo.texto.split(/\n\s*\n/).map((p, i) => <p key={i}>{p}</p>)}
          </div>
        )}
      </Modal>
    </div>
  )
}

const wrap: React.CSSProperties = {
  display: 'flex', flexDirection: 'column', gap: 6, padding: 14, marginTop: 8,
  border: '1px solid var(--border-primary)', borderRadius: 'var(--radius-md)', background: 'var(--surface-100)',
}
const titulo: React.CSSProperties = { fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: '0.95rem', color: 'var(--fg-1)' }
const label: React.CSSProperties = { fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: '0.84rem', color: 'var(--fg-1)', marginTop: 8 }
const hint: React.CSSProperties = { fontSize: '0.78rem', color: 'var(--fg-3)' }
const area: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.86rem', padding: 8, resize: 'vertical', lineHeight: 1.45,
  border: '1px solid var(--border-medium)', borderRadius: 'var(--radius-sm)', background: 'var(--surface-100)', color: 'var(--fg-1)',
}
const preview: React.CSSProperties = {
  marginTop: 8, padding: 12, borderRadius: 'var(--radius-sm)', background: 'var(--surface-400)',
  fontSize: '0.86rem', color: 'var(--fg-1)', lineHeight: 1.5,
}
const linkBtn: React.CSSProperties = {
  background: 'transparent', border: 'none', padding: 0, color: 'var(--zaris-orange)', textDecoration: 'underline',
  cursor: 'pointer', fontFamily: 'var(--font-display)', fontSize: '0.84rem', fontWeight: 600,
}
const btnGhost: React.CSSProperties = {
  padding: '8px 14px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-medium)', background: 'transparent',
  color: 'var(--fg-1)', fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: '0.84rem', cursor: 'pointer',
}
function btn(deshabilitado: boolean): React.CSSProperties {
  return {
    padding: '8px 14px', borderRadius: 'var(--radius-sm)', border: 'none', background: 'var(--zaris-orange)', color: '#fff',
    fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: '0.84rem',
    opacity: deshabilitado ? 0.5 : 1, cursor: deshabilitado ? 'not-allowed' : 'pointer',
  }
}
function aviso(_t: 'warn'): React.CSSProperties {
  return { padding: '8px 10px', borderRadius: 'var(--radius-sm)', background: 'rgba(245,127,23,.14)', color: '#b35c00', fontSize: '0.82rem' }
}
