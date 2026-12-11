# Contrato de API pública — App Vecinos (y autoservicio anónimo)

Referencia de los endpoints que consume la PWA `zaris-vecinos` (repo separado).
Todos viven en el backend de **`zaris-zge`** bajo `/api/v1/publico/*` (+ algunos
autoservicios anónimos por token bajo `/api/v1/turnos/publico/*` y
`/api/v1/agenda/publico/*`).

> **Esta tabla es el contrato.** Si la PWA necesita un campo o endpoint nuevo,
> el cambio es backend (este repo), se acuerda el shape acá y se mergea primero.
> Generado leyendo los routers reales — ante la duda, la fuente de verdad es el
> código en `backend/app/api/routes/publico_*.py` y `/docs` (Swagger).

## Prod

- API: `https://zaris-api-production-bf0b.up.railway.app`
- Swagger (todos los schemas): `…/docs`
- PWA: `https://vecinos.zaris.com.ar`

## Dos clases de autenticación

| Guard | Cómo se obtiene | Qué protege |
|---|---|---|
| **`scope: publico`** (vecino logueado) | JWT del `POST /publico/auth/login` o de activar/resetear. Header `Authorization: Bearer <token>`. Vigencia 30 días. | Todo lo que opera sobre los datos del vecino. El `id_ciudadano` SIEMPRE sale del token, nunca del body/URL. |
| **Sin auth** (anónimo) | — | Identidad del municipio, alta pública, autoservicios por token UUID (eventos/turnos compartidos por link). |

---

## 1. Auth del vecino — `/api/v1/publico/auth`

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| POST | `/login` | — | `{identificador, password}` → JWT scope publico. `identificador` = DNI (7 u 8 dígitos), **número de usuario** (6, desde 2026-11-24, mig 143) o **correo** (con «@», sin distinguir mayúsculas, desde 2026-12-10; un correo que figura en dos fichas del municipio no entra a ninguna: 401); `dni` sigue aceptado como nombre viejo. Hasta 254 caracteres. Lockout: 5 fallidos → 15 min. |
| GET | `/me` | publico | Datos del vecino logueado (incluye `ficha_completa` y `numero_usuario`). |
| POST | `/confirmar-correo` | — | **2026-11-24.** `{token}` del link del correo: confirma la casilla y deja al vecino dado de alta, sin gastar el token → `{nombre, apellido}`. 400 si no es válido o venció. |
| POST | `/activar` | — | **Generar el usuario:** `{token, password}` (7 días) → JWT + `ciudadano.numero_usuario`; manda un correo con el número. |
| POST | `/reenviar-activacion` | — | Reenvía mail. Anti-enumeración: siempre 200. |
| POST | `/recuperar-password` | — | `{identificador}` (DNI, número de usuario o correo). Pide mail de recovery. Anti-enumeración: siempre 200. |
| POST | `/resetear-password` | — | Aplica nuevo pass con `token_recovery` (24h) → JWT. |
| GET | `/nacionalidades` | publico | Catálogo para la ficha. |
| POST | `/registrar` | **agente** | Retirado el 2026-11-24 (410): el agente da de alta con la ficha completa en el backoffice. |
| POST | `/completar-ficha` | publico | Compat (el alta nuevo es en un paso, ver §38). |

## 2. Alta pública (autoregistro) — `/api/v1/publico/alta`

El municipio sale del slug `?m=<codigo_corto>` o, sin él, del `Origin`.

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `/identidad` | — | Nombre/logo/colores del municipio. |
| GET | `/actividades` · `/nacionalidades` | — | Catálogos para el form. |
| GET | `/geo/buscar?m=&q=` | — | Geocoding OSM sesgado a la zona del municipio. |
| POST | `/cuenta` | — | Registro con la ficha completa (`doc_tipo` DNI o PASAPORTE, CUIL real, domicilio, teléfono de 10 dígitos), **sin contraseña** desde 2026-11-24: el correo lleva a `{portal}/activar?token=`, donde confirma la casilla y genera su usuario. |
| POST | `/activar-existente` | — | Vecino ya en la BUC pide cuenta. Anti-enumeración: 200. |
| POST | `/empresa` | publico | El vecino logueado da de alta su empresa (`cuit`, `razon_social` ≤ 100, `id_actividad`, `id_tipo_representacion`, domicilio, `telefono` de 10 dígitos, `email`). El representante sale del token. **409** si el CUIT ya está registrado (el texto distingue si ya es suya). Manda el correo de verificación a la casilla de la empresa. |
| GET | `/verificar?token=&m=` | — | Link de los correos anteriores al 2026-11-24 (y de las empresas); devuelve página HTML, o redirige al portal si falta elegir la contraseña. |

