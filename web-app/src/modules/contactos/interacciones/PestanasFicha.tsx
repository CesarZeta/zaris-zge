import { useState } from 'react'
import { ConfirmModal } from '../../agenda/components/ConfirmModal'
import { useTiposInteraccion } from './api'
import s from './Interacciones.module.css'

interface Props {
  activa: 'datos' | 'interacciones'
  /** Hay cambios sin guardar en «Datos»: cambiar de pestaña pide confirmación. */
  hayCambios: boolean
  onDatos: () => void
  onInteracciones: () => void
}

/** «Datos | Interacciones» de las fichas (spec §6). Sin ningún tipo visible, no se muestra. */
export function PestanasFicha({ activa, hayCambios, onDatos, onInteracciones }: Props) {
  const tipos = useTiposInteraccion()
  const [confirmar, setConfirmar] = useState(false)
  if (!tipos.data?.length) return null

  function irAInteracciones() {
    if (activa === 'interacciones') return
    if (hayCambios) setConfirmar(true)
    else onInteracciones()
  }

  return (
    <>
      <nav className={s.tabs} aria-label="Secciones de la ficha">
        <button type="button" className={activa === 'datos' ? s.tabActiva : s.tab}
                aria-current={activa === 'datos' ? 'page' : undefined}
                onClick={() => activa !== 'datos' && onDatos()}>
          Datos
        </button>
        <button type="button" className={activa === 'interacciones' ? s.tabActiva : s.tab}
                aria-current={activa === 'interacciones' ? 'page' : undefined}
                onClick={irAInteracciones}>
          Interacciones
        </button>
      </nav>
      <ConfirmModal
        open={confirmar}
        title="Cambios sin guardar"
        message="Tenés cambios sin guardar. Si cambiás de pestaña se pierden."
        confirmLabel="Cambiar de pestaña"
        cancelLabel="Seguir editando"
        onCancel={() => setConfirmar(false)}
        onConfirm={() => { setConfirmar(false); onInteracciones() }}
      />
    </>
  )
}
