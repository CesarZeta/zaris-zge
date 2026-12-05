import { Fragment, useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import {
  BellRing, Check, ClipboardCheck, Loader2, Map as MapaIcono, MapPin, Settings2, Stethoscope,
} from 'lucide-react'
import { ContornoMunicipio } from '../../municipios/contorno/ContornoMunicipio'
import { useConfigGeneral, useActualizarConfigParam } from '../hooks/useConfig'
import type { ConfigParam } from '../api/configApi'
import { normalizarNumero, parLatLon, problemaZona } from '../../../lib/zonaBusqueda'

// =============================================================================
// Catálogo de presentación: agrupa las claves crudas de configuracion_general
// en secciones con etiquetas legibles, ayuda y control apropiado. Cualquier
// clave no listada cae en la sección "Otros parámetros" con editor genérico
// (futuro-proof: una clave nueva no rompe la pantalla).
// =============================================================================

type Control = 'toggle' | 'number' | 'text' | 'color'

// Valor que usa el backend cuando la clave falta, y su tipo (docs/guia_arranque_tablas.md, anexo A).
const DEFECTOS: Record<string, [string, 'boolean' | 'integer' | 'string']> = {
  encuestas_activas: ['false', 'boolean'],
  encuestas_antifatiga_activo: ['true', 'boolean'],
  reclamos_asignacion_automatica: ['false', 'boolean'],
  auditor_misma_subarea_permitido: ['false', 'boolean'],
  geo_bbox_centro_lat: ['', 'string'],
  geo_bbox_centro_lon: ['', 'string'],
  geo_bbox_delta_grados: ['', 'string'],
  id_espacio_guardia: ['', 'integer'],
  id_area_salud: ['', 'integer'],
  recurrencia_reclamos_12m: ['10', 'integer'],
}

interface ParamMeta {
  clave: string
  label: string
  ayuda: string
  control: Control
  /** Texto on/off para toggles, opcional. */
  onLabel?: string
  offLabel?: string
  /** Sufijo para números (ej. "días"). */
  sufijo?: string
}

interface Seccion {
  id: string
  titulo: string
  descripcion: string
  icon: typeof Settings2
  claves: ParamMeta[]
}

const SECCIONES: Seccion[] = [
  {
    id: 'encuestas',
    titulo: 'Encuestas de satisfacción',
    descripcion: 'Controlan el envío de encuestas (CSAT) al cierre de reclamos.',
    icon: BellRing,
    claves: [
      {
        clave: 'encuestas_activas',
        label: 'Enviar encuestas de satisfacción',
        ayuda: 'Si está activo, cada reclamo resuelto, turno cumplido, trámite terminado y asistencia a un evento dispara una encuesta al ciudadano. Desactivarlo detiene el envío en todo el municipio.',
        control: 'toggle',
      },
      {
        clave: 'encuestas_antifatiga_activo',
        label: 'Control anti-fatiga (no repetir antes de 30 días)',
        ayuda: 'Si está activo, no se reenvía una encuesta al mismo ciudadano de la misma subárea dentro de los 30 días. Desactivarlo permite encuestar en cada cierre.',
        control: 'toggle',
      },
    ],
  },
  {
    id: 'reclamos_ot',
    titulo: 'Reclamos y Órdenes de Trabajo',
    descripcion: 'Reglas operativas del circuito de reclamos y auditoría.',
    icon: ClipboardCheck,
    claves: [
      {
        // Mig 121: interruptor general; las excepciones se marcan por gestión.
        clave: 'reclamos_asignacion_automatica',
        label: 'Asignación automática de reclamos',
        ayuda: 'Si está activo, cada reclamo nuevo se asigna solo al agente de nivel Gestión (o a la cuadrilla, según el tipo) de su gestión con menos órdenes de trabajo abiertas. Las gestiones marcadas «Asigna a mano» en Maestros → Subáreas quedan afuera y sus reclamos siguen en la mesa del supervisor. Si una gestión no tiene a quién asignarle, el reclamo queda en la mesa y se avisa a sus supervisores.',
        control: 'toggle',
      },
      {
        clave: 'auditor_misma_subarea_permitido',
        label: 'Permitir que el auditor sea de la misma subárea',
        ayuda: 'Si está desactivado, un auditor no puede auditar reclamos de su propia subárea (separación de funciones).',
        control: 'toggle',
      },
    ],
  },
  {
    id: 'geocoding',
    titulo: 'Búsqueda de direcciones (zona del municipio)',
    descripcion: 'Acotan el buscador de direcciones (OpenStreetMap) a la zona del municipio: lo que cae afuera se descarta. Aplica a reclamos, emergencias, padrones y al alta pública de vecinos. Se recalcula al guardar el contorno; podés ajustarla después. Los cambios toman efecto en ~5 minutos.',
    icon: MapPin,
    claves: [
      {
        clave: 'geo_bbox_centro_lat',
        label: 'Latitud del centro del municipio',
        ayuda: 'Número decimal con punto, entre -90 y 90. Podés pegar acá «latitud, longitud» tal como lo copia Google Maps (clic derecho sobre el mapa) y se reparte en los dos campos.',
        control: 'text',
      },
      {
        clave: 'geo_bbox_centro_lon',
        label: 'Longitud del centro del municipio',
        ayuda: 'Número decimal con punto, entre -180 y 180.',
        control: 'text',
      },
      {
        clave: 'geo_bbox_delta_grados',
        label: 'Radio de la zona (en grados)',
        ayuda: 'Mayor que 0 y hasta 5. 0.1 ≈ 11 km; 0.27 ≈ 28 km. Tiene que cubrir todo el municipio.',
        control: 'text',
      },
    ],
  },
  {
    id: 'atencion',
    titulo: 'Atención (Turnos, Guardia e historia clínica)',
    descripcion: 'Qué ubicación actúa como Guardia y qué área es la gestión Salud (habilita la historia clínica a sus agentes; los administradores siempre la ven). Sin deploy.',
    icon: Stethoscope,
    claves: [
      {
        clave: 'id_espacio_guardia',
        label: 'Ubicación que actúa como Guardia',
        ayuda: 'espacios_agenda.id_espacio que recibe las derivaciones del COM.',
        control: 'number',
      },
      {
        clave: 'id_area_salud',
        label: 'Área que actúa como gestión Salud',
        ayuda: 'área.id_area. Sus agentes activos de niveles 2-4 pueden ver la historia clínica.',
        control: 'number',
      },
    ],
  },
  {
    id: 'datos',
    titulo: 'Datos',
    descripcion: 'Parámetros de los tableros de Datos.',
    icon: Settings2,
    claves: [
      {
        // Spec Vecino 360 §8.2: lo lee GET /bi/vecino360/resumen (default 10).
        clave: 'recurrencia_reclamos_12m',
        label: 'Vecino recurrente: reclamos en los últimos 12 meses',
        ayuda: 'Desde cuántos reclamos en los últimos 12 meses un vecino (o una empresa) cuenta como recurrente en el tablero Vecino 360. Entre 1 y 1000.',
        control: 'number',
        sufijo: 'reclamos',
      },
    ],
  },
]

// Claves que se gestionan en OTRAS pantallas y no deben aparecer acá para no
// duplicar edición (la identidad del municipio COMPLETA — nombre, logo,
// descripción y colores de la App Vecinos — vive en la pestaña Identidad
// desde 2026-07-16). Las vapid_* son material criptográfico del Web Push
// (etapa E App Vecinos): editarlas rompe las suscripciones y la privada no
// debe mostrarse ni al admin. geo_limite_geojson y geo_limite_origen se cargan en el bloque
// «Contorno del municipio» (services/contorno.py los depura; a mano el backend los rechaza).
// ot_pendiente_dias_vencimiento (mig 21) no la lee ningún código del backend:
// se ocultó para no ofrecer un ajuste que no hace nada (César, 2026-10-24).
const CLAVES_OCULTAS = new Set([
  'municipio_nombre', 'municipio_logo_url',
  'municipio_descripcion', 'municipio_color_primary', 'municipio_color_accent',
  'vapid_public_key', 'vapid_private_key', 'vapid_claims_email',
  'geo_limite_geojson', 'geo_limite_origen',
  'ot_pendiente_dias_vencimiento',
])

const CLAVES_CONOCIDAS = new Set(
  SECCIONES.flatMap((s) => s.claves.map((c) => c.clave)),
)

// El contorno va arriba de la zona: al guardarlo, la zona se recalcula desde él.
const SECCION_CONTORNO: Seccion = {
  id: 'contorno',
  titulo: 'Contorno del municipio',
  descripcion: 'El límite del municipio. Se usa en el mapa del inicio y para encuadrar los mapas. Se trae el oficial del IGN o se sube un archivo.',
  icon: MapaIcono,
  claves: [],
}

export function ParametrosSistemaView() {
  const { data: params, isLoading, isError } = useConfigGeneral()
  const qc = useQueryClient()

  if (isLoading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--fg-3)', padding: 24 }}>
        <Loader2 size={16} className="spin" /> Cargando parámetros…
      </div>
    )
  }
  if (isError || !params) {
    return (
      <div style={{ color: 'var(--color-error)', padding: 16 }}>
        No se pudieron cargar los parámetros del sistema.
      </div>
    )
  }

  const porClave = new Map(params.map((p) => [p.clave, p]))
  // Una clave que el municipio no tiene se muestra con su valor por defecto (el que usa el backend
  // cuando falta) y se crea al guardarla: antes la pantalla la ocultaba.
  const conDefecto = (meta: ParamMeta): ConfigParam => porClave.get(meta.clave) ?? {
    id_config: 0, clave: meta.clave, valor: DEFECTOS[meta.clave]?.[0] ?? '', tipo: DEFECTOS[meta.clave]?.[1] ?? 'string',
    descripcion: null, activo: true,
  }

  // Claves presentes en DB que no están en ninguna sección ni ocultas.
  const otras = params.filter(
    (p) => !CLAVES_CONOCIDAS.has(p.clave) && !CLAVES_OCULTAS.has(p.clave),
  )

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 22 }}>
      <p style={{ fontSize: '0.86rem', color: 'var(--fg-3)', margin: 0 }}>
        Ajustes generales del sistema. Cada cambio se guarda por separado y toma efecto de inmediato.
      </p>

      {SECCIONES.map((sec) => {
        const filas = sec.claves.map((meta) => ({ meta, param: conDefecto(meta) }))
        if (filas.length === 0) return null
        return (
          <Fragment key={sec.id}>
            {sec.id === 'geocoding' && (
              <SeccionCard seccion={SECCION_CONTORNO}>
                <div style={{ padding: '13px 16px', borderTop: '1px solid var(--border-primary)' }}>
                  <ContornoMunicipio destino={{ modo: 'config' }}
                                     onGuardado={() => qc.invalidateQueries({ queryKey: ['config', 'general'] })} />
                </div>
              </SeccionCard>
            )}
            <SeccionCard seccion={sec}>
              {sec.id === 'geocoding' ? <ZonaBusqueda filas={filas} /> : filas.map(({ meta, param }) => (
                <ParamRow key={meta.clave} meta={meta} param={param} />
              ))}
            </SeccionCard>
          </Fragment>
        )
      })}

      {otras.length > 0 && (
        <SeccionCard
          seccion={{
            id: 'otros',
            titulo: 'Otros parámetros',
            descripcion: 'Claves de sistema no clasificadas. Editar con cuidado.',
            icon: Settings2,
            claves: [],
          }}
        >
          {otras.map((param) => (
            <ParamRow
              key={param.clave}
              meta={{
                clave: param.clave,
                label: param.clave,
                ayuda: param.descripcion || '',
                control: param.tipo === 'boolean' ? 'toggle' : param.tipo === 'integer' ? 'number' : 'text',
              }}
              param={param}
            />
          ))}
        </SeccionCard>
      )}
    </div>
  )
}