## 3. Identidad del municipio — `/api/v1/publico/identidad-municipio`

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `` | — | Nombre/logo/descripción/colores. Lo lee la PWA antes de tener token. **Desde IT-01 F4 trae `modulos_habilitados`** (lista de códigos): la PWA oculta lo que el municipio no tiene. El municipio sale del `Origin` (`<sub>.vecinos.zaris.com.ar`); uno en `baja` o el modelo dan 404. **Desde 2026-12-11 trae `redes: [{red, etiqueta, url}]`**: las redes sociales que el municipio cargó en Configuración → Identidad, solo las que tienen dirección y en el orden de la tarjeta (`red` ∈ instagram, facebook, x, youtube, tiktok, linkedin, whatsapp, web; siempre `https://`). Lista vacía o sin el campo (backend viejo): la PWA no muestra la tarjeta «Accedé a nuestras redes». |

### Encuadre del mapa — `/api/v1/publico/encuadre-mapa` (2026-10-30)

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `` | — | Dónde arranca el mapa sin pin de «Nuevo reclamo» y «Nueva emergencia»: `{sur, oeste, norte, este, origen}` con `origen` = `contorno`, `zona` o `pais` (el contorno del municipio; si no hay, su zona de búsqueda; si tampoco, el país). Es el mismo encuadre que el `/geo/encuadre` del backoffice, para el municipio del `Origin`. Solo el recuadro: la app no dibuja el contorno. Un backend sin el endpoint (404) o un error dejan el mapa en la Argentina completa. |

## 4. Reclamos del vecino — `/api/v1/publico/reclamos`

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `/catalogo/tipos` | publico | Tipos de reclamo activos. |
| GET | `/geo/buscar` | publico | Geocoding para el vecino logueado. **409** si el municipio no tiene configurada su zona de búsqueda (IT-01 F4). |
| GET | `/geo/reverse?lat=&lon=` | publico | **Nuevo 2026-08-30.** Geocoding INVERSO (GPS → dirección) para autocompletar el domicilio de los tickets rápidos de emergencia y del form de reclamos. Reemplaza la llamada directa a Nominatim desde el cliente. Siempre 200: `{encontrado, direccion, display_name, calle, altura, localidad, provincia, lat, lon, address}` — con `encontrado=false` (mar / sin datos) la PWA cae a las coordenadas crudas. Rate-limit 20/min/IP. |
| GET | `` | publico | Lista SOLO los reclamos del vecino. **Desde 2026-10-20 (F4)** cada ítem trae `id_reclamo_origen_auditoria` + `origen_auditoria_nro` (null en los reclamos comunes): un reclamo que los trae fue **reabierto por el control de calidad** (auditoría) del reclamo indicado, para volver a hacer el trabajo. Su `descripcion` es la del reclamo original. Los reclamos auditados se siguen mostrando `Resuelto`. |
| GET | `/{id_reclamo}` | publico | Detalle. **404 si no es suyo** (no filtra terceros). Mismos dos campos que el listado; en un reabierto, la primera entrada del `historial` es «Reclamo reabierto por control de calidad». La PWA muestra la leyenda «Reabierto por control de calidad del reclamo REC-…» con link al original. |
| POST | `` | publico | Crea reclamo a nombre propio. Exige `id_tipo_reclamo` + `direccion` + `descripcion≥5`. |

### Adjuntos — `/api/v1/publico/reclamos/{id_reclamo}/adjuntos`

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| POST | `/upload-url` | publico | URL firmada para subir foto directo a Storage. |
| POST | `/{id_adjunto}/confirm` | publico | Confirma la subida. |
| GET | `` | publico | Lista adjuntos con URLs firmadas (TTL 1h). |

