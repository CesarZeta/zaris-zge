-- 154b — Base de conocimiento, fase 2: preguntas iniciales de ZARIS para el personal del municipio (200).
-- Lista aprobada por César el 2026-12-10 (planes/ayuda_preguntas_personal.md). Respuestas escritas
-- verificando las pantallas del backoffice y el backend. Generado por un script; editar en Maestros →
-- «Preguntas de ZARIS» (en prod, lo de prod es la verdad: una corrección posterior parte del texto de
-- prod, por codigo).
-- ON CONFLICT (codigo) DO NOTHING: re-aplicarla no pisa lo editado. Necesita la 154 (listas por audiencia).

INSERT INTO ayuda_pregunta_global
    (codigo, audiencia, tema, pantalla, modulo, pregunta, respuesta, palabras_clave, enlace, enlace_texto, orden, activo)
VALUES
    ($t$interno.ingreso.como_entro$t$, 'interno', $t$ingreso$t$, $t$bo_ingreso$t$, NULL,
     $t$¿Cómo entro a ZARIS?$t$,
     $t$Escribí tu correo electrónico (o tu DNI) y tu contraseña, y tocá «Ingresar».

Si sos administrador, después te pide el código de seis dígitos de la app de autenticación de tu celular.

Tu cuenta la crea el administrador de tu municipio. Si todavía no tenés una, pedísela a él.$t$,
     $t$entrar, iniciar sesión, login, acceder, usuario$t$, NULL, NULL, 1, TRUE),
    ($t$interno.ingreso.dni$t$, 'interno', $t$ingreso$t$, $t$bo_ingreso$t$, NULL,
     $t$¿Puedo entrar con mi DNI en vez del correo?$t$,
     $t$Sí. En «Correo electrónico o DNI» podés escribir tu número de documento, sin puntos, en lugar del correo. La contraseña es la misma.$t$,
     $t$documento, dni, usuario, correo$t$, NULL, NULL, 2, TRUE),
    ($t$interno.ingreso.olvide_clave$t$, 'interno', $t$ingreso$t$, $t$bo_ingreso$t$, NULL,
     $t$Me olvidé la contraseña.$t$,
     $t$En la pantalla de ingreso tocá «¿Olvidaste tu contraseña?», escribí el correo con el que entrás y tocá «Enviar enlace».

Te llega un correo con un enlace para elegir una contraseña nueva. El enlace dura 24 horas y sirve una sola vez.$t$,
     $t$contraseña, clave, olvidé, recuperar, restablecer$t$, NULL, NULL, 3, TRUE),
    ($t$interno.ingreso.olvide_usuario$t$, 'interno', $t$ingreso$t$, $t$bo_recuperar_usuario$t$, NULL,
     $t$No me acuerdo con qué correo me registraron.$t$,
     $t$En la pantalla de ingreso tocá «¿Olvidaste tu usuario?», escribí tu número de documento y tocá «Enviar recordatorio».

Si el documento está registrado, te llega a tu casilla un correo con el usuario con el que ingresás.$t$,
     $t$usuario, correo, email, mail, olvidé$t$, NULL, NULL, 4, TRUE),
    ($t$interno.ingreso.no_llega_correo$t$, 'interno', $t$ingreso$t$, $t$bo_recuperar_clave$t$, NULL,
     $t$No me llega el correo para recuperar la contraseña.$t$,
     $t$Puede tardar unos minutos. Revisá la carpeta de correo no deseado (spam) y la de promociones.

Si no aparece, pedí otro desde «¿Olvidaste tu contraseña?»: podés pedir uno nuevo cada 5 minutos.

Si el correo de tu cuenta ya no lo usás, pedile al administrador de tu municipio que lo corrija o que te asigne una contraseña nueva.$t$,
     $t$mail, correo, no llega, spam, recuperar$t$, NULL, NULL, 5, TRUE),
    ($t$interno.ingreso.enlace_vencido$t$, 'interno', $t$ingreso$t$, $t$bo_recuperar_clave$t$, NULL,
     $t$El enlace para elegir la contraseña nueva no funciona.$t$,
     $t$El enlace dura 24 horas y sirve una sola vez. Si dice que es inválido o que expiró, pedí uno nuevo desde «¿Olvidaste tu contraseña?».

Si pediste varios, vale solo el último.$t$,
     $t$enlace, link, vencido, expiró, inválido$t$, NULL, NULL, 6, TRUE),
    ($t$interno.ingreso.clave_temporal$t$, 'interno', $t$ingreso$t$, $t$bo_clave_temporal$t$, NULL,
     $t$Al entrar me pide cambiar la contraseña.$t$,
     $t$Tu contraseña es temporal: te la dio el administrador o se generó al crear tu cuenta. Por seguridad, ZARIS te pide elegir una propia antes de seguir.

Escribí la contraseña nueva dos veces y tocá «Guardar y entrar».$t$,
     $t$temporal, cambiar contraseña, primera vez, clave provisoria$t$, NULL, NULL, 7, TRUE),
    ($t$interno.ingreso.requisitos_clave$t$, 'interno', $t$ingreso$t$, $t$bo_clave_temporal$t$, NULL,
     $t$¿Qué tiene que tener la contraseña nueva?$t$,
     $t$Al menos 8 caracteres, y tiene que ser distinta de la que tenías.

Te conviene una frase fácil de recordar para vos y difícil de adivinar para otros. No la compartas con nadie: todo lo que se hace en ZARIS queda registrado a nombre de tu cuenta.$t$,
     $t$contraseña segura, requisitos, caracteres, mínimo$t$, NULL, NULL, 8, TRUE),
    ($t$interno.ingreso.segundo_factor$t$, 'interno', $t$ingreso$t$, $t$bo_segundo_factor$t$, NULL,
     $t$¿Qué es el código de seis dígitos y por qué me lo pide?$t$,
     $t$Las cuentas de administrador entran con la contraseña más un código que genera una app de autenticación en tu celular. Así, aunque alguien conozca tu contraseña, no puede entrar sin tu teléfono.

Abrí la app, buscá ZARIS y escribí el código que muestra en ese momento. El código cambia cada 30 segundos.$t$,
     $t$segundo factor, código, seis dígitos, autenticación, verificación en dos pasos, 2fa$t$, NULL, NULL, 9, TRUE),
    ($t$interno.ingreso.que_app$t$, 'interno', $t$ingreso$t$, $t$bo_vincular_app$t$, NULL,
     $t$¿Qué app de autenticación tengo que instalar?$t$,
     $t$Cualquier app de códigos sirve: Google Authenticator, Microsoft Authenticator u otra. Instalala desde la tienda de tu celular antes de vincularla.$t$,
     $t$google authenticator, microsoft authenticator, app de códigos$t$, NULL, NULL, 10, TRUE),
    ($t$interno.ingreso.vincular$t$, 'interno', $t$ingreso$t$, $t$bo_vincular_app$t$, NULL,
     $t$¿Cómo vinculo la app de autenticación?$t$,
     $t$Cuando ZARIS te pide vincularla, abrí la app de tu celular y escaneá el código que aparece en pantalla. Si no podés escanearlo, cargá a mano la clave que aparece debajo (con «Copiar» la copiás).

Después escribí el código de 6 dígitos que te muestra la app y tocá «Vincular».

Al terminar te muestra tus códigos de emergencia: guardalos antes de seguir.$t$,
     $t$vincular, escanear, qr, configurar app$t$, NULL, NULL, 11, TRUE),
    ($t$interno.ingreso.no_puedo_vincular$t$, 'interno', $t$ingreso$t$, $t$bo_vincular_app$t$, NULL,
     $t$Me dice que no tengo habilitada la vinculación.$t$,
     $t$Para vincular la app por primera vez, o de nuevo, el super administrador de ZARIS tiene que habilitarte. Desde que te habilita tenés 24 horas para vincularla.

Pedile al administrador de tu municipio que lo gestione con el soporte de ZARIS.$t$,
     $t$habilitar, soporte, no puede entrar, vinculación$t$, NULL, NULL, 12, TRUE),
    ($t$interno.ingreso.codigo_no_anda$t$, 'interno', $t$ingreso$t$, $t$bo_segundo_factor$t$, NULL,
     $t$El código de la app no funciona.$t$,
     $t$Revisá que estés mirando la cuenta de ZARIS en la app y escribí el código que se ve en ese momento: cada código dura 30 segundos.

Si sigue fallando, revisá que la hora de tu celular esté en automático: con la hora corrida, los códigos no coinciden.

Si pasaron más de 5 minutos desde que escribiste la contraseña, ZARIS te la vuelve a pedir.$t$,
     $t$código inválido, no funciona, error, hora$t$, NULL, NULL, 13, TRUE),
    ($t$interno.ingreso.bloqueada$t$, 'interno', $t$ingreso$t$, $t$bo_segundo_factor$t$, NULL,
     $t$Me dice que la cuenta quedó bloqueada por intentos.$t$,
     $t$Después de varios códigos incorrectos seguidos, ZARIS bloquea el ingreso con código durante 15 minutos. Esperá ese tiempo y probá de nuevo con el código que muestra la app en ese momento.$t$,
     $t$bloqueada, bloqueo, intentos, demasiados códigos$t$, NULL, NULL, 14, TRUE),
    ($t$interno.ingreso.codigos_emergencia$t$, 'interno', $t$ingreso$t$, $t$bo_codigo_emergencia$t$, NULL,
     $t$¿Para qué sirven los códigos de emergencia y dónde los guardo?$t$,
     $t$Son 10 códigos para entrar si perdés el celular o no tenés la app a mano. Cada uno sirve una sola vez.

Se muestran una sola vez, al vincular la app. Guardalos fuera de la computadora (en papel o en un gestor de contraseñas) y marcá «Los guardé en un lugar seguro» para seguir.$t$,
     $t$códigos de emergencia, respaldo, backup, recuperación$t$, NULL, NULL, 15, TRUE),
    ($t$interno.ingreso.usar_codigo_emergencia$t$, 'interno', $t$ingreso$t$, $t$bo_segundo_factor$t$, NULL,
     $t$Perdí el celular: ¿cómo entro con un código de emergencia?$t$,
     $t$Escribí tu correo y tu contraseña como siempre. Cuando te pida el código de la app, tocá «Usar un código de emergencia» y escribí uno de los códigos que guardaste.

Después de usarlo, ZARIS te pide vincular la app de nuevo en el celular que tengas.$t$,
     $t$perdí el celular, robo, código de emergencia, sin teléfono$t$, NULL, NULL, 16, TRUE),
    ($t$interno.ingreso.cambie_celular$t$, 'interno', $t$ingreso$t$, $t$bo_segundo_factor$t$, NULL,
     $t$Cambié de celular: ¿cómo paso la app de autenticación?$t$,
     $t$Si todavía tenés el celular viejo, muchas apps permiten pasar las cuentas al nuevo desde su propio menú.

Si no, entrá con un código de emergencia (tocá «Usar un código de emergencia» al pedir el código) y ZARIS te va a pedir vincular la app en el celular nuevo.

Si tampoco tenés los códigos de emergencia, pedile al administrador de tu municipio que gestione con el soporte de ZARIS que te habiliten a vincularla de nuevo.$t$,
     $t$celular nuevo, cambiar teléfono, pasar app$t$, NULL, NULL, 17, TRUE),
    ($t$interno.sistema.menu$t$, 'interno', $t$sistema$t$, $t$bo_inicio$t$, NULL,
     $t$¿Por qué no veo algunos módulos en el menú?$t$,
     $t$El menú muestra solo los módulos que tu cuenta puede usar y que tu municipio tiene habilitados. Depende de tu nivel (Administrador, Supervisor, Atención, Gestión o Consultor) y de los permisos que te haya dado el administrador.

Si necesitás un módulo que no ves, pedíselo al administrador de tu municipio. En «Mi perfil» ves la lista de módulos a los que accedés.$t$,
     $t$menú, módulos, permisos, no aparece, falta$t$, NULL, NULL, 1, TRUE),
    ($t$interno.sistema.inicio$t$, 'interno', $t$sistema$t$, $t$bo_inicio$t$, NULL,
     $t$¿Qué muestra la pantalla de inicio?$t$,
     $t$Un resumen de la actividad del municipio: las tarjetas con las emergencias activas, los reclamos activos, los espacios de atención, los turnos otorgados, las entradas emitidas y los trámites abiertos, y un mapa con dónde está cada cosa.

Volvés al inicio en cualquier momento tocando ZARIS, arriba a la izquierda.$t$,
     $t$inicio, resumen, tablero, dashboard, home$t$, NULL, NULL, 2, TRUE),
    ($t$interno.sistema.mapa_colores$t$, 'interno', $t$sistema$t$, $t$bo_inicio$t$, NULL,
     $t$¿Qué significan los colores y los bordes de los puntos del mapa?$t$,
     $t$El borde del punto dice qué es (emergencia, reclamo, espacio o trámite) y el centro dice en qué estado está: rojo, sin asignar; celeste, en gestión; amarillo, en espera; violeta, en auditoría.

La leyenda del mapa muestra las dos cosas, en «Capas del mapa» y en «Estado».$t$,
     $t$colores, puntos, leyenda, mapa, estados$t$, NULL, NULL, 3, TRUE),
    ($t$interno.sistema.mapa_capas$t$, 'interno', $t$sistema$t$, $t$bo_inicio$t$, NULL,
     $t$¿Cómo muestro u oculto capas en el mapa del inicio?$t$,
     $t$En la leyenda del mapa, tocá una capa para mostrarla u ocultarla, y tocá un estado para ver solo los puntos en ese estado.

Si moviste el mapa, «Ver el municipio completo» lo vuelve a encuadrar. Con la ventana angosta, la leyenda queda detrás del botón «Capas».$t$,
     $t$capas, filtrar mapa, ocultar, leyenda$t$, NULL, NULL, 4, TRUE),
    ($t$interno.sistema.buscar$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$Entré a un listado y está vacío.$t$,
     $t$Los listados no cargan nada hasta que se lo pedís: elegí los filtros que quieras y tocá «Buscar» (o apretá Enter). Así la pantalla no trae datos que no necesitás.

Si cambiás un filtro, tocá «Buscar» de nuevo para ver el resultado.$t$,
     $t$vacío, no carga, no aparece nada, buscar, listado$t$, NULL, NULL, 5, TRUE),
    ($t$interno.sistema.ordenar$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$¿Cómo ordeno un listado?$t$,
     $t$Tocá el título de la columna: el primer toque ordena de menor a mayor y el segundo, al revés. La flecha muestra por qué columna está ordenado.

Donde no hay columnas, como en Entradas, usá «Ordenar por».$t$,
     $t$ordenar, columna, orden, ascendente, descendente$t$, NULL, NULL, 6, TRUE),
    ($t$interno.sistema.tope$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$Me dice «se muestran los primeros…»: ¿cómo veo el resto?$t$,
     $t$Ese listado tiene un tope para no traer miles de filas juntas. Acotá la búsqueda con los filtros (fechas, gestión, estado) y tocá «Buscar» de nuevo, o cambiá el orden para ver otras filas primero.$t$,
     $t$tope, primeros, límite, faltan filas, resto$t$, NULL, NULL, 7, TRUE),
    ($t$interno.sistema.notificaciones$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$¿Qué son las notificaciones de la campana?$t$,
     $t$La campana de arriba te avisa de lo que tenés que atender: por ejemplo, un reclamo o una OT que te asignaron, o un aviso de otra persona. El número indica cuántas no leíste.

Tocá la campana para ver la lista y tocá una notificación para ir a lo que avisa.$t$,
     $t$campana, avisos, notificaciones, alertas$t$, NULL, NULL, 8, TRUE),
    ($t$interno.sistema.leidas$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$¿Cómo marco las notificaciones como leídas?$t$,
     $t$Tocá la campana. Cada notificación tiene un botón con una tilde que la marca como leída sin abrirla, y arriba está «Marcar todas como leídas».

Abrir una notificación también la marca como leída.$t$,
     $t$leídas, marcar, limpiar campana$t$, NULL, NULL, 9, TRUE),
    ($t$interno.sistema.inactividad$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$¿Por qué se cerró la sesión sola?$t$,
     $t$Por seguridad, ZARIS cierra la sesión después de 10 minutos sin actividad (contando todas las pestañas que tengas abiertas). Volvé a ingresar con tu correo y tu contraseña.

Si salís de una pestaña desde «Cerrar sesión», se cierran todas.$t$,
     $t$sesión cerrada, me sacó, inactividad, tiempo, desconectó$t$, NULL, NULL, 10, TRUE),
    ($t$interno.sistema.pestanas$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$¿Puedo usar ZARIS en varias pestañas a la vez?$t$,
     $t$Sí. Todas comparten tu sesión: si cerrás la sesión en una, se cierra en todas, y mientras trabajes en cualquiera, ninguna se cierra por inactividad.$t$,
     $t$pestañas, varias ventanas, simultáneo$t$, NULL, NULL, 11, TRUE),
    ($t$interno.sistema.actualizar$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$Me aparece el aviso «Actualizar».$t$,
     $t$Hay una versión nueva de ZARIS. Terminá lo que estabas cargando, guardalo y tocá «Actualizar»: la página se recarga con la versión nueva.

Si actualizás sin guardar, se pierde lo que no guardaste.$t$,
     $t$versión nueva, actualizar, recargar$t$, NULL, NULL, 12, TRUE),
    ($t$interno.sistema.sin_conexion$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$Abajo dice «Sin conexión».$t$,
     $t$El indicador de abajo a la izquierda muestra si ZARIS llega al servidor. «Sin conexión con el servidor» suele ser un problema de tu internet: revisá la conexión y esperá un momento, que se vuelve a probar solo.

Si tu internet anda y el aviso sigue, avisá al administrador de tu municipio.$t$,
     $t$sin conexión, servidor, caído, no anda, internet$t$, NULL, NULL, 13, TRUE),
    ($t$interno.sistema.modo_oscuro$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$¿Cómo activo el modo oscuro?$t$,
     $t$Tocá tu nombre, arriba a la derecha, y activá «Modo oscuro». Queda guardado en esta computadora.$t$,
     $t$modo oscuro, tema, fondo negro, dark$t$, NULL, NULL, 14, TRUE),
    ($t$interno.sistema.alta_vecino$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$¿Para qué es el botón «Alta vecino» de la barra superior?$t$,
     $t$Muestra el enlace al registro del portal del vecino de tu municipio, con su código QR, para que el vecino se registre y genere su usuario.

El vecino puede escanear el QR con su celular. También podés tocar «Copiar enlace» para mandárselo, «Descargar QR» para imprimirlo o «Abrir» para hacer el registro en esta computadora.$t$,
     $t$alta vecino, registrar vecino, portal, inscribir, qr$t$, NULL, NULL, 15, TRUE),
    ($t$interno.sistema.ayuda$t$, 'interno', $t$sistema$t$, NULL, NULL,
     $t$¿Cómo uso esta ayuda?$t$,
     $t$Tocá la lupa de la barra superior. Arriba aparecen las preguntas de la pantalla en la que estás, y debajo todos los temas.

Escribí lo que buscás con tus palabras: la ayuda encuentra las preguntas aunque no pongas acentos. Si una respuesta tiene un botón «Ir a…», te lleva a esa pantalla.$t$,
     $t$ayuda, lupa, preguntas, buscar ayuda$t$, NULL, NULL, 16, TRUE),
    ($t$interno.cuenta.perfil$t$, 'interno', $t$cuenta$t$, $t$bo_perfil$t$, NULL,
     $t$¿Dónde veo mis datos, mi gestión y mis módulos?$t$,
     $t$Tocá tu nombre, arriba a la derecha, y después «Mi perfil». Ahí ves tus datos, tu cargo y tu gestión, y la lista «Módulos a los que accedés».$t$,
     $t$perfil, mis datos, gestión, cargo, módulos$t$, $t$bo_perfil$t$, $t$Ir a Mi perfil$t$, 1, TRUE),
    ($t$interno.cuenta.foto$t$, 'interno', $t$cuenta$t$, $t$bo_perfil$t$, NULL,
     $t$¿Cómo cambio mi foto?$t$,
     $t$Tocá tu nombre, arriba a la derecha, y elegí «Cambiar foto…». Sirve una imagen PNG o JPG de hasta 2 MB.$t$,
     $t$foto, avatar, imagen de perfil$t$, NULL, NULL, 2, TRUE),
    ($t$interno.cuenta.clave$t$, 'interno', $t$cuenta$t$, $t$bo_perfil$t$, NULL,
     $t$¿Cómo cambio mi contraseña?$t$,
     $t$En «Mi perfil», en «Seguridad», usá «Cambiar mi contraseña»: escribí la actual y dos veces la nueva (al menos 8 caracteres).

Al cambiarla se cierran tus otras sesiones abiertas (por ejemplo, en el celular), pero no la que estás usando.$t$,
     $t$cambiar contraseña, clave, seguridad$t$, $t$bo_perfil$t$, $t$Ir a Mi perfil$t$, 3, TRUE),
    ($t$interno.cuenta.datos_mal$t$, 'interno', $t$cuenta$t$, $t$bo_perfil$t$, NULL,
     $t$Mi cargo o mi gestión están mal.$t$,
     $t$Tu cargo y tu gestión salen de tu ficha de agente, que carga el administrador (o el supervisor de tu gestión). Pedile que los corrija: el cambio se ve la próxima vez que entres.$t$,
     $t$gestión equivocada, cargo, datos incorrectos$t$, NULL, NULL, 4, TRUE),
    ($t$interno.cuenta.app_agentes$t$, 'interno', $t$cuenta$t$, $t$bo_perfil$t$, NULL,
     $t$¿Cómo instalo la app de agentes en el celular?$t$,
     $t$En «Mi perfil», en «App de agentes», está el código para escanear y el enlace.

En Android, escaneá el código con la cámara, abrí el enlace en Chrome y tocá «Instalar la app». En iPhone, abrí el enlace en Safari, tocá Compartir y luego «Agregar a inicio».

Después entrás con el mismo correo y contraseña de ZARIS.$t$,
     $t$app agentes, celular, instalar, teléfono$t$, $t$bo_perfil$t$, $t$Ir a Mi perfil$t$, 5, TRUE),
    ($t$interno.cuenta.cerrar_sesion$t$, 'interno', $t$cuenta$t$, NULL, NULL,
     $t$¿Cómo cierro la sesión?$t$,
     $t$Tocá tu nombre, arriba a la derecha, y elegí «Cerrar sesión». Se cierra en todas las pestañas de esta computadora.

Hacelo siempre si usás una computadora compartida.$t$,
     $t$cerrar sesión, salir, logout$t$, NULL, NULL, 6, TRUE),
    ($t$interno.emergencias.tablero$t$, 'interno', $t$emergencias$t$, $t$bo_emergencias$t$, $t$emergencias$t$,
     $t$¿Qué muestra el tablero de emergencias?$t$,
     $t$Los eventos abiertos en una lista y en un mapa, con su prioridad y su estado. Arriba están los totales: «Abiertos ahora», por gestión y por estado. Tocá un total para ver solo esos eventos, y tocá un evento para abrir su detalle.

El tablero se actualiza solo cada 30 segundos. «Maximizar tablero» lo pone en pantalla completa, pensado para un monitor de guardia (Esc vuelve).$t$,
     $t$tablero, despacho, monitor, eventos abiertos, com$t$, NULL, NULL, 1, TRUE),
    ($t$interno.emergencias.recibir$t$, 'interno', $t$emergencias$t$, $t$bo_emergencias$t$, $t$emergencias$t$,
     $t$¿Cómo registro un llamado de emergencia?$t$,
     $t$En el tablero tocá «Recibir llamado». La pantalla tiene dos partes:

1 · Denunciante: identificá a quien llama (o marcá «Denunciante anónimo»).
2 · Evento: elegí el tipo, la prioridad y la dirección, y escribí lo que cuenta en «Observaciones».

Al terminar tocá «Crear evento». Si falta algo, la pantalla te dice qué.$t$,
     $t$llamado, recepción, nuevo evento, registrar emergencia$t$, $t$bo_emergencia_recepcion$t$, $t$Ir a Recibir llamado$t$, 2, TRUE),
    ($t$interno.emergencias.denunciante$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_recepcion$t$, $t$emergencias$t$,
     $t$¿Cómo identifico a quien llama?$t$,
     $t$En «1 · Denunciante», buscalo por DNI, por teléfono o por nombre. ZARIS busca entre los vecinos registrados y entre quienes llamaron antes.

Si aparece, tocalo para elegirlo. Si no quiere dar sus datos, marcá «Denunciante anónimo».$t$,
     $t$denunciante, quien llama, identificar, buscar vecino$t$, NULL, NULL, 3, TRUE),
    ($t$interno.emergencias.sin_cuenta$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_recepcion$t$, $t$emergencias$t$,
     $t$Quien llama no está registrado.$t$,
     $t$Si la búsqueda no lo encuentra, la pantalla te ofrece registrarlo como contacto: completá el DNI, el nombre y apellido y el teléfono, y si querés un contacto alternativo. Una emergencia no se frena por no tener la cuenta del vecino.

Después, desde el detalle del evento, con «Registrar como vecino» podés crear su ficha y vincular el evento a ella.$t$,
     $t$no registrado, contacto eventual, sin cuenta, nuevo denunciante$t$, NULL, NULL, 4, TRUE),
    ($t$interno.emergencias.clasificar$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_recepcion$t$, $t$emergencias$t$,
     $t$¿Cómo elijo el tipo de emergencia y la prioridad?$t$,
     $t$En «2 · Evento», escribí en «Tipo» y elegí de la lista; si corresponde, elegí también el subtipo y la gestión que la atiende.

La prioridad se sugiere sola según el tipo; si hace falta, tocá otra. Si el tipo exige avisar al 911 provincial, la pantalla te lo indica.$t$,
     $t$tipo, subtipo, prioridad, clasificar, triage$t$, NULL, NULL, 5, TRUE),
    ($t$interno.emergencias.ubicacion$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_recepcion$t$, $t$emergencias$t$,
     $t$¿Cómo marco dónde es la emergencia?$t$,
     $t$En «Dirección del evento» escribí calle, altura y localidad, y elegí una de las sugerencias. Después podés ajustar el punto en el mapa tocando o arrastrando el pin.

Si no aparece la dirección, escribila a mano y marcá el lugar en el mapa. En «Referencia de ubicación» podés agregar algo como «frente a la plaza».$t$,
     $t$dirección, ubicación, mapa, pin, lugar$t$, NULL, NULL, 6, TRUE),
    ($t$interno.emergencias.estados$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_detalle$t$, $t$emergencias$t$,
     $t$¿Qué significa cada estado de un evento?$t$,
     $t$Pendiente: recién recibido. En preparación: se está organizando la respuesta. En camino: el móvil salió. En sitio: llegó al lugar. Resuelto: se cerró.

Además, un evento puede quedar derivado a un organismo externo o desestimado (solo mientras está pendiente o en preparación).$t$,
     $t$estados, pendiente, en camino, en sitio, resuelto$t$, NULL, NULL, 7, TRUE),
    ($t$interno.emergencias.avanzar$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_detalle$t$, $t$emergencias$t$,
     $t$¿Cómo paso un evento a «En preparación» o «En camino»?$t$,
     $t$Desde el tablero (botones «En preparación» y «En camino» de cada evento) o desde el detalle, en «Acciones». Te pide observaciones opcionales y el cambio queda en el historial con la hora.

Al llegar al lugar, tocá «Marcar EN SITIO»: esa hora cuenta para el tiempo de arribo.$t$,
     $t$cambiar estado, despachar, en preparación, en camino, en sitio$t$, NULL, NULL, 8, TRUE),
    ($t$interno.emergencias.derivar$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_detalle$t$, $t$emergencias$t$,
     $t$¿Cómo derivo un evento a un organismo externo?$t$,
     $t$En el detalle del evento tocá «Derivar a organismo», elegí el organismo y escribí el motivo de la derivación.$t$,
     $t$derivar, organismo, bomberos, policía, externo$t$, NULL, NULL, 9, TRUE),
    ($t$interno.emergencias.guardia$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_detalle$t$, $t$emergencias$t$,
     $t$¿Cómo derivo a la Guardia?$t$,
     $t$En el detalle del evento tocá «Derivar a la Guardia» y escribí qué tiene que saber la Guardia (lesión, síntomas, cómo llega). Si el paciente no es quien llamó, podés escribir su nombre.

El evento sigue su curso; la Guardia ve la derivación como pendiente de atención en su mesa.$t$,
     $t$guardia, derivar, paciente, salud, hospital$t$, NULL, NULL, 10, TRUE),
    ($t$interno.emergencias.nota$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_detalle$t$, $t$emergencias$t$,
     $t$¿Cómo agrego una nota a un evento?$t$,
     $t$En el detalle tocá «Agregar nota», escribila y tocá «Guardar nota». Queda en el historial con tu nombre y la hora, y no cambia el estado.$t$,
     $t$nota, comentario, novedad, historial$t$, NULL, NULL, 11, TRUE),
    ($t$interno.emergencias.cerrar$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_detalle$t$, $t$emergencias$t$,
     $t$¿Cuándo cierro o desestimo un evento?$t$,
     $t$Cerralo con «Cerrar» (en el detalle, «Cerrar (RESUELTO)») cuando la emergencia se resolvió: indicá si fue confirmada, una falsa alarma o no verificable, y cómo se resolvió.

«Desestimar» es para un evento que no requiere respuesta, y solo se puede mientras está pendiente o en preparación.$t$,
     $t$cerrar, resolver, desestimar, falsa alarma$t$, NULL, NULL, 12, TRUE),
    ($t$interno.emergencias.historial$t$, 'interno', $t$emergencias$t$, $t$bo_emergencia_detalle$t$, $t$emergencias$t$,
     $t$¿Por qué no puedo corregir el historial de un evento?$t$,
     $t$El historial registra quién hizo qué y cuándo, y no se modifica: es el respaldo de lo que pasó. Si algo quedó mal, agregá una nota que lo aclare.$t$,
     $t$historial, corregir, editar, borrar$t$, NULL, NULL, 13, TRUE),
    ($t$interno.emergencias.vecino$t$, 'interno', $t$emergencias$t$, $t$bo_emergencias$t$, $t$emergencias$t$,
     $t$¿Cómo llegan las emergencias que reporta el vecino desde su app?$t$,
     $t$Aparecen en el tablero como cualquier otro evento, marcadas como reportadas desde la app de vecinos. El vecino eligió qué le pasa entre las opciones de su app, y el detalle muestra lo que eligió y su descripción.$t$,
     $t$app vecinos, reporte del vecino, portal, celular$t$, NULL, NULL, 14, TRUE),
    ($t$interno.emergencias.panico$t$, 'interno', $t$emergencias$t$, $t$bo_emergencias$t$, $t$emergencias$t$,
     $t$¿Qué es una alerta de pánico y cómo la atiendo?$t$,
     $t$Es el botón de auxilio de la app del vecino. Llega primero en el tablero, destacada, y avisa a los operadores de la gestión.

Atendela como cualquier evento, con prioridad: abrí el detalle, contactá al vecino y despachá. En el tablero podés ver solo las alertas de pánico.$t$,
     $t$pánico, sos, auxilio, alerta, botón$t$, NULL, NULL, 15, TRUE),
    ($t$interno.reclamos.buscar$t$, 'interno', $t$reclamos$t$, $t$bo_reclamos$t$, $t$reclamos$t$,
     $t$¿Cómo encuentro un reclamo?$t$,
     $t$En Reclamos, escribí en el buscador el número de reclamo, el nombre o el DNI del vecino, o una palabra de la descripción, y tocá «Buscar».

Tocá la fila para abrir el detalle.$t$,
     $t$buscar reclamo, número, nro, dni, encontrar$t$, NULL, NULL, 1, TRUE),
    ($t$interno.reclamos.filtros$t$, 'interno', $t$reclamos$t$, $t$bo_reclamos$t$, $t$reclamos$t$,
     $t$¿Cómo veo solo los pendientes, o los de una gestión?$t$,
     $t$«Pendientes (sin resolver)» trae los reclamos sin asignar, en gestión, en espera y en auditoría, del más antiguo al más nuevo.

También podés filtrar por estado, área, gestión (subárea) o tipo, y elegir entre reclamos y relevamientos en «Transacción». Después tocá «Buscar». «Limpiar» saca los filtros.

Si sos de Gestión, ves los reclamos de tu gestión.$t$,
     $t$filtrar, pendientes, gestión, subárea, área, estado$t$, NULL, NULL, 2, TRUE),
    ($t$interno.reclamos.estados$t$, 'interno', $t$reclamos$t$, $t$bo_reclamos$t$, $t$reclamos$t$,
     $t$¿Qué significa cada estado de un reclamo?$t$,
     $t$Sin asignar: nadie lo está trabajando todavía. En gestión: tiene una orden de trabajo en curso. En espera: está frenado, por ejemplo por un subreclamo. Resuelto: se terminó. Cancelado: no se va a atender.

Después de resuelto, un supervisor puede mandarlo a auditoría: queda «En auditoría» hasta que el auditor lo revisa, y después «Auditado». Para el vecino, los dos siguen siendo un reclamo cerrado.$t$,
     $t$estados, sin asignar, en gestión, en espera, resuelto, cancelado, auditado$t$, NULL, NULL, 3, TRUE),
    ($t$interno.reclamos.vencido$t$, 'interno', $t$reclamos$t$, $t$bo_reclamos$t$, $t$reclamos$t$,
     $t$¿Qué quiere decir que un reclamo está vencido?$t$,
     $t$Cada tipo de reclamo tiene un plazo de atención (SLA). El detalle muestra el «Vencimiento SLA»: si el reclamo no se resolvió para esa fecha, está vencido.

Los plazos de cada tipo los define el administrador en Maestros.$t$,
     $t$vencido, plazo, sla, demora, atrasado$t$, NULL, NULL, 4, TRUE),
    ($t$interno.reclamos.crear$t$, 'interno', $t$reclamos$t$, $t$bo_reclamos$t$, $t$reclamos$t$,
     $t$¿Cómo cargo un reclamo?$t$,
     $t$En Reclamos tocá «+ Nuevo reclamo» y completá:

Ciudadano: buscá al vecino por DNI, CUIL, teléfono o nombre.
Tipo de reclamo: escribí y elegí de la lista; la prioridad se completa sola.
Detalle del reclamo y canal por el que llegó.
Ubicación: buscá la dirección o marcala en el mapa.

Tocá «Guardar reclamo». El reclamo queda «Sin asignar» hasta que alguien de la gestión lo toma o se asigna solo.

Cargan reclamos Atención, el supervisor y el administrador. Si sos de Gestión, no los cargás: trabajás los que llegan a tu gestión.$t$,
     $t$nuevo reclamo, cargar, crear, alta, registrar reclamo$t$, $t$bo_reclamo_form$t$, $t$Ir a Nuevo reclamo$t$, 5, TRUE),
    ($t$interno.reclamos.vecino_sin_cuenta$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_form$t$, $t$reclamos$t$,
     $t$El vecino no tiene cuenta: ¿cómo lo registro sin perder lo cargado?$t$,
     $t$Todo reclamo necesita un vecino registrado. Si al buscarlo no aparece, tocá «+ Nuevo»: se abre una ventana para registrarlo y, al terminar, queda elegido en el reclamo. Lo que ya cargaste no se pierde.

Si aparece pero dice «sin cuenta: completar su ficha», al elegirlo se abre su ficha para completarla; después tocá «Seguir con este vecino».$t$,
     $t$vecino sin cuenta, registrar vecino, nuevo vecino, no existe, completar ficha$t$, NULL, NULL, 6, TRUE),
    ($t$interno.reclamos.tipo$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_form$t$, $t$reclamos$t$,
     $t$No encuentro el tipo de reclamo.$t$,
     $t$En «Tipo de reclamo» escribí una palabra de lo que pasa (por ejemplo «luminaria» o «bache») y elegí de la lista. Probá con otras palabras: la lista busca por el nombre del tipo.

Si el tipo realmente no existe, pedile al administrador que lo cree en Maestros.$t$,
     $t$tipo de reclamo, categoría, no encuentro, catálogo$t$, NULL, NULL, 7, TRUE),
    ($t$interno.reclamos.ubicacion$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_form$t$, $t$reclamos$t$,
     $t$¿Cómo marco la ubicación en el mapa?$t$,
     $t$En «Buscar dirección» tipeá una calle y elegí una sugerencia: el pin se ubica solo. También podés tocar el mapa o arrastrar el pin para corregir el lugar exacto.

La localidad se completa sola según la ubicación. Si la dirección no aparece en la búsqueda, escribila a mano y fijá el pin en el mapa.$t$,
     $t$mapa, pin, dirección, ubicación, geolocalizar$t$, NULL, NULL, 8, TRUE),
    ($t$interno.reclamos.adjuntar$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Cómo adjunto fotos o documentos?$t$,
     $t$En el detalle del reclamo, en «Adjuntos», tocá «Subir adjuntos» y elegí los archivos. Si alguno falla, tocá «Reintentar» en ese archivo.$t$,
     $t$adjuntar, fotos, archivos, imágenes, documentos$t$, NULL, NULL, 9, TRUE),
    ($t$interno.reclamos.cambiar_estado$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Cómo cambio el estado de un reclamo?$t$,
     $t$En el detalle tocá «Cambiar estado», elegí el nuevo estado y, si querés, escribí una nota interna (el vecino no la ve).

Cambiar el estado es del supervisor de la gestión o del administrador. Si sos de Atención o de Gestión, usá «Avisar al supervisor».$t$,
     $t$cambiar estado, estado, mover, pasar a$t$, NULL, NULL, 10, TRUE),
    ($t$interno.reclamos.resolver$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Cómo resuelvo un reclamo y qué ve el vecino?$t$,
     $t$En el detalle tocá «Resolver» y escribí la resolución, por ejemplo: «Se cambió la lámpara y se verificó el encendido».

El vecino ve ese texto en su app y en el aviso de cierre, así que escribilo para él. Si hay una orden de trabajo abierta, se termina.

Pueden resolver el agente que tiene la orden de trabajo y el supervisor de la gestión.$t$,
     $t$resolver, cerrar reclamo, terminar, resolución, finalizar$t$, NULL, NULL, 11, TRUE),
    ($t$interno.reclamos.cancelar$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Cuándo y cómo cancelo un reclamo?$t$,
     $t$Cancelá un reclamo cuando no se va a atender: está duplicado, está fuera de la jurisdicción o no tiene información suficiente.

En el detalle tocá «Cancelar reclamo» y escribí el motivo. Lo hace el supervisor de la gestión o el administrador.$t$,
     $t$cancelar, anular, duplicado, dar de baja reclamo$t$, NULL, NULL, 12, TRUE),
    ($t$interno.reclamos.subreclamo$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Qué es un subreclamo y cuándo lo genero?$t$,
     $t$Es un reclamo hijo para que otra gestión haga una parte del trabajo (por ejemplo, poda antes de reparar una luminaria).

En el detalle tocá «Generar subreclamo», elegí el tipo y describí qué se necesita. El reclamo original pasa a «En espera».$t$,
     $t$subreclamo, reclamo hijo, otra gestión, derivar parte$t$, NULL, NULL, 13, TRUE),
    ($t$interno.reclamos.avisar$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Cómo aviso al supervisor?$t$,
     $t$En el detalle tocá «Avisar al supervisor», escribí qué viste o qué te pidió el vecino y tocá «Enviar aviso». El supervisor lo recibe en sus notificaciones.$t$,
     $t$avisar, supervisor, notificar, escalar$t$, NULL, NULL, 14, TRUE),
    ($t$interno.reclamos.auditoria$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Cómo envío un reclamo resuelto a auditoría?$t$,
     $t$Si sos supervisor, en el detalle de un reclamo resuelto tocá «Enviar a auditoría» y, si querés, escribí qué hay que revisar. El reclamo pasa a «En auditoría» y aparece en la mesa de auditoría de Órdenes de trabajo.

La fecha de cierre no cambia: para el vecino sigue resuelto.$t$,
     $t$auditoría, control, revisar, calidad$t$, NULL, NULL, 15, TRUE),
    ($t$interno.reclamos.historial$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Dónde veo todo lo que pasó con un reclamo?$t$,
     $t$En el detalle, en «Historial»: cada cambio de estado, nota, asignación y aviso, con quién lo hizo y cuándo.$t$,
     $t$historial, movimientos, línea de tiempo, qué pasó$t$, NULL, NULL, 16, TRUE),
    ($t$interno.reclamos.vecino_ve$t$, 'interno', $t$reclamos$t$, $t$bo_reclamo_detalle$t$, $t$reclamos$t$,
     $t$¿Qué ve el vecino de su reclamo?$t$,
     $t$En su app ve el número, el tipo, el estado y la resolución. Recibe un aviso cuando se resuelve y, a veces, una encuesta de satisfacción.

No ve las notas internas ni las observaciones operativas.$t$,
     $t$vecino, app, qué ve, privado, interno$t$, NULL, NULL, 17, TRUE),
    ($t$interno.reclamos.relevamiento$t$, 'interno', $t$reclamos$t$, $t$bo_reclamos$t$, $t$reclamos$t$,
     $t$¿Qué es un relevamiento?$t$,
     $t$Es un reclamo que inicia un agente municipal sin que un vecino lo pida, por ejemplo al recorrer la calle con la app de agentes. Se atiende igual que un reclamo.

En el listado los ves eligiendo «Relevamientos» en «Transacción».$t$,
     $t$relevamiento, agente, sin vecino, recorrida$t$, NULL, NULL, 18, TRUE),
    ($t$interno.reclamos.no_puedo$t$, 'interno', $t$reclamos$t$, NULL, $t$reclamos$t$,
     $t$No me deja crear o cambiar un reclamo.$t$,
     $t$Depende de tu nivel: Atención carga y edita reclamos y avisa al supervisor; Gestión trabaja las órdenes de trabajo de su gestión; el supervisor cambia estados, cancela y genera subreclamos en su gestión; Consultor solo mira.

Si necesitás hacer algo que tu nivel no permite, pedíselo al supervisor o al administrador.$t$,
     $t$permisos, no me deja, no aparece el botón, nivel$t$, NULL, NULL, 19, TRUE),
    ($t$interno.reclamos.tomar$t$, 'interno', $t$reclamos$t$, $t$bo_reclamos$t$, $t$reclamos$t$,
     $t$¿Cómo tomo un reclamo para trabajarlo yo?$t$,
     $t$En el listado, en un reclamo «Sin asignar» de tu gestión, tocá «Tomar». Se crea la orden de trabajo a tu nombre y el reclamo pasa a «En gestión».

También podés tomarlo desde el detalle.$t$,
     $t$tomar, asignarme, trabajar reclamo, mío$t$, NULL, NULL, 20, TRUE),
    ($t$interno.ot.que_es$t$, 'interno', $t$ot$t$, $t$bo_ot_supervisor$t$, $t$ot_supervisor$t$,
     $t$¿Qué es una orden de trabajo?$t$,
     $t$Es el encargo de hacer el trabajo de un reclamo, asignado a un agente o a un equipo de la gestión. Mientras la orden está en curso, el reclamo figura «En gestión».

El módulo tiene tres mesas: la del supervisor (asignar), la del agente (hacer el trabajo) y la de auditoría (revisar reclamos resueltos). Cada persona ve las que le corresponden.$t$,
     $t$orden de trabajo, ot, qué es, mesas$t$, NULL, NULL, 1, TRUE),
    ($t$interno.ot.asignar$t$, 'interno', $t$ot$t$, $t$bo_ot_supervisor$t$, $t$ot_supervisor$t$,
     $t$¿Cómo asigno un reclamo a un agente?$t$,
     $t$En la mesa del supervisor, buscá los reclamos y tocá «Planificar» en el que quieras asignar. Elegí un agente o un equipo, agregá observaciones si querés, y tocá «Crear OT».

«Auto-asignar al de menor carga» elige solo al agente de la gestión con menos trabajo. Para asignar varios a la vez, tildalos y usá «Planificar OT».$t$,
     $t$asignar, planificar, crear ot, agente, equipo$t$, $t$bo_ot_supervisor$t$, $t$Ir a la mesa del supervisor$t$, 2, TRUE),
    ($t$interno.ot.automatica$t$, 'interno', $t$ot$t$, $t$bo_ot_supervisor$t$, $t$ot_supervisor$t$,
     $t$¿Por qué algunos reclamos ya llegan asignados?$t$,
     $t$Si el municipio tiene activada la asignación automática, cada reclamo nuevo se asigna solo al agente de Gestión (o a la cuadrilla, según el tipo de reclamo) de su gestión con menos órdenes abiertas, rotando entre quienes están parejos.

Una gestión puede quedar como excepción («Asigna a mano»): el administrador lo marca en Maestros → Subáreas. Si una asignación no te sirve, reasigná la orden.$t$,
     $t$asignación automática, autoasignación, ya asignado, solo$t$, NULL, NULL, 3, TRUE),
    ($t$interno.ot.reasignar$t$, 'interno', $t$ot$t$, $t$bo_ot_supervisor$t$, $t$ot_supervisor$t$,
     $t$¿Cómo paso una OT a otro agente?$t$,
     $t$En la mesa del supervisor tocá «Reasignar» en la orden, elegí el nuevo agente o equipo y escribí el motivo. El motivo queda en el historial del reclamo.$t$,
     $t$reasignar, cambiar agente, pasar ot, otro agente$t$, NULL, NULL, 4, TRUE),
    ($t$interno.ot.planificar$t$, 'interno', $t$ot$t$, $t$bo_ot_supervisor$t$, $t$ot_supervisor$t$,
     $t$¿Para qué es «Planificar»?$t$,
     $t$Abre el panel para crear la orden de trabajo de un reclamo: a quién se asigna (un agente o un equipo) y con qué observaciones.

Las órdenes de trabajo no se agendan en la Agenda: se asignan y el agente las trabaja según su prioridad.$t$,
     $t$planificar, panel, crear orden$t$, NULL, NULL, 5, TRUE),
    ($t$interno.ot.mis_ot$t$, 'interno', $t$ot$t$, $t$bo_ot_agente$t$, $t$ot_agente$t$,
     $t$¿Dónde veo las OT que me asignaron?$t$,
     $t$En la mesa del agente: la pestaña «Mis OTs» tiene las órdenes a tu cargo, y «Disponibles para tomar» las de tu equipo que todavía nadie tomó. Tocá «Buscar» para traerlas.

Para quedarte con una disponible, tocá «Tomar OT»: pasa a «Mis OTs».$t$,
     $t$mis ot, asignadas, disponibles, tomar ot$t$, $t$bo_ot_agente$t$, $t$Ir a la mesa del agente$t$, 6, TRUE),
    ($t$interno.ot.estado$t$, 'interno', $t$ot$t$, $t$bo_ot_agente$t$, $t$ot_agente$t$,
     $t$¿Cómo cambio el estado de mi OT?$t$,
     $t$Tocá «Cambiar estado» en la orden y elegí el nuevo estado: «En espera» si está frenada (por ejemplo, esperando materiales) o «Terminada» cuando hiciste el trabajo.

Al terminarla, el reclamo pasa a «Resuelto».$t$,
     $t$estado ot, terminar, en espera, terminada, finalizar$t$, NULL, NULL, 7, TRUE),
    ($t$interno.ot.evidencia$t$, 'interno', $t$ot$t$, $t$bo_ot_agente$t$, $t$ot_agente$t$,
     $t$¿Cómo subo fotos del trabajo hecho?$t$,
     $t$Abrí el detalle de la orden y, en «Evidencia de la OT», tocá «Subir evidencia de la OT» y elegí las fotos. Si alguna falla, tocá «Reintentar».$t$,
     $t$fotos, evidencia, subir, antes y después$t$, NULL, NULL, 8, TRUE),
    ($t$interno.ot.celular$t$, 'interno', $t$ot$t$, $t$bo_ot_agente$t$, $t$ot_agente$t$,
     $t$¿Puedo trabajar mis OT desde el celular?$t$,
     $t$Sí, con la app de agentes: entrás con tu mismo correo y contraseña de ZARIS. La instalás desde «Mi perfil» (tocá tu nombre, arriba a la derecha).$t$,
     $t$celular, app agentes, teléfono, calle$t$, $t$bo_perfil$t$, $t$Ir a Mi perfil$t$, 9, TRUE),
    ($t$interno.ot.auditoria$t$, 'interno', $t$ot$t$, $t$bo_ot_auditoria$t$, $t$ot_auditoria$t$,
     $t$¿Qué llega a la mesa de auditoría?$t$,
     $t$Los reclamos resueltos que un supervisor envió a auditoría para revisar que el trabajo esté bien hecho. Tocá «Buscar» para traer los pendientes de auditar.$t$,
     $t$auditoría, mesa, revisar, control$t$, NULL, NULL, 10, TRUE),
    ($t$interno.ot.auditar$t$, 'interno', $t$ot$t$, $t$bo_ot_auditoria$t$, $t$ot_auditoria$t$,
     $t$¿Cómo apruebo u observo un reclamo?$t$,
     $t$En la orden de auditoría elegí «Aprobar» u «Observar».

Al aprobar, el reclamo queda «Auditado» y se cierra definitivamente; su fecha de cierre no cambia y el vecino no recibe aviso. Al observar, queda observado y ZARIS te pregunta si querés iniciar un reclamo nuevo para volver a hacer el trabajo.$t$,
     $t$aprobar, observar, auditar, auditado$t$, NULL, NULL, 11, TRUE),
    ($t$interno.ot.retrabajo$t$, 'interno', $t$ot$t$, $t$bo_ot_auditoria$t$, $t$ot_auditoria$t$,
     $t$Observé un reclamo: ¿qué pasa con el retrabajo?$t$,
     $t$Si elegiste «Sí, iniciar nuevo incidente», se crea un reclamo nuevo para rehacer el trabajo, vinculado al original. El vecino recibe un aviso de que se vuelve a trabajar su reclamo, sin el detalle de la observación.

Si elegiste «No, solo registrar», la observación queda registrada y no se abre nada nuevo.$t$,
     $t$retrabajo, observado, nuevo incidente, rehacer$t$, NULL, NULL, 12, TRUE),
    ($t$interno.turnos.ubicacion$t$, 'interno', $t$turnos$t$, $t$bo_turnos$t$, $t$turnos$t$,
     $t$¿Cómo elijo la ubicación donde atiendo?$t$,
     $t$Al entrar a Turnos ves las ubicaciones de atención del municipio, cada una con sus turnos reservados y cumplidos de hoy. Tocá la tuya para abrir su mesa del día.

La ubicación queda elegida para la próxima vez; con «Elegir ubicación» la cambiás.$t$,
     $t$ubicación, lugar de atención, oficina, sede, elegir$t$, NULL, NULL, 1, TRUE),
    ($t$interno.turnos.mesa$t$, 'interno', $t$turnos$t$, $t$bo_turnos_mesa$t$, $t$turnos$t$,
     $t$¿Qué es la mesa del día?$t$,
     $t$Es la pantalla de trabajo de una ubicación: la grilla del día con los turnos de cada persona o espacio que atiende, y abajo la lista «Atención del día» para llamar y atender a los vecinos.

Con las flechas pasás al día anterior o al siguiente.$t$,
     $t$mesa del día, grilla, atención del día, agenda del día$t$, NULL, NULL, 2, TRUE),
    ($t$interno.turnos.llamar$t$, 'interno', $t$turnos$t$, $t$bo_turnos_mesa$t$, $t$turnos$t$,
     $t$¿Cómo llamo al próximo vecino?$t$,
     $t$En «Atención del día», escribí tu puesto (por ejemplo «Box 1») y tocá «Llamar» en el turno. Si no aparece, usá «Re-llamar».

El llamado se ve en la pantalla de la sala de espera, si está proyectada.$t$,
     $t$llamar, próximo, siguiente, box, puesto$t$, NULL, NULL, 3, TRUE),
    ($t$interno.turnos.colero$t$, 'interno', $t$turnos$t$, $t$bo_turnos_mesa$t$, $t$turnos$t$,
     $t$¿Cómo muestro los llamados en una pantalla de sala de espera?$t$,
     $t$En la mesa del día, abrí la pantalla de sala en otra pestaña o copiá su link para abrirlo en la computadora conectada a la TV. Esa pantalla muestra los llamados a medida que se hacen y no necesita sesión.$t$,
     $t$pantalla, tv, sala de espera, colero, llamador$t$, NULL, NULL, 4, TRUE),
    ($t$interno.turnos.sin_turno$t$, 'interno', $t$turnos$t$, $t$bo_turnos_mesa$t$, $t$turnos$t$,
     $t$Llega un vecino sin turno.$t$,
     $t$Si hay lugar, dale un turno en ese momento: en la mesa del día tocá «Nuevo turno», elegí al vecino, la prestación y un horario libre.

Si el vecino no está registrado, se puede registrar desde la misma ventana.$t$,
     $t$sin turno, espontáneo, demanda espontánea, sin cita$t$, NULL, NULL, 5, TRUE),
    ($t$interno.turnos.dar$t$, 'interno', $t$turnos$t$, $t$bo_turnos_lista$t$, $t$turnos$t$,
     $t$¿Cómo le doy un turno a un vecino?$t$,
     $t$Tocá «Nuevo turno» (en el listado de turnos o en la mesa del día). Elegí el ciudadano, la prestación, la fecha y la hora de inicio, y guardá.

Las observaciones las ve el vecino en su app: no anotes datos clínicos.$t$,
     $t$dar turno, nuevo turno, reservar, sacar turno$t$, $t$bo_turnos_lista$t$, $t$Ir al listado de turnos$t$, 6, TRUE),
    ($t$interno.turnos.confirmacion$t$, 'interno', $t$turnos$t$, $t$bo_turnos_lista$t$, $t$turnos$t$,
     $t$¿Qué significan «Confirmó» y «Desistido»?$t$,
     $t$A cada vecino se le pide que confirme su turno 48 horas antes. Si confirma, el turno figura como confirmado. Si no confirma hasta 24 horas antes, queda «Desistido» y el lugar se libera para otro vecino.

Si el vecino te avisa por teléfono o en ventanilla que va a ir, tocá «Confirmó».$t$,
     $t$confirmación, confirmó, desistido, confirmar turno$t$, NULL, NULL, 7, TRUE),
    ($t$interno.turnos.cancelar$t$, 'interno', $t$turnos$t$, $t$bo_turnos_lista$t$, $t$turnos$t$,
     $t$¿Cómo cancelo un turno?$t$,
     $t$Tocá «Cancelar» en el turno y elegí quién pide la cancelación: «A pedido del vecino» o «Por decisión del municipio». Podés agregar un motivo, que solo ve el personal del municipio.

El lugar se libera y el vecino recibe el aviso.$t$,
     $t$cancelar turno, anular, suspender$t$, NULL, NULL, 8, TRUE),
    ($t$interno.turnos.cumplir$t$, 'interno', $t$turnos$t$, $t$bo_turnos_mesa$t$, $t$turnos$t$,
     $t$¿Cómo marco un turno como atendido?$t$,
     $t$En «Atención del día», tocá el botón de registrar la atención del turno. En el listado de turnos y en Mis turnos, tocá «Cumplir».

Si la prestación lleva historia de atención, te pide la intervención realizada (obligatoria) y, si querés, observaciones y recomendaciones.$t$,
     $t$atendido, cumplir, cumplido, registrar atención$t$, NULL, NULL, 9, TRUE),
    ($t$interno.turnos.ausente$t$, 'interno', $t$turnos$t$, $t$bo_turnos_mesa$t$, $t$turnos$t$,
     $t$El vecino no vino.$t$,
     $t$En «Atención del día», marcá el turno como «No se presentó». Queda como ausente en el historial del vecino.$t$,
     $t$ausente, no vino, no se presentó, faltó$t$, NULL, NULL, 10, TRUE),
    ($t$interno.turnos.historia$t$, 'interno', $t$turnos$t$, $t$bo_turnos_mesa$t$, $t$turnos$t$,
     $t$¿Cómo registro la atención de un turno?$t$,
     $t$Al cumplir un turno de una prestación con historia de atención, completá «Intervención realizada» (obligatoria) y, si hace falta, la observación y las recomendaciones.

Queda en el historial de atenciones del vecino, que ven quienes lo atienden después.$t$,
     $t$historia de atención, intervención, registrar, recomendaciones$t$, NULL, NULL, 11, TRUE),
    ($t$interno.turnos.historia_clinica$t$, 'interno', $t$turnos$t$, $t$bo_turnos_consultas$t$, $t$turnos$t$,
     $t$¿Quién puede ver la historia clínica de un vecino?$t$,
     $t$Solo el personal de la gestión de Salud y los administradores. Es confidencial: cada vez que alguien la abre queda registrado quién, cuándo y por qué, también si se le negó el acceso.

Ábrila solo si la necesitás para atender al vecino.$t$,
     $t$historia clínica, salud, confidencial, médico, acceso$t$, NULL, NULL, 12, TRUE),
    ($t$interno.turnos.guardia$t$, 'interno', $t$turnos$t$, $t$bo_turnos_mesa$t$, $t$turnos$t$,
     $t$¿Cómo atiendo en la Guardia?$t$,
     $t$En Turnos, tocá la ubicación «Guardia». Ahí aparecen solas las derivaciones del COM esperando atención (se actualiza cada 30 segundos).

En cada una registrá el resultado: atendida (con la intervención) o «No se presentó». Si el paciente no está identificado, buscalo por DNI, apellido o teléfono, o escribí su nombre.$t$,
     $t$guardia, derivación, com, emergencia, paciente$t$, NULL, NULL, 13, TRUE),
    ($t$interno.turnos.mis_turnos$t$, 'interno', $t$turnos$t$, $t$bo_mis_turnos$t$, $t$turnos$t$,
     $t$¿Dónde veo mis turnos del día?$t$,
     $t$En «Mis turnos» tocá «Buscar» para traer los turnos a tu cargo. Desde ahí podés cumplirlos, reprogramarlos, cancelarlos o marcar que el vecino confirmó.$t$,
     $t$mis turnos, agenda propia, a mi cargo$t$, $t$bo_mis_turnos$t$, $t$Ir a Mis turnos$t$, 14, TRUE),
    ($t$interno.turnos.agenda$t$, 'interno', $t$turnos$t$, $t$bo_turnos_agenda$t$, $t$turnos$t$,
     $t$¿Cómo veo la agenda de turnos de una semana?$t$,
     $t$En la agenda de Turnos, elegí el día o la semana y tocá el botón para traer los turnos. Con «Anterior» y «Siguiente» te movés, y podés filtrar por prestación, por quien atiende o por ciudadano.$t$,
     $t$agenda, semana, calendario, turnos de la semana$t$, NULL, NULL, 15, TRUE),
    ($t$interno.turnos.atendidos$t$, 'interno', $t$turnos$t$, $t$bo_turnos_atendidos$t$, $t$turnos$t$,
     $t$¿Cómo saco el listado de atendidos?$t$,
     $t$En «Atendidos», elegí el rango de fechas («Desde» y «Hasta») y tocá «Buscar». Tocá un turno para ver la atención registrada.

Desde el listado de turnos podés exportar a PDF los turnos que se ven, según los filtros.$t$,
     $t$atendidos, listado, informe, pdf, exportar$t$, NULL, NULL, 16, TRUE),
    ($t$interno.turnos.consultas$t$, 'interno', $t$turnos$t$, $t$bo_turnos_consultas$t$, $t$turnos$t$,
     $t$¿Cómo veo todos los turnos de un vecino?$t$,
     $t$En «Consultas», buscá al ciudadano. Ves todos sus turnos, con su estado y su confirmación, y podés abrir cada uno.$t$,
     $t$consultas, turnos de un vecino, historial de turnos$t$, NULL, NULL, 17, TRUE),
    ($t$interno.turnos.prestacion$t$, 'interno', $t$turnos$t$, $t$bo_turnos_prestaciones$t$, $t$turnos$t$,
     $t$¿Cómo creo o cambio una prestación?$t$,
     $t$En «Prestaciones», tocá «Nueva prestación» (o «Editar» en una existente). Completá el nombre, quién la atiende, la ubicación de atención y la duración del turno en minutos.

Toda prestación tiene que decir dónde se atiende. Los lugares se cargan en Agenda.$t$,
     $t$prestación, servicio, crear, duración, ubicación$t$, $t$bo_turnos_prestaciones$t$, $t$Ir a Prestaciones$t$, 18, TRUE),
    ($t$interno.turnos.autoservicio$t$, 'interno', $t$turnos$t$, $t$bo_turnos_prestaciones$t$, $t$turnos$t$,
     $t$¿Cómo saca el vecino un turno por su cuenta?$t$,
     $t$Desde el portal del vecino, con su cuenta. En el listado de turnos tenés el link para compartir («Copiar link»): lleva al portal, donde el vecino elige la prestación y el horario.$t$,
     $t$autoservicio, portal, el vecino saca turno, online, link$t$, NULL, NULL, 19, TRUE),
    ($t$interno.entradas.crear$t$, 'interno', $t$entradas$t$, $t$bo_entradas$t$, $t$entradas$t$,
     $t$¿Cómo creo un evento con entradas?$t$,
     $t$En Entradas tocá el botón para crear un evento nuevo. Completá el nombre, el espacio, la fecha, la hora de inicio y de fin, y la capacidad (cuántas entradas se pueden reservar). Elegí también el tipo de QR: «Nominal», «Genérico» o «Ninguno».

Tocá «Crear evento». El evento ocupa ese espacio en la Agenda.$t$,
     $t$evento, crear, cupo, capacidad, entradas, función$t$, NULL, NULL, 1, TRUE),
    ($t$interno.entradas.reservar$t$, 'interno', $t$entradas$t$, $t$bo_entradas$t$, $t$entradas$t$,
     $t$¿Cómo le reservo una entrada a un vecino?$t$,
     $t$En Entradas buscá el evento y tocá «Gestionar entradas». En «Nueva reserva» elegí al vecino y reservá. La reserva aparece en «Reservas activas» con su código QR.$t$,
     $t$reservar, entrada, vecino, lugar, inscribir$t$, NULL, NULL, 2, TRUE),
    ($t$interno.entradas.reservas$t$, 'interno', $t$entradas$t$, $t$bo_entradas$t$, $t$entradas$t$,
     $t$¿Dónde veo quiénes reservaron?$t$,
     $t$En el evento tocá «Gestionar entradas»: en «Reservas activas» está cada reserva, con quién la hizo (desde el backoffice o por autoservicio) y si el vecino confirmó.$t$,
     $t$reservas, inscriptos, lista, asistentes$t$, NULL, NULL, 3, TRUE),
    ($t$interno.entradas.qr$t$, 'interno', $t$entradas$t$, $t$bo_entradas$t$, $t$entradas$t$,
     $t$¿Cómo se controla la entrada con el QR?$t$,
     $t$En «Gestionar entradas» podés acreditar una entrada escribiendo su código (empieza con «EVT») o marcar la asistencia de una reserva de la lista. En la puerta también se puede leer el QR con la app de agentes.$t$,
     $t$qr, control, puerta, acceso, escanear, acreditar, asistencia$t$, NULL, NULL, 4, TRUE),
    ($t$interno.entradas.cancelar$t$, 'interno', $t$entradas$t$, $t$bo_entradas$t$, $t$entradas$t$,
     $t$¿Qué pasa si cancelo un evento o una reserva?$t$,
     $t$«Cancelar reserva» libera ese lugar. «Cancelar evento» cancela el evento entero. En los dos casos el vecino recibe el aviso.$t$,
     $t$cancelar evento, suspender, cancelar reserva$t$, NULL, NULL, 5, TRUE),
    ($t$interno.entradas.confirmacion$t$, 'interno', $t$entradas$t$, $t$bo_entradas$t$, $t$entradas$t$,
     $t$¿Qué significa que una entrada está confirmada?$t$,
     $t$Como con los turnos, se le pide al vecino que confirme que va a ir. Si no confirma a tiempo, la entrada queda desistida y el lugar se libera para otro vecino.

Si el vecino te avisa por teléfono o en ventanilla que va a ir, tocá «Confirmó» en su reserva.$t$,
     $t$confirmada, confirmación, desistida, confirmó$t$, NULL, NULL, 6, TRUE),
    ($t$interno.tramites.bandejas$t$, 'interno', $t$tramites$t$, $t$bo_tramites$t$, $t$tramites$t$,
     $t$¿Qué diferencia hay entre la bandeja y «Mi bandeja»?$t$,
     $t$La bandeja de Trámites es la consulta general: buscás cualquier expediente de tu alcance con filtros (número, tipo, estado, iniciador).

«Mi bandeja» trae solo los trámites que te corresponden trabajar: los asignados a vos y los de la mesa de tu equipo o tu gestión.$t$,
     $t$bandeja, mi bandeja, diferencia, expedientes$t$, NULL, NULL, 1, TRUE),
    ($t$interno.tramites.buscar$t$, 'interno', $t$tramites$t$, $t$bo_tramites$t$, $t$tramites$t$,
     $t$¿Cómo encuentro un expediente?$t$,
     $t$En la bandeja de Trámites, escribí el número de expediente (por ejemplo POD-LPL-2026-0001) o una palabra del asunto, elegí los filtros que quieras y tocá «Buscar». Tocá la fila para abrirlo.$t$,
     $t$buscar expediente, número, encontrar trámite$t$, NULL, NULL, 2, TRUE),
    ($t$interno.tramites.iniciar$t$, 'interno', $t$tramites$t$, $t$bo_tramites$t$, $t$tramites$t$,
     $t$¿Cómo inicio un trámite?$t$,
     $t$En la bandeja tocá «Nuevo trámite» y elegí el tipo de trámite: después aparecen los otros pasos, 2. el iniciador, 3. el asunto y 4. los datos del trámite, con los documentos que pida.

Si el tipo no aparece o dice que no tiene una versión publicada, pedile a quien configura los trámites que lo publique.$t$,
     $t$nuevo trámite, iniciar, crear expediente, alta$t$, $t$bo_tramite_nuevo$t$, $t$Ir a Nuevo trámite$t$, 3, TRUE),
    ($t$interno.tramites.iniciador$t$, 'interno', $t$tramites$t$, $t$bo_tramite_nuevo$t$, $t$tramites$t$,
     $t$¿A nombre de quién inicio el trámite?$t$,
     $t$En «2. Iniciador» elegí si lo inicia un ciudadano, una empresa o un área interna del municipio, según lo que permita el tipo de trámite.

Si lo presenta una persona en nombre de una empresa, elegí la empresa y su representante.$t$,
     $t$iniciador, a nombre de, ciudadano, empresa, área interna, representante$t$, NULL, NULL, 4, TRUE),
    ($t$interno.tramites.tomar$t$, 'interno', $t$tramites$t$, $t$bo_tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo tomo o libero un trámite?$t$,
     $t$En el detalle, en «Toma del trámite», tocá «Tomar»: el trámite queda a tu nombre y nadie más lo trabaja mientras tanto. Si no vas a seguir, tocá «Liberar» para que lo tome otra persona.

En «Mi bandeja» también podés tomarlo desde la lista.$t$,
     $t$tomar, liberar, asignarme, trabajar trámite$t$, NULL, NULL, 5, TRUE),
    ($t$interno.tramites.avanzar$t$, 'interno', $t$tramites$t$, $t$bo_tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo hago avanzar un trámite?$t$,
     $t$En el detalle, en «Acciones disponibles», aparecen los pasos que podés dar desde el estado actual (por ejemplo, aprobar, observar o enviar a revisión). Tocá el que corresponda y completá lo que pida.

Si no ves acciones, puede que el trámite esté tomado por otra persona o que ese paso le toque a otra gestión.$t$,
     $t$avanzar, siguiente paso, transición, cambiar estado, acciones$t$, NULL, NULL, 6, TRUE),
    ($t$interno.tramites.pase$t$, 'interno', $t$tramites$t$, $t$bo_tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo paso un trámite a otra gestión?$t$,
     $t$En el detalle, en «Otras acciones», tocá «Pase manual a área/equipo»: elegí el tipo de destinatario (un agente, un equipo o una gestión), buscalo y, si querés, escribí el motivo o las instrucciones. El pase queda en el historial.

Un expediente está en un solo lugar por vez: al pasarlo, deja de estar en tu bandeja.$t$,
     $t$pase, pasar, derivar, otra gestión, enviar$t$, NULL, NULL, 7, TRUE),
    ($t$interno.tramites.pedido$t$, 'interno', $t$tramites$t$, $t$bo_tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo le pido algo al vecino que inició el trámite?$t$,
     $t$En el detalle tocá «Pedir al iniciador» y escribí qué necesitás (un dato o un documento). Le llega un aviso en la app y por correo, y su respuesta aparece en «Pedidos al iniciador».

Si ya no hace falta, usá «Cancelar pedido».$t$,
     $t$pedido, pedir documento, iniciador, subsanar, falta un dato$t$, NULL, NULL, 8, TRUE),
    ($t$interno.tramites.visado$t$, 'interno', $t$tramites$t$, $t$bo_tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo apruebo o rechazo un visado?$t$,
     $t$Si el trámite necesita tu visado en esta etapa, aparece en «Aprobaciones de etapa». Tocá «Aprobar» o «Rechazar» y escribí el comentario.

Un visado «bloqueante» frena el avance del trámite hasta que se apruebe.$t$,
     $t$visado, aprobación, aprobar, rechazar, etapa$t$, NULL, NULL, 9, TRUE),
    ($t$interno.tramites.firma$t$, 'interno', $t$tramites$t$, $t$bo_tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo firmo un documento?$t$,
     $t$En la lista de documentos, tocá «Firmar electrónicamente» en el documento. Revisá con qué rol firmás, marcá que leíste la declaración y confirmá. Si no estás de acuerdo, podés rechazar la firma.

Si el documento cambió después de cargarse, ZARIS no deja firmarlo.$t$,
     $t$firma, firmar, firma electrónica, documento$t$, NULL, NULL, 10, TRUE),
    ($t$interno.tramites.documentos$t$, 'interno', $t$tramites$t$, $t$bo_tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo adjunto o veo los documentos?$t$,
     $t$En el detalle, con el botón de adjuntar subís archivos PDF, JPG, PNG, Word o Excel, de hasta 10 MB cada uno. En la lista de documentos podés verlos, descargarlos y ver sus firmas.$t$,
     $t$documentos, adjuntar, archivos, descargar, pdf$t$, NULL, NULL, 11, TRUE),
    ($t$interno.tramites.relacionar$t$, 'interno', $t$tramites$t$, $t$bo_tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo relaciono dos expedientes?$t$,
     $t$En el detalle, en «Otras acciones», tocá «Relacionar con otro expediente» y escribí su número y, si querés, una aclaración. Los dos quedan vinculados en «Expedientes relacionados».$t$,
     $t$relacionar, vincular, expediente relacionado$t$, NULL, NULL, 12, TRUE),
    ($t$interno.tramites.comentar$t$, 'interno', $t$tramites$t$, $t$bo_tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo dejo un comentario?$t$,
     $t$En el detalle, en «Agregar comentario», escribí la nota y guardala. Queda en el historial y es interna: el vecino no la ve.$t$,
     $t$comentario, nota, observación interna$t$, NULL, NULL, 13, TRUE),
    ($t$interno.tramites.portal$t$, 'interno', $t$tramites$t$, $t$bo_tramites$t$, $t$tramites$t$,
     $t$¿Cómo llegan los trámites que inicia el vecino desde el portal?$t$,
     $t$Entran a la bandeja como cualquier otro trámite, con el vecino como iniciador, y siguen el mismo circuito. Los avisos y los pedidos al iniciador le llegan al vecino en su app y por correo.$t$,
     $t$portal, vecino, online, trámite web$t$, NULL, NULL, 14, TRUE),
    ($t$interno.tramites.cerrar$t$, 'interno', $t$tramites$t$, $t$bo_tramite_detalle$t$, $t$tramites$t$,
     $t$¿Cómo termina un trámite y qué ve el vecino?$t$,
     $t$Termina cuando se ejecuta un paso final del circuito (por ejemplo, aprobado o rechazado). El vecino recibe el aviso con el resultado y puede recibir una encuesta de satisfacción.$t$,
     $t$terminar, finalizar, cerrar trámite, resultado$t$, NULL, NULL, 15, TRUE),
    ($t$interno.tramites.config_tipo$t$, 'interno', $t$tramites$t$, $t$bo_tramites_config$t$, $t$tramites$t$,
     $t$¿Cómo creo un tipo de trámite?$t$,
     $t$En la configuración de trámites tocá «Nuevo tipo», completá el código y el nombre, y tocá «Crear tipo». Después armá su primera versión: datos generales, campos, estados, transiciones, documentos y aprobaciones, y publicala.$t$,
     $t$tipo de trámite, crear, configurar, nuevo tipo$t$, $t$bo_tramites_config$t$, $t$Ir a la configuración de trámites$t$, 16, TRUE),
    ($t$interno.tramites.config_version$t$, 'interno', $t$tramites$t$, $t$bo_tramites_config$t$, $t$tramites$t$,
     $t$¿Qué es una versión y cómo la publico?$t$,
     $t$Cada tipo de trámite tiene versiones. Se trabaja sobre un borrador y, cuando está listo, se publica con «Publicar»: desde ahí los trámites nuevos usan esa versión.

Una versión publicada no se modifica. Para cambiar algo, tocá «Nuevo borrador», hacé los cambios y publicalo; los trámites ya iniciados siguen con su versión.$t$,
     $t$versión, borrador, publicar, cambiar circuito$t$, NULL, NULL, 17, TRUE),
    ($t$interno.tramites.config_campos$t$, 'interno', $t$tramites$t$, $t$bo_tramites_config$t$, $t$tramites$t$,
     $t$¿Cómo armo el formulario del trámite?$t$,
     $t$En el borrador, en la pestaña «Campos», agregá cada dato que hay que pedir: su etiqueta, su tipo y si es obligatorio. Con la vista previa ves el formulario como lo va a completar quien lo inicie.$t$,
     $t$campos, formulario, datos, preguntas$t$, NULL, NULL, 18, TRUE),
    ($t$interno.tramites.config_circuito$t$, 'interno', $t$tramites$t$, $t$bo_tramites_config$t$, $t$tramites$t$,
     $t$¿Cómo armo el circuito (estados y pasos)?$t$,
     $t$En «Estados» cargá las etapas del trámite (una inicial y las finales). En «Transiciones» definí los pasos entre estados: qué botón ve el agente, quién puede ejecutarlo y a qué gestión va el trámite.$t$,
     $t$circuito, estados, transiciones, flujo, pasos$t$, NULL, NULL, 19, TRUE),
    ($t$interno.tramites.config_documentos$t$, 'interno', $t$tramites$t$, $t$bo_tramites_config$t$, $t$tramites$t$,
     $t$¿Cómo pido documentos obligatorios?$t$,
     $t$En la pestaña «Docs requeridos» agregá cada documento: su nombre, si es obligatorio, en qué etapa se pide y cuántos archivos admite.$t$,
     $t$documentos requeridos, obligatorios, adjuntos$t$, NULL, NULL, 20, TRUE),
    ($t$interno.tramites.config_visados$t$, 'interno', $t$tramites$t$, $t$bo_tramites_config$t$, $t$tramites$t$,
     $t$¿Cómo agrego visados por etapa?$t$,
     $t$En la pestaña «Aprobaciones» indicá en qué etapa hace falta el visado de una gestión y si es bloqueante (frena el avance hasta que se apruebe) o informativo.$t$,
     $t$visados, aprobaciones, etapa, bloqueante$t$, NULL, NULL, 21, TRUE),
    ($t$interno.tramites.config_portal$t$, 'interno', $t$tramites$t$, $t$bo_tramites_config$t$, $t$tramites$t$,
     $t$¿Cómo ofrezco un trámite en el portal del vecino?$t$,
     $t$En los datos del tipo, marcá «Se ofrece en el portal». Si hace falta, marcá también «Exige identidad validada en el municipio» (el vecino tiene que haberla validado en una ventanilla) o, para trámites de empresa, «Exige representación validada en el municipio».$t$,
     $t$portal, ofrecer, vecino, online, identidad validada$t$, NULL, NULL, 22, TRUE),
    ($t$interno.agenda.vistas$t$, 'interno', $t$agenda$t$, $t$bo_agenda$t$, $t$agenda$t$,
     $t$¿Cómo uso las vistas de día, semana y mes?$t$,
     $t$En la pestaña «Vistas» de la Agenda elegí qué querés ver (agentes, equipos, espacios de atención, espacios de eventos o una ubicación), elegí «Día», «Semana» o «Mes» y la fecha, y tocá el botón para traer la agenda.

Cada bloque es una ocupación: un turno, un evento o un bloqueo. Con las flechas te movés de fecha.$t$,
     $t$agenda, día, semana, mes, grilla, calendario$t$, NULL, NULL, 1, TRUE),
    ($t$interno.agenda.disponibilidad$t$, 'interno', $t$agenda$t$, $t$bo_agenda_config$t$, $t$agenda$t$,
     $t$¿Cómo cargo los horarios de una persona, un equipo o un espacio?$t$,
     $t$En la pestaña «Config» de la Agenda, en «Disponibilidad», cargá para cada recurso los días de la semana y el horario en que atiende.

Esos horarios son los que se ofrecen para dar turnos y reservar espacios. Los carga el supervisor (de los recursos de su gestión) o el administrador.$t$,
     $t$horarios, disponibilidad, días, atención, franja$t$, NULL, NULL, 2, TRUE),
    ($t$interno.agenda.espacios$t$, 'interno', $t$agenda$t$, $t$bo_agenda_config$t$, $t$agenda$t$,
     $t$¿Cómo creo un espacio y quién lo atiende?$t$,
     $t$En la pestaña «Config» de la Agenda, en «Espacios», tocá el botón para crear uno y completá el nombre, la dirección y la capacidad. Después vinculá los agentes que lo atienden.

Los espacios son los lugares donde se atienden turnos o se hacen eventos.$t$,
     $t$espacio, lugar, sala, oficina, crear espacio$t$, NULL, NULL, 3, TRUE),
    ($t$interno.agenda.feriados$t$, 'interno', $t$agenda$t$, $t$bo_agenda_disponibilidad$t$, $t$agenda$t$,
     $t$¿Cómo cargo un feriado?$t$,
     $t$En la pestaña «Disponibilidad» de la Agenda, en «Feriados», cargá la fecha, la descripción (por ejemplo «Día del trabajador») y si es nacional, provincial o municipal. Ese día no se ofrecen turnos.$t$,
     $t$feriado, día no laborable, asueto$t$, NULL, NULL, 4, TRUE),
    ($t$interno.agenda.novedades$t$, 'interno', $t$agenda$t$, $t$bo_agenda_disponibilidad$t$, $t$agenda$t$,
     $t$¿Cómo cargo una licencia o una ausencia?$t$,
     $t$En la pestaña «Disponibilidad» de la Agenda, en «Novedades de agentes», buscá al agente y cargá el rango de fechas (o el horario, si es parte del día) y el motivo. En ese período no se le dan turnos.$t$,
     $t$licencia, ausencia, vacaciones, novedad, enfermedad$t$, NULL, NULL, 5, TRUE),
    ($t$interno.agenda.eventos$t$, 'interno', $t$agenda$t$, $t$bo_agenda_eventos$t$, $t$agenda$t$,
     $t$¿Cómo creo un evento y le asigno encargados?$t$,
     $t$En la pestaña «Eventos» de la Agenda creá el evento con su nombre, fecha, horario, capacidad y gestión. Si tiene «Autoservicio», los vecinos pueden reservar por su cuenta con el link del evento.

En la lista de eventos, con «Encargados» asignás los agentes o equipos que lo atienden.$t$,
     $t$evento, crear evento, encargados, responsables$t$, NULL, NULL, 6, TRUE),
    ($t$interno.agenda.reservas$t$, 'interno', $t$agenda$t$, $t$bo_agenda_eventos$t$, $t$agenda$t$,
     $t$¿Cómo reservo un lugar en un evento para un vecino?$t$,
     $t$En la lista de eventos tocá «Reservas» en el evento, buscá al vecino y creá la reserva. Desde ahí también podés marcar la asistencia, acreditar por código o cancelar una reserva.

Los eventos con entradas se manejan igual desde el módulo Entradas.$t$,
     $t$reserva, evento, inscribir vecino, cupo$t$, NULL, NULL, 7, TRUE),
    ($t$interno.agenda.conflictos$t$, 'interno', $t$agenda$t$, $t$bo_agenda_conflictos$t$, $t$agenda$t$,
     $t$¿Qué es un conflicto y cómo lo resuelvo?$t$,
     $t$Es una superposición en la agenda: dos ocupaciones del mismo recurso (agente, equipo o espacio) que se pisan en el horario. ZARIS la registra cuando se carga la segunda.

En la pestaña «Conflictos» tocá el botón para traerlos, abrí uno, resolvé la superposición (reprogramando o cancelando) y tocá «Marcar como resuelto».$t$,
     $t$conflicto, superposición, choque, solapamiento$t$, NULL, NULL, 8, TRUE),
    ($t$interno.padron.buscar$t$, 'interno', $t$padron$t$, $t$bo_ciudadanos$t$, $t$padrones$t$,
     $t$¿Cómo busco a un vecino?$t$,
     $t$En Contactos, entrá a ciudadanos y escribí el DNI, el CUIL, el teléfono, el nombre, el apellido o el correo. El teléfono se encuentra aunque esté escrito con guiones o paréntesis.

Del resultado podés consultar la ficha, editarla o ver sus interacciones.$t$,
     $t$buscar vecino, ciudadano, dni, persona, padrón$t$, $t$bo_ciudadanos$t$, $t$Ir a ciudadanos$t$, 1, TRUE),
    ($t$interno.padron.alta$t$, 'interno', $t$padron$t$, $t$bo_ciudadano_ficha$t$, $t$padrones$t$,
     $t$¿Cómo registro a un vecino nuevo?$t$,
     $t$Buscalo primero: si no aparece, tocá «+ Nuevo» y completá sus datos personales, de contacto y el domicilio (buscando la dirección). El correo es obligatorio.

Al guardar, ZARIS le crea la cuenta del portal del vecino y le manda un correo para que la active y elija su contraseña.$t$,
     $t$alta vecino, nuevo ciudadano, registrar, crear ficha$t$, NULL, NULL, 2, TRUE),
    ($t$interno.padron.duplicado$t$, 'interno', $t$padron$t$, $t$bo_ciudadano_ficha$t$, $t$padrones$t$,
     $t$El vecino ya existe con otro dato.$t$,
     $t$Antes de dar de alta, buscá por DNI, CUIL, teléfono y correo: si aparece, editá esa ficha en lugar de crear otra. Una persona tiene una sola ficha.

Si la búsqueda trae a otra persona parecida y estás seguro de que es alguien distinto, usá «+ Alta nueva de todas formas».$t$,
     $t$duplicado, ya existe, dos fichas, repetido$t$, NULL, NULL, 3, TRUE),
    ($t$interno.padron.cuenta$t$, 'interno', $t$padron$t$, $t$bo_ciudadano_ficha$t$, $t$padrones$t$,
     $t$¿Cómo le creo al vecino la cuenta del portal?$t$,
     $t$Se crea sola al dar de alta la ficha: el vecino recibe un correo de activación. En la ficha, el estado de la cuenta dice si está activa, pendiente de activar o si no tiene.

Si la ficha era anterior y dice «sin cuenta», completá los datos que falten y guardá.$t$,
     $t$cuenta portal, app vecinos, activar, usuario del vecino$t$, NULL, NULL, 4, TRUE),
    ($t$interno.padron.activacion$t$, 'interno', $t$padron$t$, $t$bo_ciudadano_ficha$t$, $t$padrones$t$,
     $t$Al vecino no le llegó el correo de activación.$t$,
     $t$Revisá en la ficha que el correo esté bien escrito y pedile que mire en spam y en promociones. Después tocá «Reenviar correo de activación».

Si la cuenta ya está activa, el vecino entra con su correo y su contraseña; si se la olvidó, la recupera desde el portal.$t$,
     $t$correo de activación, no llegó, reenviar, mail$t$, NULL, NULL, 5, TRUE),
    ($t$interno.padron.baja_cuenta$t$, 'interno', $t$padron$t$, $t$bo_ciudadano_ficha$t$, $t$padrones$t$,
     $t$¿Cómo doy de baja la cuenta del portal de un vecino?$t$,
     $t$Solo a pedido del vecino (Ley 25.326). En la ficha, usá «Dar de baja la cuenta del portal» y escribí el motivo (por ejemplo, «pedido en ventanilla»).

La ficha y sus registros no se borran: solo se cierra su acceso al portal. Si quiere volver, la cuenta se reabre cuando él elige una contraseña nueva.$t$,
     $t$baja cuenta, cerrar cuenta, ley 25326, datos personales, privacidad$t$, NULL, NULL, 6, TRUE),
    ($t$interno.padron.identidad$t$, 'interno', $t$padron$t$, $t$bo_ciudadano_ficha$t$, $t$padrones$t$,
     $t$¿Cómo valido la identidad de un vecino?$t$,
     $t$Con la persona y su documento delante, en la ficha, en «Identidad», tocá «Validar identidad» y, si querés, escribí una observación. Queda registrado en la ficha.

Algunos trámites del portal la exigen. Si se validó por error, usá «Revocar validación».$t$,
     $t$validar identidad, documento, ventanilla, verificar$t$, NULL, NULL, 7, TRUE),
    ($t$interno.padron.historial$t$, 'interno', $t$padron$t$, $t$bo_ciudadano_ficha$t$, $t$padrones$t$,
     $t$¿Dónde veo todo lo que hizo un vecino con el municipio?$t$,
     $t$En la ficha del vecino (o desde el buscador), entrá a «Interacciones»: reclamos, trámites, turnos, entradas y emergencias, ordenados por fecha. Solo ves lo que tu cuenta puede ver en cada módulo.$t$,
     $t$historial, interacciones, vecino 360, todo lo que hizo$t$, NULL, NULL, 8, TRUE),
    ($t$interno.padron.funcionario$t$, 'interno', $t$padron$t$, $t$bo_ciudadano_ficha$t$, $t$padrones$t$,
     $t$¿Cómo le creo la cuenta de ZARIS a un funcionario?$t$,
     $t$Si sos administrador, en la ficha de la persona marcá «Este ciudadano es funcionario del municipio» y completá el nivel de acceso, la gestión (subárea) y el nombre de usuario.

Al guardar la ficha, ZARIS crea la cuenta y le manda un correo con sus credenciales.$t$,
     $t$cuenta zaris, funcionario, empleado, usuario interno, alta de usuario$t$, NULL, NULL, 9, TRUE),
    ($t$interno.padron.empresa$t$, 'interno', $t$padron$t$, $t$bo_empresa_ficha$t$, $t$padrones$t$,
     $t$¿Cómo registro una empresa?$t$,
     $t$En Contactos, entrá a empresas, buscala por nombre o CUIT y, si no aparece, tocá «+ Nuevo» y completá sus datos.$t$,
     $t$empresa, cuit, razón social, persona jurídica, alta empresa$t$, $t$bo_empresas$t$, $t$Ir a empresas$t$, 10, TRUE),
    ($t$interno.padron.representantes$t$, 'interno', $t$padron$t$, $t$bo_empresa_ficha$t$, $t$padrones$t$,
     $t$¿Cómo vinculo y valido a los representantes de una empresa?$t$,
     $t$En la ficha de la empresa, en «Representantes», tocá «Vincular persona», buscala y elegí el tipo de representación. La persona necesita cuenta del portal: si no la tiene, se completa en la misma ventana.

Después, con el estatuto o el poder a la vista, tocá «Validar». Para trámites que la exigen, solo puede actuar un representante validado.$t$,
     $t$representante, apoderado, vincular, validar representación$t$, NULL, NULL, 11, TRUE),
    ($t$interno.padron.listado$t$, 'interno', $t$padron$t$, $t$bo_ciudadanos$t$, $t$padrones$t$,
     $t$¿Cómo saco el listado completo de vecinos o empresas?$t$,
     $t$Desde el buscador tocá «Listado». Filtrá por texto o por fecha de alta y tocá «Buscar»; los resultados vienen de a 100, y pasás de página con «Anterior» y «Siguiente».$t$,
     $t$listado, padrón completo, todos los vecinos, exportar$t$, NULL, NULL, 12, TRUE),
    ($t$interno.datos.tableros$t$, 'interno', $t$datos$t$, $t$bo_datos$t$, $t$bi$t$,
     $t$¿Qué tableros hay y qué muestra cada uno?$t$,
     $t$Operativo y Ejecutivo: los reclamos, en el día a día y en resumen para la conducción. Atención: turnos, sala de espera, Guardia y eventos. Trámites (operativo y ejecutivo): los expedientes. Vecino 360: los vecinos y empresas que interactúan con el municipio. KPI de gestión: un número por gestión para comparar y seguir en el tiempo.

Elegilos desde la portada de Datos.$t$,
     $t$tableros, datos, bi, indicadores, reportes$t$, $t$bo_datos$t$, $t$Ir a Datos$t$, 1, TRUE),
    ($t$interno.datos.alcance$t$, 'interno', $t$datos$t$, $t$bo_datos$t$, $t$bi$t$,
     $t$¿Por qué solo veo los datos de mi gestión?$t$,
     $t$Datos lo ven los administradores y los supervisores. Un supervisor ve solo lo de su gestión, salvo que el administrador lo marque como «Jerárquico»: en ese caso ve todo el municipio. El tablero lo indica con «solo tu gestión».$t$,
     $t$alcance, mi gestión, jerárquico, no veo todo, permisos$t$, NULL, NULL, 2, TRUE),
    ($t$interno.datos.filtros$t$, 'interno', $t$datos$t$, $t$bo_datos_operativo$t$, $t$bi$t$,
     $t$¿Cómo filtro por fecha, área o tipo?$t$,
     $t$Cada tablero tiene arriba sus filtros (período, área, gestión, tipo, según el tablero). Al cambiarlos, todos los gráficos se recalculan con ese recorte.$t$,
     $t$filtros, período, fechas, área, tipo$t$, NULL, NULL, 3, TRUE),
    ($t$interno.datos.detalle$t$, 'interno', $t$datos$t$, $t$bo_datos_operativo$t$, $t$bi$t$,
     $t$¿Cómo veo los casos detrás de un número?$t$,
     $t$En los gráficos que lo permiten, tocá una barra o un punto para bajar al detalle (por ejemplo, de un mes a sus días). En los históricos podés alternar entre Mes y Día.$t$,
     $t$detalle, casos, drill, bajar, ver más$t$, NULL, NULL, 4, TRUE),
    ($t$interno.datos.exportar$t$, 'interno', $t$datos$t$, $t$bo_datos_operativo$t$, $t$bi$t$,
     $t$¿Cómo exporto los datos a un archivo?$t$,
     $t$Las secciones de los tableros tienen un botón para exportar los casos filtrados a un archivo CSV, que abrís con Excel u otra planilla. Exporta lo que estás viendo, con los filtros aplicados.$t$,
     $t$exportar, csv, excel, descargar, planilla$t$, NULL, NULL, 5, TRUE),
    ($t$interno.datos.sla$t$, 'interno', $t$datos$t$, $t$bo_datos_ejecutivo$t$, $t$bi$t$,
     $t$¿Cómo se calcula el cumplimiento del plazo (SLA)?$t$,
     $t$Cada tipo de reclamo tiene un plazo. Un reclamo cumple si se cerró antes de que venciera su plazo, contado en días corridos desde que ingresó. El porcentaje es la cantidad de cerrados dentro del plazo sobre los cerrados que tienen plazo.$t$,
     $t$sla, plazo, cumplimiento, vencidos, a tiempo$t$, NULL, NULL, 6, TRUE),
    ($t$interno.datos.atencion$t$, 'interno', $t$datos$t$, $t$bo_datos_atencion$t$, $t$bi$t$,
     $t$¿Qué muestra el tablero de atención?$t$,
     $t$La atención al vecino en las ubicaciones: turnos dados y atendidos, la espera, la Guardia y los eventos con entradas, con su evolución en el tiempo.$t$,
     $t$atención, turnos, espera, guardia, eventos$t$, NULL, NULL, 7, TRUE),
    ($t$interno.datos.vecino360$t$, 'interno', $t$datos$t$, $t$bo_datos_vecino360$t$, $t$bi$t$,
     $t$¿Qué es Vecino 360?$t$,
     $t$Un tablero de los vecinos y empresas que interactúan con el municipio: cuántos son, por qué canal llegan y qué hacen (reclamos, trámites, turnos, entradas). El historial de una persona en particular se ve en su ficha, en «Interacciones».$t$,
     $t$vecino 360, vecinos, interacciones, canales$t$, NULL, NULL, 8, TRUE),
    ($t$interno.datos.tramites$t$, 'interno', $t$datos$t$, $t$bo_datos_tramites$t$, $t$bi$t$,
     $t$¿Qué muestra el tablero de trámites?$t$,
     $t$Los expedientes del período: cuántos ingresaron, en qué estado están, cuánto demoran y dónde se acumulan. El operativo es para el seguimiento diario y el ejecutivo, para la conducción.$t$,
     $t$trámites, expedientes, tablero, demoras$t$, NULL, NULL, 9, TRUE),
    ($t$interno.datos.kpi$t$, 'interno', $t$datos$t$, $t$bo_datos_kpi$t$, $t$bi$t$,
     $t$¿Cómo se calcula el KPI de gestión?$t$,
     $t$Para reclamos y trámites: satisfacción de la encuesta (45 %), tasa de cierre (35 %) y cumplimiento del plazo (20 %). Para turnos: satisfacción (45 %), cumplimiento del municipio, es decir, lo que no canceló (35 %), y puntualidad, llamados dentro de los 5 minutos del horario (20 %). En entradas no hay puntualidad y su parte se reparte entre las otras dos.

Una gestión que tiene varias de esas tareas promedia cada una según su volumen. Las emergencias y los relevamientos no entran.$t$,
     $t$kpi, indicador, fórmula, puntaje, gestión$t$, NULL, NULL, 10, TRUE),
    ($t$interno.encuestas.cuando$t$, 'interno', $t$encuestas$t$, $t$bo_encuestas$t$, $t$encuestas$t$,
     $t$¿Cuándo le llega una encuesta al vecino?$t$,
     $t$Al cerrarse lo que hizo con el municipio: un reclamo resuelto, un turno cumplido, una entrada acreditada en el evento o un trámite que inició como ciudadano y terminó aprobado o rechazado. El enlace vence a los 15 días.

Para no cansarlo, un vecino no recibe más de una encuesta de la misma gestión en 30 días.$t$,
     $t$encuesta, cuándo, satisfacción, csat, se manda$t$, NULL, NULL, 1, TRUE),
    ($t$interno.encuestas.resumen$t$, 'interno', $t$encuestas$t$, $t$bo_encuestas$t$, $t$encuestas$t$,
     $t$¿Cómo leo el resumen de satisfacción?$t$,
     $t$Arriba están el CSAT promedio, la tasa de respuesta, el porcentaje de insatisfechos y los contactos pendientes. Debajo, el CSAT por circuito y por área, su evolución mensual, la distribución de puntajes y los motivos: qué destacan los que puntuaron 4 o 5, qué faltó a los de 3 y el principal problema de los de 1 o 2.

Elegí el período (30 días, 90 días, 1 año o un rango) y el circuito.$t$,
     $t$resumen, csat, satisfacción, puntaje, insatisfechos$t$, NULL, NULL, 2, TRUE),
    ($t$interno.encuestas.contacto$t$, 'interno', $t$encuestas$t$, $t$bo_encuestas_contacto$t$, $t$encuestas$t$,
     $t$¿Qué es un pedido de contacto y cómo lo atiendo?$t$,
     $t$Es un vecino que respondió la encuesta insatisfecho y pidió que lo contacten. En «Contacto» ves los pendientes con sus datos: comunicate con él y tocá «Marcar como atendido».

Si sos supervisor, ves los pedidos de los reclamos de tu gestión.$t$,
     $t$pedido de contacto, insatisfecho, llamar al vecino, reclamo de la encuesta$t$, NULL, NULL, 3, TRUE),
    ($t$interno.encuestas.envios$t$, 'interno', $t$encuestas$t$, $t$bo_encuestas_envios$t$, $t$encuestas$t$,
     $t$¿Cómo veo las encuestas enviadas y sus respuestas?$t$,
     $t$En «Envíos», elegí el circuito (reclamos, turnos, entradas o trámites) y el estado, y tocá el botón para traerlos. Tocá un envío para ver la respuesta del vecino.$t$,
     $t$envíos, encuestas enviadas, respuestas, estado$t$, NULL, NULL, 4, TRUE),
    ($t$interno.encuestas.plantillas$t$, 'interno', $t$encuestas$t$, $t$bo_encuestas_plantillas$t$, $t$encuestas$t$,
     $t$¿Puedo cambiar las preguntas de las encuestas?$t$,
     $t$No. Las preguntas son las mismas para todos los municipios y no se editan; en «Plantillas» podés ver cuáles son para cada circuito.$t$,
     $t$plantillas, preguntas, cambiar encuesta, editar$t$, NULL, NULL, 5, TRUE),
    ($t$interno.maestros.que_es$t$, 'interno', $t$maestros$t$, $t$bo_maestros$t$, $t$admin_tablas$t$,
     $t$¿Qué son los Maestros?$t$,
     $t$Son los catálogos que usa el resto del sistema: áreas y gestiones (subáreas), cargos, agentes, equipos, tipos de reclamo, los catálogos de emergencias, lugares de atención, feriados, las preguntas de esta ayuda y la configuración general, entre otros.

Elegí el catálogo en la columna de la izquierda. Cada uno tiene un buscador, «+ Nuevo» y «Listado».$t$,
     $t$maestros, catálogos, tablas, configuración$t$, $t$bo_maestros$t$, $t$Ir a Maestros$t$, 1, TRUE),
    ($t$interno.maestros.areas$t$, 'interno', $t$maestros$t$, $t$bo_maestros$t$, $t$admin_tablas$t$,
     $t$¿Cómo creo un área o una gestión?$t$,
     $t$En Maestros, en «Áreas», tocá «+ Nuevo» y cargá el nombre (por ejemplo, una secretaría). Las gestiones se cargan en «Subáreas», eligiendo el área a la que pertenecen.

En una subárea podés marcar «Asigna a mano» para que sus reclamos no se asignen solos.$t$,
     $t$área, subárea, gestión, secretaría, dirección$t$, NULL, NULL, 2, TRUE),
    ($t$interno.maestros.agentes$t$, 'interno', $t$maestros$t$, $t$bo_maestros$t$, $t$admin_tablas$t$,
     $t$¿Cómo doy de alta un agente?$t$,
     $t$En Maestros, en «Agentes», tocá «+ Nuevo» y cargá sus datos, su gestión (subárea) y su cargo. En la sección «Equipos» del formulario lo sumás a los equipos que correspondan.

La gestión del agente es la que define qué reclamos y órdenes de trabajo ve.$t$,
     $t$agente, empleado, alta de agente, personal$t$, NULL, NULL, 3, TRUE),
    ($t$interno.maestros.equipos$t$, 'interno', $t$maestros$t$, $t$bo_maestros$t$, $t$admin_tablas$t$,
     $t$¿Cómo armo un equipo?$t$,
     $t$En Maestros, en «Equipos», tocá «+ Nuevo», elegí la gestión y el tipo de grupo: «Mesa de entrada de trámites» (recibe pases) o «Grupo de trabajo (reclamos / OT)», una cuadrilla. Después agregá sus integrantes.$t$,
     $t$equipo, cuadrilla, mesa de entrada, grupo, integrantes$t$, NULL, NULL, 4, TRUE),
    ($t$interno.maestros.tipos_reclamo$t$, 'interno', $t$maestros$t$, $t$bo_maestros$t$, $t$admin_tablas$t$,
     $t$¿Cómo creo un tipo de reclamo y su plazo?$t$,
     $t$En Maestros, en «Tipos de Reclamo», tocá «+ Nuevo», escribí el nombre, elegí la gestión que lo atiende, el plazo para resolverlo (SLA) y si se asigna a un agente o a una cuadrilla.

El plazo se cuenta desde que entra el reclamo, en tiempo corrido: sábados, domingos y feriados cuentan.$t$,
     $t$tipo de reclamo, sla, plazo, categoría, crear tipo$t$, NULL, NULL, 5, TRUE),
    ($t$interno.maestros.baja$t$, 'interno', $t$maestros$t$, $t$bo_maestros$t$, $t$admin_tablas$t$,
     $t$¿Cómo doy de baja un registro?$t$,
     $t$Abrí el registro y tocá «Dar de baja». No se borra: queda inactivo, deja de ofrecerse en las pantallas y lo que ya lo usaba lo conserva.$t$,
     $t$baja, borrar, eliminar, desactivar$t$, NULL, NULL, 6, TRUE),
    ($t$interno.maestros.ayuda$t$, 'interno', $t$maestros$t$, $t$bo_maestros$t$, $t$admin_tablas$t$,
     $t$¿Cómo agrego preguntas propias a esta ayuda?$t$,
     $t$En Maestros, en «Preguntas del municipio», tocá «+ Nuevo». Elegí si es para el vecino (portal) o para el personal, el tema, la pantalla donde aparece primero y, si querés, un botón «Ir a…». Escribí la pregunta como la haría quien la busca y la respuesta en texto simple, con una línea en blanco entre párrafos.

Las preguntas de ZARIS las mantiene el soporte de ZARIS; las tuyas se suman a esas. En el portal del vecino pueden tardar hasta un minuto en aparecer.$t$,
     $t$agregar pregunta, ayuda propia, preguntas frecuentes, editar ayuda$t$, NULL, NULL, 7, TRUE),
    ($t$interno.maestros.mi_gestion$t$, 'interno', $t$maestros$t$, $t$bo_maestros$t$, $t$agentes_gestion$t$,
     $t$¿Cómo veo y edito los agentes de mi gestión?$t$,
     $t$Si sos supervisor, en Maestros ves «Agentes» con los de tu gestión. Podés cambiar su legajo, su cargo y sus equipos; el resto de los datos lo cambia el administrador.$t$,
     $t$agentes de mi gestión, supervisor, mi equipo, legajo$t$, NULL, NULL, 8, TRUE),
    ($t$interno.usuarios.crear$t$, 'interno', $t$usuarios$t$, $t$bo_usuarios$t$, $t$usuarios$t$,
     $t$¿Cómo creo una cuenta de ZARIS?$t$,
     $t$Desde la ficha de la persona en el padrón: marcá «Este ciudadano es funcionario del municipio», completá el nivel de acceso, la gestión y el nombre de usuario, y guardá. ZARIS crea la cuenta y le manda un correo con sus credenciales.

También podés crearla en Usuarios con «+ Nuevo»: recibe por correo una contraseña temporal que tiene que cambiar en su primer ingreso.$t$,
     $t$crear usuario, cuenta nueva, alta de usuario, funcionario$t$, NULL, NULL, 1, TRUE),
    ($t$interno.usuarios.niveles$t$, 'interno', $t$usuarios$t$, $t$bo_usuarios$t$, $t$usuarios$t$,
     $t$¿Qué puede hacer cada nivel?$t$,
     $t$Administrador: todo el municipio. Supervisor: gestiona su gestión (asigna, cambia estados, audita). Atención: atiende al vecino, ve todos los reclamos para consultas y los carga, y avisa al supervisor. Gestión: trabaja las órdenes de trabajo y los reclamos de su gestión. Consultor: solo mira.

Además, cada módulo tiene un nivel mínimo, que se puede ampliar o recortar por persona.$t$,
     $t$niveles, roles, permisos, administrador, supervisor, atención, gestión, consultor$t$, NULL, NULL, 2, TRUE),
    ($t$interno.usuarios.permisos$t$, 'interno', $t$usuarios$t$, $t$bo_usuarios$t$, $t$usuarios$t$,
     $t$¿Cómo le doy o le saco un módulo a una persona?$t$,
     $t$En Usuarios, abrí la cuenta y entrá a sus permisos. Cada módulo muestra si la persona lo tiene por su nivel; con «Otorgar» o «Bloquear» hacés una excepción para ella, con un motivo si querés.$t$,
     $t$permisos, módulo, otorgar, bloquear, acceso$t$, NULL, NULL, 3, TRUE),
    ($t$interno.usuarios.jerarquico$t$, 'interno', $t$usuarios$t$, $t$bo_usuarios$t$, $t$usuarios$t$,
     $t$¿Qué es el tilde «Jerárquico»?$t$,
     $t$Un supervisor «Jerárquico» ve Datos y Encuestas de todo el municipio, no solo de su gestión, y recibe los pedidos de contacto de las encuestas. Lo marca un administrador en la cuenta.$t$,
     $t$jerárquico, director, ver todo, datos completos$t$, NULL, NULL, 4, TRUE),
    ($t$interno.usuarios.clave$t$, 'interno', $t$usuarios$t$, $t$bo_usuarios$t$, $t$usuarios$t$,
     $t$¿Cómo le restablezco la contraseña a alguien?$t$,
     $t$En Usuarios, editá la cuenta y escribí la nueva contraseña dos veces (al menos 8 caracteres). Se cierran las sesiones que tenía abiertas.

La persona también puede recuperarla sola desde la pantalla de ingreso, con «¿Olvidaste tu contraseña?».$t$,
     $t$restablecer contraseña, resetear clave, olvidó, cambiar clave de otro$t$, NULL, NULL, 5, TRUE),
    ($t$interno.usuarios.segundo_factor$t$, 'interno', $t$usuarios$t$, $t$bo_usuarios$t$, $t$usuarios$t$,
     $t$¿Cómo habilito a alguien a vincular de nuevo la app de autenticación?$t$,
     $t$Lo hace el super administrador de ZARIS: en Usuarios, en la cuenta, «Restablecer y habilitar vinculación». La cuenta pierde la app vinculada y sus códigos de emergencia, se cierran sus sesiones y tiene 24 horas para vincularla de nuevo desde el ingreso.

Si sos administrador del municipio, pedíselo al soporte de ZARIS.$t$,
     $t$segundo factor, app de autenticación, perdió el celular, habilitar vinculación$t$, NULL, NULL, 6, TRUE),
    ($t$interno.usuarios.baja$t$, 'interno', $t$usuarios$t$, $t$bo_usuarios$t$, $t$usuarios$t$,
     $t$¿Cómo doy de baja una cuenta?$t$,
     $t$En Usuarios, en la cuenta, tocá «Dar de baja». La persona ya no puede entrar; lo que hizo queda registrado a su nombre. Con «Reactivar» la habilitás de nuevo.$t$,
     $t$baja usuario, desactivar cuenta, dejó de trabajar$t$, NULL, NULL, 7, TRUE),
    ($t$interno.usuarios.accesos$t$, 'interno', $t$usuarios$t$, $t$bo_usuarios$t$, $t$usuarios$t$,
     $t$¿Dónde veo cuándo entró una persona?$t$,
     $t$En Usuarios, el listado muestra el último inicio de sesión de cada cuenta, y en el detalle está su actividad.$t$,
     $t$último login, accesos, cuándo entró, actividad$t$, NULL, NULL, 8, TRUE),
    ($t$interno.usuarios.modulos$t$, 'interno', $t$usuarios$t$, $t$bo_usuarios_modulos$t$, $t$usuarios$t$,
     $t$¿Qué es el catálogo de módulos?$t$,
     $t$La lista de módulos con el nivel mínimo que hace falta para verlos (por ejemplo, Atención o superior). Desde ahí el administrador cambia ese nivel para todo el municipio. Habilitar o quitar módulos al municipio lo hace el soporte de ZARIS.$t$,
     $t$catálogo de módulos, nivel mínimo, módulos$t$, NULL, NULL, 9, TRUE),
    ($t$interno.configuracion.sistema$t$, 'interno', $t$configuracion$t$, $t$bo_config_sistema$t$, $t$admin_tablas$t$,
     $t$¿Qué se configura en «Sistema»?$t$,
     $t$En Configuración, «Sistema» reúne los parámetros del municipio: reclamos y órdenes de trabajo, encuestas de satisfacción, la atención (Guardia y gestión de Salud), la búsqueda de direcciones, el contorno del municipio y datos. Cada parámetro tiene su explicación al lado.$t$,
     $t$configuración, sistema, parámetros, ajustes$t$, $t$bo_config_sistema$t$, $t$Ir a Configuración$t$, 1, TRUE),
    ($t$interno.configuracion.asignacion$t$, 'interno', $t$configuracion$t$, $t$bo_config_sistema$t$, $t$admin_tablas$t$,
     $t$¿Cómo activo la asignación automática de reclamos?$t$,
     $t$En Configuración → Sistema, en «Reclamos y Órdenes de Trabajo», activá «Asignación automática de reclamos». Cada reclamo nuevo se asigna solo al agente de Gestión (o a la cuadrilla, según el tipo) de su gestión con menos órdenes abiertas.

Las gestiones marcadas «Asigna a mano» en Maestros → Subáreas quedan afuera.$t$,
     $t$asignación automática, autoasignar, reclamos solos$t$, NULL, NULL, 2, TRUE),
    ($t$interno.configuracion.zona$t$, 'interno', $t$configuracion$t$, $t$bo_config_sistema$t$, $t$admin_tablas$t$,
     $t$¿Qué es la zona de búsqueda de direcciones?$t$,
     $t$El centro y el radio que acotan el buscador de direcciones a tu municipio: lo que cae afuera se descarta, así «Avenida Maipú» no trae la de otra provincia. Se usa en reclamos, emergencias, el padrón y el alta de vecinos.

Si cargaste el contorno del municipio, la zona se calcula sola a partir de él.$t$,
     $t$zona, búsqueda de direcciones, mapa, radio, centro$t$, NULL, NULL, 3, TRUE),
    ($t$interno.configuracion.contorno$t$, 'interno', $t$configuracion$t$, $t$bo_config_sistema$t$, $t$admin_tablas$t$,
     $t$¿Cómo cargo el contorno del municipio?$t$,
     $t$En Configuración → Sistema, en «Contorno del municipio», traé el contorno oficial (si el municipio tiene partido con código oficial) o tocá «Subir archivo…». Revisalo en el mapa y recién ahí guardalo.

El contorno se usa para el mapa del inicio y para recalcular la zona de búsqueda de direcciones.$t$,
     $t$contorno, límite, mapa del municipio, geojson, polígono$t$, NULL, NULL, 4, TRUE),
    ($t$interno.configuracion.identidad$t$, 'interno', $t$configuracion$t$, $t$bo_config_identidad$t$, $t$admin_tablas$t$,
     $t$¿Cómo cambio el nombre o el logo del municipio?$t$,
     $t$En Configuración → Identidad, cambiá el nombre del municipio (aparece arriba, después del logo de ZARIS) y subí el logo (PNG, JPG, WebP o SVG, de hasta 2 MB, idealmente cuadrado). Ahí también están los colores y la bienvenida de la app del vecino.$t$,
     $t$logo, nombre del municipio, identidad, colores, marca$t$, $t$bo_config_identidad$t$, $t$Ir a Identidad$t$, 5, TRUE),
    ($t$interno.configuracion.privacidad$t$, 'interno', $t$configuracion$t$, $t$bo_config_identidad$t$, $t$admin_tablas$t$,
     $t$¿Cómo actualizo el aviso de privacidad?$t$,
     $t$En Configuración → Identidad, en «Aviso de privacidad (Ley 25.326)», editá el resumen y el texto completo y guardá: cada guardado crea una versión nueva, vigente desde ese momento.

Completá los datos entre corchetes (por ejemplo, el domicilio legal) y hacelo revisar por el área legal.$t$,
     $t$privacidad, ley 25326, aviso legal, datos personales$t$, NULL, NULL, 6, TRUE),
    ($t$interno.municipios.operando$t$, 'interno', $t$municipios$t$, NULL, $t$municipios$t$,
     $t$¿Cómo elijo el municipio en el que trabajo?$t$,
     $t$Como super administrador, elegilo en «Operando en», arriba, al lado del nombre del municipio. Todo lo que ves y hacés pasa a ser de ese municipio, y las otras pestañas abiertas lo siguen.$t$,
     $t$operando en, elegir municipio, cambiar municipio$t$, NULL, NULL, 1, TRUE),
    ($t$interno.municipios.alta$t$, 'interno', $t$municipios$t$, $t$bo_municipio_alta$t$, $t$municipios$t$,
     $t$¿Cómo doy de alta un municipio?$t$,
     $t$En Municipios, entrá a «Dar de alta un municipio» y seguí el asistente: el partido, los datos, los módulos habilitados y los catálogos que se copian del municipio modelo. Todo es opcional: lo que no se cargue queda con los valores por defecto.

Al terminar, invitá a su administrador desde la ficha.$t$,
     $t$alta municipio, nuevo municipio, asistente$t$, NULL, NULL, 2, TRUE),
    ($t$interno.municipios.estados$t$, 'interno', $t$municipios$t$, $t$bo_municipio_ficha$t$, $t$municipios$t$,
     $t$¿Qué significa cada estado de un municipio?$t$,
     $t$Puesta en marcha: se está configurando. Producción: opera con vecinos reales. Demo: para mostrar. Modelo: el municipio del que se copian los catálogos al dar de alta otro (no tiene cuentas ni dirección). Baja: ya no opera.

Un municipio que estuvo en producción no se puede vaciar nunca más.$t$,
     $t$estados municipio, producción, demo, modelo, puesta en marcha$t$, NULL, NULL, 3, TRUE),
    ($t$interno.municipios.modulos$t$, 'interno', $t$municipios$t$, $t$bo_municipio_ficha$t$, $t$municipios$t$,
     $t$¿Cómo habilito o quito módulos a un municipio?$t$,
     $t$En la ficha del municipio, en «Módulos habilitados». Los módulos fijos no se pueden quitar, y algunos necesitan otro habilitado. Un módulo quitado desaparece del menú y deja de responder en ese municipio.$t$,
     $t$módulos, habilitar, quitar, municipio$t$, NULL, NULL, 4, TRUE),
    ($t$interno.municipios.dominios$t$, 'interno', $t$municipios$t$, $t$bo_municipio_ficha$t$, $t$municipios$t$,
     $t$¿Cómo se crean las direcciones web de un municipio?$t$,
     $t$Las crea el equipo técnico de ZARIS: una para el backoffice, otra para el portal del vecino y otra para la app de agentes. En la ficha, «Dominios» verifica que cada una responda con HTTPS.$t$,
     $t$dominio, subdominio, dirección web, url, https$t$, NULL, NULL, 5, TRUE),
    ($t$interno.municipios.exportar$t$, 'interno', $t$municipios$t$, $t$bo_municipio_ficha$t$, $t$municipios$t$,
     $t$¿Cómo exporto los datos de un municipio?$t$,
     $t$En la ficha del municipio, en «Exportaciones», tocá «Exportar ahora». Cuando está lista, la descargás; cada exportación tiene fecha de vencimiento.$t$,
     $t$exportar, respaldo, backup, descargar datos$t$, NULL, NULL, 6, TRUE),
    ($t$interno.municipios.vaciar$t$, 'interno', $t$municipios$t$, $t$bo_municipio_ficha$t$, $t$municipios$t$,
     $t$¿Qué hace «vaciar» y cuándo se puede?$t$,
     $t$Borra los datos de los grupos que elijas (por ejemplo, lo operativo de una prueba), para empezar limpio. Solo se puede en un municipio que nunca estuvo en producción. Primero ZARIS te muestra qué se va a borrar.

Mientras corre, no cierres la ventana ni la pestaña. No se puede deshacer: exportá antes si necesitás conservar algo.$t$,
     $t$vaciar, borrar datos, limpiar, empezar de cero$t$, NULL, NULL, 7, TRUE),
    ($t$interno.municipios.super$t$, 'interno', $t$municipios$t$, $t$bo_super_administradores$t$, $t$municipios$t$,
     $t$¿Cómo agrego otro super administrador?$t$,
     $t$En Municipios, entrá a «Super administradores», cargá su nombre y correo y tocá «Invitar». Le llega una invitación por correo; mientras no la use, figura como invitación pendiente.$t$,
     $t$super administrador, invitar, nuevo super$t$, NULL, NULL, 8, TRUE),
    ($t$interno.municipios.registro$t$, 'interno', $t$municipios$t$, $t$bo_accesos_super$t$, $t$municipios$t$,
     $t$¿Por qué queda registrado todo lo que hago en un municipio?$t$,
     $t$El super administrador puede entrar a cualquier municipio, así que cada acceso y cada cambio queda registrado con fecha, municipio y acción. Si el registro falla, la acción no se hace. El registro se consulta en Usuarios → accesos del super administrador.$t$,
     $t$registro, auditoría, accesos del super, trazabilidad$t$, NULL, NULL, 9, TRUE)
ON CONFLICT (codigo) DO NOTHING;
