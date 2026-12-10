# Genera backend/migrations/153b_ayuda_contenido_inicial.sql desde la lista aprobada por César (2026-12-10).
import sys

P = []  # (codigo, tema, pantalla, modulo, pregunta, respuesta, palabras, enlace, enlace_texto)


def q(codigo, tema, pantalla, modulo, pregunta, respuesta, palabras="", enlace=None, enlace_texto=None):
    P.append((codigo, tema, pantalla, modulo, pregunta, respuesta.strip(), palabras, enlace, enlace_texto))


# ── Usar el portal ──────────────────────────────────────────────────────────────────────────────
q("portal.que_puedo_hacer", "portal", "inicio", None, "¿Qué puedo hacer desde el portal?",
  """Desde el portal podés hacer reclamos, reportar emergencias, sacar turnos, reservar entradas para eventos e iniciar trámites del municipio, y seguir cómo avanza cada uno.

En Inicio tenés un resumen de todo. En Historial ves toda tu actividad con el municipio en un solo lugar, y en Alertas, las novedades.

Según tu municipio, algunas de estas opciones pueden no estar disponibles.""",
  "app, sirve, servicios, para que sirve")
q("portal.instalar", "portal", "inicio", None, "¿Cómo instalo la app en mi teléfono?",
  """En Cuenta, en «La app en tu teléfono», tocá «¿Cómo se instala?» y seguí los pasos de tu teléfono.

En Android: abrí el portal en Chrome, tocá el menú (los tres puntos, arriba a la derecha) y elegí «Instalar app» o «Agregar a pantalla principal».

En iPhone: abrí el portal en Safari, tocá el botón Compartir (el cuadrado con la flecha hacia arriba) y elegí «Agregar a inicio».

La app queda con su ícono, como cualquier otra, y así podés recibir las notificaciones del municipio.""",
  "instalar, descargar, bajar, icono, celular, android, iphone, play store", "configuracion", "Ir a Cuenta")
q("portal.computadora", "portal", None, None, "¿Puedo usar el portal desde la computadora?",
  """Sí. Abrí la misma dirección del portal en el navegador de la computadora e ingresá con tu usuario y contraseña. Vas a ver lo mismo que en el teléfono: tus reclamos, turnos, entradas, trámites y emergencias.""",
  "pc, notebook, navegador, escritorio, web")
q("portal.version_nueva", "portal", "acerca", None, "Me aparece un aviso de versión nueva. ¿Qué hago?",
  """Tocá «Actualizar» en el aviso: la app se recarga con la versión nueva. Lo que ya enviaste queda guardado.

También podés buscar actualizaciones en Cuenta → «Acerca de» → «Buscar actualizaciones».""",
  "actualizar, actualizacion, version, aviso")
q("portal.sin_conexion", "portal", None, None, "La app no carga o dice «Sin conexión». ¿Qué hago?",
  """Revisá que tengas internet (datos o wifi) y volvé a intentar.

Si sigue sin cargar, cerrá la app y abrila de nuevo. Si tenés un aviso de versión nueva, tocá «Actualizar».

Si el problema sigue, probá más tarde: puede ser un corte momentáneo.""",
  "no anda, no funciona, error, falla, no carga, internet, conexion")

# ── Tu cuenta ───────────────────────────────────────────────────────────────────────────────────
q("cuenta.registrarme", "cuenta", "registro", None, "¿Cómo me registro?",
  """En la pantalla de inicio del portal tocá «Registrarme» y completá tus datos.

Después te llega un correo: abrí el enlace, elegí una contraseña y tocá «Generar mi usuario». Ahí te asignamos tu número de usuario y ya podés ingresar.

Si el municipio ya te tiene cargado, usá «Ya estoy registrado en el municipio».""",
  "registrarse, crear cuenta, alta, inscribirme, usuario nuevo", "registro", "Ir al registro")
q("cuenta.datos_registro", "cuenta", "registro", None, "¿Qué datos me piden para registrarme y por qué?",
  """Te pedimos tus datos de identidad (documento, sexo, CUIL, nombre, apellido, fecha de nacimiento y nacionalidad), tu domicilio, tu teléfono y tu correo.

Sirven para identificarte en todas tus gestiones con el municipio y para avisarte cómo avanzan. El correo además lo usamos para confirmar tu registro.

Cómo se usan y quién los ve lo explica «Cómo usamos tus datos».""",
  "datos personales, cuil, documento, por que piden", "privacidad", "Ver cómo usamos tus datos")