## 5. Portal (home) — `/api/v1/publico/portal`

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `/mi-resumen` | publico | Conteos `{vigentes,total}` de reclamos/turnos/entradas en 1 request. **Desde 2026-08-30** suma `avisos: {no_leidos}` (badge de la campana, ver §11). **Desde 2026-12-09** `tramites` cuenta también los de las empresas activas en las que el vecino actúa (§12 bis); **desde 2026-12-10** suma `tramites.empresas: [{id_empresa, nombre, vigentes, pedidos_abiertos}]` con el detalle de cada una (el inicio dice de qué empresa es un pedido). **Desde 2026-12-11** suma `emergencias: {vigentes, total}`: las mismas que `GET /publico/emergencias/eventos` (activas, suyas, del municipio del token), vigente = estado no terminal (no `RESUELTO` ni `DESESTIMADO`). Sin el campo (backend viejo), la PWA las cuenta del listado. |

## 6. Turnos del vecino — `/api/v1/publico/turnos`

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `` | publico | Mis turnos. |
| POST | `/reservar` | publico | Reserva un slot. Valida disponibilidad + sin solape + no pasado (hora local AR). |
| PATCH | `/{id_turno}/cancelar` | publico | Cancela un turno propio. |

## 7. Entradas del vecino — `/api/v1/publico/entradas`

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `` | publico | Mis reservas. Desde el 2026-12-09 trae `estado_evento` (`activo` · `cancelado` · `finalizado`): con `cancelado` el evento está **suspendido**, la reserva sigue `reservada` y no se ofrece confirmarla (`vence_confirmacion` nulo); la app la muestra como «Evento suspendido», sin QR ni botones. |
| GET | `/eventos` | publico | Cartelera con cupo disponible. |
| POST | `/eventos/{id_evento}/reservar` | publico | Reserva entrada → genera QR. |
| PATCH | `/{id_evento_reserva}/cancelar` | publico | Cancela una reserva. |

## 8. Emergencias del vecino — `/api/v1/publico/emergencias`

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `/catalogo` | publico | **Nuevo 2026-11-24.** Lo que el vecino elige: `{grupos: [{id_grupo, nombre, icono, opciones: [{id_opcion, nombre, texto_ayuda, descripcion_obligatoria}]}], botones_sos: {seguridad?, incendio?, asistencia?, accidente?, tormenta?: opción}}`. Sin datos del triage. `icono` ∈ salud, fuego, gas, arbol, derrumbe, agua, personas, animales, seguridad, otra. |
| GET | `/tipos` | publico | Tipos del COM. Solo para versiones anteriores de la app. |
| GET | `/tipos/{id_tipo}/subtipos` | publico | Subtipos. Solo para versiones anteriores de la app. |
| GET | `/eventos` | publico | Mis reportes. `tipo_nombre` es la opción que eligió el vecino (aunque el COM reclasifique); en los reportes sin opción, el tipo del COM. |
| POST | `/eventos` | publico | Reporta emergencia. La clasificación va por **una** de tres vías (422 con ninguna o con dos): `id_opcion` (catálogo), `boton_sos` (abanico SOS; el backend resuelve la opción y 422 si el municipio no la tiene, salvo `seguridad`, que entra siempre) o `id_tipo` + `id_subtipo` (versiones anteriores). Con `descripcion_obligatoria` y sin descripción, 422. Canal `APP_VECINO` forzado server-side. Rate-limit 5/min/IP. |

> **Alerta de pánico (botón «Seguridad» de la PWA — mig 97; desde el 2026-11-24, por `boton_sos: "seguridad"`).** El body de `POST /eventos` **no tiene** campo `es_panico`: el backend lo deriva del botón o, en versiones anteriores de la app, del prefijo de `descripcion`. Si `descripcion` empieza con **`ALERTA DE PANICO`** (se compara con `strip` + mayúsculas + sin tildes, así que `"Alerta de pánico: …"` también cuenta), el evento se guarda con `es_panico=true`, se notifica in-app + mail a los operadores COM de la subárea del tipo (fallback: admins) y el tablero de Emergencias lo muestra primero, con card destacada, banner rojo y sonido. Con el botón, entra como tipo «Alerta de pánico» (P1). Sin el botón ni ese prefijo, es un evento común. `GET /eventos` no expone `es_panico` (el vecino ve su reporte como uno más). Fuente: `publico_emergencias.py` (`_PREFIJO_PANICO`, `_es_alerta_panico`).

## 9. Web Push — `/api/v1/publico/push`

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `/public-key` | publico | Clave VAPID pública para suscribir. |
| POST | `/subscribe` | publico | Registra la suscripción (UPSERT, activa `canal_push`). El mismo dispositivo deja de avisar a otro vecino que lo tuviera registrado. |
| POST | `/unsubscribe` | publico | Da de baja la suscripción. `canal_push` se apaga solo si no le queda otro dispositivo. Sin `endpoint`, da de baja todas. |

