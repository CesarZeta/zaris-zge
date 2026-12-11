import { TextoNoticia } from './TextoNoticia'
import s from '../Noticias.module.css'

interface Props {
  titulo: string
  resumen: string
  cuerpo: string
  imagenUrl: string | null
  imagenAlt: string | null
  enlace: string | null
  enlaceTexto: string | null
  fecha: Date | null
}

function fechaLarga(d: Date | null): string {
  return (d ?? new Date()).toLocaleDateString('es-AR', { day: 'numeric', month: 'long', year: 'numeric' })
}

/** Cómo verá el vecino la nota en el portal: la tarjeta del listado y la nota completa. */
export function VistaPrevia(p: Props) {
  const titulo = p.titulo.trim() || 'Título de la noticia'
  return (
    <aside className={s.previa} aria-label="Vista previa">
      <div className={s.previaRotulo}>Así la ve el vecino</div>

      <div className={s.previaSub}>En el listado</div>
      <div className={s.tarjeta}>
        {p.imagenUrl ? <img className={s.tarjetaImg} src={p.imagenUrl} alt="" /> : null}
        <div className={s.tarjetaCuerpo}>
          <span className={s.tarjetaFecha}>{fechaLarga(p.fecha)}</span>
          <span className={s.tarjetaTitulo}>{titulo}</span>
          {p.resumen.trim() ? <span className={s.tarjetaResumen}>{p.resumen}</span> : null}
        </div>
      </div>

      <div className={s.previaSub}>La nota completa</div>
      <article className={s.nota}>
        {p.imagenUrl ? <img className={s.notaImg} src={p.imagenUrl} alt={p.imagenAlt ?? ''} /> : null}
        <span className={s.tarjetaFecha}>{fechaLarga(p.fecha)}</span>
        <h2 className={s.notaTitulo}>{titulo}</h2>
        <TextoNoticia texto={p.cuerpo} className={s.notaTexto} />
        {p.enlace ? (
          <a className={s.notaEnlace} href={p.enlace} target="_blank" rel="noopener noreferrer">
            {p.enlaceTexto?.trim() || 'Más información'}
          </a>
        ) : null}
      </article>
    </aside>
  )
}
