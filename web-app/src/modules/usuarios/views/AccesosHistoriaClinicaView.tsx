import { useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api } from '../../../lib/api'
import { AvisoBuscar, useBusquedaDiferida } from '../../../ui/busqueda'
import { ThOrden, useOrden } from '../../../ui/orden'
import { Button, EmptyState, Skeleton } from '../../../ui'
import { CiudadanoSearch } from '../../agenda/components/CiudadanoSearch'
import { EntitySelect } from '../../tramites/components/EntitySelect'

// «Accesos a historias clínicas» (spec 2026-12-11-accesos-historia-clinica-design.md): quién consultó cada
// historia clínica del municipio. Solo lectura y solo el administrador (decisión de César). No muestra
// contenido clínico: solo que hubo un acceso.

const LIMITE = 200

const RESULTADOS: Record<string, string> = {
  ok: 'Vio la historia',
  denegado: 'Acceso denegado',
  inexistente: 'Paciente inexistente',
}

const CONTEXTOS: Record<string, string> = {
  consulta: 'Consultas',
  turno: 'Detalle de turno',
  guardia: 'Guardia',
  mesa: 'Mesa del día',
  otro: 'Otro',
}

// Por qué el control dejó pasar o no (services/historia_clinica.py::permiso_historia_clinica).
const MOTIVOS: Record<string, string> = {
  admin: 'Administrador',
  admin_sin_config: 'Administrador (sin la gestión Salud configurada)',
  salud: 'Gestión Salud',
  super_admin: 'Super administrador',
  requiere_motivo: 'Super administrador sin motivo declarado',
  nivel: 'Nivel Consultor: no accede',
  fuera_salud: 'Fuera de la gestión Salud',
  sin_config: 'Falta configurar la gestión Salud',
  sin_agente: 'Usuario sin agente vinculado',
  sin_subarea: 'Agente sin subárea activa',
}

interface AccesoHC {
  id_historia_clinica_acceso: number
  fecha_hora: string
  id_usuario: number
  usuario: string | null
  id_ciudadano: number
  paciente: string | null
  documento: string | null
  origen: string
  contexto: string
  resultado: string
  motivo: string
  n_registros: number | null
  ip: string | null
  user_agent: string | null
}

type Campo = 'fecha' | 'usuario' | 'paciente' | 'resultado'
interface Filtros {
  desde: string
  hasta: string
  resultado: string
  idUsuario: number | null
  idCiudadano: number | null
}

