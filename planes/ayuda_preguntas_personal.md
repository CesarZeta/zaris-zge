# Ayuda del personal — lista de preguntas para revisar

Base de conocimiento, fase 2 (plan `planes/superpowers/plans/2026-12-10-base-conocimiento-personal.md`, Task 6).
Para revisar: **solo las preguntas**, que son lo que la gente va a buscar. Las respuestas se escriben después de tu OK,
recorriendo cada pantalla en local con cuentas de cada nivel.

- **Pantalla:** dónde la pregunta aparece primero al abrir la lupa (sin pantalla = solo por búsqueda y por tema).
- **Módulo:** solo la ve quien puede ver ese módulo, en un municipio que lo tenga. Sin módulo = la ve cualquiera.
- Lo que cambia según el nivel lo aclara la respuesta («Si sos supervisor…»).
- 200 preguntas en 17 temas: las 199 aprobadas por César el 2026-12-10 más «¿Cómo tomo un reclamo para trabajarlo yo?», que se sumó al escribir las respuestas. Las respuestas están en `backend/migrations/154b_ayuda_contenido_personal.sql`.
- Al recorrer la Agenda cambiaron tres pantallas: los horarios van en «Config» y los feriados y las licencias en «Disponibilidad».

## Ingresar a ZARIS (sin módulo; también en la pantalla de ingreso, sin sesión)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.ingreso.como_entro | ¿Cómo entro a ZARIS? | Ingreso |
| interno.ingreso.dni | ¿Puedo entrar con mi DNI en vez del correo? | Ingreso |
| interno.ingreso.olvide_clave | Me olvidé la contraseña. | Ingreso |
| interno.ingreso.olvide_usuario | No me acuerdo con qué correo me registraron. | Recuperar el usuario |
| interno.ingreso.no_llega_correo | No me llega el correo para recuperar la contraseña. | Recuperar la clave |
| interno.ingreso.enlace_vencido | El enlace para elegir la contraseña nueva no funciona. | Recuperar la clave |
| interno.ingreso.clave_temporal | Al entrar me pide cambiar la contraseña. | Cambiar la clave temporal |
| interno.ingreso.requisitos_clave | ¿Qué tiene que tener la contraseña nueva? | Cambiar la clave temporal |
| interno.ingreso.segundo_factor | ¿Qué es el código de seis dígitos y por qué me lo pide? | Código de la app de autenticación |
| interno.ingreso.que_app | ¿Qué app de autenticación tengo que instalar? | Vincular la app |
| interno.ingreso.vincular | ¿Cómo vinculo la app de autenticación? | Vincular la app |
| interno.ingreso.no_puedo_vincular | Me dice que no tengo habilitada la vinculación. | Vincular la app |
| interno.ingreso.codigo_no_anda | El código de la app no funciona. | Código de la app de autenticación |
| interno.ingreso.bloqueada | Me dice que la cuenta quedó bloqueada por intentos. | Código de la app de autenticación |
| interno.ingreso.codigos_emergencia | ¿Para qué sirven los códigos de emergencia y dónde los guardo? | Códigos de emergencia |
| interno.ingreso.usar_codigo_emergencia | Perdí el celular: ¿cómo entro con un código de emergencia? | Código de la app de autenticación |
| interno.ingreso.cambie_celular | Cambié de celular: ¿cómo paso la app de autenticación? | Código de la app de autenticación |

