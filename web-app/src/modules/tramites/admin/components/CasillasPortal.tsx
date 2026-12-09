import type { IniciadorTipo } from '../../types'

/**
 * Casillas del tipo que gobiernan el portal del vecino (mig 139).
 * Solo se muestran si el tipo admite iniciador ciudadano: el backend rechaza
 * «se ofrece al vecino» en un tipo sin ciudadano (422).
 */
export function CasillasPortal({
  iniciadores, ofrecer, onOfrecer, exige, onExige, exigeRep, onExigeRep,
}: {
  iniciadores: IniciadorTipo[]
  ofrecer: boolean
  onOfrecer: (v: boolean) => void
  exige: boolean
  onExige: (v: boolean) => void
  /** mig 150: la representación de la empresa tiene que estar validada en el municipio. */
  exigeRep: boolean
  onExigeRep: (v: boolean) => void
}) {
  const conEmpresa = iniciadores.includes('empresa')
  if (!iniciadores.includes('ciudadano') && !conEmpresa) return null
  return (
    <>
      <label style={casilla}>
        <input type="checkbox" checked={ofrecer} onChange={(e) => onOfrecer(e.target.checked)} style={{ marginTop: 3 }} />
        Se ofrece en el portal
      </label>
      <p style={hint}>
        Aparece en la app del vecino para iniciarlo desde ahí{conEmpresa ? ', a su nombre o al de una empresa que representa' : ''}.
      </p>

      <label style={casilla}>
        <input type="checkbox" checked={exige} onChange={(e) => onExige(e.target.checked)} style={{ marginTop: 3 }} />
        Exige identidad validada en el municipio
      </label>
      <p style={hint}>El vecino tiene que haber validado su identidad en una ventanilla.</p>

      {conEmpresa && (
        <>
          <label style={casilla}>
            <input type="checkbox" checked={exigeRep} onChange={(e) => onExigeRep(e.target.checked)} style={{ marginTop: 3 }} />
            Exige representación validada en el municipio
          </label>
          <p style={hint}>
            Para iniciarlo o responder a nombre de una empresa, su representación (estatuto o poder) tiene que estar
            validada en la ficha de la empresa.
          </p>
        </>
      )}
    </>
  )
}

const casilla: React.CSSProperties = {
  display: 'flex', alignItems: 'flex-start', gap: 6, fontSize: 14, cursor: 'pointer', marginBottom: 4,
}
const hint: React.CSSProperties = { fontSize: 11, color: 'var(--fg-3)', margin: '0 0 12px 24px' }
