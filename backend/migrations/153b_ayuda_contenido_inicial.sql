-- 153b — Base de conocimiento: preguntas iniciales de ZARIS para el vecino (66).
-- Lista aprobada por César el 2026-12-10 (planes/AYUDA_VECINO_LISTA_PREGUNTAS.md). Respuestas escritas
-- verificando el portal y el backend. Generado por un script; editar en Maestros → Ayuda → «Preguntas de
-- ZARIS» (en prod, lo de prod es la verdad: una corrección posterior parte del texto de prod, por codigo).
-- ON CONFLICT (codigo) DO NOTHING: re-aplicarla no pisa lo editado.

INSERT INTO ayuda_pregunta_global
    (codigo, audiencia, tema, pantalla, modulo, pregunta, respuesta, palabras_clave, enlace, enlace_texto, orden, activo)
VALUES
    ($t$portal.que_puedo_hacer$t$, 'vecino', $t$portal$t$, $t$inicio$t$, NULL,
     $t$¿Qué puedo hacer desde el portal?$t$,
     $t$Desde el portal podés hacer reclamos, reportar emergencias, sacar turnos, reservar entradas para eventos e iniciar trámites del municipio, y seguir cómo avanza cada uno.

En Inicio tenés un resumen de todo. En Historial ves toda tu actividad con el municipio en un solo lugar, y en Alertas, las novedades.

Según tu municipio, algunas de estas opciones pueden no estar disponibles.$t$,
     $t$app, sirve, servicios, para que sirve$t$, NULL, NULL, 1, TRUE),
    ($t$portal.instalar$t$, 'vecino', $t$portal$t$, $t$inicio$t$, NULL,
     $t$¿Cómo instalo la app en mi teléfono?$t$,
     $t$En Cuenta, en «La app en tu teléfono», tocá «¿Cómo se instala?» y seguí los pasos de tu teléfono.

En Android: abrí el portal en Chrome, tocá el menú (los tres puntos, arriba a la derecha) y elegí «Instalar app» o «Agregar a pantalla principal».

En iPhone: abrí el portal en Safari, tocá el botón Compartir (el cuadrado con la flecha hacia arriba) y elegí «Agregar a inicio».

La app queda con su ícono, como cualquier otra, y así podés recibir las notificaciones del municipio.$t$,
     $t$instalar, descargar, bajar, icono, celular, android, iphone, play store$t$, $t$configuracion$t$, $t$Ir a Cuenta$t$, 2, TRUE),
    ($t$portal.computadora$t$, 'vecino', $t$portal$t$, NULL, NULL,
     $t$¿Puedo usar el portal desde la computadora?$t$,
     $t$Sí. Abrí la misma dirección del portal en el navegador de la computadora e ingresá con tu usuario y contraseña. Vas a ver lo mismo que en el teléfono: tus reclamos, turnos, entradas, trámites y emergencias.$t$,
     $t$pc, notebook, navegador, escritorio, web$t$, NULL, NULL, 3, TRUE),
    ($t$portal.version_nueva$t$, 'vecino', $t$portal$t$, $t$acerca$t$, NULL,
     $t$Me aparece un aviso de versión nueva. ¿Qué hago?$t$,
     $t$Tocá «Actualizar» en el aviso: la app se recarga con la versión nueva. Lo que ya enviaste queda guardado.

También podés buscar actualizaciones en Cuenta → «Acerca de» → «Buscar actualizaciones».$t$,
     $t$actualizar, actualizacion, version, aviso$t$, NULL, NULL, 4, TRUE),
    ($t$portal.sin_conexion$t$, 'vecino', $t$portal$t$, NULL, NULL,
     $t$La app no carga o dice «Sin conexión». ¿Qué hago?$t$,
     $t$Revisá que tengas internet (datos o wifi) y volvé a intentar.

Si sigue sin cargar, cerrá la app y abrila de nuevo. Si tenés un aviso de versión nueva, tocá «Actualizar».

Si el problema sigue, probá más tarde: puede ser un corte momentáneo.$t$,
     $t$no anda, no funciona, error, falla, no carga, internet, conexion$t$, NULL, NULL, 5, TRUE),
    ($t$cuenta.registrarme$t$, 'vecino', $t$cuenta$t$, $t$registro$t$, NULL,
     $t$¿Cómo me registro?$t$,
     $t$En la pantalla de inicio del portal tocá «Registrarme» y completá tus datos.

Después te llega un correo: abrí el enlace, elegí una contraseña y tocá «Generar mi usuario». Ahí te asignamos tu número de usuario y ya podés ingresar.

Si el municipio ya te tiene cargado, usá «Ya estoy registrado en el municipio».$t$,
     $t$registrarse, crear cuenta, alta, inscribirme, usuario nuevo$t$, $t$registro$t$, $t$Ir al registro$t$, 1, TRUE),
    ($t$cuenta.datos_registro$t$, 'vecino', $t$cuenta$t$, $t$registro$t$, NULL,
     $t$¿Qué datos me piden para registrarme y por qué?$t$,
     $t$Te pedimos tus datos de identidad (documento, sexo, CUIL, nombre, apellido, fecha de nacimiento y nacionalidad), tu domicilio, tu teléfono y tu correo.

Sirven para identificarte en todas tus gestiones con el municipio y para avisarte cómo avanzan. El correo además lo usamos para confirmar tu registro.

Cómo se usan y quién los ve lo explica «Cómo usamos tus datos».$t$,
     $t$datos personales, cuil, documento, por que piden$t$, $t$privacidad$t$, $t$Ver cómo usamos tus datos$t$, 2, TRUE),
    ($t$cuenta.dni_registrado$t$, 'vecino', $t$cuenta$t$, $t$registro$t$, NULL,
     $t$Mi DNI ya está registrado. ¿Qué hago?$t$,
     $t$Si te aparece «Ya hay una persona registrada con ese documento», es porque el municipio ya te tiene cargado o porque ya te registraste antes.

Usá «Ya estoy registrado en el municipio», ingresá tu documento y te mandamos un correo para que generes tu usuario.$t$,
     $t$documento repetido, ya existe, ya registrado, duplicado$t$, NULL, NULL, 3, TRUE),
    ($t$cuenta.ya_cargado$t$, 'vecino', $t$cuenta$t$, $t$registro$t$, NULL,
     $t$El municipio ya me cargó. ¿Cómo genero mi usuario?$t$,
     $t$En el registro tocá «Ya estoy registrado en el municipio», ingresá tu documento y tocá «Enviarme el correo».

Te llega un correo a la casilla que tiene registrada el municipio: abrí el enlace, elegí una contraseña y tocá «Generar mi usuario».

Si el correo no te llega porque esa casilla ya no la usás, acercate a una oficina de atención del municipio para actualizarla.$t$,
     $t$generar usuario, ya estoy registrado, me cargaron, cuenta existente$t$, NULL, NULL, 4, TRUE),
    ($t$cuenta.no_llega_activacion$t$, 'vecino', $t$cuenta$t$, $t$activar$t$, NULL,
     $t$No me llegó el correo para confirmar el registro.$t$,
     $t$Puede tardar unos minutos. Revisá la carpeta de correo no deseado (spam) y la de promociones.

Si no aparece, pedí otro desde el registro con «Ya estoy registrado en el municipio»: podés pedir uno nuevo cada 5 minutos.

Si te registraste con un correo equivocado, acercate a una oficina de atención del municipio para corregirlo.$t$,
     $t$mail, email, correo, no llega, activacion, confirmar registro, spam$t$, $t$registro$t$, $t$Ir al registro$t$, 5, TRUE),
    ($t$cuenta.enlace_vencido$t$, 'vecino', $t$cuenta$t$, $t$activar$t$, NULL,
     $t$El enlace del correo venció o ya se usó.$t$,
     $t$El enlace para generar tu usuario dura 7 días y sirve una sola vez.

Si ya generaste tu usuario, ingresá con tu documento, tu número de usuario o tu correo. Si no, tocá «Pedir un correo nuevo»: solo necesitás tu documento.$t$,
     $t$link vencido, expirado, no funciona el enlace, caducado$t$, $t$ingreso$t$, $t$Ir al ingreso$t$, 6, TRUE),
    ($t$cuenta.como_ingreso$t$, 'vecino', $t$cuenta$t$, $t$ingreso$t$, NULL,
     $t$¿Con qué datos ingreso?$t$,
     $t$Ingresá con tu DNI, tu número de usuario o tu correo, y tu contraseña.

Si te equivocás 5 veces seguidas, la cuenta se bloquea por 15 minutos. Esperá y volvé a probar, o usá «Olvidé mi contraseña».$t$,
     $t$login, entrar, iniciar sesion, usuario, bloqueada$t$, NULL, NULL, 7, TRUE),
    ($t$cuenta.olvide_clave$t$, 'vecino', $t$cuenta$t$, $t$ingreso$t$, NULL,
     $t$Olvidé mi contraseña.$t$,
     $t$En la pantalla de ingreso tocá «Olvidé mi contraseña», ingresá tu DNI, tu número de usuario o tu correo y tocá «Enviar correo».

Te llega un correo con un enlace que dura 24 horas. Abrilo, elegí la contraseña nueva (mínimo 8 caracteres) y tocá «Guardar y entrar».$t$,
     $t$clave, password, recuperar, restablecer, cambiar contraseña$t$, $t$recuperar$t$, $t$Recuperar la contraseña$t$, 8, TRUE),
    ($t$cuenta.no_llega_recuperar$t$, 'vecino', $t$cuenta$t$, $t$recuperar$t$, NULL,
     $t$No me llega el correo para cambiar la contraseña.$t$,
     $t$Puede tardar unos minutos. Revisá la carpeta de correo no deseado (spam) y la de promociones.

El correo solo sale si los datos corresponden a una cuenta activa, y llega a la casilla registrada. Si pediste uno hace poco, esperá 5 minutos antes de pedir otro.

Si esa casilla ya no la usás, acercate a una oficina de atención del municipio para actualizarla.$t$,
     $t$mail, email, no llega, recuperar clave, spam$t$, NULL, NULL, 9, TRUE),
    ($t$cuenta.numero_usuario$t$, 'vecino', $t$cuenta$t$, $t$datos_personales$t$, NULL,
     $t$¿Dónde veo mi número de usuario?$t$,
     $t$En Cuenta, en tus datos, figura tu número de usuario. Te lo mostramos también cuando lo generaste.

Podés usarlo para ingresar, en lugar de tu documento o tu correo.$t$,
     $t$numero, usuario, nro de usuario$t$, $t$configuracion$t$, $t$Ir a Cuenta$t$, 10, TRUE),
    ($t$cuenta.cambiar_datos$t$, 'vecino', $t$cuenta$t$, $t$datos_personales$t$, NULL,
     $t$¿Cómo cambio mi teléfono o mi domicilio?$t$,
     $t$En Cuenta, en tus datos, tocá «Editar teléfono» o «Editar domicilio», corregilo y tocá «Guardar cambios».

El teléfono va con código de área y sin el 0: 10 dígitos en total (por ejemplo, 1164295018).$t$,
     $t$modificar, actualizar, telefono, celular, direccion, domicilio, mudanza$t$, $t$configuracion$t$, $t$Ir a Cuenta$t$, 11, TRUE),
    ($t$cuenta.corregir_identidad$t$, 'vecino', $t$cuenta$t$, $t$datos_personales$t$, NULL,
     $t$Me equivoqué en el nombre, el DNI o el correo. ¿Cómo lo corrijo?$t$,
     $t$Los datos de identidad y el correo electrónico solo se corrigen en el municipio, para proteger tu cuenta. Acercate a una oficina de atención con tu documento.

El teléfono y el domicilio sí los podés cambiar vos desde Cuenta.$t$,
     $t$error, corregir, nombre mal, dni mal, cambiar correo, cambiar email$t$, NULL, NULL, 12, TRUE),
    ($t$cuenta.foto$t$, 'vecino', $t$cuenta$t$, $t$configuracion$t$, NULL,
     $t$¿Cómo cambio o quito mi foto de perfil?$t$,
     $t$En Cuenta tocá «Cargar foto» o «Cambiar foto», elegí la imagen y tocá «Guardar foto». Para sacarla, tocá «Quitar».

La foto tiene que medir al menos 100 × 100 píxeles. Se recorta en forma cuadrada automáticamente.$t$,
     $t$foto, imagen, avatar, perfil$t$, NULL, NULL, 13, TRUE),
    ($t$reclamos.que_es$t$, 'vecino', $t$reclamos$t$, $t$reclamos$t$, $t$reclamos$t$,
     $t$¿Qué es un reclamo y cuándo conviene hacerlo?$t$,
     $t$Un reclamo es un aviso al municipio de un problema en la vía pública o en un servicio: un bache, una luminaria apagada, basura acumulada, un árbol caído, y otros.

Si hay riesgo para alguien o es urgente, no hagas un reclamo: reportá una emergencia o llamá al 911.$t$,
     $t$queja, denuncia, problema, aviso, para que sirve$t$, $t$reclamo_nuevo$t$, $t$Hacer un reclamo$t$, 1, TRUE),
    ($t$reclamos.como_hago$t$, 'vecino', $t$reclamos$t$, $t$reclamo_nuevo$t$, $t$reclamos$t$,
     $t$¿Cómo hago un reclamo?$t$,
     $t$En Inicio o en Mis reclamos tocá «Nuevo reclamo».

Elegí el tipo de reclamo, contá qué pasa, sumá fotos si tenés e indicá la dirección. Después tocá «Enviar reclamo».

Al enviarlo se abre el reclamo con su número. Lo seguís desde Mis reclamos.$t$,
     $t$nuevo reclamo, reclamar, denunciar, pozo, bache, luz, basura$t$, $t$reclamo_nuevo$t$, $t$Hacer un reclamo$t$, 2, TRUE),
    ($t$reclamos.no_encuentro_tipo$t$, 'vecino', $t$reclamos$t$, $t$reclamo_nuevo$t$, $t$reclamos$t$,
     $t$No encuentro el tipo de reclamo que busco.$t$,
     $t$En «Tipo de reclamo» escribí una palabra corta que describa el problema, por ejemplo «bache», «luminaria» o «ruido», y elegí de la lista la opción que más se parezca.

Si ninguna encaja, elegí la más cercana y explicá bien el problema en «¿Qué querés reportar?».$t$,
     $t$tipo, categoria, no aparece, no esta en la lista$t$, NULL, NULL, 3, TRUE),
    ($t$reclamos.ubicacion$t$, 'vecino', $t$reclamos$t$, $t$reclamo_nuevo$t$, $t$reclamos$t$,
     $t$¿Cómo marco el lugar exacto en el mapa?$t$,
     $t$En «Dirección» escribí la calle y la altura y elegí la opción correcta de la lista.

Si querés marcar el punto exacto, tocá el lugar en el mapa o arrastrá el pin. Con «Quitar pin» lo sacás. Marcar el punto es opcional, pero ayuda a encontrar el problema.$t$,
     $t$direccion, mapa, pin, ubicacion, lugar, calle, gps$t$, NULL, NULL, 4, TRUE),
    ($t$reclamos.fotos$t$, 'vecino', $t$reclamos$t$, $t$reclamo_nuevo$t$, $t$reclamos$t$,
     $t$¿Puedo agregar fotos? ¿Cuántas?$t$,
     $t$Sí: hasta 5 fotos por reclamo, de hasta 10 MB cada una. Tocá «Sacar foto» para usar la cámara o «Elegir de galería».

Las fotos son opcionales, pero ayudan a resolver el reclamo más rápido.$t$,
     $t$foto, imagen, camara, adjuntar, galeria$t$, NULL, NULL, 5, TRUE),
    ($t$reclamos.seguir$t$, 'vecino', $t$reclamos$t$, $t$reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Cómo sigo el estado de mi reclamo?$t$,
     $t$En Mis reclamos tocá el reclamo. Vas a ver su estado, los datos que cargaste, las fotos y el seguimiento con cada novedad.

Cuando cambia el estado te avisamos en Alertas y, si tenés las notificaciones activadas, también en tu teléfono.$t$,
     $t$seguimiento, estado, ver reclamo, como va, numero de reclamo$t$, $t$reclamos$t$, $t$Ir a Mis reclamos$t$, 6, TRUE),
    ($t$reclamos.estados$t$, 'vecino', $t$reclamos$t$, $t$reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Qué significa cada estado de un reclamo?$t$,
     $t$Sin asignar: el municipio lo recibió y todavía no lo tomó un equipo.

En gestión: un equipo del municipio lo está trabajando.

En espera: está detenido hasta que se resuelva algo previo (por ejemplo, un material o un permiso).

Resuelto: el municipio terminó el trabajo. Si hay una resolución, la ves en el detalle.

Cancelado: el reclamo no va a seguir (por ejemplo, porque estaba repetido o no corresponde al municipio).$t$,
     $t$estado, sin asignar, en gestion, en espera, resuelto, cancelado$t$, NULL, NULL, 7, TRUE),
    ($t$reclamos.sigue_problema$t$, 'vecino', $t$reclamos$t$, $t$reclamo_detalle$t$, $t$reclamos$t$,
     $t$Mi reclamo figura resuelto pero el problema sigue. ¿Qué hago?$t$,
     $t$Si te llega la encuesta de satisfacción, contá ahí que el problema sigue: el municipio la lee.

También podés hacer un reclamo nuevo y mencionar en la descripción el número del reclamo anterior.$t$,
     $t$no lo arreglaron, sigue igual, mal resuelto, reabrir$t$, $t$reclamo_nuevo$t$, $t$Hacer un reclamo$t$, 8, TRUE),
    ($t$tramites.cuales$t$, 'vecino', $t$tramites$t$, $t$tramites$t$, $t$tramites$t$,
     $t$¿Qué trámites puedo hacer desde el portal?$t$,
     $t$Los que tu municipio ofrece desde la app. Para verlos, tocá «Nuevo trámite» en Mis trámites: aparece la lista con una descripción de cada uno.

Si un trámite no está en la lista, se hace de forma presencial en el municipio.$t$,
     $t$tramite, expediente, gestion, que puedo tramitar$t$, $t$tramite_nuevo$t$, $t$Ver los trámites$t$, 1, TRUE),
    ($t$tramites.como_inicio$t$, 'vecino', $t$tramites$t$, $t$tramite_nuevo$t$, $t$tramites$t$,
     $t$¿Cómo inicio un trámite?$t$,
     $t$En Inicio o en Mis trámites tocá «Nuevo trámite».

Elegí el trámite, completá los datos que pide, subí los documentos y tocá «Iniciar trámite».

Te avisamos por la app y por correo cada vez que avance.$t$,
     $t$iniciar, empezar, nuevo tramite, expediente$t$, $t$tramite_nuevo$t$, $t$Iniciar un trámite$t$, 2, TRUE),
    ($t$tramites.documentos$t$, 'vecino', $t$tramites$t$, $t$tramite_nuevo$t$, $t$tramites$t$,
     $t$¿Qué documentos necesito y en qué formato los subo?$t$,
     $t$Cada trámite indica qué documentos pide. Debajo de cada uno ves los formatos que acepta (por ejemplo, PDF o JPG) y el tamaño máximo por archivo.

En cada envío los archivos pueden sumar hasta 24 MB. Si el trámite no pide documentos para iniciarlo, te lo indica.$t$,
     $t$archivos, adjuntar, subir, pdf, foto, documentacion, requisitos$t$, NULL, NULL, 3, TRUE),
    ($t$tramites.etapa$t$, 'vecino', $t$tramites$t$, $t$tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo sé en qué etapa está mi trámite?$t$,
     $t$En Mis trámites tocá el trámite. Vas a ver su estado, los datos que cargaste, tus documentos y el historial con cada movimiento.

Cada vez que avanza te avisamos en Alertas y por correo.$t$,
     $t$estado, seguimiento, como va, expediente, numero$t$, $t$tramites$t$, $t$Ir a Mis trámites$t$, 4, TRUE),
    ($t$tramites.pedido$t$, 'vecino', $t$tramites$t$, $t$tramite_detalle$t$, $t$tramites$t$,
     $t$El municipio me pide algo en un trámite. ¿Cómo respondo?$t$,
     $t$En Mis trámites, el trámite figura con «Te piden algo» o «Falta un documento». Tocalo: arriba vas a ver «El municipio te pide algo».

Escribí tu respuesta, adjuntá los archivos que te pidan y tocá «Responder».

Respondé a tiempo: si no contestás, el trámite puede quedar desistido.$t$,
     $t$responder, pedido, me piden, falta documento, completar$t$, $t$tramites$t$, $t$Ir a Mis trámites$t$, 5, TRUE),
    ($t$tramites.empresa$t$, 'vecino', $t$tramites$t$, $t$tramite_nuevo$t$, $t$tramites$t$,
     $t$¿Puedo iniciar un trámite a nombre de una empresa?$t$,
     $t$Sí, si la empresa está registrada en tu cuenta y tu forma de representarla te permite actuar (representante legal o apoderado especial).

En «Nuevo trámite», el portal te pregunta «¿A nombre de quién iniciás el trámite?»: elegí la empresa. Algunos trámites además piden que tu representación esté validada en el municipio.$t$,
     $t$empresa, comercio, sociedad, cuit, razon social, a nombre de$t$, $t$empresas$t$, $t$Ir a Mis empresas$t$, 6, TRUE),
    ($t$tramites.identidad_validada$t$, 'vecino', $t$tramites$t$, $t$tramite_nuevo$t$, $t$tramites$t$,
     $t$Un trámite me pide la identidad validada. ¿Qué significa?$t$,
     $t$Algunos trámites solo se pueden iniciar desde la app si el municipio ya confirmó tu identidad en persona.

Para validarla, acercate a una oficina de atención del municipio con tu documento. Después ya vas a poder iniciar esos trámites.$t$,
     $t$validar identidad, verificar, no me deja iniciar, documento$t$, NULL, NULL, 7, TRUE),
    ($t$tramites.rechazado$t$, 'vecino', $t$tramites$t$, $t$tramite_detalle$t$, $t$tramites$t$,
     $t$Mi trámite fue rechazado o desistido. ¿Qué puedo hacer?$t$,
     $t$Rechazado: el municipio lo resolvió de forma desfavorable. En el historial del trámite ves los movimientos.

Desistido: el municipio te pidió algo y no llegó la respuesta a tiempo, aunque te avisamos antes.

En los dos casos podés iniciar un trámite nuevo. Si tenés dudas sobre el motivo, consultá en una oficina de atención del municipio.$t$,
     $t$rechazo, desistido, cerrado, archivado, denegado$t$, $t$tramite_nuevo$t$, $t$Iniciar un trámite$t$, 8, TRUE),
    ($t$turnos.como_saco$t$, 'vecino', $t$turnos$t$, $t$turno_nuevo$t$, $t$turnos$t$,
     $t$¿Cómo saco un turno?$t$,
     $t$En Inicio o en Mis turnos tocá «Nuevo turno».

Elegí para qué necesitás el turno, después el día y el horario, y tocá «Confirmar turno». Si querés, podés agregar algo que debamos saber.

El turno aparece en Mis turnos.$t$,
     $t$turno, reservar, pedir turno, sacar turno, cita$t$, $t$turno_nuevo$t$, $t$Pedir un turno$t$, 1, TRUE),
    ($t$turnos.sin_horarios$t$, 'vecino', $t$turnos$t$, $t$turno_nuevo$t$, $t$turnos$t$,
     $t$No hay horarios disponibles. ¿Qué hago?$t$,
     $t$Los horarios se muestran para los próximos 14 días. Si no hay lugar, probá más adelante: se liberan turnos cuando otros vecinos cancelan.

También podés probar con otro servicio, si hay uno que te sirva.$t$,
     $t$sin turnos, no hay lugar, agotado, horarios$t$, NULL, NULL, 2, TRUE),
    ($t$turnos.por_que_confirmar$t$, 'vecino', $t$turnos$t$, $t$turnos$t$, $t$turnos$t$,
     $t$¿Por qué me piden que confirme el turno?$t$,
     $t$Dos días antes del turno te pedimos que confirmes que vas a ir. Si no podés, avisá con «No voy a ir»: el lugar queda libre para otro vecino.

Confirmá desde Mis turnos o desde el correo que te mandamos. Si sacaste el turno con menos de dos días de anticipación, ya queda confirmado.

El día anterior te mandamos un recordatorio.$t$,
     $t$confirmar, confirmacion, voy a ir, aviso, recordatorio$t$, $t$turnos$t$, $t$Ir a Mis turnos$t$, 3, TRUE),
    ($t$turnos.no_confirmo$t$, 'vecino', $t$turnos$t$, $t$confirmar$t$, $t$turnos$t$,
     $t$¿Qué pasa si no confirmo el turno a tiempo?$t$,
     $t$Tenés tiempo de confirmar hasta 24 horas antes del turno. Antes te mandamos un segundo aviso.

Si no confirmás, el turno queda sin efecto y el lugar se libera para otro vecino. Si todavía lo necesitás, podés sacar uno nuevo.$t$,
     $t$sin efecto, se libero, perdi el turno, vencido, no confirme$t$, $t$turno_nuevo$t$, $t$Pedir un turno$t$, 4, TRUE),
    ($t$turnos.cancelar$t$, 'vecino', $t$turnos$t$, $t$turnos$t$, $t$turnos$t$,
     $t$¿Cómo cancelo un turno?$t$,
     $t$En Mis turnos, en el turno, tocá «Cancelar turno» y después «Sí, cancelar turno». Si te llegó el pedido de confirmación, también podés tocar «No voy a ir».

Cancelar a tiempo deja el lugar libre para otro vecino.$t$,
     $t$anular, no puedo ir, dar de baja turno$t$, $t$turnos$t$, $t$Ir a Mis turnos$t$, 5, TRUE),
    ($t$turnos.donde_cuando$t$, 'vecino', $t$turnos$t$, $t$turnos$t$, $t$turnos$t$,
     $t$¿Dónde veo el lugar y la hora de mi turno?$t$,
     $t$En Mis turnos ves el día, la hora, el servicio y quién te atiende o el lugar de cada turno.

Si el municipio cambia el día, la hora o el lugar, te avisamos en Alertas y por correo.$t$,
     $t$hora, dia, lugar, direccion, donde es$t$, $t$turnos$t$, $t$Ir a Mis turnos$t$, 6, TRUE),
    ($t$turnos.cancelado_municipio$t$, 'vecino', $t$turnos$t$, NULL, $t$turnos$t$,
     $t$El municipio canceló mi turno. ¿Qué hago?$t$,
     $t$Si el municipio tuvo que cancelar tu turno, te avisamos en Alertas y por correo. No hace falta que hagas nada más.

Si todavía lo necesitás, sacá un turno nuevo.$t$,
     $t$cancelaron, suspendido, cancelado por el municipio$t$, $t$turno_nuevo$t$, $t$Pedir un turno$t$, 7, TRUE),
    ($t$entradas.reservar$t$, 'vecino', $t$entradas$t$, $t$eventos$t$, $t$entradas$t$,
     $t$¿Cómo reservo una entrada para un evento?$t$,
     $t$En Mis entradas tocá «Ver eventos disponibles», elegí el evento y tocá «Reservar entrada».

La entrada aparece en Mis entradas, con su código QR.$t$,
     $t$evento, entrada, reservar, ticket, show, actividad$t$, $t$eventos$t$, $t$Ver los eventos$t$, 1, TRUE),
    ($t$entradas.sin_cupo$t$, 'vecino', $t$entradas$t$, $t$eventos$t$, $t$entradas$t$,
     $t$El evento no tiene cupo. ¿Qué hago?$t$,
     $t$Si dice «Sin cupo disponible», ya se reservaron todas las entradas. Volvé a mirar más adelante: si alguien cancela, el lugar se libera.$t$,
     $t$agotado, sin lugar, lleno, no hay entradas$t$, NULL, NULL, 2, TRUE),
    ($t$entradas.mostrar_qr$t$, 'vecino', $t$entradas$t$, $t$entradas$t$, $t$entradas$t$,
     $t$¿Dónde está mi entrada y cómo la muestro en la puerta?$t$,
     $t$En Mis entradas tocá «Mostrar mi QR» y mostralo en la entrada del evento para acreditarte.$t$,
     $t$qr, codigo, ticket, entrada, acreditar, puerta$t$, $t$entradas$t$, $t$Ir a Mis entradas$t$, 3, TRUE),
    ($t$entradas.confirmar$t$, 'vecino', $t$entradas$t$, $t$entradas$t$, $t$entradas$t$,
     $t$¿Tengo que confirmar la entrada?$t$,
     $t$Sí. Dos días antes del evento te pedimos que confirmes que vas a ir, desde Mis entradas o desde el correo. Tenés tiempo hasta 24 horas antes del evento.

Si no confirmás, la entrada queda sin efecto y el lugar se libera para otro vecino. Si reservaste con menos de dos días de anticipación, ya queda confirmada.$t$,
     $t$confirmar, confirmacion, voy a ir$t$, $t$entradas$t$, $t$Ir a Mis entradas$t$, 4, TRUE),
    ($t$entradas.cancelar$t$, 'vecino', $t$entradas$t$, $t$entradas$t$, $t$entradas$t$,
     $t$¿Cómo cancelo una entrada?$t$,
     $t$En Mis entradas, en la entrada, tocá «Cancelar entrada» y después «Sí, cancelar entrada». Si te llegó el pedido de confirmación, también podés tocar «No voy a ir».

Cancelar deja el lugar libre para otro vecino.$t$,
     $t$anular, no puedo ir, devolver entrada$t$, $t$entradas$t$, $t$Ir a Mis entradas$t$, 5, TRUE),
    ($t$entradas.suspendido$t$, 'vecino', $t$entradas$t$, NULL, $t$entradas$t$,
     $t$El evento fue suspendido. ¿Qué pasa con mi entrada?$t$,
     $t$Si el municipio suspende el evento, te avisamos en Alertas y por correo, y en Mis entradas lo vas a ver suspendido. No hace falta que hagas nada.$t$,
     $t$cancelado, suspendido, se suspendio, evento cancelado$t$, NULL, NULL, 6, TRUE),
    ($t$emergencias.sos_o_911$t$, 'vecino', $t$emergencias$t$, $t$emergencias$t$, $t$emergencias$t$,
     $t$¿Cuándo uso el botón SOS y cuándo llamo al 911?$t$,
     $t$Si hay riesgo de vida o necesitás ayuda inmediata, llamá al 911.

El botón SOS avisa al Centro de Operaciones del municipio. Está en el centro de la barra de abajo del teléfono (en la computadora, arriba) y tiene cinco opciones: Seguridad, Incendio, Asistencia, Accidente de tránsito y Tormenta.

«Seguridad» es la alerta de pánico: se envía sola apenas el teléfono obtiene tu ubicación. Las otras opciones te piden confirmar el tipo de incidente y la dirección antes de enviar.$t$,
     $t$sos, panico, emergencia, 911, urgencia, boton rojo, alerta$t$, NULL, NULL, 1, TRUE),
    ($t$emergencias.despues$t$, 'vecino', $t$emergencias$t$, $t$emergencia_nueva$t$, $t$emergencias$t$,
     $t$¿Qué pasa después de que envío una alerta o un reporte?$t$,
     $t$El Centro de Operaciones del municipio lo recibe y te damos un número de seguimiento.

Una alerta de pánico la atiende un operador de inmediato y puede llamarte: tené el teléfono a mano. Un reporte se atiende según su prioridad.

Podés seguir el estado en Mis emergencias.$t$,
     $t$despues de enviar, que pasa, me llaman, seguimiento$t$, $t$emergencias$t$, $t$Ir a Mis emergencias$t$, 2, TRUE),
    ($t$emergencias.no_urgente$t$, 'vecino', $t$emergencias$t$, $t$emergencia_nueva$t$, $t$emergencias$t$,
     $t$¿Cómo reporto una emergencia que no es urgente?$t$,
     $t$En Mis emergencias tocá «Reportar emergencia». Elegí qué está pasando, indicá la dirección, y si querés una referencia del lugar y más detalles. Después tocá «Enviar reporte».

Si es un problema que no es una emergencia (un bache, una luminaria), hacé un reclamo.$t$,
     $t$reportar, avisar, incidente, formulario$t$, $t$emergencia_nueva$t$, $t$Reportar una emergencia$t$, 3, TRUE),
    ($t$emergencias.ubicacion$t$, 'vecino', $t$emergencias$t$, $t$emergencia_nueva$t$, $t$emergencias$t$,
     $t$La ubicación sale mal o no se detecta. ¿Qué hago?$t$,
     $t$Podés corregir la dirección a mano: escribí la calle y la altura.

Para que se detecte bien, permití el acceso a la ubicación (en Cuenta, «Ubicación») y, cuando el teléfono pregunte, elegí ubicación «Precisa» en lugar de «Aproximada». Si el permiso está bloqueado, activalo en los ajustes del navegador o del teléfono.$t$,
     $t$gps, ubicacion, direccion mal, no detecta, permiso$t$, $t$configuracion$t$, $t$Ir a Cuenta$t$, 4, TRUE),
    ($t$emergencias.seguir$t$, 'vecino', $t$emergencias$t$, $t$emergencias$t$, $t$emergencias$t$,
     $t$¿Cómo sigo una emergencia que reporté?$t$,
     $t$En Mis emergencias ves cada alerta o reporte con su número y su estado. Las novedades también te llegan en Alertas.$t$,
     $t$seguimiento, estado, numero, como va$t$, $t$emergencias$t$, $t$Ir a Mis emergencias$t$, 5, TRUE),
    ($t$emergencias.sin_querer$t$, 'vecino', $t$emergencias$t$, $t$emergencias$t$, $t$emergencias$t$,
     $t$Toqué el botón SOS sin querer. ¿Qué hago?$t$,
     $t$Si todavía dice que está buscando tu ubicación, tocá «Cancelar y volver al inicio»: no se envía nada.

Si la alerta ya se envió, no se puede anular desde la app. Un operador puede llamarte: atendé y explicale que fue sin querer.$t$,
     $t$sin querer, error, por equivocacion, cancelar alerta, panico$t$, NULL, NULL, 6, TRUE),
    ($t$empresas.registrar$t$, 'vecino', $t$empresas$t$, $t$empresa_nueva$t$, NULL,
     $t$¿Cómo registro una empresa que represento?$t$,
     $t$En Cuenta, en «Mis empresas», tocá «Ver y registrar empresas» y después «Registrar una empresa».

Elegí cómo la representás y completá el CUIT, el nombre o razón social, la actividad, el domicilio y el contacto. Tocá «Registrar la empresa».

Al correo de la empresa le llega un enlace para verificarlo.$t$,
     $t$empresa, comercio, cuit, sociedad, alta empresa, negocio$t$, $t$empresas$t$, $t$Ir a Mis empresas$t$, 1, TRUE),
    ($t$empresas.roles$t$, 'vecino', $t$empresas$t$, $t$empresa_nueva$t$, NULL,
     $t$¿Qué diferencia hay entre representante legal, apoderado y contacto autorizado?$t$,
     $t$Es la forma en que representás a la empresa, y define qué podés hacer en su nombre.

Representante legal y apoderado especial: pueden iniciar trámites y actuar en nombre de la empresa.

Las demás formas (por ejemplo, contacto autorizado o apoderado sin poder especial) solo pueden ver los trámites de la empresa, sin actuar.$t$,
     $t$representante, apoderado, contacto, poder, que puedo hacer$t$, NULL, NULL, 2, TRUE),
    ($t$empresas.no_puedo_tramitar$t$, 'vecino', $t$empresas$t$, $t$empresas$t$, NULL,
     $t$¿Por qué no puedo hacer trámites a nombre de mi empresa?$t$,
     $t$Puede ser por alguno de estos motivos:

Tu forma de representarla no te permite actuar: vas a ver «Solo lectura».

El trámite pide que tu representación esté validada en el municipio: acercate a una oficina de atención con el estatuto o el poder.

El municipio todavía no ofrece trámites de empresa desde la app.$t$,
     $t$solo lectura, no me deja, empresa, representacion validada$t$, NULL, NULL, 3, TRUE),
    ($t$empresas.historial$t$, 'vecino', $t$empresas$t$, $t$historial$t$, NULL,
     $t$¿Cómo veo lo que hice a nombre de una empresa?$t$,
     $t$En Historial, y también en Mis trámites, elegí la empresa en «De quién». Para volver a lo tuyo, elegí «Míos».$t$,
     $t$empresa, historial, tramites de la empresa, de quien$t$, $t$historial$t$, $t$Ir al Historial$t$, 4, TRUE),
    ($t$avisos.como_avisa$t$, 'vecino', $t$avisos$t$, $t$alertas$t$, NULL,
     $t$¿Cómo me avisa el municipio de las novedades?$t$,
     $t$Todas las novedades de tus reclamos, emergencias, turnos, entradas y trámites, y los avisos del municipio, quedan en Alertas.

Además, si activás las notificaciones te llegan al teléfono, y lo importante (turnos, entradas, trámites) también te llega por correo.

Con «Marcar todas como leídas» limpiás las pendientes.$t$,
     $t$avisos, alertas, novedades, notificaciones, correo$t$, $t$alertas$t$, $t$Ir a Alertas$t$, 1, TRUE),
    ($t$avisos.activar_notificaciones$t$, 'vecino', $t$avisos$t$, $t$configuracion$t$, NULL,
     $t$¿Cómo activo las notificaciones en el teléfono?$t$,
     $t$En Cuenta, en «Notificaciones en este dispositivo», tocá «Activar notificaciones» y aceptá el permiso que pide el teléfono.

En iPhone y iPad las notificaciones funcionan con la app instalada: primero instalala (en Cuenta, «La app en tu teléfono») y activalas desde ahí.$t$,
     $t$notificaciones, push, avisos, activar, permiso$t$, $t$configuracion$t$, $t$Ir a Cuenta$t$, 2, TRUE),
    ($t$avisos.no_llegan$t$, 'vecino', $t$avisos$t$, $t$configuracion$t$, NULL,
     $t$No me llegan las notificaciones.$t$,
     $t$Revisá en Cuenta, «Notificaciones en este dispositivo», que estén activadas.

Si dice que están bloqueadas, permitilas desde los ajustes del navegador o del teléfono y volvé a entrar. En iPhone tienen que estar activadas desde la app instalada.

Aunque no te lleguen, los avisos quedan siempre en Alertas.$t$,
     $t$no llegan, notificaciones, bloqueadas, push$t$, NULL, NULL, 3, TRUE),
    ($t$avisos.encuesta$t$, 'vecino', $t$avisos$t$, NULL, NULL,
     $t$Me llegó una encuesta de satisfacción. ¿Es del municipio?$t$,
     $t$Sí. Cuando termina un reclamo, un turno, un evento o un trámite, el municipio te manda una encuesta corta por correo para saber cómo te atendieron.

Responderla es voluntario y ayuda a mejorar el servicio. Si algo no salió bien, contalo ahí: el municipio la lee.$t$,
     $t$encuesta, opinion, satisfaccion, calificar, correo$t$, NULL, NULL, 4, TRUE),
    ($t$avisos.historial$t$, 'vecino', $t$avisos$t$, $t$historial$t$, NULL,
     $t$¿Qué es el Historial?$t$,
     $t$Es toda tu actividad con el municipio en un solo lugar: reclamos, emergencias, turnos, entradas y trámites. Podés filtrar por tipo y, si representás empresas, por «De quién».$t$,
     $t$historial, actividad, todo, resumen$t$, $t$historial$t$, $t$Ir al Historial$t$, 5, TRUE),
    ($t$privacidad.datos$t$, 'vecino', $t$privacidad$t$, $t$privacidad$t$, NULL,
     $t$¿Qué hace el municipio con mis datos?$t$,
     $t$El aviso «Cómo usamos tus datos» explica para qué se usan, quién los ve, cuánto tiempo se guardan y cómo ejercer tus derechos. Está en Cuenta, en «Privacidad y cuenta», y en el registro.$t$,
     $t$datos personales, privacidad, ley, proteccion de datos$t$, $t$privacidad$t$, $t$Ver cómo usamos tus datos$t$, 1, TRUE),
    ($t$privacidad.ubicacion$t$, 'vecino', $t$privacidad$t$, $t$configuracion$t$, NULL,
     $t$¿Para qué me pide la ubicación la app?$t$,
     $t$La ubicación se usa para que, en una emergencia, tu dirección se complete sola con el GPS.

Podés permitirla o no en Cuenta, en «Ubicación». Si la permitís, elegí «Precisa» cuando el teléfono pregunte.$t$,
     $t$gps, ubicacion, permiso, localizacion$t$, $t$configuracion$t$, $t$Ir a Cuenta$t$, 2, TRUE),
    ($t$privacidad.baja$t$, 'vecino', $t$privacidad$t$, $t$baja_cuenta$t$, NULL,
     $t$¿Cómo doy de baja mi cuenta y qué pasa con mis reclamos, turnos y trámites?$t$,
     $t$En Cuenta, en «Privacidad y cuenta», tocá «Dar de baja mi cuenta» y confirmá con tu contraseña.

Al darla de baja, la cuenta se cierra y no te escribimos más. Los turnos y entradas que tengas se cancelan. Tus reclamos y trámites siguen su curso, pero sin avisos. Tus registros se conservan, porque el municipio está obligado a guardarlos.

Te mandamos un correo con el detalle.$t$,
     $t$baja, borrar cuenta, eliminar cuenta, cerrar cuenta$t$, $t$baja_cuenta$t$, $t$Dar de baja la cuenta$t$, 3, TRUE),
    ($t$privacidad.volver$t$, 'vecino', $t$privacidad$t$, $t$cuenta_dada_de_baja$t$, NULL,
     $t$Di de baja mi cuenta. ¿Cómo vuelvo a usar el portal?$t$,
     $t$En el registro tocá «Ya estoy registrado en el municipio», ingresá tu documento y te mandamos un correo.

Abrí el enlace y elegí una contraseña nueva: la cuenta vuelve a estar activa, con tu mismo número de usuario.$t$,
     $t$volver, reactivar, recuperar cuenta, baja$t$, $t$registro$t$, $t$Ir al registro$t$, 4, TRUE)
ON CONFLICT (codigo) DO NOTHING;
