import { ESTADO_ETIQUETA, type EstadoNoticia } from '../lib/types'
import s from '../Noticias.module.css'

export function PastillaEstado({ estado }: { estado: EstadoNoticia }) {
  return <span className={`${s.pastilla} ${s[`estado_${estado}`]}`}>{ESTADO_ETIQUETA[estado]}</span>
}