q("cuenta.dni_registrado", "cuenta", "registro", None, "Mi DNI ya está registrado. ¿Qué hago?",
  """Si te aparece «Ya hay una persona registrada con ese documento», es porque el municipio ya te tiene cargado o porque ya te registraste antes.

Usá «Ya estoy registrado en el municipio», ingresá tu documento y te mandamos un correo para que generes tu usuario.""",
  "documento repetido, ya existe, ya registrado, duplicado")
q("cuenta.ya_cargado", "cuenta", "registro", None, "El municipio ya me cargó. ¿Cómo genero mi usuario?",
  """En el registro tocá «Ya estoy registrado en el municipio», ingresá tu documento y tocá «Enviarme el correo».

Te llega un correo a la casilla que tiene registrada el municipio: abrí el enlace, elegí una contraseña y tocá «Generar mi usuario».

Si el correo no te llega porque esa casilla ya no la usás, acercate a una oficina de atención del municipio para actualizarla.""",
  "generar usuario, ya estoy registrado, me cargaron, cuenta existente")
q("cuenta.no_llega_activacion", "cuenta", "activar", None, "No me llegó el correo para confirmar el registro.",
  """Puede tardar unos minutos. Revisá la carpeta de correo no deseado (spam) y la de promociones.

Si no aparece, pedí otro desde el registro con «Ya estoy registrado en el municipio»: podés pedir uno nuevo cada 5 minutos.

Si te registraste con un correo equivocado, acercate a una oficina de atención del municipio para corregirlo.""",
  "mail, email, correo, no llega, activacion, confirmar registro, spam", "registro", "Ir al registro")
q("cuenta.enlace_vencido", "cuenta", "activar", None, "El enlace del correo venció o ya se usó.",
  """El enlace para generar tu usuario dura 7 días y sirve una sola vez.

Si ya generaste tu usuario, ingresá con tu documento, tu número de usuario o tu correo. Si no, tocá «Pedir un correo nuevo»: solo necesitás tu documento.""",
  "link vencido, expirado, no funciona el enlace, caducado", "ingreso", "Ir al ingreso")
q("cuenta.como_ingreso", "cuenta", "ingreso", None, "¿Con qué datos ingreso?",
  """Ingresá con tu DNI, tu número de usuario o tu correo, y tu contraseña.

Si te equivocás 5 veces seguidas, la cuenta se bloquea por 15 minutos. Esperá y volvé a probar, o usá «Olvidé mi contraseña».""",
  "login, entrar, iniciar sesion, usuario, bloqueada")
q("cuenta.olvide_clave", "cuenta", "ingreso", None, "Olvidé mi contraseña.",
  """En la pantalla de ingreso tocá «Olvidé mi contraseña», ingresá tu DNI, tu número de usuario o tu correo y tocá «Enviar correo».

Te llega un correo con un enlace que dura 24 horas. Abrilo, elegí la contraseña nueva (mínimo 8 caracteres) y tocá «Guardar y entrar».""",
  "clave, password, recuperar, restablecer, cambiar contraseña", "recuperar", "Recuperar la contraseña")
q("cuenta.no_llega_recuperar", "cuenta", "recuperar", None, "No me llega el correo para cambiar la contraseña.",
  """Puede tardar unos minutos. Revisá la carpeta de correo no deseado (spam) y la de promociones.

El correo solo sale si los datos corresponden a una cuenta activa, y llega a la casilla registrada. Si pediste uno hace poco, esperá 5 minutos antes de pedir otro.

Si esa casilla ya no la usás, acercate a una oficina de atención del municipio para actualizarla.""",
  "mail, email, no llega, recuperar clave, spam")
q("cuenta.numero_usuario", "cuenta", "datos_personales", None, "¿Dónde veo mi número de usuario?",
  """En Cuenta, en tus datos, figura tu número de usuario. Te lo mostramos también cuando lo generaste.

Podés usarlo para ingresar, en lugar de tu documento o tu correo.""",
  "numero, usuario, nro de usuario", "configuracion", "Ir a Cuenta")
q("cuenta.cambiar_datos", "cuenta", "datos_personales", None, "¿Cómo cambio mi teléfono o mi domicilio?",
  """En Cuenta, en tus datos, tocá «Editar teléfono» o «Editar domicilio», corregilo y tocá «Guardar cambios».

El teléfono va con código de área y sin el 0: 10 dígitos en total (por ejemplo, 1164295018).""",
  "modificar, actualizar, telefono, celular, direccion, domicilio, mudanza", "configuracion", "Ir a Cuenta")
