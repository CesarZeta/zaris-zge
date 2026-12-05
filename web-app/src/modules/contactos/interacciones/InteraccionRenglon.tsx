import { useState } from 'react'
import { CalendarClock, ClipboardList, FileText, Siren, Ticket, type LucideIcon } from 'lucide-react'
import { Badge } from '../../../ui'
import { shellNavigate } from '../../../lib/shellNav'
import { ETIQUETA_TIPO, type Interaccion, type TipoInteraccion } from './api'
import s from './Interacciones.module.css'

const ICONO: Record<TipoInteraccion, LucideIcon> = {
  reclamo: ClipboardList,
  turno: CalendarClock,
  entrada: Ticket,
  tramite: FileText,
  emergencia: Siren,
}

const CANAL: Record<string, string> = {
  telefono: 'Teléfono',
  presencial: 'Presencial',
  web: 'Web',
  app_movil: 'App del vecino',
  whatsapp: 'WhatsApp',
  app_agentes: 'App de agentes',
  autoservicio: 'Autoservicio',
  backoffice: 'Atención municipal',
  portal: 'Portal del vecino',
  atencion_municipal: 'Atención municipal',
}

/** Destino en el shell de los asuntos con página propia (spec §6). */
function destino(i: Interaccion): string | null {
  if (i.tipo === 'reclamo') return `web-app/dist/index.html#/reclamos/${i.id}`
  if (i.tipo === 'tramite' && i.numero) return `web-app/dist/index.html#/tramites/${encodeURIComponent(i.numero)}`
  if (i.tipo === 'emergencia') return `web-app/dist/index.html#/emergencias/evento/${i.id}`
  return null
}

function fecha(iso: string, conHora: boolean): string {
  const d = new Date(iso)
  const dia = d.toLocaleDateString('es-AR', { day: '2-digit', month: '2-digit', year: 'numeric' })
  return conHora ? `${dia} ${d.toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit', hour12: false })}` : dia
}

export function InteraccionRenglon({ item, mostrarEmpresa }: { item: Interaccion; mostrarEmpresa: boolean }) {
  const [abierto, setAbierto] = useState(false)
  const Icono = ICONO[item.tipo]
  const ir = destino(item)
  const desplegable = !ir && !item.enmascarado && (item.tipo === 'turno' || item.tipo === 'entrada')
  const conHora = item.tipo === 'turno' || item.tipo === 'entrada'

  return (
    <div className={s.renglon}>
      <span className={s.fecha}>{fecha(item.fecha, conHora)}</span>
      <span className={s.tipo}>
        <Icono size={15} strokeWidth={1.5} aria-hidden />
        {ETIQUETA_TIPO[item.tipo].una}
      </span>
      <span className={s.numero}>{item.numero ?? ''}</span>
      <span className={s.titulo}>
        {item.titulo}
        {mostrarEmpresa && item.empresa && <span className={s.por}>por {item.empresa.nombre}</span>}
      </span>
      <span className={s.estado}>
        <Badge kind={item.sin_registrar ? 'warn' : 'neutral'}>
          {item.color && <span className={s.punto} style={{ background: item.color }} aria-hidden />}
          {item.estado}
        </Badge>
        {item.calificacion != null && <span title="Calificación de la encuesta">· {item.calificacion}/5</span>}
      </span>
      {ir ? (
        <button type="button" className={s.accion} onClick={() => shellNavigate(ir)}>Abrir</button>
      ) : desplegable ? (
        <button type="button" className={s.accion} aria-expanded={abierto} onClick={() => setAbierto((v) => !v)}>
          {abierto ? 'Cerrar' : 'Ver'}
        </button>
      ) : (
        <span />
      )}
      {abierto && desplegable && (
        <div className={s.desplegado}>
          {item.detalle?.lugar && <span>Lugar: {item.detalle.lugar}</span>}
          {item.detalle?.atiende && <span>Atiende: {item.detalle.atiende}</span>}
          {item.gestion && <span>Gestión: {item.gestion}</span>}
          {item.canal && <span>Canal: {CANAL[item.canal] ?? item.canal}</span>}
        </div>
      )}
    </div>
  )
}