// Los tres campos de la zona se editan y se guardan juntos, con la validación de lib/zonaBusqueda
// (prueba de cierre de F4+F5, 2026-10-28: «lat, lon» pegado en la latitud se guardaba y el buscador
// de direcciones dejaba de andar sin aviso).
function ZonaBusqueda({ filas }: { filas: { meta: ParamMeta; param: ConfigParam }[] }) {
  const mut = useActualizarConfigParam()
  const remotos = Object.fromEntries(filas.map(({ param }) => [param.clave, param.valor ?? '']))
  const clave = filas.map(({ param }) => `${param.id_config}:${param.valor}`).join('|')
  const [valores, setValores] = useState<Record<string, string>>(remotos)
  const [estado, setEstado] = useState<'idle' | 'guardando' | 'ok' | { error: string }>('idle')

  // Al cambiar lo guardado (refetch después de guardar), se vuelve a partir de lo que hay en la base.
  useEffect(() => { setValores(remotos) }, [clave]) // eslint-disable-line react-hooks/exhaustive-deps

  const cambiar = (c: string, v: string) => {
    const par = c !== 'geo_bbox_delta_grados' ? parLatLon(v) : null
    setValores((prev) => par
      ? { ...prev, geo_bbox_centro_lat: par[0], geo_bbox_centro_lon: par[1] }
      : { ...prev, [c]: v })
    setEstado('idle')
  }

  const errores = Object.fromEntries(filas.map(({ param }) => [param.clave, problemaZona(param.clave, valores[param.clave] ?? '')]))
  const hayError = Object.values(errores).some(Boolean)
  const sucias = filas.filter(({ param }) => normalizarNumero(valores[param.clave] ?? '') !== (param.valor ?? '').trim())
  const vacias = filas.filter(({ param }) => normalizarNumero(valores[param.clave] ?? '') === '').map(({ meta }) => meta.label.toLowerCase())

  const guardar = async () => {
    if (hayError || sucias.length === 0 || estado === 'guardando') return
    setEstado('guardando')
    try {
      for (const { param } of sucias) {
        await mut.mutateAsync({ id_config: param.id_config, valor: normalizarNumero(valores[param.clave] ?? ''),
          clave: param.clave, tipo: param.tipo })
      }
      setEstado('ok')
    } catch (e) {
      setEstado({ error: (e as Error).message })
    }
  }

  return (
    <div data-zona-busqueda>
      {filas.map(({ meta, param }) => {
        const error = errores[param.clave]
        const sucia = sucias.some((s) => s.param.clave === param.clave)
        return (
          <div key={meta.clave} style={{ display: 'flex', alignItems: 'center', gap: 16, padding: '13px 16px',
            borderTop: '1px solid var(--border-primary)' }}>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontWeight: 600, fontSize: '0.9rem', color: 'var(--fg-1)' }}>{meta.label}</div>
              <div style={{ fontSize: '0.78rem', color: 'var(--fg-3)', marginTop: 3, lineHeight: 1.45 }}>{meta.ayuda}</div>
              <code style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--fg-3)', opacity: 0.7 }}>
                {param.clave}
              </code>
            </div>
            <div style={{ flexShrink: 0, display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 4 }}>
              <input
                value={valores[param.clave] ?? ''}
                placeholder="—"
                aria-invalid={!!error}
                disabled={estado === 'guardando'}
                onChange={(e) => cambiar(param.clave, e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') void guardar() }}
                style={{ ...inputBase, width: 220, fontFamily: 'var(--font-mono)',
                  borderColor: error ? 'var(--color-error)' : sucia ? 'var(--zaris-orange)' : 'var(--border-primary)' }}
              />
              {error && <span role="alert" style={{ fontSize: '0.74rem', color: 'var(--color-error)' }}>{error}</span>}
            </div>
          </div>
        )
      })}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 12, padding: '12px 16px',
        borderTop: '1px solid var(--border-primary)', flexWrap: 'wrap' }}>
        {vacias.length > 0 && !hayError && (
          <span style={{ fontSize: '0.78rem', color: 'var(--fg-3)', marginRight: 'auto' }}>
            Falta {vacias.join(', ')}: el buscador de direcciones no funciona hasta completar los tres.
          </span>
        )}
        {estado === 'ok' && sucias.length === 0 && (
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'var(--color-success)', fontSize: '0.78rem' }}>
            <Check size={14} /> Guardado
          </span>
        )}
        {typeof estado === 'object' && (
          <span role="alert" style={{ fontSize: '0.78rem', color: 'var(--color-error)' }}>No se guardó: {estado.error}</span>
        )}
        <button type="button" onClick={() => void guardar()} disabled={hayError || sucias.length === 0 || estado === 'guardando'}
          style={{ ...inputBase, cursor: hayError || sucias.length === 0 ? 'default' : 'pointer', fontWeight: 600,
            background: hayError || sucias.length === 0 ? 'var(--surface-300)' : 'var(--zaris-orange)',
            color: hayError || sucias.length === 0 ? 'var(--fg-3)' : '#fff', border: 'none' }}>
          {estado === 'guardando' ? 'Guardando…' : 'Guardar zona'}
        </button>
      </div>
    </div>
  )
}