## 10. Perfil del vecino — `/api/v1/publico/perfil` (nuevo 2026-08-30)

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `` | publico | Ficha completa de la BUC del vecino logueado: `id_ciudadano, dni, doc_tipo, cuil, cuil_es_placeholder, nombre, apellido, sexo, fecha_nac (YYYY-MM-DD), id_nacionalidad, nacionalidad, calle, altura, localidad, provincia, latitud, longitud, telefono, email, email_verificado, estado_validacion, ficha_completa, canal_email, canal_push, fecha_alta, fecha_modificacion`. |
| PUT | `` | publico | Update **parcial** (solo los campos presentes en el body). Editables: `telefono` (10 dígitos sin el 0 de área; se guarda digit-only), `calle`, `altura`, `localidad`, `provincia`, `latitud`, `longitud` (mandar `null` explícito limpia lat/lon). Devuelve el perfil completo. Body vacío o inválido → 422. Rate-limit 10/min/IP. |
| POST | `/foto` | publico | **Nuevo 2026-08-30 (mig 102).** Sube/reemplaza la foto de perfil: multipart, campo `archivo`, **solo JPEG**, 1 KB a 512 KB, mínimo 100×100 px (la PWA ya reduce a 256 px). Path fijo por vecino con upsert (1 foto, sin huérfanos). Devuelve el perfil con `foto_url` (URL firmada, **TTL 1 h** — no cachearla más que eso) y `foto_actualizada_en`. 422 si no cumple; rate-limit 5/min/IP. |
| DELETE | `/foto` | publico | Quita la foto (bucket + columnas). Idempotente. Devuelve el perfil con `foto_url: null`. |

> `GET /perfil` también trae `foto_url` (firmada, TTL 1 h) y `foto_actualizada_en`, o `null` sin foto. La foto deja de vivir en `localStorage` del dispositivo: sigue al vecino entre dispositivos.

> **CUIL placeholder:** el alta por agente inventa `20 + DNI + 9` porque la columna es NOT NULL. En ese caso `cuil` viene `null` y `cuil_es_placeholder=true` — no mostrar el dato inventado.
>
> **NO editables desde la app** (se ignoran si vienen en el body): DNI, CUIL, nombre, apellido, sexo, fecha_nac, nacionalidad (datos de identidad → mostrador) y **email** (es la credencial de recovery; cambiarlo exige re-verificación, flujo aparte pendiente de definir).

## 10 bis. Empresas del vecino — `/api/v1/publico/empresas` (nuevo 2026-11-24)

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `` | publico | Las empresas activas que representa: `{id_empresa, cuit, nombre, actividad, tipo_representacion, calle, localidad, provincia, telefono, email, email_verificado, puede_actuar, representacion_validada}`. **Desde 2026-12-09:** `puede_actuar` = su representación inicia y responde trámites de la empresa (Representante legal, Apoderado especial); `representacion_validada` = además está validada en el municipio. |
| GET | `/catalogos` | publico | `{actividades, tipos_representacion}` (`{id, nombre, detalle}`) del formulario de alta. |

## 11. Avisos del vecino (bandeja "Alertas") — `/api/v1/publico/avisos` (nuevo 2026-08-30, mig 99)

Los avisos los escribe el **backend** en los mismos hooks post-commit que disparan el push (cambio de estado de un reclamo — todas las vías, incluidas las OT — y de un reporte de emergencia). Quedan persistidos haya o no suscripción push, así la bandeja nunca depende del dispositivo. La PWA solo lee y marca leído.

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `?solo_no_leidos=&limit=&offset=` | publico | `{avisos: [...], no_leidos, total}`, del más nuevo al más viejo. Cada aviso: `{id_aviso, tipo ('reclamo_estado' \| 'emergencia_estado' \| 'tramite_estado' \| 'tramite_pendiente' \| 'tramite_pedido' \| 'turno' \| 'entrada' \| 'municipio'), titulo, mensaje, url (ruta RELATIVA en la PWA, misma que el push: "/reclamos/123", "/emergencias"; los de trámites traen "/tramites/{id_tramite}" desde el 2026-11-22 y los anteriores conservan "/alertas"), recurso_tipo ('reclamo' \| 'emergencia' \| 'tramite' \| 'turno' \| 'entrada'), recurso_id, leido, leido_en, fecha}`. **Trámites (desde 2026-08-30):** `tramite_estado` = "tu trámite terminó: APROBADO/RECHAZADO" (o desistido); `tramite_pendiente` = avisos escalonados cuando el expediente espera documentación del vecino (30/60 días y 72 h antes de darlo por desistido). Tocarlos abre el trámite en la PWA (sección 12). **Turnos y entradas (mig 144):** confirmación, cambio, cancelación por el municipio y recordatorio; abren `/turnos` y `/entradas`. |
| PATCH | `/{id_aviso}/leer` | publico | Marca UN aviso leído. Idempotente. **404 si no existe o no es del vecino** (mismo cuerpo). Devuelve `{ok, id_aviso, leido, leido_en, no_leidos}`. |
| POST | `/leer-todos` | publico | Marca todos los pendientes. `{ok, marcados, no_leidos: 0}`. |