q("cuenta.corregir_identidad", "cuenta", "datos_personales", None, "Me equivoqué en el nombre, el DNI o el correo. ¿Cómo lo corrijo?",
  """Los datos de identidad y el correo electrónico solo se corrigen en el municipio, para proteger tu cuenta. Acercate a una oficina de atención con tu documento.

El teléfono y el domicilio sí los podés cambiar vos desde Cuenta.""",
  "error, corregir, nombre mal, dni mal, cambiar correo, cambiar email")
q("cuenta.foto", "cuenta", "configuracion", None, "¿Cómo cambio o quito mi foto de perfil?",
  """En Cuenta tocá «Cargar foto» o «Cambiar foto», elegí la imagen y tocá «Guardar foto». Para sacarla, tocá «Quitar».

La foto tiene que medir al menos 100 × 100 píxeles. Se recorta en forma cuadrada automáticamente.""",
  "foto, imagen, avatar, perfil")

# ── Reclamos ────────────────────────────────────────────────────────────────────────────────────
q("reclamos.que_es", "reclamos", "reclamos", "reclamos", "¿Qué es un reclamo y cuándo conviene hacerlo?",
  """Un reclamo es un aviso al municipio de un problema en la vía pública o en un servicio: un bache, una luminaria apagada, basura acumulada, un árbol caído, y otros.

Si hay riesgo para alguien o es urgente, no hagas un reclamo: reportá una emergencia o llamá al 911.""",
  "queja, denuncia, problema, aviso, para que sirve", "reclamo_nuevo", "Hacer un reclamo")
q("reclamos.como_hago", "reclamos", "reclamo_nuevo", "reclamos", "¿Cómo hago un reclamo?",
  """En Inicio o en Mis reclamos tocá «Nuevo reclamo».

Elegí el tipo de reclamo, contá qué pasa, sumá fotos si tenés e indicá la dirección. Después tocá «Enviar reclamo».

Al enviarlo se abre el reclamo con su número. Lo seguís desde Mis reclamos.""",
  "nuevo reclamo, reclamar, denunciar, pozo, bache, luz, basura", "reclamo_nuevo", "Hacer un reclamo")
q("reclamos.no_encuentro_tipo", "reclamos", "reclamo_nuevo", "reclamos", "No encuentro el tipo de reclamo que busco.",
  """En «Tipo de reclamo» escribí una palabra corta que describa el problema, por ejemplo «bache», «luminaria» o «ruido», y elegí de la lista la opción que más se parezca.

Si ninguna encaja, elegí la más cercana y explicá bien el problema en «¿Qué querés reportar?».""",
  "tipo, categoria, no aparece, no esta en la lista")
q("reclamos.ubicacion", "reclamos", "reclamo_nuevo", "reclamos", "¿Cómo marco el lugar exacto en el mapa?",
  """En «Dirección» escribí la calle y la altura y elegí la opción correcta de la lista.

Si querés marcar el punto exacto, tocá el lugar en el mapa o arrastrá el pin. Con «Quitar pin» lo sacás. Marcar el punto es opcional, pero ayuda a encontrar el problema.""",
  "direccion, mapa, pin, ubicacion, lugar, calle, gps")
q("reclamos.fotos", "reclamos", "reclamo_nuevo", "reclamos", "¿Puedo agregar fotos? ¿Cuántas?",
  """Sí: hasta 5 fotos por reclamo, de hasta 10 MB cada una. Tocá «Sacar foto» para usar la cámara o «Elegir de galería».

Las fotos son opcionales, pero ayudan a resolver el reclamo más rápido.""",
  "foto, imagen, camara, adjuntar, galeria")
q("reclamos.seguir", "reclamos", "reclamo_detalle", "reclamos", "¿Cómo sigo el estado de mi reclamo?",
  """En Mis reclamos tocá el reclamo. Vas a ver su estado, los datos que cargaste, las fotos y el seguimiento con cada novedad.

Cuando cambia el estado te avisamos en Alertas y, si tenés las notificaciones activadas, también en tu teléfono.""",
  "seguimiento, estado, ver reclamo, como va, numero de reclamo", "reclamos", "Ir a Mis reclamos")
q("reclamos.estados", "reclamos", "reclamo_detalle", "reclamos", "¿Qué significa cada estado de un reclamo?",
  """Sin asignar: el municipio lo recibió y todavía no lo tomó un equipo.

En gestión: un equipo del municipio lo está trabajando.

En espera: está detenido hasta que se resuelva algo previo (por ejemplo, un material o un permiso).

Resuelto: el municipio terminó el trabajo. Si hay una resolución, la ves en el detalle.

Cancelado: el reclamo no va a seguir (por ejemplo, porque estaba repetido o no corresponde al municipio).""",
  "estado, sin asignar, en gestion, en espera, resuelto, cancelado")