function SeccionCard({ seccion, children }: { seccion: Seccion; children: React.ReactNode }) {
  const Icon = seccion.icon
  return (
    <section style={{
      background: 'var(--surface-100)',
      border: '1px solid var(--border-primary)',
      borderRadius: 12,
      overflow: 'hidden',
    }}>
      <header style={{
        display: 'flex', alignItems: 'flex-start', gap: 12,
        padding: '14px 16px',
        borderBottom: '1px solid var(--border-primary)',
        background: 'var(--surface-200)',
      }}>
        <div style={{
          width: 34, height: 34, flexShrink: 0,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          background: 'rgba(245, 78, 0, 0.08)', borderRadius: 8,
        }}>
          <Icon size={18} strokeWidth={1.5} color="var(--zaris-orange)" />
        </div>
        <div>
          <div style={{ fontFamily: 'var(--font-display)', fontWeight: 600, fontSize: '0.98rem', color: 'var(--fg-1)' }}>
            {seccion.titulo}
          </div>
          <div style={{ fontSize: '0.8rem', color: 'var(--fg-3)', marginTop: 2 }}>
            {seccion.descripcion}
          </div>
        </div>
      </header>
      <div>{children}</div>
    </section>
  )
}

function ParamRow({ meta, param }: { meta: ParamMeta; param: ConfigParam }) {
  const mut = useActualizarConfigParam()
  const [valor, setValor] = useState(param.valor)
  const [savedFlash, setSavedFlash] = useState(false)

  // Si el dato remoto cambia (otra edición / refetch), re-sincronizar salvo que
  // el usuario tenga cambios sin guardar.
  useEffect(() => {
    setValor(param.valor)
  }, [param.valor])

  const dirty = valor !== param.valor
  const esBool = meta.control === 'toggle'
  const boolOn = String(param.valor).trim().toLowerCase() === 'true'

  const guardar = (nuevo: string) => {
    mut.mutate(
      { id_config: param.id_config, valor: nuevo, clave: param.clave, tipo: param.tipo },
      { onSuccess: () => { setSavedFlash(true); setTimeout(() => setSavedFlash(false), 1500) } },
    )
  }

  const guardarTexto = () => { if (dirty) guardar(valor.trim()) }

  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 16,
      padding: '13px 16px',
      borderTop: '1px solid var(--border-primary)',
    }}>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontWeight: 600, fontSize: '0.9rem', color: 'var(--fg-1)' }}>{meta.label}</div>
        <div style={{ fontSize: '0.78rem', color: 'var(--fg-3)', marginTop: 3, lineHeight: 1.45 }}>{meta.ayuda}</div>
        <code style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--fg-3)', opacity: 0.7 }}>
          {param.clave}
        </code>
        {param.id_config === 0 && (
          <div data-sin-cargar style={{ fontSize: '0.74rem', color: 'var(--fg-3)', marginTop: 2 }}>
            No está cargada: vale el valor por defecto. Se crea al guardarla.
          </div>
        )}
      </div>

      <div style={{ flexShrink: 0, display: 'flex', alignItems: 'center', gap: 10 }}>
        {savedFlash && (
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'var(--color-success)', fontSize: '0.76rem' }}>
            <Check size={14} /> Guardado
          </span>
        )}
        {mut.isPending && <Loader2 size={14} className="spin" color="var(--fg-3)" />}
        {mut.isError && (
          <span role="alert" style={{ fontSize: '0.76rem', color: 'var(--color-error)', maxWidth: 220 }}>
            No se guardó: {mut.error.message}
          </span>
        )}

        {esBool ? (
          <Toggle
            on={boolOn}
            disabled={mut.isPending}
            onChange={(next) => guardar(next ? 'true' : 'false')}
          />
        ) : meta.control === 'color' ? (
          <ColorField
            value={valor}
            onChange={setValor}
            onCommit={guardarTexto}
            disabled={mut.isPending}
            dirty={dirty}
          />
        ) : meta.control === 'number' ? (
          <NumberField
            value={valor}
            sufijo={meta.sufijo}
            onChange={setValor}
            onCommit={guardarTexto}
            disabled={mut.isPending}
            dirty={dirty}
          />
        ) : (
          <TextField
            value={valor}
            onChange={setValor}
            onCommit={guardarTexto}
            disabled={mut.isPending}
            dirty={dirty}
          />
        )}
      </div>
    </div>
  )
}

