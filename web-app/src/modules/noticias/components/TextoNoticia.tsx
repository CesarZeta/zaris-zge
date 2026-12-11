import { Fragment } from 'react'
import { analizarMarca } from '../../../lib/marcaNoticia'

/** Dibuja el texto de una noticia con su marca (párrafos, negrita, enlaces https) como elementos
 *  React: nunca como HTML. El portal tiene el mismo componente sobre el mismo parser. */
export function TextoNoticia({ texto, className }: { texto: string; className?: string }) {
  return (
    <div className={className}>
      {analizarMarca(texto).map((parrafo, i) => (
        <p key={i}>
          {parrafo.map((linea, j) => (
            <Fragment key={j}>
              {j > 0 ? <br /> : null}
              {linea.map((s, k) =>
                s.tipo === 'negrita' ? <strong key={k}>{s.texto}</strong>
                  : s.tipo === 'enlace'
                    ? <a key={k} href={s.url} target="_blank" rel="noopener noreferrer">{s.texto}</a>
                    : <Fragment key={k}>{s.texto}</Fragment>,
              )}
            </Fragment>
          ))}
        </p>
      ))}
    </div>
  )
}
