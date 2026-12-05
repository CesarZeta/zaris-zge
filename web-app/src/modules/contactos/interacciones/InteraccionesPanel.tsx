import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button, EmptyState, Pill, Skeleton } from '../../../ui'
import {
  ETIQUETA_TIPO,
  useInteracciones,
  type FiltrosInteracciones,
  type SujetoInteracciones,
  type TipoInteraccion,
  type VinculoCiudadano,
  type VinculoEmpresa,
} from './api'
import { InteraccionRenglon } from './InteraccionRenglon'
import s from './Interacciones.module.css'

function cantidad(n: number, tipo: TipoInteraccion): string {
  const e = ETIQUETA_TIPO[tipo]
  return `${n} ${(n === 1 ? e.una : e.varias).toLowerCase()}`
}

export function InteraccionesPanel({ sujeto }: { sujeto: SujetoInteracciones }) {
  const navigate = useNavigate()
  const [filtros, setFiltros] = useState<FiltrosInteracciones>({ tipo: null, soloAbiertos: false })
  const q = useInteracciones(sujeto, filtros)

  if (q.isLoading) {
    return (
      <div className={s.panel}>
        <Skeleton height={20} width="60%" />
        <Skeleton height={28} width="45%" />
        {[0, 1, 2, 3, 4].map((i) => <Skeleton key={i} height={40} />)}
      </div>
    )
  }
  if (q.isError) return <p className={s.error}>No se pudieron cargar las interacciones: {(q.error as Error).message}</p>

  const paginas = q.data?.pages ?? []
  const primera = paginas[0]
  if (!primera) return null
  const items = paginas.flatMap((p) => p.items)
  const { resumen, tipos_visibles: tipos } = primera
  const abiertos = tipos.filter((t) => (resumen.abiertos[t] ?? 0) > 0)
  const conFiltros = filtros.tipo !== null || filtros.soloAbiertos

  return (
    <div className={s.panel}>
      <div className={s.resumen}>
        {abiertos.length > 0 ? (
          <span className={s.filtros}>
            <span>Abiertos:</span>
            {abiertos.map((t) => (
              <button key={t} type="button" className={s.chip}
                      onClick={() => setFiltros({ tipo: t, soloAbiertos: true })}>
                {cantidad(resumen.abiertos[t] ?? 0, t)}
              </button>
            ))}
          </span>
        ) : (
          <span>Sin asuntos abiertos</span>
        )}
        <span className={s.dato}>Total <strong>{resumen.total}</strong></span>
        {resumen.ultimo_contacto && (
          <span className={s.dato}>
            Último contacto <strong>{new Date(resumen.ultimo_contacto).toLocaleDateString('es-AR')}</strong>
          </span>
        )}
        {resumen.calificacion_promedio != null && (
          <span className={s.dato}>
            Calificó <strong>{resumen.calificacion_promedio.toLocaleString('es-AR', { minimumFractionDigits: 1 })}</strong>
          </span>
        )}
      </div>

      {primera.vinculos.length > 0 && (
        <div className={s.vinculos}>
          {sujeto.clase === 'ciudadano' ? 'Empresas: ' : 'Representantes: '}
          {primera.vinculos.map((v, i) => {
            const empresa = 'id_empresa' in v
            const etiqueta = empresa
              ? (v as VinculoEmpresa).nombre
              : `${(v as VinculoCiudadano).apellido}, ${(v as VinculoCiudadano).nombre}`
            const ruta = empresa ? `/empresas/${(v as VinculoEmpresa).id_empresa}` : `/ciudadanos/${(v as VinculoCiudadano).id_ciudadano}`
            return (
              <span key={ruta}>
                {i > 0 && ', '}
                <button type="button" onClick={() => navigate(ruta)}>{etiqueta}</button>
              </span>
            )
          })}
        </div>
      )}

      <div className={s.filtros}>
        <Pill active={filtros.tipo === null} onClick={() => setFiltros((f) => ({ ...f, tipo: null }))}>Todos</Pill>
        {tipos.map((t) => (
          <Pill key={t} active={filtros.tipo === t} onClick={() => setFiltros((f) => ({ ...f, tipo: t }))}>
            {ETIQUETA_TIPO[t].varias}
          </Pill>
        ))}
        <label className={s.check}>
          <input type="checkbox" checked={filtros.soloAbiertos}
                 onChange={(e) => setFiltros((f) => ({ ...f, soloAbiertos: e.target.checked }))} />
          Solo abiertos
        </label>
      </div>

      {items.length === 0 ? (
        <EmptyState
          title={conFiltros ? 'Nada con estos filtros' : 'Sin interacciones'}
          description={conFiltros ? 'Probá con otro tipo o sacá «Solo abiertos».' : undefined}
        />
      ) : (
        <div className={s.lista} style={q.isPlaceholderData ? { opacity: 0.6 } : undefined} aria-busy={q.isPlaceholderData}>
          {items.map((it) => (
            <InteraccionRenglon key={`${it.tipo}-${it.id}`} item={it} mostrarEmpresa={sujeto.clase === 'ciudadano'} />
          ))}
        </div>
      )}

      {q.hasNextPage && (
        <div className={s.verMas}>
          <Button variant="ghost" onClick={() => q.fetchNextPage()} disabled={q.isFetchingNextPage}>
            {q.isFetchingNextPage ? 'Cargando…' : `Ver más (${items.length} de ${primera.total})`}
          </Button>
        </div>
      )}
    </div>
  )
}