## Usar ZARIS (sin módulo)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.sistema.menu | ¿Por qué no veo algunos módulos en el menú? | Inicio |
| interno.sistema.inicio | ¿Qué muestra la pantalla de inicio? | Inicio |
| interno.sistema.mapa_colores | ¿Qué significan los colores y los bordes de los puntos del mapa? | Inicio |
| interno.sistema.mapa_capas | ¿Cómo muestro u oculto capas en el mapa del inicio? | Inicio |
| interno.sistema.buscar | Entré a un listado y está vacío. | — |
| interno.sistema.ordenar | ¿Cómo ordeno un listado? | — |
| interno.sistema.tope | Me dice «se muestran los primeros…»: ¿cómo veo el resto? | — |
| interno.sistema.notificaciones | ¿Qué son las notificaciones de la campana? | — |
| interno.sistema.leidas | ¿Cómo marco las notificaciones como leídas? | — |
| interno.sistema.inactividad | ¿Por qué se cerró la sesión sola? | — |
| interno.sistema.pestanas | ¿Puedo usar ZARIS en varias pestañas a la vez? | — |
| interno.sistema.actualizar | Me aparece el aviso «Actualizar». | — |
| interno.sistema.sin_conexion | Abajo dice «Sin conexión». | — |
| interno.sistema.modo_oscuro | ¿Cómo activo el modo oscuro? | — |
| interno.sistema.alta_vecino | ¿Para qué es el botón «Alta vecino» de la barra superior? | — |
| interno.sistema.ayuda | ¿Cómo uso esta ayuda? | — |

## Tu cuenta (sin módulo)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.cuenta.perfil | ¿Dónde veo mis datos, mi gestión y mis módulos? | Mi perfil |
| interno.cuenta.foto | ¿Cómo cambio mi foto? | Mi perfil |
| interno.cuenta.clave | ¿Cómo cambio mi contraseña? | Mi perfil |
| interno.cuenta.datos_mal | Mi cargo o mi gestión están mal. | Mi perfil |
| interno.cuenta.app_agentes | ¿Cómo instalo la app de agentes en el celular? | Mi perfil |
| interno.cuenta.cerrar_sesion | ¿Cómo cierro la sesión? | — |

## Emergencias (módulo Emergencias)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.emergencias.tablero | ¿Qué muestra el tablero de emergencias? | Emergencias: tablero |
| interno.emergencias.recibir | ¿Cómo registro un llamado de emergencia? | Emergencias: recepción |
| interno.emergencias.denunciante | ¿Cómo identifico a quien llama? | Emergencias: recepción |
| interno.emergencias.sin_cuenta | Quien llama no está registrado. | Emergencias: recepción |
| interno.emergencias.clasificar | ¿Cómo elijo el tipo de emergencia y la prioridad? | Emergencias: recepción |
| interno.emergencias.ubicacion | ¿Cómo marco dónde es la emergencia? | Emergencias: recepción |
| interno.emergencias.estados | ¿Qué significa cada estado de un evento? | Emergencias: detalle |
| interno.emergencias.avanzar | ¿Cómo paso un evento a «En preparación» o «En camino»? | Emergencias: detalle |
| interno.emergencias.derivar | ¿Cómo derivo un evento a un organismo externo? | Emergencias: detalle |
| interno.emergencias.guardia | ¿Cómo derivo a la Guardia? | Emergencias: detalle |
| interno.emergencias.nota | ¿Cómo agrego una nota a un evento? | Emergencias: detalle |
| interno.emergencias.cerrar | ¿Cuándo cierro o desestimo un evento? | Emergencias: detalle |
| interno.emergencias.historial | ¿Por qué no puedo corregir el historial de un evento? | Emergencias: detalle |
| interno.emergencias.vecino | ¿Cómo llegan las emergencias que reporta el vecino desde su app? | Emergencias: tablero |
| interno.emergencias.panico | ¿Qué es una alerta de pánico y cómo la atiendo? | Emergencias: tablero |

