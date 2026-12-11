import { MAX_FOTO_BYTES } from './types'

const LADO_MAYOR = 1600
const CALIDAD = 0.85

/** Achica la foto en el navegador antes de subirla (lado mayor ≤ 1600 px, JPEG 0,85): una foto de
 *  teléfono entra en el tope de 2 MB del bucket. */
export async function achicarFoto(archivo: File): Promise<Blob> {
  if (!archivo.type.startsWith('image/')) throw new Error('El archivo no es una imagen.')
  const imagen = await createImageBitmap(archivo)
  const escala = Math.min(1, LADO_MAYOR / Math.max(imagen.width, imagen.height))
  const lienzo = document.createElement('canvas')
  lienzo.width = Math.round(imagen.width * escala)
  lienzo.height = Math.round(imagen.height * escala)
  const ctx = lienzo.getContext('2d')
  if (!ctx) throw new Error('El navegador no pudo procesar la foto.')
  ctx.fillStyle = '#ffffff' // un PNG transparente no queda con fondo negro al pasar a JPEG
  ctx.fillRect(0, 0, lienzo.width, lienzo.height)
  ctx.drawImage(imagen, 0, 0, lienzo.width, lienzo.height)
  imagen.close()
  const blob = await new Promise<Blob | null>((ok) => lienzo.toBlob(ok, 'image/jpeg', CALIDAD))
  if (!blob) throw new Error('El navegador no pudo procesar la foto.')
  if (blob.size > MAX_FOTO_BYTES) throw new Error('La foto es demasiado grande.')
  return blob
}
