import { useState } from 'react'
import { Button, Input } from '../../../../ui'
import { useCrearTipo, useSubareasCatalogo } from '../hooks'
import type { SubareaCatalogoItem } from '../api'
import { ModalShell, label, requiredMark, errorMsg, formRow } from './_modalShell'
import { CasillasPortal } from '../components/CasillasPortal'
import { ofrecerTrasCambioIniciadores } from '../portalVecino'
import type { IniciadorTipo } from '../../types'

const INICIADORES: IniciadorTipo[] = ['ciudadano', 'empresa', 'area_interna']

export function NuevoTipoModal({
  onCerrar, onCreado,
}: {
  onCerrar: () => void
  onCreado: (idTipo: number) => void
}) {
  const [codigo, setCodigo] = useState('')
  const [nombre, setNombre] = useState('')
  const [prefijo, setPrefijo] = useState('')
  const [descripcion, setDescripcion] = useState('')
  const [iniciadores, setIniciadores] = useState<IniciadorTipo[]>(['ciudadano'])
  const [permiteRep, setPermiteRep] = useState(false)
  const [nuncaDepurar, setNuncaDepurar] = useState(false)
  const [ofrecer, setOfrecer] = useState(false)
  const [exigeIdentidad, setExigeIdentidad] = useState(false)
  const [exigeRep, setExigeRep] = useState(false)
  const [slaDias, setSlaDias] = useState(0)
  const [largoCorr, setLargoCorr] = useState(4)
  const [idSubarea, setIdSubarea] = useState(0)
  const [error, setError] = useState('')
  const subareas = useSubareasCatalogo()

  // Agrupadas por área: el catálogo se ordena área → subárea → tipo (mig 104).
  const porArea = new Map<string, SubareaCatalogoItem[]>()
  for (const sa of subareas.data ?? []) {
    const area = sa.area_nombre ?? 'Sin área'
    const lista = porArea.get(area) ?? []
    lista.push(sa)
    porArea.set(area, lista)
  }
  const agrupadasPorArea = [...porArea.entries()].sort(([a], [b]) => a.localeCompare(b, 'es'))

  const crear = useCrearTipo()

  function toggleIni(i: IniciadorTipo) {
    const nuevos = iniciadores.includes(i) ? iniciadores.filter((x) => x !== i) : [...iniciadores, i]
    setIniciadores(nuevos)
    setOfrecer((o) => ofrecerTrasCambioIniciadores(nuevos, o))
  }

  async function handleGuardar() {
    setError('')
    if (!codigo.trim()) { setError('Código obligatorio'); return }
    if (!/^[a-z][a-z0-9-]{0,49}$/.test(codigo.trim())) {
      setError('Código debe ser kebab-case (a-z, 0-9, guiones), empezar con letra')
      return
    }
    if (!nombre.trim()) { setError('Nombre obligatorio'); return }
    if (!prefijo.trim()) { setError('Prefijo obligatorio'); return }
    if (!/^[A-Z0-9]{1,20}$/.test(prefijo.trim())) {
      setError('Prefijo: MAYÚSCULAS y números, máx 20')
      return
    }
    if (iniciadores.length === 0) { setError('Al menos un iniciador'); return }
    try {
      const res = await crear.mutateAsync({
        codigo: codigo.trim(),
        nombre: nombre.trim(),
        prefijo: prefijo.trim(),
        descripcion: descripcion.trim() || null,
        iniciadores_permitidos: iniciadores,
        permite_representante: permiteRep,
        retencion_nunca_depurar: nuncaDepurar,
        ofrecer_al_vecino: ofrecer,
        exige_identidad_validada: exigeIdentidad,
        exige_representacion_validada: exigeRep,
        sla_dias: slaDias > 0 ? slaDias : null,
        id_subarea: idSubarea > 0 ? idSubarea : null,  // mig 104
        largo_correlativo: largoCorr,
      })
      onCreado(res.id_tipo_tramite)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Error al crear')
    }
  }

  return (
    <ModalShell titulo="Nuevo tipo de trámite" onCerrar={onCerrar} ancho={560}>
      <p style={{ margin: '0 0 16px', fontSize: 13, color: 'var(--fg-2)' }}>
        Se creará el tipo con una versión <strong>v1 en borrador</strong>. Después podrás
        agregar estados, transiciones y campos antes de publicarla.
      </p>

      <div style={formRow}>
        <label style={label}>Código <span style={requiredMark}>*</span></label>
        <Input value={codigo} onChange={(e) => setCodigo(e.target.value.toLowerCase())} placeholder="poda-arbol" />
        <p style={{ fontSize: 11, color: 'var(--fg-3)', margin: '4px 0 0' }}>
          Identificador único. Kebab-case (a-z, 0-9, guiones).
        </p>
      </div>

      <div style={formRow}>
        <label style={label}>Nombre <span style={requiredMark}>*</span></label>
        <Input value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Poda de árbol" />
      </div>

      <div style={formRow}>
        <label style={label}>Prefijo numerador <span style={requiredMark}>*</span></label>
        <Input value={prefijo} onChange={(e) => setPrefijo(e.target.value.toUpperCase())} placeholder="POD" style={{ width: 200, fontFamily: 'var(--font-mono)' }} />
        <p style={{ fontSize: 11, color: 'var(--fg-3)', margin: '4px 0 0' }}>
          Ej: POD → expedientes "POD-LPL-2026-0001"
        </p>
      </div>

      <div style={formRow}>
        <label style={label}>Iniciadores permitidos <span style={requiredMark}>*</span></label>
        <div style={{ display: 'flex', gap: 8 }}>
          {INICIADORES.map((i) => (
            <label key={i} style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 13, cursor: 'pointer', padding: '6px 10px', background: iniciadores.includes(i) ? 'var(--zaris-orange)' : 'var(--surface-300)', color: iniciadores.includes(i) ? 'white' : 'var(--fg-2)', borderRadius: 4 }}>
              <input type="checkbox" checked={iniciadores.includes(i)} onChange={() => toggleIni(i)} style={{ display: 'none' }} />
              {i}
            </label>
          ))}
        </div>
      </div>

      <div style={formRow}>
        <label style={label}>Gestión responsable</label>
        <select
          value={idSubarea}
          onChange={(e) => setIdSubarea(Number(e.target.value))}
          style={{
            width: '100%', padding: '8px 10px', fontSize: 14,
            fontFamily: 'inherit', color: 'var(--fg-1)',
            background: 'var(--surface-100)',
            border: '1px solid var(--border-medium)', borderRadius: 6,
          }}
        >
          <option value={0}>— Sin asignar —</option>
          {agrupadasPorArea.map(([area, items]) => (
            <optgroup key={area} label={area}>
              {items.map((sa) => (
                <option key={sa.id_subarea} value={sa.id_subarea}>{sa.nombre}</option>
              ))}
            </optgroup>
          ))}
        </select>
        <p style={{ fontSize: 11, color: 'var(--fg-3)', margin: '4px 0 0' }}>
          Quién tramita este tipo. El área sale de la subárea. Se puede cambiar después.
        </p>
      </div>

      <div style={{ display: 'flex', gap: 12, marginBottom: 12 }}>
        <div style={{ width: 160 }}>
          <label style={label}>Largo correlativo</label>
          <Input type="number" min={1} max={8} value={largoCorr} onChange={(e) => setLargoCorr(Number(e.target.value) || 4)} />
        </div>
      </div>

      <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 14, cursor: 'pointer', marginBottom: 12 }}>
        <input type="checkbox" checked={permiteRep} onChange={(e) => setPermiteRep(e.target.checked)} />
        Permitir representante (ciudadano apoderado)
      </label>

      <CasillasPortal
        iniciadores={iniciadores}
        ofrecer={ofrecer} onOfrecer={setOfrecer}
        exige={exigeIdentidad} onExige={setExigeIdentidad}
        exigeRep={exigeRep} onExigeRep={setExigeRep}
      />

      <label style={{ display: 'flex', alignItems: 'flex-start', gap: 6, fontSize: 14, cursor: 'pointer', marginBottom: 4 }}>
        <input type="checkbox" checked={nuncaDepurar} onChange={(e) => setNuncaDepurar(e.target.checked)} style={{ marginTop: 3 }} />
        Nunca depurar adjuntos de este tipo
      </label>
      <p style={{ fontSize: 11, color: 'var(--fg-3)', margin: '0 0 12px 24px' }}>
        Conserva los archivos indefinidamente (excepción a la política de retención por antigüedad).
        Recomendado para Habilitaciones u otros trámites con valor permanente.
      </p>

      <div style={{ width: 220, marginBottom: 12 }}>
        <label style={label}>SLA del trámite (días)</label>
        <Input type="number" min={0} value={slaDias} onChange={(e) => setSlaDias(Math.max(0, Number(e.target.value) || 0))} />
        <p style={{ fontSize: 11, color: 'var(--fg-3)', margin: '4px 0 0' }}>
          Plazo esperado de resolución. 0 = usa el valor global (Config → Sistema). Vencido el SLA,
          en los estados que esperan al vecino arrancan los avisos de desistimiento.
        </p>
      </div>

      <div style={formRow}>
        <label style={label}>Descripción</label>
        <textarea value={descripcion} onChange={(e) => setDescripcion(e.target.value)} rows={2} style={textarea} />
      </div>

      {error && <p style={errorMsg}>{error}</p>}

      <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 12 }}>
        <Button onClick={onCerrar}>Cancelar</Button>
        <Button variant="accent" onClick={handleGuardar} disabled={crear.isPending}>
          {crear.isPending ? 'Creando…' : 'Crear tipo'}
        </Button>
      </div>
    </ModalShell>
  )
}

const textarea: React.CSSProperties = {
  width: '100%', padding: '8px 10px', borderRadius: 'var(--radius-md)',
  border: '1px solid var(--border-medium)', fontSize: 14,
  fontFamily: 'inherit', color: 'var(--fg-1)', background: 'var(--surface-100)',
  resize: 'vertical',
}