## Reclamos (módulo Reclamos)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.reclamos.buscar | ¿Cómo encuentro un reclamo? | Reclamos |
| interno.reclamos.filtros | ¿Cómo veo solo los pendientes, o los de una gestión? | Reclamos |
| interno.reclamos.estados | ¿Qué significa cada estado de un reclamo? | Reclamos |
| interno.reclamos.vencido | ¿Qué quiere decir que un reclamo está vencido? | Reclamos |
| interno.reclamos.crear | ¿Cómo cargo un reclamo? | Reclamos: nuevo |
| interno.reclamos.vecino_sin_cuenta | El vecino no tiene cuenta: ¿cómo lo registro sin perder lo cargado? | Reclamos: nuevo |
| interno.reclamos.tipo | No encuentro el tipo de reclamo. | Reclamos: nuevo |
| interno.reclamos.ubicacion | ¿Cómo marco la ubicación en el mapa? | Reclamos: nuevo |
| interno.reclamos.adjuntar | ¿Cómo adjunto fotos o documentos? | Reclamos: detalle |
| interno.reclamos.cambiar_estado | ¿Cómo cambio el estado de un reclamo? | Reclamos: detalle |
| interno.reclamos.resolver | ¿Cómo resuelvo un reclamo y qué ve el vecino? | Reclamos: detalle |
| interno.reclamos.cancelar | ¿Cuándo y cómo cancelo un reclamo? | Reclamos: detalle |
| interno.reclamos.subreclamo | ¿Qué es un subreclamo y cuándo lo genero? | Reclamos: detalle |
| interno.reclamos.avisar | ¿Cómo aviso al supervisor? | Reclamos: detalle |
| interno.reclamos.auditoria | ¿Cómo envío un reclamo resuelto a auditoría? | Reclamos: detalle |
| interno.reclamos.historial | ¿Dónde veo todo lo que pasó con un reclamo? | Reclamos: detalle |
| interno.reclamos.vecino_ve | ¿Qué ve el vecino de su reclamo? | Reclamos: detalle |
| interno.reclamos.relevamiento | ¿Qué es un relevamiento? | Reclamos |
| interno.reclamos.no_puedo | No me deja crear o cambiar un reclamo. | — |
| interno.reclamos.tomar | ¿Cómo tomo un reclamo para trabajarlo yo? | Reclamos |

## Órdenes de trabajo (módulos OT; cada pregunta, la de su mesa)

| Código | Pregunta | Pantalla | Módulo |
|---|---|---|---|
| interno.ot.que_es | ¿Qué es una orden de trabajo? | OT: supervisor | OT - Supervisor |
| interno.ot.asignar | ¿Cómo asigno un reclamo a un agente? | OT: supervisor | OT - Supervisor |
| interno.ot.automatica | ¿Por qué algunos reclamos ya llegan asignados? | OT: supervisor | OT - Supervisor |
| interno.ot.reasignar | ¿Cómo paso una OT a otro agente? | OT: supervisor | OT - Supervisor |
| interno.ot.planificar | ¿Para qué es «Planificar»? | OT: supervisor | OT - Supervisor |
| interno.ot.mis_ot | ¿Dónde veo las OT que me asignaron? | OT: agente | OT - Agente |
| interno.ot.estado | ¿Cómo cambio el estado de mi OT? | OT: agente | OT - Agente |
| interno.ot.evidencia | ¿Cómo subo fotos del trabajo hecho? | OT: agente | OT - Agente |
| interno.ot.celular | ¿Puedo trabajar mis OT desde el celular? | OT: agente | OT - Agente |
| interno.ot.auditoria | ¿Qué llega a la mesa de auditoría? | OT: auditoría | OT - Auditoría |
| interno.ot.auditar | ¿Cómo apruebo u observo un reclamo? | OT: auditoría | OT - Auditoría |
| interno.ot.retrabajo | Observé un reclamo: ¿qué pasa con el retrabajo? | OT: auditoría | OT - Auditoría |