q("reclamos.sigue_problema", "reclamos", "reclamo_detalle", "reclamos", "Mi reclamo figura resuelto pero el problema sigue. ¿Qué hago?",
  """Si te llega la encuesta de satisfacción, contá ahí que el problema sigue: el municipio la lee.

También podés hacer un reclamo nuevo y mencionar en la descripción el número del reclamo anterior.""",
  "no lo arreglaron, sigue igual, mal resuelto, reabrir", "reclamo_nuevo", "Hacer un reclamo")

# ── Trámites ────────────────────────────────────────────────────────────────────────────────────
q("tramites.cuales", "tramites", "tramites", "tramites", "¿Qué trámites puedo hacer desde el portal?",
  """Los que tu municipio ofrece desde la app. Para verlos, tocá «Nuevo trámite» en Mis trámites: aparece la lista con una descripción de cada uno.

Si un trámite no está en la lista, se hace de forma presencial en el municipio.""",
  "tramite, expediente, gestion, que puedo tramitar", "tramite_nuevo", "Ver los trámites")
q("tramites.como_inicio", "tramites", "tramite_nuevo", "tramites", "¿Cómo inicio un trámite?",
  """En Inicio o en Mis trámites tocá «Nuevo trámite».

Elegí el trámite, completá los datos que pide, subí los documentos y tocá «Iniciar trámite».

Te avisamos por la app y por correo cada vez que avance.""",
  "iniciar, empezar, nuevo tramite, expediente", "tramite_nuevo", "Iniciar un trámite")
q("tramites.documentos", "tramites", "tramite_nuevo", "tramites", "¿Qué documentos necesito y en qué formato los subo?",
  """Cada trámite indica qué documentos pide. Debajo de cada uno ves los formatos que acepta (por ejemplo, PDF o JPG) y el tamaño máximo por archivo.

En cada envío los archivos pueden sumar hasta 24 MB. Si el trámite no pide documentos para iniciarlo, te lo indica.""",
  "archivos, adjuntar, subir, pdf, foto, documentacion, requisitos")
q("tramites.etapa", "tramites", "tramite_detalle", "tramites", "¿Cómo sé en qué etapa está mi trámite?",
  """En Mis trámites tocá el trámite. Vas a ver su estado, los datos que cargaste, tus documentos y el historial con cada movimiento.

Cada vez que avanza te avisamos en Alertas y por correo.""",
  "estado, seguimiento, como va, expediente, numero", "tramites", "Ir a Mis trámites")
q("tramites.pedido", "tramites", "tramite_detalle", "tramites", "El municipio me pide algo en un trámite. ¿Cómo respondo?",
  """En Mis trámites, el trámite figura con «Te piden algo» o «Falta un documento». Tocalo: arriba vas a ver «El municipio te pide algo».

Escribí tu respuesta, adjuntá los archivos que te pidan y tocá «Responder».

Respondé a tiempo: si no contestás, el trámite puede quedar desistido.""",
  "responder, pedido, me piden, falta documento, completar", "tramites", "Ir a Mis trámites")
q("tramites.empresa", "tramites", "tramite_nuevo", "tramites", "¿Puedo iniciar un trámite a nombre de una empresa?",
  """Sí, si la empresa está registrada en tu cuenta y tu forma de representarla te permite actuar (representante legal o apoderado especial).

En «Nuevo trámite», el portal te pregunta «¿A nombre de quién iniciás el trámite?»: elegí la empresa. Algunos trámites además piden que tu representación esté validada en el municipio.""",
  "empresa, comercio, sociedad, cuit, razon social, a nombre de", "empresas", "Ir a Mis empresas")
q("tramites.identidad_validada", "tramites", "tramite_nuevo", "tramites", "Un trámite me pide la identidad validada. ¿Qué significa?",
  """Algunos trámites solo se pueden iniciar desde la app si el municipio ya confirmó tu identidad en persona.

Para validarla, acercate a una oficina de atención del municipio con tu documento. Después ya vas a poder iniciar esos trámites.""",
  "validar identidad, verificar, no me deja iniciar, documento")
