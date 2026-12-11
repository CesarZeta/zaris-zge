// Noticias del municipio (mig 156). Contrato: backend/app/api/routes/noticias.py.

export type EstadoNoticia = 'baja' | 'borrador' | 'programada' | 'vencida' | 'publicada'
export type Publicacion = 'borrador' | 'ahora' | 'programada'
export type CampoOrden = 'titulo' | 'estado' | 'fecha_publicacion' | 'visible_hasta' | 'fecha_alta'

export interface NoticiaFila {
  id_noticia: number
  titulo: string
  resumen: string
  imagen_path: string | null
  imagen_url: string | null
  imagen_alt: string | null
  enlace: string | null
  enlace_texto: string | null
  publicada: boolean
  fecha_publicacion: string | null
  visible_hasta: string | null
  estado: EstadoNoticia
  activo: boolean
  fecha_alta: string
  fecha_modificacion: string
}

export interface Noticia extends NoticiaFila {
  cuerpo: string
}

export interface NoticiaIn {
  titulo: string
  resumen: string
  cuerpo: string
  imagen_path: string | null
  imagen_alt: string | null
  enlace: string | null
  enlace_texto: string | null
  publicacion: Publicacion
  fecha_publicacion: string | null
  visible_hasta: string | null
}

export interface FiltrosNoticias {
  q: string
  estado: EstadoNoticia | ''
  desde: string
  hasta: string
}

export const ESTADO_ETIQUETA: Record<EstadoNoticia, string> = {
  borrador: 'Borrador',
  programada: 'Programada',
  publicada: 'Publicada',
  vencida: 'Vencida',
  baja: 'Dada de baja',
}

export const LARGOS = { titulo: 120, resumen: 280, cuerpo: 20000, imagen_alt: 200, enlace: 500, enlace_texto: 60 }
export const MAX_FOTO_BYTES = 2_097_152
