import { headerMunicipio } from './municipioActivo'
import { shellIrAlLogin } from './shellNav'

// BASE se resuelve por variable de entorno de Vite. Dev (sin .env) cae a localhost;
// prod (.env.production) apunta a Railway. Documentado en CLAUDE.md §6.
const BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? 'http://127.0.0.1:8000'

function getToken(): string | null {
  try {
    const raw = localStorage.getItem('zaris_session')
    if (!raw) return null
    const parsed = JSON.parse(raw)
    return parsed?.state?.accessToken ?? parsed?.access_token ?? null
  } catch {
    return null
  }
}

type ParamValue = string | number | boolean | null | undefined
type Params = Record<string, ParamValue>

function buildQuery(params?: Params): string {
  if (!params) return ''
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v === null || v === undefined || v === '') continue
    sp.append(k, String(v))
  }
  const qs = sp.toString()
  return qs ? `?${qs}` : ''
}

export interface ApiOptions {
  params?: Params
  /** When true, also return response headers (e.g. X-Total-Count). */
  withHeaders?: boolean
  /** La request sigue aunque se cierre la página (fetch keepalive): para avisos al salir. */
  keepalive?: boolean
}

export interface ApiResponseWithHeaders<T> {
  data: T
  headers: Headers
}

/** Error HTTP del backend con su `status`. Sigue siendo un `Error` con el mismo
 *  `message` (el `detail` de FastAPI): los consumidores que hacen
 *  `e instanceof Error` / `e.message` no cambian. Permite distinguir 403/404/429
 *  en la UI (ej. historia clínica F5) sin parsear el texto. */
export class ApiError extends Error {
  readonly status: number
  /** El cuerpo JSON del error, para los que traen más que `detail` (ej. el `paso` del contorno). */
  readonly body: unknown
  constructor(status: number, message: string, body?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }
}
export const httpStatus = (e: unknown): number | undefined => (e instanceof ApiError ? e.status : undefined)

async function request<T>(
  path: string,
  init: RequestInit = {},
  opts: ApiOptions = {},
): Promise<T | ApiResponseWithHeaders<T>> {
  const token = getToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    // Super administrador (IT-01 F3): el municipio elegido en el selector del shell.
    ...headerMunicipio(),
    ...(init.headers as Record<string, string>),
  }
  if (token) headers['Authorization'] = `Bearer ${token}`

  const url = `${BASE}${path}${buildQuery(opts.params)}`
  const res = await fetch(url, { ...init, headers, ...(opts.keepalive ? { keepalive: true } : {}) })

  if (res.status === 401) {
    localStorage.removeItem('zaris_session')
    // Si vivimos en iframe del shell vanilla (prod), redirigir el parent al
    // login del shell. Si estamos standalone (localhost:5173 dev), al /login interno.
    if (typeof window !== 'undefined' && window.self !== window.top) {
      try {
        shellIrAlLogin()
      } catch {
        window.location.href = '/login'
      }
    } else {
      window.location.href = '/login'
    }
    throw new Error('No autenticado')
  }

  if (res.status === 204) {
    return opts.withHeaders
      ? ({ data: undefined as T, headers: res.headers } as ApiResponseWithHeaders<T>)
      : (undefined as unknown as T)
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    const msg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail ?? err)
    throw new ApiError(res.status, msg || 'Error desconocido', err)
  }

  const data = (await res.json()) as T
  return opts.withHeaders
    ? ({ data, headers: res.headers } as ApiResponseWithHeaders<T>)
    : data
}

export const api = {
  get:    <T>(path: string, opts: ApiOptions = {}) =>
    request<T>(path, { method: 'GET' }, opts) as Promise<T>,
  getWithHeaders: <T>(path: string, opts: ApiOptions = {}) =>
    request<T>(path, { method: 'GET' }, { ...opts, withHeaders: true }) as Promise<ApiResponseWithHeaders<T>>,
  post:   <T>(path: string, body?: unknown, opts: ApiOptions = {}) =>
    request<T>(path, { method: 'POST', body: body !== undefined ? JSON.stringify(body) : undefined }, opts) as Promise<T>,
  put:    <T>(path: string, body?: unknown, opts: ApiOptions = {}) =>
    request<T>(path, { method: 'PUT', body: body !== undefined ? JSON.stringify(body) : undefined }, opts) as Promise<T>,
  patch:  <T>(path: string, body?: unknown, opts: ApiOptions = {}) =>
    request<T>(path, { method: 'PATCH', body: body !== undefined ? JSON.stringify(body) : undefined }, opts) as Promise<T>,
  delete: <T>(path: string, body?: unknown, opts: ApiOptions = {}) =>
    request<T>(path, { method: 'DELETE', body: body !== undefined ? JSON.stringify(body) : undefined }, opts) as Promise<T>,
}
