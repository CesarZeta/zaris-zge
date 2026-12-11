// Casos de la marca del texto de las noticias (spec 2026-12-11-noticias-portal-design.md, «Marca del texto»).
// El mismo parser vive en web-app y en zaris-vecinos: este test prueba el de web-app y que las dos
// copias sean idénticas.
//     node --test tools/test_marca_noticia.mjs
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'
import { analizarMarca } from '../web-app/src/lib/marcaNoticia.ts'

const aqui = dirname(fileURLToPath(import.meta.url))
const texto = (t) => ({ tipo: 'texto', texto: t })

test('una palabra es un párrafo de una línea', () => {
  assert.deepEqual(analizarMarca('Hola'), [[[texto('Hola')]]])
})

test('\\r\\n y varias líneas en blanco son un solo corte de párrafo', () => {
  assert.deepEqual(analizarMarca('Uno\r\n\r\n\r\nDos'), [[[texto('Uno')]], [[texto('Dos')]]])
})

test('un salto simple es otra línea del mismo párrafo', () => {
  assert.deepEqual(analizarMarca('a\nb'), [[[texto('a')], [texto('b')]]])
})

test('negrita', () => {
  assert.deepEqual(analizarMarca('Es **muy** importante'),
    [[[texto('Es '), { tipo: 'negrita', texto: 'muy' }, texto(' importante')]]])
})

test('enlace https', () => {
  assert.deepEqual(analizarMarca('Ver [la nota](https://x.gob.ar/a?b=1)'),
    [[[texto('Ver '), { tipo: 'enlace', texto: 'la nota', url: 'https://x.gob.ar/a?b=1' }]]])
})

test('enlace con paréntesis en la dirección (Wikipedia)', () => {
  assert.deepEqual(analizarMarca('Ver [Foo](https://es.wikipedia.org/wiki/Foo_(bar)) hoy'),
    [[[texto('Ver '), { tipo: 'enlace', texto: 'Foo', url: 'https://es.wikipedia.org/wiki/Foo_(bar)' }, texto(' hoy')]]])
})

test('enlace entre paréntesis del texto', () => {
  assert.deepEqual(analizarMarca('(ver [acá](https://a.com/x))'),
    [[[texto('(ver '), { tipo: 'enlace', texto: 'acá', url: 'https://a.com/x' }, texto(')')]]])
})

test('paréntesis sin cerrar en la dirección: no es enlace', () => {
  assert.deepEqual(analizarMarca('[x](https://a.com/(b)'), [[[texto('[x](https://a.com/(b)')]]])
})

test('enlace http queda como texto literal', () => {
  assert.deepEqual(analizarMarca('[mal](http://x.com)'), [[[texto('[mal](http://x.com)')]]])
})

test('enlace javascript queda como texto literal', () => {
  assert.deepEqual(analizarMarca('[js](javascript:alert(1))'), [[[texto('[js](javascript:alert(1))')]]])
})

test('negrita sin cerrar queda como texto literal', () => {
  assert.deepEqual(analizarMarca('**sin cerrar'), [[[texto('**sin cerrar')]]])
})

test('HTML queda como texto literal', () => {
  assert.deepEqual(analizarMarca('<b>hola</b>'), [[[texto('<b>hola</b>')]]])
})

test('solo espacios no da párrafos', () => {
  assert.deepEqual(analizarMarca('   \n\n  '), [])
})

test('los espacios al final de cada línea se recortan', () => {
  assert.deepEqual(analizarMarca('uno   \ndos  '), [[[texto('uno')], [texto('dos')]]])
})

test('la copia del portal es idéntica', (t) => {
  const vecinos = join(aqui, '..', '..', 'zaris-vecinos', 'src', 'lib', 'marcaNoticia.ts')
  if (!existsSync(vecinos)) {
    t.skip('zaris-vecinos/src/lib/marcaNoticia.ts no existe todavía')
    return
  }
  // Sin los finales de línea: git en Windows (autocrlf) puede dejar CRLF en una copia y LF en la otra.
  const leer = (ruta) => readFileSync(ruta, 'utf8').replace(/\r\n/g, '\n')
  assert.equal(leer(vecinos), leer(join(aqui, '..', 'web-app', 'src', 'lib', 'marcaNoticia.ts')))
})