## 12. Trámites del vecino — `/api/v1/publico/tramites` (nuevo 2026-11-22, mig 139)

Todos los endpoints son scope `publico` (el `id_ciudadano` sale del token) y exigen el módulo `tramites` habilitado en el municipio. La PWA los usa desde el 2026-11-22: `/tramites` (lista), `/tramites/nuevo` (alta en cuatro pasos) y `/tramites/{id}` (detalle, documentos del paso y respuesta a pedidos). Un trámite que no es del vecino responde **404 idéntico** al de un id inexistente.

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `/tipos` | publico | Tipos que el municipio ofrece al vecino (`ofrecer_al_vecino`): `{id_tipo_tramite, nombre, descripcion, exige_identidad_validada, puede_iniciar, motivo_no_puede}`. `puede_iniciar=false` si el tipo exige identidad validada y el vecino no la tiene (el motivo trae el texto para mostrar). |
| GET | `/tipos/{id_tipo_tramite}` | publico | Lo mismo más `campos` (`nombre_interno, etiqueta, tipo_dato, obligatorio, opciones, ayuda, orden, validacion`; `validacion` = `{min?, max?, regex?}` o `null`: largo en texto y dirección, valor en número y moneda) y `documentos` del alta. 404 si el tipo no se ofrece. |
| POST | `` | publico | Inicia un trámite en UN request **multipart**, todo o nada. Form: `id_tipo_tramite` (int), `datos` (JSON objeto, default `{}`), `documentos` (JSON lista de ids de documento requerido, uno por archivo, en el mismo orden), `archivos` (partes de archivo, hasta 20). **201** `{id_tramite, numero_expediente}`. Rate-limit 20/min/IP (clave `trampub:`). Avisa a la bandeja de la gestión y manda mail al vecino con el número. |
| GET | `` | publico | Mis trámites: `{id_tramite, numero_expediente, tipo_nombre, estado_etiqueta, estado_color, resultado, fecha_alta, tiene_pedido_abierto, documentos_pendientes}`, del más nuevo al más viejo. Un estado `oculto_para_iniciador` nunca se muestra: sale el último estado visible o «En trámite». |
| GET | `/{id_tramite}` | publico | Detalle: lo anterior más `datos` (etiqueta/valor legibles), `documentos` (los que subió el vecino), `documentos_del_paso`, `pedido_abierto` (`{id_tramite_pedido, texto, pide_archivo, fecha_pedido}` o `null`) e `historial` (`{fecha, texto}`, lista cerrada: nada interno ni de agentes). |
| GET | `/{id_tramite}/documentos/{id_doc}/contenido` | publico | Descarga un documento que SUBIÓ el vecino (404 si es del personal o de otro vecino). 410 si el binario fue depurado por retención. |
| POST | `/{id_tramite}/documentos` | publico | Suma documentos del paso actual. Multipart: `documentos` (JSON lista de ids, uno por archivo) y `archivos` (1 a 20). **201** `{subidos}`. Rate-limit 20/min/IP (`trampubdoc:`). |
| POST | `/{id_tramite}/pedidos/{id_pedido}/responder` | publico | Responde un pedido del municipio. Multipart: `texto` (5 a 4000 caracteres, obligatorio) y `archivos` (hasta 20; obligatorios si el pedido tiene `pide_archivo`). `{respondido: true}`. Rate-limit 20/min/IP (`trampub:ped:`). |

Códigos que la PWA tiene que manejar:

