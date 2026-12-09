import { useEffect, useRef, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, RefreshCw, Paperclip, MessageCircleQuestion } from 'lucide-react'
import { Skeleton } from '../../../ui'
import { useAuthStore } from '../../../stores/auth'
import { useTramite } from '../hooks/useTramites'
import { DatosTramite } from '../components/DatosTramite'
import { EstadoBadge } from '../components/EstadoBadge'
import { ResultadoChip } from '../components/ResultadoChip'
import { Timeline } from '../components/Timeline'
import { ListaDocumentos } from '../components/ListaDocumentos'
import { PanelAcciones } from '../components/PanelAcciones'
import { PanelAprobaciones } from '../components/PanelAprobaciones'
import { FileUploader } from '../components/FileUploader'
import { ETIQUETA_INICIADOR } from '../lib/actor'
import { PanelPedidos } from '../components/PanelPedidos'
import { ModalPedido } from '../components/ModalPedido'
import { usePedirAlVecino, useCancelarPedido } from '../hooks/useTramites'
import { marcarPedidoVisto } from '../lib/api'
import { useNotificationsStore } from '../../../stores/notifications'
import type { PedidoTramite } from '../types'

export function DetalleTramite() {
  const { numero } = useParams<{ numero: string }>()
  const navigate = useNavigate()
  const user = useAuthStore((s) => s.user)
  const [showUploader, setShowUploader] = useState(false)

  const { detalle, movimientos, transiciones, documentos, refetch } = useTramite(numero ?? '')

  const isLoading = detalle.isLoading
  const error = detalle.error
  const data = detalle.data
  const movData = movimientos.data?.movimientos ?? []
  const transData = transiciones.data
  const docsData = documentos.data?.documentos ?? []

  const push = useNotificationsStore((s) => s.push)
  const qc = useQueryClient()
  const hasPermission = useAuthStore((s) => s.hasPermission)
  const puedeOperar = hasPermission(4)  // el Consultor (5) es solo lectura
  const pedir = usePedirAlVecino(numero ?? '')
  const cancelar = useCancelarPedido(numero ?? '')
  const [modalPedir, setModalPedir] = useState(false)
  const [pedidoACancelar, setPedidoACancelar] = useState<PedidoTramite | null>(null)

  // Una sola marca de «visto» por respuesta, aunque el detalle se refetchee (foco, invalidaciones).
  const vistosEnviados = useRef<Set<number>>(new Set())
  const pedidosData = data?.pedidos
  const numeroData = data?.numero_expediente
  useEffect(() => {
    if (!numeroData || !pedidosData) return
    const sinVer = pedidosData.filter((p) =>
      p.estado === 'respondido' && !p.respuesta_vista_en && !vistosEnviados.current.has(p.id_tramite_pedido))
    if (sinVer.length === 0) return
    sinVer.forEach((p) => vistosEnviados.current.add(p.id_tramite_pedido))
    void Promise.allSettled(sinVer.map((p) => marcarPedidoVisto(numeroData, p.id_tramite_pedido))).then(() => {
      void qc.invalidateQueries({ queryKey: ['tramites', 'bandeja'] })
      void qc.invalidateQueries({ queryKey: ['tramites', 'mi-bandeja'] })
    })
  }, [numeroData, pedidosData, qc])

  function enviarPedido(body: { texto: string; pide_archivo: boolean }) {
    pedir.mutate(body, {
      onSuccess: () => push({ kind: 'success', title: 'Pedido enviado', body: 'Le llega un aviso al vecino en la app y por correo' }),
      onError: (e) => push({ kind: 'error', title: 'No se pudo enviar el pedido', body: e instanceof Error ? e.message : undefined }),
    })
  }

  function confirmarCancelacion(body: { motivo: string }) {
    if (!pedidoACancelar) return
    cancelar.mutate({ idPedido: pedidoACancelar.id_tramite_pedido, motivo: body.motivo }, {
      onSuccess: () => push({ kind: 'success', title: 'Pedido cancelado', body: 'Se le avisó al vecino' }),
      onError: (e) => push({ kind: 'error', title: 'No se pudo cancelar el pedido', body: e instanceof Error ? e.message : undefined }),
    })
  }

  if (isLoading) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} height={40} />)}
      </div>
    )
  }

  if (error || !data) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12, alignItems: 'flex-start' }}>
        <button type="button" onClick={() => navigate('/tramites')} style={btnBackStyle}>
          <ArrowLeft size={14} strokeWidth={1.5} /> Volver a bandeja
        </button>
        <p style={{ color: 'var(--color-error)', fontFamily: 'var(--font-display)', fontSize: 13 }}>
          {error instanceof Error ? error.message : 'No se encontró el trámite.'}
        </p>
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <button type="button" onClick={() => navigate('/tramites')} style={btnBackStyle}>
            <ArrowLeft size={14} strokeWidth={1.5} /> Bandeja
          </button>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <h1 style={h1Style}>{data.numero_expediente}</h1>
            <EstadoBadge etiqueta={data.estado_etiqueta} color={data.estado_color} />
            <ResultadoChip numero={data.numero_expediente} resultado={data.resultado} />
          </div>
          <p style={{ margin: 0, fontSize: 13, fontFamily: 'var(--font-display)', color: 'var(--fg-2)' }}>
            {data.tipo_nombre}
            {data.asunto && <> · {data.asunto}</>}
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          {puedeOperar && (data.iniciador_tipo === 'ciudadano' || data.iniciador_tipo === 'empresa') && !data.fecha_archivado
            && data.resultado === 'pendiente' && !(data.pedidos ?? []).some((p) => p.estado === 'abierto') && (
            <button type="button" onClick={() => setModalPedir(true)} style={btnOutlineStyle}
              title="Pedirle al iniciador un dato o un documento: le llega a la app y por correo">
              <MessageCircleQuestion size={14} strokeWidth={1.5} />
              Pedir al iniciador
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowUploader(true)}
            style={btnOutlineStyle}
            title="Adjuntar documentos — PDF, JPG, PNG, Word, Excel · máx. 10 MB por archivo"
          >
            <Paperclip size={14} strokeWidth={1.5} />
            Adjuntar
          </button>
          <button
            type="button"
            onClick={() => { void refetch() }}
            title="Actualizar"
            style={iconBtnStyle}
          >
            <RefreshCw size={15} strokeWidth={1.5} />
          </button>
        </div>
      </div>

      {/* Layout 2 columnas */}
      <div style={layoutStyle}>
        {/* Columna izquierda */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          {/* Metadatos */}
          <section style={cardStyle}>
            <h2 style={cardTitleStyle}>Datos del trámite</h2>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px 24px' }}>
              <MetaDato
                label="Iniciador"
                valor={`${ETIQUETA_INICIADOR[data.iniciador_tipo] ?? data.iniciador_tipo}${data.iniciador_nombre ? ` — ${data.iniciador_nombre}` : ''}`}
              />
              <MetaDato
                label="Fecha de alta"
                valor={new Date(data.fecha_alta).toLocaleDateString('es-AR', { day: '2-digit', month: 'long', year: 'numeric' })}
              />
              {data.destinatario_actual_nombre && (
                <MetaDato label="Ubicación actual" valor={`${data.destinatario_actual_tipo ?? ''} — ${data.destinatario_actual_nombre}`} />
              )}
              {data.tomado_por_nombre && (
                <MetaDato label="Tomado por" valor={data.tomado_por_nombre} />
              )}
              {data.representante_nombre && (
                <MetaDato label="Representante" valor={data.representante_nombre} />
              )}
              <MetaDato label="Tipo" valor={`${data.tipo_nombre} (v${data.version_num})`} />
            </div>
            {/* Datos cargados en el formulario dinamico (datos_jsonb). Sin el
                catalogo de campos a mano: DatosTramite resuelve etiquetas desde
                las claves y detecta el shape de direccion {texto, lat, lon}. */}
            {data.datos_jsonb && Object.keys(data.datos_jsonb).length > 0 && (
              <div style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid var(--border-primary)' }}>
                <DatosTramite datos={data.datos_jsonb} campos={[]} />
              </div>
            )}
          </section>

          {/* Pedidos al iniciador (mig 139; empresas desde la 150) */}
          {(data.iniciador_tipo === 'ciudadano' || data.iniciador_tipo === 'empresa') && (
            <PanelPedidos
              numero={data.numero_expediente}
              pedidos={data.pedidos ?? []}
              puedeCancelar={puedeOperar}
              onCancelar={setPedidoACancelar}
            />
          )}

          {/* Documentos */}
          <section style={cardStyle}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
              <h2 style={{ ...cardTitleStyle, margin: 0 }}>
                Documentos ({docsData.length})
              </h2>
              <button
                type="button"
                onClick={() => setShowUploader(true)}
                style={btnSmallStyle}
                title="Adjuntar documentos — PDF, JPG, PNG, Word, Excel · máx. 10 MB por archivo"
              >
                <Paperclip size={13} strokeWidth={1.5} /> Adjuntar
              </button>
            </div>
            <ListaDocumentos
              tramiteNumero={data.numero_expediente}
              documentos={docsData}
              onCambio={() => { void refetch() }}
            />
          </section>

          {/* Timeline */}
          <section style={cardStyle}>
            <h2 style={cardTitleStyle}>Historial</h2>
            <Timeline movimientos={movData} />
          </section>

          {/* Relaciones */}
          {data.relaciones && data.relaciones.length > 0 && (
            <section style={cardStyle}>
              <h2 style={cardTitleStyle}>Expedientes relacionados</h2>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {data.relaciones.map((r) => (
                  <div key={r.id_tramite_relacion} style={relacionRowStyle}>
                    <div>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12, color: 'var(--zaris-orange)', fontWeight: 600 }}>
                        {r.numero_expediente_relacionado}
                      </span>
                      <span style={{ fontSize: 12, color: 'var(--fg-3)', fontFamily: 'var(--font-display)', marginLeft: 8 }}>
                        {r.tipo_relacion.replace(/_/g, ' ')}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => navigate(`/tramites/${r.numero_expediente_relacionado}`)}
                      style={btnSmallStyle}
                    >
                      Ver
                    </button>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>

        {/* Columna derecha */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16, position: 'sticky', top: 20, alignSelf: 'flex-start' }}>
          <PanelAcciones
            tramite={data}
            transicionesPermitidas={transData?.transiciones ?? []}
            documentosDesdeEstado={docsData.filter((d) =>
              data.fecha_entrada_estado_actual
                ? new Date(d.fecha_alta) >= new Date(data.fecha_entrada_estado_actual)
                : true,
            )}
            idUsuarioActual={user?.id_usuario}
            onActualizar={() => { void refetch() }}
          />
          <PanelAprobaciones
            numero={data.numero_expediente}
            aprobaciones={data.aprobaciones ?? []}
            onActualizar={() => { void refetch() }}
          />
        </div>
      </div>

      <ModalPedido modo="pedir" abierto={modalPedir} onConfirmar={enviarPedido} onCerrar={() => setModalPedir(false)} />
      <ModalPedido modo="cancelar" abierto={pedidoACancelar !== null} onConfirmar={confirmarCancelacion}
        onCerrar={() => setPedidoACancelar(null)} />

      {showUploader && (
        <FileUploader
          numeroExpediente={data.numero_expediente}
          onExito={() => { void refetch() }}
          onCerrar={() => setShowUploader(false)}
        />
      )}
    </div>
  )
}

function MetaDato({ label, valor, destacar }: { label: string; valor: string; destacar?: boolean }) {
  return (
    <div>
      <p style={{ margin: 0, fontSize: 11, color: 'var(--fg-3)', fontFamily: 'var(--font-display)', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 500 }}>
        {label}
      </p>
      <p style={{ margin: '2px 0 0', fontSize: 13, color: destacar ? 'var(--color-error)' : 'var(--fg-1)', fontFamily: 'var(--font-display)', fontWeight: destacar ? 600 : 400 }}>
        {valor}
      </p>
    </div>
  )
}

const h1Style: React.CSSProperties = {
  fontSize: '1.35rem', fontWeight: 600, letterSpacing: '-0.5px',
  color: 'var(--fg-1)', margin: 0, fontFamily: 'var(--font-display)',
}
const layoutStyle: React.CSSProperties = {
  display: 'grid',
  gridTemplateColumns: 'minmax(0, 1fr) 300px',
  gap: 20,
  alignItems: 'flex-start',
}
const cardStyle: React.CSSProperties = {
  background: 'var(--surface-100)', borderRadius: 'var(--radius-xl)',
  border: '1px solid var(--border-primary)', padding: '20px',
}
const cardTitleStyle: React.CSSProperties = {
  margin: '0 0 14px', fontSize: 14, fontWeight: 600,
  fontFamily: 'var(--font-display)', color: 'var(--fg-1)',
}
const relacionRowStyle: React.CSSProperties = {
  display: 'flex', alignItems: 'center', justifyContent: 'space-between',
  padding: '8px 12px', background: 'var(--surface-300)', borderRadius: 'var(--radius-lg)',
}
const btnBackStyle: React.CSSProperties = {
  display: 'inline-flex', alignItems: 'center', gap: 5,
  background: 'none', border: 'none', cursor: 'pointer',
  fontFamily: 'var(--font-display)', fontSize: 12, color: 'var(--fg-3)',
  padding: 0,
}
const btnOutlineStyle: React.CSSProperties = {
  display: 'inline-flex', alignItems: 'center', gap: 6,
  padding: '8px 14px', borderRadius: 'var(--radius-lg)',
  border: '1px solid var(--border-primary)',
  background: 'transparent', color: 'var(--fg-2)', cursor: 'pointer',
  fontFamily: 'var(--font-display)', fontSize: 13,
}
const btnSmallStyle: React.CSSProperties = {
  display: 'inline-flex', alignItems: 'center', gap: 4,
  padding: '5px 10px', borderRadius: 'var(--radius-lg)',
  border: '1px solid var(--border-primary)',
  background: 'transparent', color: 'var(--fg-2)', cursor: 'pointer',
  fontFamily: 'var(--font-display)', fontSize: 12,
}
const iconBtnStyle: React.CSSProperties = {
  background: 'var(--surface-300)', border: '1px solid var(--border-primary)',
  borderRadius: 'var(--radius-lg)', padding: '8px 9px',
  color: 'var(--fg-3)', cursor: 'pointer', display: 'inline-flex', alignItems: 'center',
}