function Toggle({ on, onChange, disabled }: { on: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      disabled={disabled}
      onClick={() => onChange(!on)}
      style={{
        position: 'relative', width: 46, height: 26, borderRadius: 13,
        border: 'none', cursor: disabled ? 'default' : 'pointer',
        background: on ? 'var(--zaris-orange)' : 'var(--border-medium)',
        transition: 'background 150ms ease', flexShrink: 0,
        opacity: disabled ? 0.6 : 1,
      }}
    >
      <span style={{
        position: 'absolute', top: 3, left: on ? 23 : 3,
        width: 20, height: 20, borderRadius: '50%', background: '#fff',
        transition: 'left 150ms ease', boxShadow: '0 1px 3px rgba(0,0,0,.25)',
      }} />
    </button>
  )
}

const inputBase: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.86rem',
  padding: '7px 10px', borderRadius: 8,
  border: '1px solid var(--border-primary)', background: 'var(--surface-100)',
  color: 'var(--fg-1)', outline: 'none',
}

function commitKeys(e: React.KeyboardEvent) {
  if (e.key === 'Enter') { (e.target as HTMLInputElement).blur() }
}

function TextField({ value, onChange, onCommit, disabled, dirty }: {
  value: string; onChange: (v: string) => void; onCommit: () => void; disabled?: boolean; dirty: boolean
}) {
  return (
    <input
      value={value}
      disabled={disabled}
      placeholder="—"
      onChange={(e) => onChange(e.target.value)}
      onBlur={onCommit}
      onKeyDown={(e) => commitKeys(e)}
      style={{ ...inputBase, width: 220, borderColor: dirty ? 'var(--zaris-orange)' : 'var(--border-primary)' }}
    />
  )
}