- **404** trámite, tipo o documento ajeno o inexistente (mismo cuerpo).
- **409** el trámite ya terminó o se archivó: no se suman documentos ni se responde un pedido (el pedido abierto se canceló al cerrar). También 409 si el pedido ya no está abierto (respuesta concurrente).
- **413** el cuerpo supera **25 MB** (tope de todo POST bajo `/api/v1/publico/tramites`, antes de parsear el multipart). **411** si falta `Content-Length`.
- **422** validación: sin cuenta de vecino, tipo que exige identidad validada y el vecino no la tiene (el texto manda acercarse al municipio con el documento), campos o documentos inválidos o faltantes, formato o tamaño de archivo no aceptado, JSON mal formado en `datos`/`documentos`.

**Bandeja de avisos (sección 11).** Los pedidos del municipio llegan al vecino como aviso `tramite_pedido` (nuevo) con `url` `/tramites/{id_tramite}`, `recurso_tipo` `tramite`; se suman a `tramite_estado` y `tramite_pendiente`. Un pedido cancelado por el municipio también se avisa.

## 12 bis. Trámites a nombre de una empresa (nuevo 2026-12-09, mig 150)

Las 8 rutas de §12 aceptan **`empresa`** (id de una empresa que el vecino representa, de `GET /publico/empresas`): como **query** en los GET y como **campo del multipart** en los POST. Sin `empresa` todo sigue igual (a nombre propio).

- **404** si el vecino no representa esa empresa (sin vinculación activa, dada de baja, de otro municipio): mismo cuerpo `{"detail": "Empresa no encontrada"}`. La PWA vuelve a «Míos» y la saca del selector, como el Historial.
- `GET /tipos?empresa=` lista los tipos con `empresa` entre sus iniciadores (los solo de empresa no aparecen sin `empresa`). `puede_iniciar=false` con `motivo_no_puede`:
  - «Tu representación no te permite actuar en nombre de esta empresa.» (Contacto autorizado);
  - «Para iniciar este trámite a nombre de la empresa, tu representación tiene que estar validada en el municipio. Acercate con el estatuto o el poder.» (el tipo exige representación validada);
  - el texto de identidad de §12, si el tipo exige identidad validada (es la de la persona que actúa).
- `GET ?empresa=` devuelve **todos** los trámites de la empresa, también los de ventanilla. En el detalle, `documentos` son los que subió algún representante desde el portal (nunca los del personal) y el `historial` dice quién actuó («Ana Pérez respondió el pedido.»).
- Las escrituras (`POST ""`, `POST /{id}/documentos`, responder) devuelven **403** con el primer texto si la representación del vecino no actúa, y **422** con el segundo si el tipo exige representación validada y no lo está. El trámite nace con la empresa como iniciadora y el vecino como representante.
- Avisos: un trámite de empresa avisa a **cada** vinculado con cuenta (también al Contacto autorizado) con `url` `/tramites/{id}?empresa={id_empresa}`; la PWA tiene que leer `empresa` de la URL.

## 13. Historial del vecino — `/api/v1/publico/interacciones` (nuevo 2026-12-05, Vecino 360 fase 3)

Una sola consulta para la pantalla «Historial»: reclamos, turnos, entradas, trámites y emergencias del vecino, del más nuevo al más viejo. Las consultas de cada módulo (secciones 4, 6, 7, 8 y 12) **siguen vivas** para las versiones anteriores de la app.

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `?tipos=&empresa=&limit=&offset=` | publico | `{tipos_visibles, total, items}`. `tipos` (repetible): `reclamo \| turno \| entrada \| tramite \| emergencia` (otro valor: 422). `limit` 1 a 50 (default 20), `offset` desde 0. |

