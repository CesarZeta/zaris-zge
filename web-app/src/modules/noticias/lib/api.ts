import { api } from '../../../lib/api'
import type { CampoOrden, FiltrosNoticias, Noticia, NoticiaFila, NoticiaIn } from './types'
import type { Orden } from '../../../ui/orden'

const BASE = '/api/v1/noticias'

export const LIMITE_LISTADO = 100

export async function listarNoticias(f: FiltrosNoticias, orden: Orden<CampoOrden> | null) {
  const params: Record<string, string | number> = { limit: LIMITE_LISTADO }
  if (f.q.trim()) params.q = f.q.trim()
  if (f.estado) params.estado = f.estado
  if (f.desde) params.desde = f.desde
  if (f.hasta) params.hasta = f.hasta
  if (orden) {
    params.orden = orden.campo
    params.dir = orden.dir
  }
  const { data, headers } = await api.getWithHeaders<NoticiaFila[]>(BASE, { params })
  return { filas: data, total: Number(headers.get('X-Total-Count') ?? data.length) }
}

export const obtenerNoticia = (id: number) => api.get<Noticia>(`${BASE}/${id}`)
export const crearNoticia = (datos: NoticiaIn) => api.post<Noticia>(BASE, datos)
export const editarNoticia = (id: number, datos: NoticiaIn) => api.put<Noticia>(`${BASE}/${id}`, datos)
export const cambiarEstadoNoticia = (id: number, activo: boolean) =>
  api.put<Noticia>(`${BASE}/${id}/estado`, undefined, { params: { activo: String(activo) } })

interface SubidaFirmada { upload_url: string; public_url: string; path: string }

/** Sube la foto (ya achicada) y devuelve su ruta y su URL pública. */
export async function subirFoto(foto: Blob): Promise<{ path: string; url: string }> {
  const firmada = await api.post<SubidaFirmada>(`${BASE}/imagen-upload-url`,
    { mime_type: foto.type, tamano_bytes: foto.size })
  const res = await fetch(firmada.upload_url, {
    method: 'PUT', headers: { 'Content-Type': foto.type, 'x-upsert': 'true' }, body: foto,
  })
  if (!res.ok) throw new Error('No se pudo subir la foto. Probá de nuevo.')
  return { path: firmada.path, url: firmada.public_url }
}

/** Borra de Storage las fotos subidas que no quedaron en ninguna nota (el backend ignora las ajenas y las
 *  que una nota usa). `keepalive`: sigue aunque se esté cerrando la página. */
export const descartarFotos = (rutas: string[]) =>
  api.post<{ borradas: number }>(`${BASE}/imagenes/descartar`, { rutas }, { keepalive: true })