function NumberField({ value, sufijo, onChange, onCommit, disabled, dirty }: {
  value: string; sufijo?: string; onChange: (v: string) => void; onCommit: () => void; disabled?: boolean; dirty: boolean
}) {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
      <input
        type="number"
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        onBlur={onCommit}
        onKeyDown={(e) => commitKeys(e)}
        style={{ ...inputBase, width: 90, borderColor: dirty ? 'var(--zaris-orange)' : 'var(--border-primary)' }}
      />
      {sufijo && <span style={{ fontSize: '0.8rem', color: 'var(--fg-3)' }}>{sufijo}</span>}
    </span>
  )
}

function ColorField({ value, onChange, onCommit, disabled, dirty }: {
  value: string; onChange: (v: string) => void; onCommit: () => void; disabled?: boolean; dirty: boolean
}) {
  const hexValido = /^#[0-9a-fA-F]{6}$/.test(value)
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
      <input
        type="color"
        value={hexValido ? value : '#000000'}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        onBlur={onCommit}
        style={{
          width: 34, height: 30, padding: 0, border: '1px solid var(--border-primary)',
          borderRadius: 6, background: 'transparent', cursor: disabled ? 'default' : 'pointer',
        }}
        title={value || 'Sin color'}
      />
      <input
        value={value}
        disabled={disabled}
        placeholder="#RRGGBB"
        onChange={(e) => onChange(e.target.value)}
        onBlur={onCommit}
        onKeyDown={(e) => commitKeys(e)}
        style={{ ...inputBase, width: 110, fontFamily: 'var(--font-mono)', fontSize: '0.8rem',
          borderColor: dirty ? 'var(--zaris-orange)' : 'var(--border-primary)' }}
      />
    </span>
  )
}