## Turnos (módulo Turnos)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.turnos.ubicacion | ¿Cómo elijo la ubicación donde atiendo? | Turnos: ubicaciones |
| interno.turnos.mesa | ¿Qué es la mesa del día? | Turnos: mesa del día |
| interno.turnos.llamar | ¿Cómo llamo al próximo vecino? | Turnos: mesa del día |
| interno.turnos.colero | ¿Cómo muestro los llamados en una pantalla de sala de espera? | Turnos: mesa del día |
| interno.turnos.sin_turno | Llega un vecino sin turno. | Turnos: mesa del día |
| interno.turnos.dar | ¿Cómo le doy un turno a un vecino? | Turnos: listado |
| interno.turnos.confirmacion | ¿Qué significan «Confirmó» y «Desistido»? | Turnos: listado |
| interno.turnos.cancelar | ¿Cómo cancelo un turno? | Turnos: listado |
| interno.turnos.cumplir | ¿Cómo marco un turno como atendido? | Turnos: mesa del día |
| interno.turnos.ausente | El vecino no vino. | Turnos: mesa del día |
| interno.turnos.historia | ¿Cómo registro la atención de un turno? | Turnos: mesa del día |
| interno.turnos.historia_clinica | ¿Quién puede ver la historia clínica de un vecino? | Turnos: consultas |
| interno.turnos.guardia | ¿Cómo atiendo en la Guardia? | Turnos: mesa del día |
| interno.turnos.mis_turnos | ¿Dónde veo mis turnos del día? | Mis turnos |
| interno.turnos.agenda | ¿Cómo veo la agenda de turnos de una semana? | Turnos: agenda |
| interno.turnos.atendidos | ¿Cómo saco el listado de atendidos? | Turnos: atendidos |
| interno.turnos.consultas | ¿Cómo veo todos los turnos de un vecino? | Turnos: consultas |
| interno.turnos.prestacion | ¿Cómo creo o cambio una prestación? | Turnos: prestaciones |
| interno.turnos.autoservicio | ¿Cómo saca el vecino un turno por su cuenta? | Turnos: prestaciones |

## Entradas y eventos (módulo Entradas)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.entradas.crear | ¿Cómo creo un evento con entradas? | Entradas |
| interno.entradas.reservar | ¿Cómo le reservo una entrada a un vecino? | Entradas |
| interno.entradas.reservas | ¿Dónde veo quiénes reservaron? | Entradas |
| interno.entradas.qr | ¿Cómo se controla la entrada con el QR? | Entradas |
| interno.entradas.cancelar | ¿Qué pasa si cancelo un evento o una reserva? | Entradas |
| interno.entradas.confirmacion | ¿Qué significa que una entrada está «Confirmada»? | Entradas |

## Trámites (módulo Trámites)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.tramites.bandejas | ¿Qué diferencia hay entre la bandeja y «Mi bandeja»? | Trámites: bandeja |
| interno.tramites.buscar | ¿Cómo encuentro un expediente? | Trámites: bandeja |
| interno.tramites.iniciar | ¿Cómo inicio un trámite? | Trámites: nuevo |
| interno.tramites.iniciador | ¿A nombre de quién inicio el trámite? | Trámites: nuevo |
| interno.tramites.tomar | ¿Cómo tomo o libero un trámite? | Trámites: detalle |
| interno.tramites.avanzar | ¿Cómo hago avanzar un trámite? | Trámites: detalle |
| interno.tramites.pase | ¿Cómo paso un trámite a otra gestión? | Trámites: detalle |
| interno.tramites.pedido | ¿Cómo le pido algo al vecino que inició el trámite? | Trámites: detalle |
| interno.tramites.visado | ¿Cómo apruebo o rechazo un visado? | Trámites: detalle |
| interno.tramites.firma | ¿Cómo firmo un documento? | Trámites: detalle |
| interno.tramites.documentos | ¿Cómo adjunto o veo los documentos? | Trámites: detalle |
| interno.tramites.relacionar | ¿Cómo relaciono dos expedientes? | Trámites: detalle |
| interno.tramites.comentar | ¿Cómo dejo un comentario? | Trámites: detalle |
| interno.tramites.portal | ¿Cómo llegan los trámites que inicia el vecino desde el portal? | Trámites: bandeja |
| interno.tramites.cerrar | ¿Cómo termina un trámite y qué ve el vecino? | Trámites: detalle |
| interno.tramites.config_tipo | ¿Cómo creo un tipo de trámite? | Trámites: configuración |
| interno.tramites.config_version | ¿Qué es una versión y cómo la publico? | Trámites: configuración |
| interno.tramites.config_campos | ¿Cómo armo el formulario del trámite? | Trámites: configuración |
| interno.tramites.config_circuito | ¿Cómo armo el circuito (estados y pasos)? | Trámites: configuración |
| interno.tramites.config_documentos | ¿Cómo pido documentos obligatorios? | Trámites: configuración |
| interno.tramites.config_visados | ¿Cómo agrego visados por etapa? | Trámites: configuración |
| interno.tramites.config_portal | ¿Cómo ofrezco un trámite en el portal del vecino? | Trámites: configuración |

