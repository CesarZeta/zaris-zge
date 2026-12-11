-- 155b — Base de conocimiento, fase 3: preguntas iniciales de ZARIS para la app de agentes (42).
-- Lista aprobada por César el 2026-12-11 (planes/ayuda_preguntas_agentes.md). Respuestas escritas
-- verificando las pantallas de zaris-agentes. Generado por un script; editar en Maestros →
-- «Preguntas de ZARIS» (en prod, lo de prod es la verdad: una corrección posterior parte del texto de
-- prod, por codigo).
-- ON CONFLICT (codigo) DO NOTHING: re-aplicarla no pisa lo editado. Necesita la 155 (audiencia agentes).

INSERT INTO ayuda_pregunta_global
    (codigo, audiencia, tema, pantalla, modulo, pregunta, respuesta, palabras_clave, enlace, enlace_texto, orden, activo)
VALUES
    ($t$agentes.ingreso.como_entro$t$, 'agentes', $t$ingreso$t$, $t$ag_ingreso$t$, NULL,
     $t$¿Cómo entro a la app?$t$,
     $t$En la pantalla de bienvenida tocá «Ingresar». Escribí tu correo electrónico o tu DNI y tu contraseña, y tocá «Ingresar».

Son el mismo usuario y la misma contraseña que usás en ZARIS en la computadora.$t$,
     $t$entrar, iniciar sesión, login, acceder, usuario, ingresar$t$, NULL, NULL, 1, TRUE),
    ($t$agentes.ingreso.dni$t$, 'agentes', $t$ingreso$t$, $t$ag_ingreso$t$, NULL,
     $t$¿Puedo entrar con mi DNI en vez del correo?$t$,
     $t$Sí. En «Correo electrónico o DNI» podés escribir tu número de documento, sin puntos, en lugar del correo. La contraseña es la misma.$t$,
     $t$documento, dni, usuario, correo, mail$t$, NULL, NULL, 2, TRUE),
    ($t$agentes.ingreso.olvide_clave$t$, 'agentes', $t$ingreso$t$, $t$ag_ingreso$t$, NULL,
     $t$Me olvidé la contraseña.$t$,
     $t$La app no tiene la opción para recuperarla. Entrá al ingreso de ZARIS en la computadora y tocá «¿Olvidaste tu contraseña?».

Te llega un correo con un enlace para elegir una contraseña nueva. Después entrás a la app con esa contraseña.$t$,
     $t$contraseña, clave, olvidé, recuperar, restablecer, no me acuerdo$t$, NULL, NULL, 3, TRUE),
    ($t$agentes.ingreso.no_tengo_cuenta$t$, 'agentes', $t$ingreso$t$, $t$ag_bienvenida$t$, NULL,
     $t$No tengo usuario: ¿quién me lo da?$t$,
     $t$Tu usuario lo crea el administrador de ZARIS de tu municipio. Pedíselo a él o a tu supervisor.

Cuando te lo crean, te llega un correo con una contraseña temporal. La primera vez que entrás, la app te pide elegir una propia.$t$,
     $t$usuario, cuenta, alta, registrarme, crear cuenta, no tengo$t$, NULL, NULL, 4, TRUE),
    ($t$agentes.ingreso.clave_temporal$t$, 'agentes', $t$ingreso$t$, $t$ag_cambiar_clave$t$, NULL,
     $t$Al entrar me pide elegir una contraseña nueva.$t$,
     $t$Tu contraseña es temporal (te la dieron al crear tu cuenta o al restablecerla) o venció. Por seguridad, antes de seguir tenés que elegir una propia.

Escribí la contraseña nueva dos veces y tocá «Guardar contraseña». Si no querés hacerlo ahora, tocá «Cerrar sesión».$t$,
     $t$temporal, cambiar contraseña, primera vez, clave provisoria, vencida$t$, NULL, NULL, 5, TRUE),
    ($t$agentes.ingreso.requisitos_clave$t$, 'agentes', $t$ingreso$t$, $t$ag_cambiar_clave$t$, NULL,
     $t$¿Qué tiene que tener la contraseña nueva?$t$,
     $t$Al menos 8 caracteres. Si la cambiás desde «Mi cuenta», además tiene que ser distinta de la actual.

Es la misma contraseña de ZARIS: al cambiarla en la app, cambia también para la computadora. No la compartas con nadie: todo lo que hacés queda registrado a nombre de tu cuenta.$t$,
     $t$contraseña segura, requisitos, caracteres, mínimo, largo$t$, NULL, NULL, 6, TRUE),
    ($t$agentes.ingreso.codigo$t$, 'agentes', $t$ingreso$t$, $t$ag_codigo$t$, NULL,
     $t$Me pide un código de 6 dígitos.$t$,
     $t$Las cuentas de administrador entran con la contraseña más un código de 6 dígitos que genera una app de autenticación en tu celular.

Abrí esa app, buscá ZARIS, escribí el código que muestra y tocá «Verificar». El código cambia cada 30 segundos.

Si pasan más de 5 minutos, la app te pide de nuevo la contraseña.$t$,
     $t$segundo factor, código, seis dígitos, autenticación, verificación en dos pasos, 2fa$t$, NULL, NULL, 7, TRUE),
    ($t$agentes.ingreso.vincular$t$, 'agentes', $t$ingreso$t$, $t$ag_aviso_vincular$t$, NULL,
     $t$Me dice que falta vincular la app de códigos.$t$,
     $t$Tu cuenta entra con el código de 6 dígitos, pero todavía no vinculaste la app de autenticación. Eso se hace una sola vez, desde el ingreso de ZARIS en la computadora: si aparece «Abrir el ingreso de ZARIS», tocalo, o entrá desde la computadora y seguí los pasos.

Después volvé a la app y entrá con tu contraseña y el código.$t$,
     $t$vincular, falta un paso, app de autenticación, google authenticator, configurar$t$, NULL, NULL, 8, TRUE),
    ($t$agentes.ingreso.codigo_emergencia$t$, 'agentes', $t$ingreso$t$, $t$ag_codigo$t$, NULL,
     $t$Perdí el celular con la app de códigos.$t$,
     $t$Desde la app no se pueden usar los códigos de emergencia. Entrá al ingreso de ZARIS en la computadora: ahí podés usar uno de los códigos de emergencia que guardaste al vincular la app.

Si tampoco tenés esos códigos, pedile al administrador de ZARIS que te habilite una vinculación nueva.$t$,
     $t$perdí el celular, robo, código de emergencia, cambié de teléfono, no tengo el código$t$, NULL, NULL, 9, TRUE),
    ($t$agentes.app.instalar_android$t$, 'agentes', $t$app$t$, $t$ag_bienvenida$t$, NULL,
     $t$¿Cómo instalo la app en un Android?$t$,
     $t$Abrí la app en Chrome. Si aparece el botón «Instalar la app» (o «Instalar» en el inicio), tocalo y confirmá.

Si no aparece, tocá el menú (los tres puntos, arriba a la derecha), elegí «Instalar app» (o «Agregar a pantalla principal») y confirmá. La app queda con su ícono en el escritorio y en la lista de apps, como cualquier otra.$t$,
     $t$instalar, android, chrome, ícono, escritorio, descargar, samsung, motorola$t$, NULL, NULL, 1, TRUE),
    ($t$agentes.app.instalar_iphone$t$, 'agentes', $t$app$t$, $t$ag_bienvenida$t$, NULL,
     $t$¿Cómo instalo la app en un iPhone?$t$,
     $t$Abrí la app en Safari: otros navegadores del iPhone no la instalan. Tocá el botón Compartir (el cuadrado con la flecha hacia arriba), elegí «Agregar a inicio» y confirmá.

La app queda con su ícono en la pantalla de inicio, como las demás.$t$,
     $t$instalar, iphone, ios, safari, apple, agregar a inicio, descargar$t$, NULL, NULL, 2, TRUE),
    ($t$agentes.app.no_tienda$t$, 'agentes', $t$app$t$, NULL, NULL,
     $t$¿Por qué no está en Play Store ni en la App Store?$t$,
     $t$Porque no hace falta: la app se instala desde el navegador del teléfono y queda como un ícono más, con notificaciones cuando te asignan una orden.

Así tenés siempre la última versión, sin pasar por una tienda.$t$,
     $t$play store, app store, tienda, descargar, apk, google play$t$, NULL, NULL, 3, TRUE),
    ($t$agentes.app.otro_telefono$t$, 'agentes', $t$app$t$, $t$ag_cuenta$t$, NULL,
     $t$¿Cómo la instalo en otro teléfono?$t$,
     $t$En el otro teléfono abrí la misma dirección con la que entrás a la app (por ejemplo, la del correo que te llegó al crear tu cuenta), o escaneá el código QR de «Mi perfil» en ZARIS desde la computadora. Después seguí los pasos para instalarla.

En «Mi cuenta», en «La app en tu teléfono», tenés esos pasos.$t$,
     $t$otro teléfono, celular nuevo, cambiar de teléfono, segundo celular, qr$t$, NULL, NULL, 4, TRUE),
    ($t$agentes.app.pestanas$t$, 'agentes', $t$app$t$, $t$ag_inicio$t$, NULL,
     $t$¿Qué hay en cada pestaña de abajo?$t$,
     $t$«Inicio»: el resumen de tus órdenes y los accesos a cada apartado.

«Mis OT»: las órdenes de trabajo que tenés a cargo y las que podés tomar.

«Relevamientos»: lo que cargaste de la calle.

«Entradas»: los eventos de hoy y el lector de QR.

«Cuenta»: tus datos, las notificaciones y la contraseña.$t$,
     $t$pestañas, menú, barra de abajo, secciones, qué hace$t$, NULL, NULL, 5, TRUE),
    ($t$agentes.app.falta_pestana$t$, 'agentes', $t$app$t$, $t$ag_inicio$t$, NULL,
     $t$No me aparece una pestaña (Mis OT, Relevamientos o Entradas).$t$,
     $t$Cada pestaña aparece si tu municipio usa ese módulo y si tu cuenta puede usarlo. «Relevamientos» y «Entradas» no aparecen en las cuentas de solo consulta.

Si necesitás una que no ves, consultalo con tu supervisor o con el administrador de ZARIS de tu municipio.$t$,
     $t$no aparece, falta, pestaña, no veo, permisos, consultor$t$, NULL, NULL, 6, TRUE),
    ($t$agentes.app.actualizar$t$, 'agentes', $t$app$t$, NULL, NULL,
     $t$Me aparece «Hay una versión nueva de la app».$t$,
     $t$Significa que se publicó una versión nueva. Tocá «Actualizar» cuando no estés cargando nada: la app se recarga con la versión nueva.

Para buscarla a mano, entrá a «Mi cuenta» → «Acerca de la app» y tocá «Buscar actualizaciones». Si algo no aparece, cerrá la app del todo y volvé a abrirla.$t$,
     $t$versión nueva, actualizar, actualización, novedades, vieja$t$, NULL, NULL, 7, TRUE),
    ($t$agentes.app.sin_conexion$t$, 'agentes', $t$app$t$, NULL, NULL,
     $t$Me dice «Sin conexión».$t$,
     $t$La app no pudo comunicarse con el servidor. Revisá que el teléfono tenga datos o wifi y volvé a intentar.

Si estabas validando una entrada, volvé a leerla: sin respuesta no se sabe si quedó registrada.$t$,
     $t$sin conexión, internet, datos, wifi, señal, no carga, error$t$, NULL, NULL, 8, TRUE),
    ($t$agentes.app.tema_oscuro$t$, 'agentes', $t$app$t$, $t$ag_cuenta$t$, NULL,
     $t$¿Cómo pongo el tema oscuro?$t$,
     $t$Entrá a «Mi cuenta» (la pestaña «Cuenta») y activá «Tema oscuro». También está en el menú de tu foto, arriba a la derecha.

El cambio vale para este teléfono.$t$,
     $t$tema oscuro, modo oscuro, noche, colores, pantalla negra$t$, $t$ag_cuenta$t$, $t$Ir a Mi cuenta$t$, 9, TRUE),
    ($t$agentes.app.avisos$t$, 'agentes', $t$app$t$, $t$ag_avisos$t$, NULL,
     $t$¿Qué son los avisos de la campana?$t$,
     $t$La campana de arriba muestra cuántos avisos tenés sin leer; por ejemplo, cuando te asignan una orden de trabajo.

Tocala para ver la lista. Con «Ver la orden» vas directo a la orden. Con la marca de cada aviso lo marcás como leído, y con «Marcar todas como leídas», todos juntos.$t$,
     $t$avisos, campana, notificaciones, sin leer, mensajes$t$, $t$ag_avisos$t$, $t$Ir a Avisos$t$, 10, TRUE),
    ($t$agentes.app.cerrar_sesion$t$, 'agentes', $t$app$t$, NULL, NULL,
     $t$¿Cómo cierro la sesión?$t$,
     $t$Tocá tu foto o tus iniciales, arriba a la derecha, y elegí «Cerrar sesión». También está al final de «Mi cuenta».

Si el teléfono es compartido, cerrá la sesión al terminar.$t$,
     $t$cerrar sesión, salir, logout, desconectar$t$, NULL, NULL, 11, TRUE),
    ($t$agentes.ot.mias_y_para_tomar$t$, 'agentes', $t$ot$t$, $t$ag_ot$t$, $t$ot_agente$t$,
     $t$¿Qué diferencia hay entre «Mías» y «Para tomar»?$t$,
     $t$«Mías» son las órdenes que tenés asignadas. «Para tomar» son las de tu cuadrilla que todavía no tienen a nadie: cualquiera del equipo puede tomarlas.

En «Mías» podés filtrar por estado: «En gestión», «En espera» o «Pendiente».$t$,
     $t$mías, para tomar, cuadrilla, equipo, disponibles, asignadas, ot$t$, NULL, NULL, 1, TRUE),
    ($t$agentes.ot.tomar$t$, 'agentes', $t$ot$t$, $t$ag_ot$t$, $t$ot_agente$t$,
     $t$¿Cómo tomo una orden de mi cuadrilla?$t$,
     $t$En «Mis OT» abrí «Para tomar» y tocá «Tomar» en la orden que vas a hacer. Desde el detalle de la orden también está «Tomar esta orden».

La orden pasa a «Mías» y queda a tu nombre.$t$,
     $t$tomar, agarrar, asignarme, cuadrilla, ot$t$, $t$ag_ot$t$, $t$Ir a Mis OT$t$, 2, TRUE),
    ($t$agentes.ot.no_veo_ordenes$t$, 'agentes', $t$ot$t$, $t$ag_ot$t$, $t$ot_agente$t$,
     $t$No veo ninguna orden.$t$,
     $t$Si «Mías» está vacía, no tenés órdenes a cargo: mirá «Para tomar».

Si la app dice que tu usuario no está vinculado a ningún agente, el administrador tiene que asociar tu cuenta al registro de Agentes: sin eso no se te pueden asignar órdenes.

Para ver lo último, tocá el botón de actualizar, a la derecha del título.$t$,
     $t$no veo, vacía, no aparecen, sin órdenes, agente, actualizar$t$, NULL, NULL, 3, TRUE),
    ($t$agentes.ot.vencidas$t$, 'agentes', $t$ot$t$, $t$ag_inicio$t$, $t$ot_agente$t$,
     $t$¿Qué quiere decir «Vencidas» y «Vencen hoy»?$t$,
     $t$Cada orden tiene un plazo según el tipo de reclamo. «Vencidas» son las tuyas cuyo plazo ya pasó, y «Vencen hoy», las que vencen en el día.

Tocá cualquiera de los recuadros para ir a tus órdenes.$t$,
     $t$vencidas, vencen hoy, plazo, atrasadas, demora, sla$t$, NULL, NULL, 4, TRUE),
    ($t$agentes.ot.estados$t$, 'agentes', $t$ot$t$, $t$ag_ot_detalle$t$, $t$ot_agente$t$,
     $t$¿Qué estado le pongo a la orden?$t$,
     $t$En el detalle de la orden tocá «Cambiar estado». Aparecen solo los cambios posibles desde el estado actual:

«En gestión»: estás trabajando en la orden.

«En espera»: está frenada por algo externo (materiales, clima, acceso).

«Pendiente»: todavía no la empezaste.

«Terminada»: el trabajo está hecho.

Podés escribir una observación y tocar «Confirmar». Cancelar una orden lo hace solo el supervisor.$t$,
     $t$estado, cambiar estado, en gestión, en espera, pendiente, terminada, cancelar$t$, NULL, NULL, 5, TRUE),
    ($t$agentes.ot.como_llegar$t$, 'agentes', $t$ot$t$, $t$ag_ot_detalle$t$, $t$ot_agente$t$,
     $t$¿Cómo llego al lugar del reclamo?$t$,
     $t$En el detalle de la orden, en «Ubicación», tocá «Cómo llegar»: se abre Google Maps con el lugar del reclamo.

Si dice «Sin dirección cargada», revisá la descripción del reclamo o consultá a tu supervisor.$t$,
     $t$cómo llegar, mapa, dirección, ubicación, google maps, gps, recorrido$t$, NULL, NULL, 6, TRUE),
    ($t$agentes.ot.fotos$t$, 'agentes', $t$ot$t$, $t$ag_ot_detalle$t$, $t$ot_agente$t$,
     $t$¿Cómo agrego fotos del trabajo hecho?$t$,
     $t$En el detalle de una orden tuya, en «Evidencia del trabajo», tocá «Sacar o elegir foto». Podés sacarla con la cámara o elegir una imagen del teléfono; cada foto puede pesar hasta 10 MB.

Para borrar una, tocá el tacho que tiene encima. Subí las fotos antes de terminar la orden: después ya no se pueden agregar.$t$,
     $t$fotos, evidencia, cámara, imagen, sacar foto, subir foto, borrar foto$t$, NULL, NULL, 7, TRUE),
    ($t$agentes.ot.terminar$t$, 'agentes', $t$ot$t$, $t$ag_ot_detalle$t$, $t$ot_agente$t$,
     $t$¿Cómo termino una orden?$t$,
     $t$En el detalle de la orden tocá «Cambiar estado», elegí «Terminada» y tocá «Confirmar». Si la orden está «Pendiente», primero pasala a «En gestión».

En «Resolución para el vecino» podés contar qué se hizo: el vecino lo recibe en su app y en el aviso de cierre.

Una orden terminada no se puede reabrir: subí las fotos antes. Si el tipo de reclamo se audita, el reclamo pasa a auditoría.$t$,
     $t$terminar, cerrar, finalizar, resolver, resolución, listo, terminada$t$, NULL, NULL, 8, TRUE),
    ($t$agentes.ot.solo_consultar$t$, 'agentes', $t$ot$t$, $t$ag_ot_detalle$t$, $t$ot_agente$t$,
     $t$Me dice «Solo podés consultarla».$t$,
     $t$La orden está asignada a otro agente: podés ver sus datos, pero no cambiarle el estado ni agregar fotos.

Si te toca a vos, pedile a tu supervisor que te la reasigne.$t$,
     $t$solo consultar, asignada a otro, no puedo cambiar, otro agente, reasignar$t$, NULL, NULL, 9, TRUE),
    ($t$agentes.relevamientos.que_es$t$, 'agentes', $t$relevamientos$t$, $t$ag_relevamientos$t$, $t$reclamos$t$,
     $t$¿Qué es un relevamiento?$t$,
     $t$Es un problema que encontrás en la calle mientras trabajás (un bache, una luminaria apagada, una rama caída) y que cargás vos, sin que lo haya pedido un vecino.

Sigue el mismo camino que un reclamo: va a la gestión que corresponde según el tipo y se resuelve con una orden de trabajo.$t$,
     $t$relevamiento, qué es, reclamo, problema en la calle, cargar$t$, $t$ag_relevamiento_nuevo$t$, $t$Cargar un relevamiento$t$, 1, TRUE),
    ($t$agentes.relevamientos.cargar$t$, 'agentes', $t$relevamientos$t$, $t$ag_relevamiento_nuevo$t$, $t$reclamos$t$,
     $t$¿Cómo cargo un relevamiento?$t$,
     $t$En «Relevamientos» tocá «Nuevo relevamiento». Elegí el tipo (escribí, por ejemplo, «bache» o «poda»), contá qué encontraste y escribí la dirección.

Si querés, sumá hasta 5 fotos con «Sacar foto» o «Galería» y marcá el punto en el mapa.

Tocá «Cargar relevamiento». Son obligatorios el tipo, una descripción de al menos 5 caracteres y la dirección.$t$,
     $t$cargar, nuevo relevamiento, crear, registrar, bache, luminaria, poda$t$, $t$ag_relevamiento_nuevo$t$, $t$Ir a Nuevo relevamiento$t$, 2, TRUE),
    ($t$agentes.relevamientos.ubicacion$t$, 'agentes', $t$relevamientos$t$, $t$ag_relevamiento_nuevo$t$, $t$reclamos$t$,
     $t$¿Cómo marco dónde está el problema?$t$,
     $t$Escribí la calle y la altura en «Dirección» y elegí la que corresponda de la lista: el punto se marca solo en el mapa.

También podés tocar el mapa, o «Usar mi ubicación actual» para marcar donde estás. Si el punto quedó mal, tocá «Quitar pin». El punto en el mapa es opcional; la dirección, no.$t$,
     $t$ubicación, dirección, mapa, pin, gps, dónde, marcar, mi ubicación$t$, NULL, NULL, 3, TRUE),
    ($t$agentes.relevamientos.foto_no_subio$t$, 'agentes', $t$relevamientos$t$, $t$ag_relevamiento_detalle$t$, $t$reclamos$t$,
     $t$Una foto no se pudo subir.$t$,
     $t$El relevamiento quedó registrado igual; solo falta la foto. Abrí el relevamiento y, en «Fotos», tocá «Agregar foto».

Suele pasar con poca señal: probá de nuevo donde tengas mejor conexión. Cada foto puede pesar hasta 10 MB.$t$,
     $t$foto, no se subió, error, falló, agregar foto, señal$t$, NULL, NULL, 4, TRUE),
    ($t$agentes.relevamientos.despues$t$, 'agentes', $t$relevamientos$t$, $t$ag_relevamiento_detalle$t$, $t$reclamos$t$,
     $t$¿Qué pasa después de cargarlo?$t$,
     $t$Recibe un número y queda «Sin asignar» en la gestión que corresponde al tipo. Desde ahí sigue como cualquier reclamo: se asigna, se trabaja con una orden y se cierra.

En «Relevamientos» ves los que cargaste y, en el detalle de cada uno, su estado y su historial.$t$,
     $t$después, estado, sin asignar, seguimiento, número, historial$t$, $t$ag_relevamientos$t$, $t$Ir a Relevamientos$t$, 5, TRUE),
    ($t$agentes.entradas.validar$t$, 'agentes', $t$entradas$t$, $t$ag_escanear$t$, $t$entradas$t$,
     $t$¿Cómo valido una entrada en la puerta?$t$,
     $t$En «Entradas» tocá «Escanear QR» y apuntá la cámara al código QR de la entrada. La app la verifica sola: en verde, puede pasar; en rojo, no.

Después de cada lectura tocá «Escanear otra». Si la cámara no la lee, escribí el código de la entrada (empieza con EVT) y tocá «Verificar código».$t$,
     $t$validar, escanear, qr, puerta, ingreso, controlar, acreditar$t$, $t$ag_escanear$t$, $t$Ir a Escanear entrada$t$, 1, TRUE),
    ($t$agentes.entradas.resultados$t$, 'agentes', $t$entradas$t$, $t$ag_escanear$t$, $t$entradas$t$,
     $t$¿Qué significa cada resultado (válida, ya usada, cancelada, de otro día)?$t$,
     $t$«Entrada válida»: puede pasar, y la entrada queda marcada como usada.

«Entrada ya usada»: ya ingresó con esa entrada.

«Entrada cancelada»: la reserva o el evento están cancelados.

«Es de otro día»: la entrada es para otra fecha; no se marcó como usada.

«No es una entrada válida»: el código no corresponde a ninguna entrada del municipio.

Abajo ves cuántas validaste y cuántas rechazaste, y las últimas entradas que validaste.$t$,
     $t$resultado, válida, ya usada, cancelada, otro día, rechazada, verde, rojo$t$, NULL, NULL, 2, TRUE),
    ($t$agentes.entradas.no_lee$t$, 'agentes', $t$entradas$t$, $t$ag_escanear$t$, $t$entradas$t$,
     $t$La cámara no lee el QR.$t$,
     $t$Acercá o alejá el teléfono hasta que el código entre completo, con buena luz y sin reflejos.

Si la app dice que no tiene permiso para usar la cámara, habilitalo en los ajustes del navegador y tocá «Volver a intentar con la cámara». Mientras tanto, escribí el código de la entrada y tocá «Verificar código».$t$,
     $t$cámara, no lee, no escanea, permiso, qr, enfoque$t$, NULL, NULL, 3, TRUE),
    ($t$agentes.entradas.sin_eventos$t$, 'agentes', $t$entradas$t$, $t$ag_entradas$t$, $t$entradas$t$,
     $t$Me dice «Hoy no hay eventos en el municipio».$t$,
     $t$Esta pantalla muestra solo los eventos de hoy. Si no hay ninguno, no hay entradas para controlar.

Si el evento es hoy y no aparece, tocá el botón de actualizar o consultá a quien lo organiza. Los eventos que tenés a cargo llevan la marca «A tu cargo».$t$,
     $t$eventos, hoy, no hay, no aparece, evento, a tu cargo$t$, NULL, NULL, 4, TRUE),
    ($t$agentes.cuenta.notificaciones$t$, 'agentes', $t$cuenta$t$, $t$ag_cuenta$t$, NULL,
     $t$¿Cómo activo las notificaciones?$t$,
     $t$Entrá a «Mi cuenta» y, en «Notificaciones», activá «Avisos de órdenes de trabajo». El teléfono te pide permiso: aceptalo.

Te avisamos cuando te asignan una orden de trabajo. Se activa en cada teléfono: si usás la app en otro, activalo también ahí.$t$,
     $t$notificaciones, avisos, push, alertas, activar$t$, $t$ag_cuenta$t$, $t$Ir a Mi cuenta$t$, 1, TRUE),
    ($t$agentes.cuenta.no_llegan$t$, 'agentes', $t$cuenta$t$, $t$ag_cuenta$t$, NULL,
     $t$No me llegan las notificaciones.$t$,
     $t$Revisá en «Mi cuenta» que «Avisos de órdenes de trabajo» esté activo. Si dice que están bloqueadas, habilitalas desde la configuración del sitio en el navegador.

En iPhone, las notificaciones llegan solo con la app instalada en la pantalla de inicio. Revisá también que el teléfono no tenga silenciadas las notificaciones del navegador o de la app.$t$,
     $t$no llegan, notificaciones, bloqueadas, silencio, push, avisos$t$, NULL, NULL, 2, TRUE),
    ($t$agentes.cuenta.cambiar_clave$t$, 'agentes', $t$cuenta$t$, $t$ag_cuenta$t$, NULL,
     $t$¿Cómo cambio mi contraseña?$t$,
     $t$En «Mi cuenta», en «Seguridad», tocá «Cambiar mi contraseña». Escribí la actual y la nueva dos veces, y tocá «Guardar contraseña».

Es la misma contraseña de ZARIS: cambia también para la computadora. En este teléfono la sesión sigue abierta; en los demás vas a tener que ingresar de nuevo.$t$,
     $t$cambiar contraseña, clave, seguridad, nueva contraseña$t$, NULL, NULL, 3, TRUE),
    ($t$agentes.cuenta.foto$t$, 'agentes', $t$cuenta$t$, $t$ag_cuenta$t$, NULL,
     $t$¿Cómo cambio mi foto?$t$,
     $t$En «Mi cuenta» tocá «Cambiar foto» y elegí una imagen PNG o JPG de hasta 2 MB. Para sacarla, tocá «Quitar».

Es la misma foto que se ve en ZARIS.$t$,
     $t$foto, imagen, perfil, avatar, cambiar foto$t$, NULL, NULL, 4, TRUE)
ON CONFLICT (codigo) DO NOTHING;