q("tramites.rechazado", "tramites", "tramite_detalle", "tramites", "Mi trámite fue rechazado o desistido. ¿Qué puedo hacer?",
  """Rechazado: el municipio lo resolvió de forma desfavorable. En el historial del trámite ves los movimientos.

Desistido: el municipio te pidió algo y no llegó la respuesta a tiempo, aunque te avisamos antes.

En los dos casos podés iniciar un trámite nuevo. Si tenés dudas sobre el motivo, consultá en una oficina de atención del municipio.""",
  "rechazo, desistido, cerrado, archivado, denegado", "tramite_nuevo", "Iniciar un trámite")

# ── Turnos ──────────────────────────────────────────────────────────────────────────────────────
q("turnos.como_saco", "turnos", "turno_nuevo", "turnos", "¿Cómo saco un turno?",
  """En Inicio o en Mis turnos tocá «Nuevo turno».

Elegí para qué necesitás el turno, después el día y el horario, y tocá «Confirmar turno». Si querés, podés agregar algo que debamos saber.

El turno aparece en Mis turnos.""",
  "turno, reservar, pedir turno, sacar turno, cita", "turno_nuevo", "Pedir un turno")
q("turnos.sin_horarios", "turnos", "turno_nuevo", "turnos", "No hay horarios disponibles. ¿Qué hago?",
  """Los horarios se muestran para los próximos 14 días. Si no hay lugar, probá más adelante: se liberan turnos cuando otros vecinos cancelan.

También podés probar con otro servicio, si hay uno que te sirva.""",
  "sin turnos, no hay lugar, agotado, horarios")
q("turnos.por_que_confirmar", "turnos", "turnos", "turnos", "¿Por qué me piden que confirme el turno?",
  """Dos días antes del turno te pedimos que confirmes que vas a ir. Si no podés, avisá con «No voy a ir»: el lugar queda libre para otro vecino.

Confirmá desde Mis turnos o desde el correo que te mandamos. Si sacaste el turno con menos de dos días de anticipación, ya queda confirmado.

El día anterior te mandamos un recordatorio.""",
  "confirmar, confirmacion, voy a ir, aviso, recordatorio", "turnos", "Ir a Mis turnos")
q("turnos.no_confirmo", "turnos", "confirmar", "turnos", "¿Qué pasa si no confirmo el turno a tiempo?",
  """Tenés tiempo de confirmar hasta 24 horas antes del turno. Antes te mandamos un segundo aviso.

Si no confirmás, el turno queda sin efecto y el lugar se libera para otro vecino. Si todavía lo necesitás, podés sacar uno nuevo.""",
  "sin efecto, se libero, perdi el turno, vencido, no confirme", "turno_nuevo", "Pedir un turno")
q("turnos.cancelar", "turnos", "turnos", "turnos", "¿Cómo cancelo un turno?",
  """En Mis turnos, en el turno, tocá «Cancelar turno» y después «Sí, cancelar turno». Si te llegó el pedido de confirmación, también podés tocar «No voy a ir».

Cancelar a tiempo deja el lugar libre para otro vecino.""",
  "anular, no puedo ir, dar de baja turno", "turnos", "Ir a Mis turnos")
q("turnos.donde_cuando", "turnos", "turnos", "turnos", "¿Dónde veo el lugar y la hora de mi turno?",
  """En Mis turnos ves el día, la hora, el servicio y quién te atiende o el lugar de cada turno.

Si el municipio cambia el día, la hora o el lugar, te avisamos en Alertas y por correo.""",
  "hora, dia, lugar, direccion, donde es", "turnos", "Ir a Mis turnos")
q("turnos.cancelado_municipio", "turnos", None, "turnos", "El municipio canceló mi turno. ¿Qué hago?",
  """Si el municipio tuvo que cancelar tu turno, te avisamos en Alertas y por correo. No hace falta que hagas nada más.

Si todavía lo necesitás, sacá un turno nuevo.""",
  "cancelaron, suspendido, cancelado por el municipio", "turno_nuevo", "Pedir un turno")

# ── Entradas y eventos ──────────────────────────────────────────────────────────────────────────
q("entradas.reservar", "entradas", "eventos", "entradas", "¿Cómo reservo una entrada para un evento?",
  """En Mis entradas tocá «Ver eventos disponibles», elegí el evento y tocá «Reservar entrada».

La entrada aparece en Mis entradas, con su código QR.""",
  "evento, entrada, reservar, ticket, show, actividad", "eventos", "Ver los eventos")
q("entradas.sin_cupo", "entradas", "eventos", "entradas", "El evento no tiene cupo. ¿Qué hago?",
  """Si dice «Sin cupo disponible», ya se reservaron todas las entradas. Volvé a mirar más adelante: si alguien cancela, el lugar se libera.""",
  "agotado, sin lugar, lleno, no hay entradas")
