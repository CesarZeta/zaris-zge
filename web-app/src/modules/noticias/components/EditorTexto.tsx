import { useRef } from 'react'
import s from '../Noticias.module.css'

interface Props {
  id: string
  valor: string
  max: number
  onChange: (v: string) => void
}

/** Texto de la nota con dos botones que aplican la marca sobre lo seleccionado: **negrita** y
 *  [texto](https://). Sin selección, insertan un ejemplo para completar. */
export function EditorTexto({ id, valor, max, onChange }: Props) {
  const ref = useRef<HTMLTextAreaElement>(null)

  function envolver(antes: string, despues: string, ejemplo: string, cursor: 'final' | 'url') {
    const el = ref.current
    if (!el) return
    const ini = el.selectionStart
    const fin = el.selectionEnd
    const elegido = valor.slice(ini, fin) || ejemplo
    const nuevo = valor.slice(0, ini) + antes + elegido + despues + valor.slice(fin)
    onChange(nuevo)
    // El cursor queda donde hay que seguir escribiendo: después de la negrita, o dentro de la dirección.
    const pos = cursor === 'url' ? ini + antes.length + elegido.length + despues.length - 1
      : ini + antes.length + elegido.length + despues.length
    requestAnimationFrame(() => { el.focus(); el.setSelectionRange(pos, pos) })
  }

  return (
    <div className={s.editor}>
      <div className={s.editorBarra} role="toolbar" aria-label="Formato del texto">
        <button type="button" className={s.editorBoton} onClick={() => envolver('**', '**', 'texto en negrita', 'final')}>
          <strong>Negrita</strong>
        </button>
        <button type="button" className={s.editorBoton} onClick={() => envolver('[', '](https://)', 'texto del enlace', 'url')}>
          Enlace
        </button>
        <span className={s.editorAyuda}>Dejá una línea en blanco para empezar otro párrafo.</span>
      </div>
      <textarea
        id={id}
        ref={ref}
        className={s.textarea}
        value={valor}
        maxLength={max}
        rows={14}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  )
}