- **`tipos_visibles`**: los tipos de los módulos que el municipio tiene habilitados (con `empresa`, solo `reclamo` y `tramite`). La app arma los filtros con esta lista.
- **Sin `empresa` («Míos»)**: cada ítem trae `{tipo, id, numero, titulo, estado, color, fecha}`. `fecha` es ISO con zona: la del alta (reclamo, trámite), la del turno o evento, o la de recepción (emergencia). `titulo`: el tipo de reclamo, la prestación, el evento, el tipo de trámite (sin el asunto) o la emergencia elegida. `color`: el de turnos, entradas y emergencias; en reclamos viene `null` y la app usa su paleta. En turnos `numero` viene `null`: el número del llamador es el de la sala ese día y no identifica el turno (2026-12-06). Trámites: solo los que el vecino inició.
- **Con `empresa=<id_empresa>`**: lo de una empresa que el vecino representa hoy (representación activa, empresa activa, mismo municipio; se comprueba en cada pedido). Cada ítem trae solo `{tipo, numero, titulo, estado, fecha}`: sin `id`, no se abre. Empresa que no representa, dada de baja o inexistente: **404** «Empresa no encontrada» (mismo cuerpo).
- **Estados, como en cada pantalla de hoy:** un reclamo en auditoría o auditado es «Resuelto»; un estado oculto de trámite sale como el último visible o «En trámite» sin color (al estado se le suma el resultado: «Finalizado · Aprobado»); turnos «Reservado», «Atendido», «Cancelado», «Ausente», «Llamado»; entradas «Reservada», «Utilizada», «Cancelada». Nada de gestión, canal ni triage.
- Toque en la app: reclamo `/reclamos/{id}`, trámite `/tramites/{id}`; emergencia, turno y entrada a sus listas.

## 14. Baja de la cuenta y aviso de privacidad (nuevo 2026-12-10, mig 152, Ley 25.326)

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `/api/v1/publico/privacidad` | — | `{resumen, texto, vigente_desde}` del municipio de la dirección (`Origin`). `texto` en párrafos separados por una línea en blanco. Sin versión propia: el texto modelo, con `vigente_desde = null`. |
| GET | `/api/v1/publico/cuenta/baja/previa` | publico | `{turnos, entradas, reclamos, tramites, empresas}`: lo que el vecino tiene en curso. Turnos y entradas se cancelan con la baja; reclamos y trámites siguen sin avisos; empresas quedan como están. |
| POST | `/api/v1/publico/cuenta/baja` | publico | `{password}` → `{cancelados: {turnos, entradas}}`. Clave equivocada: **422** «La clave no coincide.» (nunca 401: no debe cerrar la sesión). Ya de baja: 409. |

- **Después de la baja** el token deja de valer (401) y nada le escribe a la persona salvo el correo que confirma la baja.
- **Login de una cuenta dada de baja**: con la clave correcta, **403** con el texto «Tu cuenta está dada de baja. Si querés volver, usá «Ya estoy registrado» en la pantalla de registro.»; con otra clave, el 401 de siempre.
- **Volver**: `POST /publico/alta/activar-existente` (la misma pantalla «Ya estoy registrado») manda el correo de activación; la cuenta sigue de baja hasta que el vecino elige una clave nueva en `/activar` (`confirmar-correo` acepta ese token). Conserva su número de usuario.
- **Sesiones**: el token del vecino lleva `iat`; uno emitido antes de la última activación (antes de la baja) da 401.
- **El login de una cuenta de baja** también se bloquea tras 5 intentos fallidos.

## 15. Ayuda del portal (base de conocimiento) — `/api/v1/publico/ayuda` (nuevo 2026-12-10, mig 153)

| Verbo | Ruta | Auth | Para qué |
|---|---|---|---|
| GET | `/api/v1/publico/ayuda?q=&pantalla=` | — | Preguntas de ayuda para el vecino: las de ZARIS más las del municipio de la dirección (`Origin`), sin las de módulos que el municipio no tiene. |

