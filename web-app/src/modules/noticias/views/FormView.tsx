import { useEffect, useRef, useState } from 'react'
import { useBlocker, useNavigate, useParams } from 'react-router-dom'
import { useNotificationsStore } from '../../../stores/notifications'
import { ConfirmModal } from '../../agenda/components/ConfirmModal'
import { EditorTexto } from '../components/EditorTexto'
import { VistaPrevia } from '../components/VistaPrevia'
import { useEstadoNoticia, useGuardarNoticia, useNoticia } from '../hooks/useNoticias'
import { achicarFoto } from '../lib/achicarFoto'
import { descartarFotos, subirFoto } from '../lib/api'
import { aLocalArgentina, desdeLocalArgentina } from '../lib/formato'
import { LARGOS, type Noticia, type NoticiaIn, type Publicacion } from '../lib/types'
import { PastillaEstado } from '../components/PastillaEstado'
import s from '../Noticias.module.css'

interface Form {
  titulo: string
  resumen: string
  cuerpo: string
  imagenPath: string | null
  imagenUrl: string | null
  imagenAlt: string
  enlace: string
  enlaceTexto: string
  publicacion: Publicacion
  programada: string   // datetime-local, hora de Argentina
  visibleHasta: string // datetime-local, hora de Argentina
}

const VACIO: Form = {
  titulo: '', resumen: '', cuerpo: '', imagenPath: null, imagenUrl: null, imagenAlt: '', enlace: '',
  enlaceTexto: '', publicacion: 'borrador', programada: '', visibleHasta: '',
}

const aLocal = aLocalArgentina
const aIso = (local: string): string | null => desdeLocalArgentina(local)?.toISOString() ?? null

function desdeNoticia(n: Noticia): Form {
  return {
    titulo: n.titulo, resumen: n.resumen, cuerpo: n.cuerpo, imagenPath: n.imagen_path, imagenUrl: n.imagen_url,
    imagenAlt: n.imagen_alt ?? '', enlace: n.enlace ?? '', enlaceTexto: n.enlace_texto ?? '',
    publicacion: n.estado === 'borrador' ? 'borrador' : n.estado === 'programada' ? 'programada' : 'ahora',
    programada: n.estado === 'programada' ? aLocal(n.fecha_publicacion) : '',
    visibleHasta: aLocal(n.visible_hasta),
  }
}

/** Lo que falta o está mal antes de mandar (el backend valida lo mismo). */
function problemas(f: Form): string[] {
  const p: string[] = []
  if (!f.titulo.trim()) p.push('Falta el título.')
  if (!f.resumen.trim()) p.push('Falta el resumen.')
  if (!f.cuerpo.trim()) p.push('Falta el texto.')
  if (f.enlace.trim() && !f.enlace.trim().startsWith('https://')) p.push('El enlace tiene que empezar con https://')
  if (f.publicacion === 'programada' && !f.programada) p.push('Falta la fecha y hora de publicación.')
  return p
}