export function AccesosHistoriaClinicaView() {
  const { borrador, setBorrador, aplicado, buscar, buscado, version } = useBusquedaDiferida<Filtros>({
    desde: '', hasta: '', resultado: '', idUsuario: null, idCiudadano: null,
  })
  const [paciente, setPaciente] = useState<string | null>(null)
  const [claveBuscador, setClaveBuscador] = useState(0)
  const { orden, alternar } = useOrden<Campo>()
  const q = useQuery({
    queryKey: ['auditoria', 'accesos-historia-clinica', aplicado, orden, version],
    queryFn: () => api.getWithHeaders<AccesoHC[]>('/api/v1/auditoria/accesos-historia-clinica', {
      params: {
        desde: aplicado?.desde || null, hasta: aplicado?.hasta || null, resultado: aplicado?.resultado || null,
        id_usuario: aplicado?.idUsuario ?? null, id_ciudadano: aplicado?.idCiudadano ?? null,
        orden: orden?.campo ?? null, dir: orden?.dir ?? null, limit: LIMITE,
      },
    }),
    enabled: buscado,
    placeholderData: keepPreviousData,
  })
  const filas = q.data?.data ?? []
  const total = Number(q.data?.headers.get('X-Total-Count') ?? filas.length)

  const quitarPaciente = () => {
    setPaciente(null)
    setBorrador((b) => ({ ...b, idCiudadano: null }))
    setClaveBuscador((k) => k + 1)
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <p style={{ margin: 0, fontSize: 13, color: 'var(--fg-2)' }}>
        Cada vez que alguien abre una historia clínica queda registrado, también cuando el sistema se lo niega.
        Acá se ve quién la pidió, cuándo, desde dónde y con qué resultado. No se muestra el contenido clínico.
      </p>
      <form onSubmit={(e) => { e.preventDefault(); buscar() }} style={barra}>
        <label style={campo}>Desde
          <input type="date" value={borrador.desde} onChange={(e) => setBorrador((b) => ({ ...b, desde: e.target.value }))} style={input} />
        </label>
        <label style={campo}>Hasta
          <input type="date" value={borrador.hasta} onChange={(e) => setBorrador((b) => ({ ...b, hasta: e.target.value }))} style={input} />
        </label>
        <label style={campo}>Resultado
          <select value={borrador.resultado} onChange={(e) => setBorrador((b) => ({ ...b, resultado: e.target.value }))} style={input}>
            <option value="">Todos</option>
            {Object.entries(RESULTADOS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <div style={{ ...campo, minWidth: 220 }} data-filtro-usuario>Usuario
          <EntitySelect
            endpoint="/api/v1/buc/usuarios/buscar"
            idField="id_usuario"
            labelField="nombre"
            value={borrador.idUsuario}
            onChange={(id) => setBorrador((b) => ({ ...b, idUsuario: id }))}
            placeholder="Nombre de la cuenta…"
          />
        </div>
        <div style={{ ...campo, minWidth: 260 }} data-filtro-paciente>Paciente
          {paciente ? (
            <div style={{ display: 'flex', gap: 8, alignItems: 'center', textTransform: 'none', letterSpacing: 'normal' }}>
              <span style={{ fontSize: 13, fontWeight: 400, color: 'var(--fg-1)' }}>{paciente}</span>
              <Button type="button" variant="ghost" onClick={quitarPaciente}>Quitar</Button>
            </div>
          ) : (
            <div style={{ textTransform: 'none', letterSpacing: 'normal', fontWeight: 400 }}>
              <CiudadanoSearch
                key={claveBuscador}
                permitirNuevo={false}
                placeholder="DNI o apellido…"
                onSelect={(c) => {
                  setPaciente([c.apellido, c.nombre].filter(Boolean).join(', ') + (c.doc_nro ? ` (${c.doc_nro})` : ''))
                  setBorrador((b) => ({ ...b, idCiudadano: c.id_ciudadano }))
                }}
              />
            </div>
          )}
        </div>
        <Button variant="primary" type="submit">Buscar</Button>
      </form>

      {!buscado ? <AvisoBuscar /> : q.isLoading ? <Skeleton height={140} /> : q.isError ? (
        <EmptyState title="No se pudo cargar el registro" description={q.error.message} />
      ) : filas.length === 0 ? (
        <EmptyState title="Sin accesos a historias clínicas" description="No hay registros con esos filtros." />
      ) : (
        <>
          {total > filas.length && (
            <div style={{ fontSize: 12, color: 'var(--fg-3)' }}>
              Se muestran los primeros {filas.length} de {total}: acotá por fecha, usuario, paciente o resultado.
            </div>
          )}
          <div style={{ overflowX: 'auto' }}>
            <table style={tabla} data-accesos-hc>
              <thead>
                <tr>
                  <ThOrden campo="fecha" orden={orden} onOrdenar={alternar} style={th}>Fecha y hora</ThOrden>
                  <ThOrden campo="usuario" orden={orden} onOrdenar={alternar} style={th}>Usuario</ThOrden>
                  <ThOrden campo="paciente" orden={orden} onOrdenar={alternar} style={th}>Paciente</ThOrden>
                  <th style={th}>Dónde</th>
                  <ThOrden campo="resultado" orden={orden} onOrdenar={alternar} style={th}>Resultado</ThOrden>
                  <th style={{ ...th, textAlign: 'right' }}>Registros</th>
                  <th style={th}>IP</th>
                </tr>
              </thead>
              <tbody>
                {filas.map((a) => (
                  <tr key={a.id_historia_clinica_acceso}>
                    <td style={{ ...td, fontFamily: 'var(--font-mono)', whiteSpace: 'nowrap' }}>
                      {new Date(a.fecha_hora).toLocaleString('es-AR', { dateStyle: 'short', timeStyle: 'medium' })}
                    </td>
                    <td style={td}>
                      {a.usuario ?? `Usuario #${a.id_usuario}`}
                      {a.motivo === 'super_admin' && (
                        <div style={nota}>
                          Super administrador: el motivo que declaró está en «Registro del super administrador».
                        </div>
                      )}
                    </td>
                    <td style={td}>
                      {a.paciente ?? <span style={{ color: 'var(--fg-3)' }}>Paciente inexistente (#{a.id_ciudadano})</span>}
                      {a.documento && <div style={nota}>{a.documento}</div>}
                    </td>
                    <td style={td}>
                      {CONTEXTOS[a.contexto] ?? a.contexto}
                      {a.origen === 'export' && <div style={nota}>Exportó a PDF</div>}
                    </td>
                    <td style={td}>
                      <span style={{ color: a.resultado === 'ok' ? 'var(--fg-1)' : 'var(--color-error)', fontWeight: 500 }}>
                        {RESULTADOS[a.resultado] ?? a.resultado}
                      </span>
                      <div style={nota}>{MOTIVOS[a.motivo] ?? a.motivo}</div>
                    </td>
                    <td style={{ ...td, textAlign: 'right', fontFamily: 'var(--font-mono)' }}>{a.n_registros ?? '—'}</td>
                    <td style={{ ...td, fontFamily: 'var(--font-mono)', fontSize: 12 }} title={a.user_agent ?? undefined}>
                      {a.ip ?? '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}

const barra: React.CSSProperties = { display: 'flex', alignItems: 'flex-end', gap: 12, flexWrap: 'wrap' }
const campo: React.CSSProperties = {
  display: 'flex', flexDirection: 'column', gap: 4, fontSize: 11, fontWeight: 600, textTransform: 'uppercase',
  letterSpacing: '0.04em', color: 'var(--fg-3)',
}
const input: React.CSSProperties = {
  fontFamily: 'inherit', fontSize: 13, color: 'var(--fg-1)', background: 'var(--surface-100)',
  border: '1px solid var(--border-medium)', borderRadius: 'var(--radius-md)', padding: '6px 10px',
  textTransform: 'none', letterSpacing: 'normal', fontWeight: 400,
}
const tabla: React.CSSProperties = { width: '100%', borderCollapse: 'collapse', fontSize: 13 }
const th: React.CSSProperties = {
  textAlign: 'left', padding: '8px 10px', borderBottom: '1px solid var(--border-medium)', color: 'var(--fg-3)',
  fontFamily: 'var(--font-display)', fontSize: 11, textTransform: 'uppercase', letterSpacing: '0.04em',
}
const td: React.CSSProperties = {
  padding: '8px 10px', borderBottom: '1px solid var(--border-primary)', color: 'var(--fg-1)', verticalAlign: 'top',
}
const nota: React.CSSProperties = { fontSize: 12, color: 'var(--fg-3)', marginTop: 2 }