- **Respuesta:** `{temas: [{codigo, nombre}], preguntas: [{id, origen, tema, pantalla, pregunta, respuesta, enlace, enlace_texto}]}`. `id` es `g<n>` (ZARIS) o `m<n>` (municipio); `origen` es `zaris` o `municipio`. `respuesta` es texto plano, en párrafos separados por una línea en blanco; los teléfonos se muestran tocables.
- **Sin `q`:** todas, ordenadas por tema (el orden de `temas`) y `orden`. El portal arma «Sobre esta pantalla» con las de `pantalla` = la actual.
- **Con `q`** (máx. 100 caracteres): las que coinciden, por relevancia, sin importar acentos; la última palabra busca por prefijo («turn» encuentra «turnos»). Si ninguna tiene todas las palabras, vuelven las que tienen alguna. A igual relevancia, primero las de `pantalla`. Hasta 30.
- **`pantalla` y `enlace`** son códigos de pantalla del portal: `ingreso` (/, /login), `registro`, `activar`, `recuperar` (/recuperar, /resetear-password), `confirmar` (/confirmar/*), `privacidad`, `cuenta_dada_de_baja`, `inicio`, `reclamos`, `reclamo_nuevo`, `reclamo_detalle`, `tramites`, `tramite_nuevo`, `tramite_detalle`, `turnos`, `turno_nuevo`, `entradas`, `eventos` (/entradas/eventos), `emergencias`, `emergencia_nueva`, `historial`, `alertas`, `configuracion`, `datos_personales` (/configuracion/datos-personales), `baja_cuenta` (/configuracion/baja), `empresas`, `empresa_nueva`, `acerca`. `enlace` es la pantalla del botón «Ir a…» (con `enlace_texto`); el portal la traduce a su ruta.
- **Errores:** 422 si `pantalla` no es de la lista o `q` pasa de 100 caracteres; 429 a las 60 consultas por minuto de una misma IP.
- **Cache:** `Cache-Control: public, max-age=60`: un cambio en Maestros tarda hasta un minuto en verse.

## 16. Noticias del municipio — `/api/v1/publico/noticias` (nuevo 2026-12-11, mig 156)

Sin sesión: son información pública del municipio de la dirección (`Origin`). Las carga el municipio desde el módulo «Noticias» del backoffice; publicar no manda ningún aviso.

| Método | Ruta | Auth | Devuelve |
|---|---|---|---|
| GET | `/api/v1/publico/noticias?limit=&offset=` | — | `[{id_noticia, titulo, resumen, fecha_publicacion, imagen_url, imagen_alt}]`, la más reciente primero. `limit` 1–50 (20), `offset` 0–10.000. Header `X-Total-Count`. |
| GET | `/api/v1/publico/noticias/{id_noticia}` | — | `{id_noticia, titulo, resumen, cuerpo, fecha_publicacion, imagen_url, imagen_alt, enlace, enlace_texto}`. |

- **Qué se ve:** solo las publicadas cuya fecha de publicación ya llegó y que no vencieron (`visible_hasta`). Un borrador, una nota programada, vencida, dada de baja, de otro municipio o un id que no es un número dan el mismo **404**. Si el municipio no tiene el módulo `noticias`, las dos rutas dan 404.
- **`cuerpo`** es texto plano con una marca mínima: párrafos separados por una línea en blanco, salto simple = otra línea, `**negrita**` y `[texto](https://…)`. Se dibuja como texto, nunca como HTML (parser `src/lib/marcaNoticia.ts`, idéntico al del backoffice).
- **`imagen_url`** es la URL pública de la foto o `null`; `enlace` siempre empieza con `https://` y, si `enlace_texto` es `null`, el portal muestra «Más información».
- **Cache:** `Cache-Control: public, max-age=60` y `Vary: Origin`. Rate limit: 120 consultas por minuto por IP.

---

## Autoservicios ANÓNIMOS por token UUID (no requieren login)

Para compartir por link sin que el ciudadano tenga cuenta.

### Turnos — `/api/v1/turnos/publico`
- GET `/prestaciones` · GET `/slots?id_tipo_prestacion=&fecha_desde=&dias=`
- POST `/reservar` → **410 desde el 2026-11-23**: el turno se saca con la cuenta (`/publico/turnos/reservar`)
- GET `/turno/{token_turno}` · DELETE `/turno/{token_turno}`

### Eventos/Entradas — `/api/v1/agenda/publico`
- GET `/evento/{token_publico}` · POST `/evento/{token_publico}/reservar` (**410 desde el 2026-11-23**: la entrada se reserva con la cuenta)
- GET `/reserva/{token_reserva}` · DELETE `/reserva/{token_reserva}`

### Encuestas CSAT — `/api/v1/publico/encuesta` (rate-limited 5/min/IP)
- GET `/{token}` · POST `/{token}/responder`
- Token inválido → 404; completada/expirada → 410.

---

## Reglas que la PWA debe respetar

- **El `id_ciudadano` nunca viaja en el body ni en la URL** en endpoints scope
  publico — sale del token. La PWA no puede operar sobre terceros.
- **CORS:** los orígenes de la PWA (`vecinos.zaris.com.ar`,
  `zaris-vecinos.vercel.app`, `localhost:5174`) deben estar en `allow_origins`
  de `backend/app/main.py`. Origen nuevo → agregarlo ahí (CORS de FastAPI no
  acepta wildcards).
- **Sesión propia de la PWA:** `localStorage` key `zaris_vecino_session` (NO
  `zaris_session` del backoffice — son apps distintas).
- Anti-enumeración: los endpoints de reenvío/recovery siempre devuelven 200, no
  reveles al usuario si el DNI existe.