export function FormView() {
  const { id } = useParams()
  const idNoticia = id && /^[0-9]+$/.test(id) ? Number(id) : null
  const idInvalido = id != null && idNoticia == null  // #/noticias/abc: no es «Nueva noticia»
  const navigate = useNavigate()
  const push = useNotificationsStore((st) => st.push)
  const existente = useNoticia(idNoticia)
  const guardar = useGuardarNoticia()
  const estado = useEstadoNoticia()

  const [form, setForm] = useState<Form>(VACIO)
  const [sucio, setSucio] = useState(false)
  const [subiendo, setSubiendo] = useState(false)
  const [errorFoto, setErrorFoto] = useState<string | null>(null)
  const [errorGuardar, setErrorGuardar] = useState<string | null>(null)
  const [confirmar, setConfirmar] = useState<null | 'baja'>(null)
  const inputFoto = useRef<HTMLInputElement>(null)

  // Fotos que este formulario subió. Las que no quedan en la nota (cancelar, «Quitar foto», cambiarla
  // antes de guardar) se borran de Storage al guardar o al salir; el backend no borra las que una nota usa.
  const subidas = useRef<Set<string>>(new Set())
  const fotoGuardada = useRef<string | null>(null)
  useEffect(() => {
    const descartar = () => {
      const sobran = [...subidas.current].filter((r) => r !== fotoGuardada.current)
      subidas.current.clear()
      if (sobran.length) void descartarFotos(sobran).catch(() => undefined)
    }
    // pagehide: se cierra la pestaña o el shell carga otro documento en el iframe (no hay desmontaje).
    window.addEventListener('pagehide', descartar)
    return () => { window.removeEventListener('pagehide', descartar); descartar() }
  }, [])

  // Hidrata una sola vez por nota y con la lectura hecha al abrirla (no con la copia de la caché: si otra
  // persona la editó, se guardaría encima lo viejo). Un refetch posterior no pisa lo que se está escribiendo.
  // (Ajuste de estado durante el render, el patrón de React para «cuando cambia un dato, reiniciar el estado».)
  const [hidratadaId, setHidratadaId] = useState<number | null>(null)
  if (existente.data && existente.isFetchedAfterMount && hidratadaId !== existente.data.id_noticia) {
    setHidratadaId(existente.data.id_noticia)
    setForm(desdeNoticia(existente.data))
    setSucio(false)
  }

  // Con cambios sin guardar, cualquier salida de la pantalla pide confirmación. Dos caminos:
  // - las navegaciones del propio módulo («Volver al listado», «atrás» del router): useBlocker;
  // - las del shell (menú lateral, «Mi perfil», shellNavigate): el router no las puede frenar porque
  //   cambian el # del iframe desde afuera, así que el shell pregunta antes a `window.zarisConfirmarSalida`
  //   (CLAUDE.md §14) y sigue solo si se confirma.
  // `sucioRef` y no `sucio`: al guardar se navega en el mismo evento, antes de que llegue el estado nuevo.
  const sucioRef = useRef(false)
  useEffect(() => { sucioRef.current = sucio }, [sucio])
  const bloqueo = useBlocker(({ currentLocation, nextLocation }) =>
    sucioRef.current && currentLocation.pathname !== nextLocation.pathname)
  const [salidaShell, setSalidaShell] = useState<(() => void) | null>(null)
  useEffect(() => {
    if (!sucio) return
    const w = window as Window & { zarisConfirmarSalida?: (seguir: () => void) => void }
    w.zarisConfirmarSalida = (seguir) => setSalidaShell(() => seguir)
    return () => { delete w.zarisConfirmarSalida }
  }, [sucio])

  function confirmarSalida() {
    if (salidaShell) {
      const seguir = salidaShell
      setSalidaShell(null)
      sucioRef.current = false
      setSucio(false)
      seguir()
    } else {
      bloqueo.proceed?.()
    }
  }

  function cancelarSalida() {
    setSalidaShell(null)
    if (bloqueo.state === 'blocked') bloqueo.reset?.()
  }

  // Aviso del navegador si se cierra la pestaña con cambios sin guardar.
  useEffect(() => {
    if (!sucio) return
    const avisar = (e: BeforeUnloadEvent) => { e.preventDefault() }
    window.addEventListener('beforeunload', avisar)
    return () => window.removeEventListener('beforeunload', avisar)
  }, [sucio])

  const set = <K extends keyof Form>(k: K, v: Form[K]) => { setForm((f) => ({ ...f, [k]: v })); setSucio(true) }

  async function elegirFoto(archivo: File | undefined) {
    if (!archivo) return
    setErrorFoto(null)
    setSubiendo(true)
    try {
      const foto = await achicarFoto(archivo)
      const { path, url } = await subirFoto(foto)
      subidas.current.add(path)
      setForm((f) => ({ ...f, imagenPath: path, imagenUrl: url }))
      setSucio(true)
    } catch (e) {
      setErrorFoto(e instanceof Error ? e.message : 'No se pudo subir la foto.')
    } finally {
      setSubiendo(false)
      if (inputFoto.current) inputFoto.current.value = ''
    }
  }

  const faltan = problemas(form)

  function enviar(e: React.FormEvent) {
    e.preventDefault()
    if (faltan.length || subiendo || guardar.isPending) return
    setErrorGuardar(null)
    const datos: NoticiaIn = {
      titulo: form.titulo, resumen: form.resumen, cuerpo: form.cuerpo,
      imagen_path: form.imagenPath, imagen_alt: form.imagenAlt.trim() || null,
      enlace: form.enlace.trim() || null, enlace_texto: form.enlaceTexto.trim() || null,
      publicacion: form.publicacion,
      fecha_publicacion: form.publicacion === 'programada' ? aIso(form.programada) : null,
      visible_hasta: aIso(form.visibleHasta),
    }
    guardar.mutate({ id: idNoticia, datos }, {
      onSuccess: (n) => {
        fotoGuardada.current = n.imagen_path  // al desmontar se descartan las demás subidas
        sucioRef.current = false
        setSucio(false)
        push({ kind: 'success', title: idNoticia == null ? 'Noticia creada' : 'Noticia guardada', body: n.titulo })
        navigate('/noticias')
      },
      onError: (err) => setErrorGuardar((err as Error).message),
    })
  }

  function cambiarEstado(activo: boolean) {
    if (idNoticia == null) return
    setConfirmar(null)
    estado.mutate({ id: idNoticia, activo }, {
      onSuccess: () => push({ kind: 'success', title: activo ? 'Noticia reactivada' : 'Noticia dada de baja' }),
      onError: (err) => push({ kind: 'error', title: 'No se pudo cambiar el estado', body: (err as Error).message }),
    })
  }

  if (idNoticia != null && !existente.isError && hidratadaId !== idNoticia) return <div className={s.pagina}><p className={s.nota_muted}>Cargando…</p></div>
  if (idInvalido || (idNoticia != null && existente.isError)) {
    return (
      <div className={s.pagina}>
        <div className={s.error} role="alert">No se encontró la noticia.</div>
        <div><button type="button" className={s.btnContorno} onClick={() => navigate('/noticias')}>Volver al listado</button></div>
      </div>
    )
  }
  const actual = existente.data
  const fechaPrevia = form.publicacion === 'programada' && form.programada ? desdeLocalArgentina(form.programada)
    : actual?.fecha_publicacion && form.publicacion === 'ahora' ? new Date(actual.fecha_publicacion) : null

  return (
    <div className={s.pagina}>
      <header className={s.cabecera}>
        <div>
          <h1 className={s.titulo}>{idNoticia == null ? 'Nueva noticia' : 'Editar noticia'}</h1>
          {actual ? <PastillaEstado estado={actual.estado} /> : null}
        </div>
        <button type="button" className={s.btnContorno}
                onClick={() => navigate('/noticias')}>
          Volver al listado
        </button>
      </header>

      {actual && !actual.activo ? (
        <div className={s.aviso}>Esta noticia está dada de baja: el vecino no la ve. Podés reactivarla abajo.</div>
      ) : null}

      <div className={s.grilla}>
        <form className={s.form} onSubmit={enviar} noValidate>
          <label className={s.campo}>
            <span className={s.etiqueta}>Título</span>
            <input className={s.input} value={form.titulo} maxLength={LARGOS.titulo}
                   onChange={(e) => set('titulo', e.target.value)} />
          </label>
          <label className={s.campo}>
            <span className={s.etiqueta}>Resumen <span className={s.contador}>{form.resumen.length}/{LARGOS.resumen}</span></span>
            <textarea className={s.textareaCorta} value={form.resumen} maxLength={LARGOS.resumen} rows={3}
                      onChange={(e) => set('resumen', e.target.value)} />
            <span className={s.ayuda}>Es lo que se lee en el listado del portal, debajo del título.</span>
          </label>

          <div className={s.campo}>
            <span className={s.etiqueta}>Foto</span>
            {form.imagenUrl ? <img className={s.fotoMini} src={form.imagenUrl} alt="" /> : null}
            <div className={s.fila}>
              <button type="button" className={s.btnContorno} disabled={subiendo}
                      onClick={() => inputFoto.current?.click()}>
                {subiendo ? 'Subiendo…' : form.imagenPath ? 'Cambiar foto' : 'Elegir foto'}
              </button>
              {form.imagenPath ? (
                <button type="button" className={s.btnContorno} disabled={subiendo}
                        onClick={() => { setForm((f) => ({ ...f, imagenPath: null, imagenUrl: null })); setSucio(true) }}>
                  Quitar foto
                </button>
              ) : null}
              <input ref={inputFoto} type="file" accept="image/jpeg,image/png,image/webp" hidden
                     onChange={(e) => elegirFoto(e.target.files?.[0])} />
            </div>
            {errorFoto ? <span className={s.errorCampo}>{errorFoto}</span> : null}
            <span className={s.ayuda}>JPG, PNG o WebP. Se achica sola antes de subirla.</span>
            {form.imagenPath ? (
              <label className={s.campo}>
                <span className={s.etiqueta}>Descripción de la foto (para quien no la puede ver)</span>
                <input className={s.input} value={form.imagenAlt} maxLength={LARGOS.imagen_alt}
                       onChange={(e) => set('imagenAlt', e.target.value)} />
              </label>
            ) : null}
          </div>

          <div className={s.campo}>
            <label className={s.etiqueta} htmlFor="noticia-cuerpo">Texto</label>
            <EditorTexto id="noticia-cuerpo" valor={form.cuerpo} max={LARGOS.cuerpo} onChange={(v) => set('cuerpo', v)} />
          </div>

          <div className={s.fila}>
            <label className={s.campo} style={{ flex: 2 }}>
              <span className={s.etiqueta}>Enlace a más información (opcional)</span>
              <input className={s.input} value={form.enlace} maxLength={LARGOS.enlace} placeholder="https://…"
                     onChange={(e) => set('enlace', e.target.value)} />
            </label>
            <label className={s.campo} style={{ flex: 1 }}>
              <span className={s.etiqueta}>Texto del botón</span>
              <input className={s.input} value={form.enlaceTexto} maxLength={LARGOS.enlace_texto}
                     placeholder="Más información" onChange={(e) => set('enlaceTexto', e.target.value)} />
            </label>
          </div>

          <fieldset className={s.publicacion}>
            <legend className={s.etiqueta}>Publicación</legend>
            {([['borrador', 'Guardar como borrador (el vecino no la ve)'],
               ['ahora', actual?.estado === 'publicada' || actual?.estado === 'vencida' ? 'Publicada' : 'Publicar ahora'],
               ['programada', 'Programar para una fecha y hora']] as const).map(([v, etiqueta]) => (
              <label key={v} className={s.opcion}>
                <input type="radio" name="publicacion" checked={form.publicacion === v}
                       onChange={() => set('publicacion', v)} />
                {etiqueta}
              </label>
            ))}
            {form.publicacion === 'programada' ? (
              <input type="datetime-local" className={s.input} value={form.programada} aria-label="Fecha y hora de publicación"
                     onChange={(e) => set('programada', e.target.value)} />
            ) : null}
            <label className={s.campo}>
              <span className={s.etiqueta}>Visible hasta (opcional)</span>
              <input type="datetime-local" className={s.input} value={form.visibleHasta}
                     onChange={(e) => set('visibleHasta', e.target.value)} />
              <span className={s.ayuda}>Después de esa fecha deja de verse en el portal.</span>
            </label>
          </fieldset>

          {/* Región siempre montada: un lector de pantalla anuncia lo que falta cuando aparece o cambia. */}
          <div role="status" aria-live="polite">
            {faltan.length && sucio ? (
              <ul className={s.faltan} aria-label="Falta completar">{faltan.map((f) => <li key={f}>{f}</li>)}</ul>
            ) : null}
          </div>
          {errorGuardar ? <div className={s.error} role="alert">{errorGuardar}</div> : null}

          <div className={s.fila}>
            <button type="submit" className={s.btnAcento} disabled={faltan.length > 0 || subiendo || guardar.isPending}>
              {guardar.isPending ? 'Guardando…' : 'Guardar'}
            </button>
            {actual ? (
              actual.activo ? (
                <button type="button" className={s.btnPeligro} onClick={() => setConfirmar('baja')}>Dar de baja</button>
              ) : (
                <button type="button" className={s.btnContorno} onClick={() => cambiarEstado(true)}>Reactivar</button>
              )
            ) : null}
          </div>
        </form>

        <VistaPrevia titulo={form.titulo} resumen={form.resumen} cuerpo={form.cuerpo} imagenUrl={form.imagenUrl}
                     imagenAlt={form.imagenAlt || null} enlace={form.enlace.trim().startsWith('https://') ? form.enlace.trim() : null}
                     enlaceTexto={form.enlaceTexto || null} fecha={fechaPrevia} />
      </div>

      <ConfirmModal
        open={confirmar === 'baja'}
        title="Dar de baja la noticia"
        message="El vecino deja de verla en el portal. Podés reactivarla después."
        confirmLabel="Dar de baja"
        danger
        onConfirm={() => cambiarEstado(false)}
        onCancel={() => setConfirmar(null)}
      />
      <ConfirmModal
        open={bloqueo.state === 'blocked' || salidaShell != null}
        title="Salir sin guardar"
        message="Hay cambios sin guardar. Si salís, se pierden."
        confirmLabel="Salir sin guardar"
        danger
        onConfirm={confirmarSalida}
        onCancel={cancelarSalida}
      />
    </div>
  )
}