q("entradas.mostrar_qr", "entradas", "entradas", "entradas", "¿Dónde está mi entrada y cómo la muestro en la puerta?",
  """En Mis entradas tocá «Mostrar mi QR» y mostralo en la entrada del evento para acreditarte.""",
  "qr, codigo, ticket, entrada, acreditar, puerta", "entradas", "Ir a Mis entradas")
q("entradas.confirmar", "entradas", "entradas", "entradas", "¿Tengo que confirmar la entrada?",
  """Sí. Dos días antes del evento te pedimos que confirmes que vas a ir, desde Mis entradas o desde el correo. Tenés tiempo hasta 24 horas antes del evento.

Si no confirmás, la entrada queda sin efecto y el lugar se libera para otro vecino. Si reservaste con menos de dos días de anticipación, ya queda confirmada.""",
  "confirmar, confirmacion, voy a ir", "entradas", "Ir a Mis entradas")
q("entradas.cancelar", "entradas", "entradas", "entradas", "¿Cómo cancelo una entrada?",
  """En Mis entradas, en la entrada, tocá «Cancelar entrada» y después «Sí, cancelar entrada». Si te llegó el pedido de confirmación, también podés tocar «No voy a ir».

Cancelar deja el lugar libre para otro vecino.""",
  "anular, no puedo ir, devolver entrada", "entradas", "Ir a Mis entradas")
q("entradas.suspendido", "entradas", None, "entradas", "El evento fue suspendido. ¿Qué pasa con mi entrada?",
  """Si el municipio suspende el evento, te avisamos en Alertas y por correo, y en Mis entradas lo vas a ver suspendido. No hace falta que hagas nada.""",
  "cancelado, suspendido, se suspendio, evento cancelado")

# ── Emergencias ─────────────────────────────────────────────────────────────────────────────────
q("emergencias.sos_o_911", "emergencias", "emergencias", "emergencias", "¿Cuándo uso el botón SOS y cuándo llamo al 911?",
  """Si hay riesgo de vida o necesitás ayuda inmediata, llamá al 911.

El botón SOS avisa al Centro de Operaciones del municipio. Está en el centro de la barra de abajo del teléfono (en la computadora, arriba) y tiene cinco opciones: Seguridad, Incendio, Asistencia, Accidente de tránsito y Tormenta.

«Seguridad» es la alerta de pánico: se envía sola apenas el teléfono obtiene tu ubicación. Las otras opciones te piden confirmar el tipo de incidente y la dirección antes de enviar.""",
  "sos, panico, emergencia, 911, urgencia, boton rojo, alerta")
q("emergencias.despues", "emergencias", "emergencia_nueva", "emergencias", "¿Qué pasa después de que envío una alerta o un reporte?",
  """El Centro de Operaciones del municipio lo recibe y te damos un número de seguimiento.

Una alerta de pánico la atiende un operador de inmediato y puede llamarte: tené el teléfono a mano. Un reporte se atiende según su prioridad.

Podés seguir el estado en Mis emergencias.""",
  "despues de enviar, que pasa, me llaman, seguimiento", "emergencias", "Ir a Mis emergencias")
q("emergencias.no_urgente", "emergencias", "emergencia_nueva", "emergencias", "¿Cómo reporto una emergencia que no es urgente?",
  """En Mis emergencias tocá «Reportar emergencia». Elegí qué está pasando, indicá la dirección, y si querés una referencia del lugar y más detalles. Después tocá «Enviar reporte».

Si es un problema que no es una emergencia (un bache, una luminaria), hacé un reclamo.""",
  "reportar, avisar, incidente, formulario", "emergencia_nueva", "Reportar una emergencia")
q("emergencias.ubicacion", "emergencias", "emergencia_nueva", "emergencias", "La ubicación sale mal o no se detecta. ¿Qué hago?",
  """Podés corregir la dirección a mano: escribí la calle y la altura.

Para que se detecte bien, permití el acceso a la ubicación (en Cuenta, «Ubicación») y, cuando el teléfono pregunte, elegí ubicación «Precisa» en lugar de «Aproximada». Si el permiso está bloqueado, activalo en los ajustes del navegador o del teléfono.""",
  "gps, ubicacion, direccion mal, no detecta, permiso", "configuracion", "Ir a Cuenta")
q("emergencias.seguir", "emergencias", "emergencias", "emergencias", "¿Cómo sigo una emergencia que reporté?",
  """En Mis emergencias ves cada alerta o reporte con su número y su estado. Las novedades también te llegan en Alertas.""",
  "seguimiento, estado, numero, como va", "emergencias", "Ir a Mis emergencias")
