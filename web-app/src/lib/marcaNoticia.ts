// Marca mínima del texto de las noticias del municipio. Copia IDÉNTICA en
// zaris-zge/web-app/src/lib/marcaNoticia.ts y zaris-vecinos/src/lib/marcaNoticia.ts
// (tools/test_marca_noticia.mjs lo verifica). Spec: planes/superpowers/specs/2026-12-11-noticias-portal-design.md
//
// - Párrafo: bloque separado por una línea en blanco. Salto simple: otra línea del párrafo.
// - Negrita: **texto**. Enlace: [texto](https://…) (solo https; lo demás queda como texto).
// - Todo lo demás es texto: se dibuja como texto, nunca como HTML.
// Solo sintaxis borrable de TypeScript (sin enum ni namespace): Node lo corre sin compilar.

export type Segmento =
  | { tipo: 'texto'; texto: string }
  | { tipo: 'negrita'; texto: string }
  | { tipo: 'enlace'; texto: string; url: string }
export type Linea = Segmento[]
export type Parrafo = Linea[]

// La dirección admite paréntesis balanceados de un nivel (las de Wikipedia: …/Foo_(bar)); el backend
// (services/noticias.py) acepta la misma.
const MARCA = /\*\*(.+?)\*\*|\[([^\]\n]+)\]\((https:\/\/(?:[^\s()]|\([^\s()]*\))+)\)/g

function analizarLinea(linea: string): Linea {
  const segmentos: Linea = []
  const agregarTexto = (t: string) => {
    if (!t) return
    const ultimo = segmentos[segmentos.length - 1]
    if (ultimo && ultimo.tipo === 'texto') ultimo.texto += t
    else segmentos.push({ tipo: 'texto', texto: t })
  }
  let desde = 0
  for (const m of linea.matchAll(MARCA)) {
    const inicio = m.index ?? 0
    agregarTexto(linea.slice(desde, inicio))
    if (m[1] !== undefined) segmentos.push({ tipo: 'negrita', texto: m[1] })
    else segmentos.push({ tipo: 'enlace', texto: m[2], url: m[3] })
    desde = inicio + m[0].length
  }
  agregarTexto(linea.slice(desde))
  return segmentos
}

export function analizarMarca(texto: string): Parrafo[] {
  return texto
    .replace(/\r\n?/g, '\n')
    .split(/\n[ \t]*\n/)
    .map((p) => p.trim())
    .filter((p) => p.length > 0)
    .map((p) => p.split('\n').map((l) => analizarLinea(l.trimEnd())))
}