## Agenda (módulo Agenda)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.agenda.vistas | ¿Cómo uso las vistas de día, semana y mes? | Agenda |
| interno.agenda.disponibilidad | ¿Cómo cargo los horarios de una persona, un equipo o un espacio? | Agenda: configuración |
| interno.agenda.espacios | ¿Cómo creo un espacio y quién lo atiende? | Agenda: configuración |
| interno.agenda.feriados | ¿Cómo cargo un feriado? | Agenda: disponibilidad |
| interno.agenda.novedades | ¿Cómo cargo una licencia o una ausencia? | Agenda: disponibilidad |
| interno.agenda.eventos | ¿Cómo creo un evento y le asigno encargados? | Agenda: eventos |
| interno.agenda.reservas | ¿Cómo reservo un lugar en un evento para un vecino? | Agenda: eventos |
| interno.agenda.conflictos | ¿Qué es un conflicto y cómo lo resuelvo? | Agenda: conflictos |

## Vecinos y empresas (módulo Padrones)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.padron.buscar | ¿Cómo busco a un vecino? | Padrón: vecinos |
| interno.padron.alta | ¿Cómo registro a un vecino nuevo? | Padrón: ficha de un vecino |
| interno.padron.duplicado | El vecino ya existe con otro dato. | Padrón: ficha de un vecino |
| interno.padron.cuenta | ¿Cómo le creo al vecino la cuenta del portal? | Padrón: ficha de un vecino |
| interno.padron.activacion | Al vecino no le llegó el correo de activación. | Padrón: ficha de un vecino |
| interno.padron.baja_cuenta | ¿Cómo doy de baja la cuenta del portal de un vecino? | Padrón: ficha de un vecino |
| interno.padron.identidad | ¿Cómo valido la identidad de un vecino? | Padrón: ficha de un vecino |
| interno.padron.historial | ¿Dónde veo todo lo que hizo un vecino con el municipio? | Padrón: ficha de un vecino |
| interno.padron.funcionario | ¿Cómo le creo la cuenta de ZARIS a un funcionario? | Padrón: ficha de un vecino |
| interno.padron.empresa | ¿Cómo registro una empresa? | Padrón: ficha de una empresa |
| interno.padron.representantes | ¿Cómo vinculo y valido a los representantes de una empresa? | Padrón: ficha de una empresa |
| interno.padron.listado | ¿Cómo saco el listado completo de vecinos o empresas? | Padrón: vecinos |

## Datos (módulo Datos)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.datos.tableros | ¿Qué tableros hay y qué muestra cada uno? | Datos |
| interno.datos.alcance | ¿Por qué solo veo los datos de mi gestión? | Datos |
| interno.datos.filtros | ¿Cómo filtro por fecha, área o tipo? | Datos: operativo |
| interno.datos.detalle | ¿Cómo veo los casos detrás de un número? | Datos: operativo |
| interno.datos.exportar | ¿Cómo exporto los datos a un archivo? | Datos: operativo |
| interno.datos.sla | ¿Cómo se calcula el cumplimiento del plazo (SLA)? | Datos: ejecutivo |
| interno.datos.atencion | ¿Qué muestra el tablero de atención? | Datos: atención |
| interno.datos.vecino360 | ¿Qué es Vecino 360? | Datos: Vecino 360 |
| interno.datos.tramites | ¿Qué muestra el tablero de trámites? | Datos: trámites |
| interno.datos.kpi | ¿Cómo se calcula el KPI de gestión? | Datos: KPI de gestión |

## Encuestas (módulo Encuestas)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.encuestas.cuando | ¿Cuándo le llega una encuesta al vecino? | Encuestas |
| interno.encuestas.resumen | ¿Cómo leo el resumen de satisfacción? | Encuestas |
| interno.encuestas.contacto | ¿Qué es un pedido de contacto y cómo lo atiendo? | Encuestas: pedidos de contacto |
| interno.encuestas.envios | ¿Cómo veo las encuestas enviadas y sus respuestas? | Encuestas: envíos |
| interno.encuestas.plantillas | ¿Puedo cambiar las preguntas de las encuestas? | Encuestas: plantillas |