q("emergencias.sin_querer", "emergencias", "emergencias", "emergencias", "Toqué el botón SOS sin querer. ¿Qué hago?",
  """Si todavía dice que está buscando tu ubicación, tocá «Cancelar y volver al inicio»: no se envía nada.

Si la alerta ya se envió, no se puede anular desde la app. Un operador puede llamarte: atendé y explicale que fue sin querer.""",
  "sin querer, error, por equivocacion, cancelar alerta, panico")

# ── Empresas ────────────────────────────────────────────────────────────────────────────────────
q("empresas.registrar", "empresas", "empresa_nueva", None, "¿Cómo registro una empresa que represento?",
  """En Cuenta, en «Mis empresas», tocá «Ver y registrar empresas» y después «Registrar una empresa».

Elegí cómo la representás y completá el CUIT, el nombre o razón social, la actividad, el domicilio y el contacto. Tocá «Registrar la empresa».

Al correo de la empresa le llega un enlace para verificarlo.""",
  "empresa, comercio, cuit, sociedad, alta empresa, negocio", "empresas", "Ir a Mis empresas")
q("empresas.roles", "empresas", "empresa_nueva", None, "¿Qué diferencia hay entre representante legal, apoderado y contacto autorizado?",
  """Es la forma en que representás a la empresa, y define qué podés hacer en su nombre.

Representante legal y apoderado especial: pueden iniciar trámites y actuar en nombre de la empresa.

Las demás formas (por ejemplo, contacto autorizado o apoderado sin poder especial) solo pueden ver los trámites de la empresa, sin actuar.""",
  "representante, apoderado, contacto, poder, que puedo hacer")
q("empresas.no_puedo_tramitar", "empresas", "empresas", None, "¿Por qué no puedo hacer trámites a nombre de mi empresa?",
  """Puede ser por alguno de estos motivos:

Tu forma de representarla no te permite actuar: vas a ver «Solo lectura».

El trámite pide que tu representación esté validada en el municipio: acercate a una oficina de atención con el estatuto o el poder.

El municipio todavía no ofrece trámites de empresa desde la app.""",
  "solo lectura, no me deja, empresa, representacion validada")
q("empresas.historial", "empresas", "historial", None, "¿Cómo veo lo que hice a nombre de una empresa?",
  """En Historial, y también en Mis trámites, elegí la empresa en «De quién». Para volver a lo tuyo, elegí «Míos».""",
  "empresa, historial, tramites de la empresa, de quien", "historial", "Ir al Historial")

# ── Avisos ──────────────────────────────────────────────────────────────────────────────────────
q("avisos.como_avisa", "avisos", "alertas", None, "¿Cómo me avisa el municipio de las novedades?",
  """Todas las novedades de tus reclamos, emergencias, turnos, entradas y trámites, y los avisos del municipio, quedan en Alertas.

Además, si activás las notificaciones te llegan al teléfono, y lo importante (turnos, entradas, trámites) también te llega por correo.

Con «Marcar todas como leídas» limpiás las pendientes.""",
  "avisos, alertas, novedades, notificaciones, correo", "alertas", "Ir a Alertas")
q("avisos.activar_notificaciones", "avisos", "configuracion", None, "¿Cómo activo las notificaciones en el teléfono?",
  """En Cuenta, en «Notificaciones en este dispositivo», tocá «Activar notificaciones» y aceptá el permiso que pide el teléfono.

En iPhone y iPad las notificaciones funcionan con la app instalada: primero instalala (en Cuenta, «La app en tu teléfono») y activalas desde ahí.""",
  "notificaciones, push, avisos, activar, permiso", "configuracion", "Ir a Cuenta")
q("avisos.no_llegan", "avisos", "configuracion", None, "No me llegan las notificaciones.",
  """Revisá en Cuenta, «Notificaciones en este dispositivo», que estén activadas.

Si dice que están bloqueadas, permitilas desde los ajustes del navegador o del teléfono y volvé a entrar. En iPhone tienen que estar activadas desde la app instalada.

Aunque no te lleguen, los avisos quedan siempre en Alertas.""",
  "no llegan, notificaciones, bloqueadas, push")
