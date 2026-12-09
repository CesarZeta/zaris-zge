import { useMemo } from 'react'
import { labelPeriodo } from './FiltrosGlobales'
import {
  LABEL_CANAL_TR, LABEL_INICIADOR, LABEL_SITUACION, SITUACIONES, useTrTipos,
  type CanalTr, type FiltrosTr, type GestionCatalogo, type IniciadorTr, type SituacionTr,
} from '../lib/tramites'

// Panel «Filtrado de análisis» de los tableros de trámites: mismo look y misma lógica de período
// que FiltrosEjecutivo (chips de año, tildes de meses, rango manual, contraíble). Operativo: la
// GESTIÓN es el selector principal + tipo, iniciador, canal y situación. Ejecutivo: área + gestión
// + iniciador (la composición se ve en los gráficos, como en el Ejecutivo de reclamos).
const TODOS_LOS_MESES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]

export function FiltrosTramites({
  variante, filtros, onChange, defecto, gestiones, permiteTodas, colapsado, onColapsar,
}: {
  variante: 'operativo' | 'ejecutivo' | 'kpi'
  filtros: FiltrosTr
  onChange: (f: FiltrosTr) => void
  /** Al que vuelve «Limpiar filtros». */
  defecto: FiltrosTr
  gestiones: GestionCatalogo[]
  /** Administrador o jerárquico: puede elegir «Todas». */
  permiteTodas: boolean
  colapsado: boolean
  onColapsar: (v: boolean) => void
}) {
  const set = (patch: Partial<FiltrosTr>) => onChange({ ...filtros, ...patch })
  // Ejecutivo y KPI: área + gestión (el KPI no tiene iniciador: es de la gestión entera).
  const conArea = variante !== 'operativo'
  const tipos = useTrTipos(variante === 'operativo' ? filtros.id_subarea : undefined)
  const anioActual = new Date().getFullYear()
  const anios = [anioActual - 2, anioActual - 1, anioActual]
  const meses = filtros.meses ?? []
  const anioCompleto = meses.length === 12

  const areas = useMemo(() => {
    const m = new Map<number, string>()
    gestiones.forEach((g) => { if (g.id_area != null) m.set(g.id_area, g.area ?? '—') })
    return [...m].map(([id_area, nombre]) => ({ id_area, nombre }))
  }, [gestiones])
  const gestionesVisibles = conArea && filtros.id_area
    ? gestiones.filter((g) => g.id_area === filtros.id_area) : gestiones
  const porArea = useMemo(() => {
    const out = new Map<string, GestionCatalogo[]>()
    gestionesVisibles.forEach((g) => out.set(g.area ?? 'Sin área', [...(out.get(g.area ?? 'Sin área') ?? []), g]))
    return [...out]
  }, [gestionesVisibles])

  const elegirAnio = (y: number) =>
    set(filtros.anio === y ? { anio: undefined, desde: undefined, hasta: undefined } : { anio: y, desde: undefined, hasta: undefined })
  const toggleMes = (m: number) => {
    const nuevo = meses.includes(m) ? meses.filter((x) => x !== m) : [...meses, m].sort((a, b) => a - b)
    set({ meses: nuevo.length ? nuevo : undefined, anio: filtros.anio ?? anioActual, desde: undefined, hasta: undefined })
  }
  const toggleAnioCompleto = () =>
    set(anioCompleto ? { meses: undefined } : { meses: TODOS_LOS_MESES, anio: filtros.anio ?? anioActual, desde: undefined, hasta: undefined })
  const setRango = (patch: { desde?: string; hasta?: string }) => set({ ...patch, anio: undefined, meses: undefined })

  const hayFiltros = JSON.stringify(limpio(filtros)) !== JSON.stringify(limpio(defecto))
  const nombreGestion = filtros.id_subarea ? gestiones.find((g) => g.id_subarea === filtros.id_subarea)?.subarea : 'Todas las gestiones'
  const nombreTipo = filtros.id_tipo_tramite ? tipos.data?.find((t) => t.id_tipo_tramite === filtros.id_tipo_tramite)?.nombre : undefined
  const resumen = [
    conArea && filtros.id_area ? areas.find((a) => a.id_area === filtros.id_area)?.nombre : undefined,
    nombreGestion, nombreTipo, labelPeriodo(filtros) ?? 'todo el período',
    filtros.iniciador && LABEL_INICIADOR[filtros.iniciador], filtros.canal && LABEL_CANAL_TR[filtros.canal],
    filtros.situacion && LABEL_SITUACION[filtros.situacion],
  ].filter(Boolean).join(' · ')

  const selectGestion = (
    <div>
      <label style={labelStyle}>Gestión</label>
      <select
        value={filtros.id_subarea ?? ''}
        onChange={(e) => set({ id_subarea: e.target.value ? Number(e.target.value) : undefined, id_tipo_tramite: undefined })}
        style={variante === 'operativo'
          ? { ...inputStyle, minWidth: 250, fontWeight: 600, borderColor: 'var(--zaris-orange)', borderWidth: 2 }
          : { ...inputStyle, minWidth: 200 }}
      >
        {permiteTodas && <option value="">Todas las gestiones</option>}
        {porArea.map(([area, gs]) => (
          <optgroup key={area} label={area}>
            {gs.map((g) => <option key={g.id_subarea} value={g.id_subarea}>{g.subarea}</option>)}
          </optgroup>
        ))}
      </select>
    </div>
  )

  return (
    <div style={wrapStyle}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <h2 style={tituloStyle}>Filtrado de análisis</h2>
        {colapsado && (
          <span style={{ fontFamily: 'var(--font-display)', fontSize: '0.8rem', color: 'var(--fg-1)', flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={resumen}>
            {resumen}
          </span>
        )}
        <div style={{ marginLeft: 'auto', display: 'flex', gap: 8 }}>
          {hayFiltros && <button type="button" onClick={() => onChange(defecto)} style={btnOutlineStyle}>Limpiar filtros</button>}
          <button type="button" onClick={() => onColapsar(!colapsado)} style={btnOutlineStyle} aria-expanded={!colapsado}>
            {colapsado ? '▾ Mostrar filtros' : '▴ Ocultar filtros'}
          </button>
        </div>
      </div>

      {!colapsado && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, alignItems: 'flex-end' }}>
          {conArea && permiteTodas && (
            <div>
              <label style={labelStyle}>Área</label>
              <select value={filtros.id_area ?? ''} style={{ ...inputStyle, minWidth: 220, fontWeight: 600, borderColor: 'var(--zaris-orange)', borderWidth: 2 }}
                onChange={(e) => set({ id_area: e.target.value ? Number(e.target.value) : undefined, id_subarea: undefined })}>
                <option value="">Todas las áreas</option>
                {areas.map((a) => <option key={a.id_area} value={a.id_area}>{a.nombre}</option>)}
              </select>
            </div>
          )}
          {selectGestion}
          {variante === 'operativo' && (
            <div>
              <label style={labelStyle}>Tipo de trámite</label>
              <select value={filtros.id_tipo_tramite ?? ''} style={{ ...inputStyle, maxWidth: 260 }}
                onChange={(e) => set({ id_tipo_tramite: e.target.value ? Number(e.target.value) : undefined })}>
                <option value="">Todos</option>
                {(tipos.data ?? []).map((t) => <option key={t.id_tipo_tramite} value={t.id_tipo_tramite}>{t.nombre}</option>)}
              </select>
            </div>
          )}
          <div>
            <label style={labelStyle}>Año</label>
            <div style={chipsStyle}>
              {anios.map((y) => <button key={y} type="button" onClick={() => elegirAnio(y)} style={chipStyle(filtros.anio === y)}>{y}</button>)}
            </div>
          </div>
          <div>
            <label style={labelStyle}>Meses {filtros.anio ? `de ${filtros.anio}` : `(${anioActual})`}</label>
            <div style={{ ...chipsStyle, alignItems: 'center' }}>
              {TODOS_LOS_MESES.map((m) => (
                <button key={m} type="button" role="checkbox" aria-checked={meses.includes(m)} onClick={() => toggleMes(m)}
                  style={chipStyle(meses.includes(m))} title={meses.includes(m) ? 'Desmarcar mes' : 'Marcar mes'}>
                  {m}
                </button>
              ))}
              <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, marginLeft: 6, fontFamily: 'var(--font-display)', fontSize: '0.78rem', color: 'var(--fg-1)', cursor: 'pointer', fontWeight: 600 }}>
                <input type="checkbox" checked={anioCompleto} onChange={toggleAnioCompleto} />
                Seleccionar año completo
              </label>
            </div>
          </div>
          <div>
            <label style={labelStyle}>Desde</label>
            <input type="date" value={filtros.desde ?? ''} onChange={(e) => setRango({ desde: e.target.value || undefined, hasta: filtros.hasta })} style={inputStyle} />
          </div>
          <div>
            <label style={labelStyle}>Hasta</label>
            <input type="date" value={filtros.hasta ?? ''} onChange={(e) => setRango({ desde: filtros.desde, hasta: e.target.value || undefined })} style={inputStyle} />
          </div>
          {variante !== 'kpi' && <div>
            <label style={labelStyle}>Iniciador</label>
            <select value={filtros.iniciador ?? ''} style={inputStyle}
              onChange={(e) => set({ iniciador: (e.target.value || undefined) as IniciadorTr | undefined })}>
              <option value="">Todos</option>
              {Object.entries(LABEL_INICIADOR).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </div>}
          {variante === 'operativo' && (
            <>
              <div>
                <label style={labelStyle}>Canal</label>
                <select value={filtros.canal ?? ''} style={inputStyle}
                  onChange={(e) => set({ canal: (e.target.value || undefined) as CanalTr | undefined })}>
                  <option value="">Todos</option>
                  {Object.entries(LABEL_CANAL_TR).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </div>
              <div>
                <label style={labelStyle}>Situación</label>
                <select value={filtros.situacion ?? ''} style={inputStyle}
                  onChange={(e) => set({ situacion: (e.target.value || undefined) as SituacionTr | undefined })}>
                  <option value="">Todas</option>
                  {SITUACIONES.map((s) => <option key={s} value={s}>{LABEL_SITUACION[s]}</option>)}
                </select>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  )
}

// Para comparar filtros sin claves vacías.
function limpio(f: FiltrosTr) {
  return Object.fromEntries(Object.entries(f).filter(([, v]) => v !== undefined && v !== null && !(Array.isArray(v) && !v.length)))
}

// Mismos estilos del panel de los otros tableros (panel naranja del brand).
const wrapStyle: React.CSSProperties = {
  display: 'flex', flexDirection: 'column', gap: 10,
  background: 'rgba(245, 78, 0, 0.10)', border: '2px solid var(--zaris-orange)', borderRadius: 12, padding: '8px 16px 12px',
}
const tituloStyle: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.98rem', fontWeight: 700, color: 'var(--zaris-orange)',
  margin: 0, letterSpacing: '0.02em', textTransform: 'uppercase',
}
const inputStyle: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.82rem', padding: '6px 10px',
  border: '1px solid var(--border-medium)', borderRadius: 8, background: 'var(--surface-100)', color: 'var(--fg-1)',
}
const btnOutlineStyle: React.CSSProperties = {
  ...inputStyle, cursor: 'pointer', color: 'var(--zaris-orange)', borderColor: 'var(--zaris-orange)', fontWeight: 600,
}
const labelStyle: React.CSSProperties = {
  fontFamily: 'var(--font-display)', fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.04em',
  color: 'var(--fg-2)', fontWeight: 700, marginBottom: 3, display: 'block',
}
const chipsStyle: React.CSSProperties = { display: 'flex', gap: 4, flexWrap: 'wrap' }
function chipStyle(active: boolean): React.CSSProperties {
  return {
    fontFamily: 'var(--font-display)', fontSize: '0.76rem', fontWeight: 600, padding: '5px 9px', borderRadius: 6,
    cursor: 'pointer', minWidth: 30, border: `1px solid ${active ? 'var(--zaris-orange)' : 'var(--border-medium)'}`,
    background: active ? 'var(--zaris-orange)' : 'var(--surface-100)', color: active ? '#fff' : 'var(--fg-2)',
  }
}
