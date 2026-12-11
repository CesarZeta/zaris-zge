// Las fechas de las noticias se muestran y se cargan en la hora de Argentina, no en la del navegador
// (una computadora con otra zona horaria programaría la nota a otra hora).
const ZONA = 'America/Argentina/Buenos_Aires'

const PARTES = new Intl.DateTimeFormat('en-CA', {
  timeZone: ZONA, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  hourCycle: 'h23',
})

function partes(d: Date): Record<string, string> {
  return Object.fromEntries(PARTES.formatToParts(d).map((x) => [x.type, x.value]))
}

/** Fecha y hora cortas en es-AR y hora de Argentina; «—» si no hay. */
export function fechaHora(iso: string | null): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('es-AR', {
    timeZone: ZONA, day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}

/** Fecha larga en es-AR y hora de Argentina («11 de diciembre de 2026»). */
export function fechaLarga(d: Date): string {
  return d.toLocaleDateString('es-AR', { timeZone: ZONA, day: 'numeric', month: 'long', year: 'numeric' })
}

/** ISO → valor de un <input type="datetime-local"> en la hora de Argentina. */
export function aLocalArgentina(iso: string | null): string {
  if (!iso) return ''
  const p = partes(new Date(iso))
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`
}

/** Valor de un <input type="datetime-local">, leído como hora de Argentina → Date. */
export function desdeLocalArgentina(local: string): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(local)
  if (!m) return null
  const [y, mo, d, h, mi] = m.slice(1).map(Number)
  const comoUtc = Date.UTC(y, mo - 1, d, h, mi)
  // Desfase de la zona en ese momento: lo que marca el reloj de Argentina menos la hora UTC.
  const p = partes(new Date(comoUtc))
  const relojArg = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute)
  return new Date(comoUtc - (relojArg - comoUtc))
}