q("avisos.encuesta", "avisos", None, None, "Me llegó una encuesta de satisfacción. ¿Es del municipio?",
  """Sí. Cuando termina un reclamo, un turno, un evento o un trámite, el municipio te manda una encuesta corta por correo para saber cómo te atendieron.

Responderla es voluntario y ayuda a mejorar el servicio. Si algo no salió bien, contalo ahí: el municipio la lee.""",
  "encuesta, opinion, satisfaccion, calificar, correo")
q("avisos.historial", "avisos", "historial", None, "¿Qué es el Historial?",
  """Es toda tu actividad con el municipio en un solo lugar: reclamos, emergencias, turnos, entradas y trámites. Podés filtrar por tipo y, si representás empresas, por «De quién».""",
  "historial, actividad, todo, resumen", "historial", "Ir al Historial")

# ── Tus datos y privacidad ──────────────────────────────────────────────────────────────────────
q("privacidad.datos", "privacidad", "privacidad", None, "¿Qué hace el municipio con mis datos?",
  """El aviso «Cómo usamos tus datos» explica para qué se usan, quién los ve, cuánto tiempo se guardan y cómo ejercer tus derechos. Está en Cuenta, en «Privacidad y cuenta», y en el registro.""",
  "datos personales, privacidad, ley, proteccion de datos", "privacidad", "Ver cómo usamos tus datos")
q("privacidad.ubicacion", "privacidad", "configuracion", None, "¿Para qué me pide la ubicación la app?",
  """La ubicación se usa para que, en una emergencia, tu dirección se complete sola con el GPS.

Podés permitirla o no en Cuenta, en «Ubicación». Si la permitís, elegí «Precisa» cuando el teléfono pregunte.""",
  "gps, ubicacion, permiso, localizacion", "configuracion", "Ir a Cuenta")
q("privacidad.baja", "privacidad", "baja_cuenta", None, "¿Cómo doy de baja mi cuenta y qué pasa con mis reclamos, turnos y trámites?",
  """En Cuenta, en «Privacidad y cuenta», tocá «Dar de baja mi cuenta» y confirmá con tu contraseña.

Al darla de baja, la cuenta se cierra y no te escribimos más. Los turnos y entradas que tengas se cancelan. Tus reclamos y trámites siguen su curso, pero sin avisos. Tus registros se conservan, porque el municipio está obligado a guardarlos.

Te mandamos un correo con el detalle.""",
  "baja, borrar cuenta, eliminar cuenta, cerrar cuenta", "baja_cuenta", "Dar de baja la cuenta")
q("privacidad.volver", "privacidad", "cuenta_dada_de_baja", None, "Di de baja mi cuenta. ¿Cómo vuelvo a usar el portal?",
  """En el registro tocá «Ya estoy registrado en el municipio», ingresá tu documento y te mandamos un correo.

Abrí el enlace y elegí una contraseña nueva: la cuenta vuelve a estar activa, con tu mismo número de usuario.""",
  "volver, reactivar, recuperar cuenta, baja", "registro", "Ir al registro")

assert len(P) == 66, len(P)
codigos = [p[0] for p in P]
assert len(set(codigos)) == len(codigos)


def lit(v):
    if v is None:
        return "NULL"
    assert "$t$" not in v
    return "$t$" + v + "$t$"


orden = {}
filas = []
for c, tema, pant, mod, pre, resp, pal, enl, enlt in P:
    orden[tema] = orden.get(tema, 0) + 1
    filas.append(f"    ({lit(c)}, 'vecino', {lit(tema)}, {lit(pant)}, {lit(mod)},\n     {lit(pre)},\n     {lit(resp)},\n"
                 f"     {lit(pal or None)}, {lit(enl)}, {lit(enlt)}, {orden[tema]}, TRUE)")

sql = """-- 153b — Base de conocimiento: preguntas iniciales de ZARIS para el vecino (66).
-- Lista aprobada por César el 2026-12-10 (planes/AYUDA_VECINO_LISTA_PREGUNTAS.md). Respuestas escritas
-- verificando el portal y el backend. Generado por un script; editar en Maestros → Ayuda → «Preguntas de
-- ZARIS» (en prod, lo de prod es la verdad: una corrección posterior parte del texto de prod, por codigo).
-- ON CONFLICT (codigo) DO NOTHING: re-aplicarla no pisa lo editado.

INSERT INTO ayuda_pregunta_global
    (codigo, audiencia, tema, pantalla, modulo, pregunta, respuesta, palabras_clave, enlace, enlace_texto, orden, activo)
VALUES
""" + ",\n".join(filas) + "\nON CONFLICT (codigo) DO NOTHING;\n"
open(sys.argv[1], "w", encoding="utf-8", newline="\n").write(sql)
print("ok", len(P))