## Maestros (módulo Maestros, salvo donde se indica)

| Código | Pregunta | Pantalla | Módulo |
|---|---|---|---|
| interno.maestros.que_es | ¿Qué son los Maestros? | Maestros | Maestros |
| interno.maestros.areas | ¿Cómo creo un área o una gestión? | Maestros | Maestros |
| interno.maestros.agentes | ¿Cómo doy de alta un agente? | Maestros | Maestros |
| interno.maestros.equipos | ¿Cómo armo un equipo? | Maestros | Maestros |
| interno.maestros.tipos_reclamo | ¿Cómo creo un tipo de reclamo y su plazo? | Maestros | Maestros |
| interno.maestros.baja | ¿Cómo doy de baja un registro? | Maestros | Maestros |
| interno.maestros.ayuda | ¿Cómo agrego preguntas propias a esta ayuda? | Maestros | Maestros |
| interno.maestros.mi_gestion | ¿Cómo veo y edito los agentes de mi gestión? | Maestros | Agentes de mi gestión |

## Usuarios y permisos (módulo Usuarios)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.usuarios.crear | ¿Cómo creo una cuenta de ZARIS? | Usuarios |
| interno.usuarios.niveles | ¿Qué puede hacer cada nivel? | Usuarios |
| interno.usuarios.permisos | ¿Cómo le doy o le saco un módulo a una persona? | Usuarios |
| interno.usuarios.jerarquico | ¿Qué es el tilde «Jerárquico»? | Usuarios |
| interno.usuarios.clave | ¿Cómo le restablezco la contraseña a alguien? | Usuarios |
| interno.usuarios.segundo_factor | ¿Cómo habilito a alguien a vincular de nuevo la app de autenticación? | Usuarios |
| interno.usuarios.baja | ¿Cómo doy de baja una cuenta? | Usuarios |
| interno.usuarios.accesos | ¿Dónde veo cuándo entró una persona? | Usuarios |
| interno.usuarios.modulos | ¿Qué es el catálogo de módulos? | Usuarios: catálogo de módulos |

## Configuración (módulo Maestros)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.configuracion.sistema | ¿Qué se configura en «Sistema»? | Configuración: sistema |
| interno.configuracion.asignacion | ¿Cómo activo la asignación automática de reclamos? | Configuración: sistema |
| interno.configuracion.zona | ¿Qué es la zona de búsqueda de direcciones? | Configuración: sistema |
| interno.configuracion.contorno | ¿Cómo cargo el contorno del municipio? | Configuración: sistema |
| interno.configuracion.identidad | ¿Cómo cambio el nombre o el logo del municipio? | Configuración: identidad |
| interno.configuracion.privacidad | ¿Cómo actualizo el aviso de privacidad? | Configuración: identidad |

## Municipios (solo el super administrador)

| Código | Pregunta | Pantalla |
|---|---|---|
| interno.municipios.operando | ¿Cómo elijo el municipio en el que trabajo? | — |
| interno.municipios.alta | ¿Cómo doy de alta un municipio? | Municipios: alta |
| interno.municipios.estados | ¿Qué significa cada estado de un municipio? | Municipios: ficha |
| interno.municipios.modulos | ¿Cómo habilito o quito módulos a un municipio? | Municipios: ficha |
| interno.municipios.dominios | ¿Cómo se crean las direcciones web de un municipio? | Municipios: ficha |
| interno.municipios.exportar | ¿Cómo exporto los datos de un municipio? | Municipios: ficha |
| interno.municipios.vaciar | ¿Qué hace «vaciar» y cuándo se puede? | Municipios: ficha |
| interno.municipios.super | ¿Cómo agrego otro super administrador? | Municipios: super administradores |
| interno.municipios.registro | ¿Por qué queda registrado todo lo que hago en un municipio? | Usuarios: accesos del super administrador |
