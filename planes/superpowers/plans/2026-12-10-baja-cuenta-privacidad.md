# Baja de cuenta del vecino y aviso de privacidad — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** que el vecino (o un administrador a su pedido) dé de baja la cuenta del portal sin borrar nada, que después no le llegue ningún correo ni aviso, que pueda volver con un paso suyo, y que todo vecino vea el aviso de privacidad del municipio (Ley 25.326).

**Architecture:** la baja es la credencial inactiva (`ciudadano_credencial.activo = FALSE`, `baja_en`) más una fila en una tabla de movimientos append-only; un servicio único (`services/baja_cuenta.py`) la ejecuta para las dos vías. Un helper único (`acepta_correos`) frena todo correo al vecino, y un barrido en `tools/` falla si aparece un envío sin clasificar. El aviso de privacidad es una tabla de versiones por municipio, leída por una ruta pública y editada desde Configuración → Identidad.

**Tech Stack:** FastAPI + SQLAlchemy async (`text()`), PostgreSQL con RLS (`zaris_app`), React 19 + react-query (backoffice `web-app/`), React + Vite (PWA `zaris-vecinos`, repo aparte). Verificación del backend con smokes in-process (`backend/smoke_*.py`, patrón `smoke_publico_push.py`); del frontend con `pnpm typecheck` y navegando (CLAUDE.md §41).

**Spec:** [`planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md`](../specs/2026-12-10-baja-cuenta-privacidad-design.md)

## Global Constraints

- Nada se borra físicamente: ni la ficha (`ciudadanos`), ni la credencial, ni los movimientos, ni las versiones de privacidad.
- La ficha del padrón no se toca con la baja; la cuenta ZARIS de un funcionario tampoco.
- Todo texto que ve una persona lleva sus acentos (CLAUDE.md §5 «Ortografía»).
- Migración: número **152** si sigue libre al aplicar (si no, el siguiente). Sin DROP. Tablas nuevas: clasificadas en `municipio_tabla_clase` con grupo, `ENABLE ROW LEVEL SECURITY`, permisos de `zaris_app` y política `barrera_municipio` (patrón de `migrations/150_tramites_empresa.sql` líneas 94-118).
- La migración va a prod (por MCP) ANTES de pushear el código que la lee (CLAUDE.md §21).
- Smokes: solo local (`zaris_dev`), mail en modo MOCK (`settings.RESEND_API_KEY = ""`), filtrando por `id_municipio`, corridos con `DB_BARRERA=true` y `false`, y dejando todo como estaba.
- En la PWA un 401 cierra la sesión (`zaris-vecinos/src/lib/api.ts:76`): la clave equivocada al dar la baja responde **422**, nunca 401.
- Mensajes fijos (copiar tal cual):
  - `MSG_CUENTA_DE_BAJA` (backoffice, `exigir_cuenta_vecino`): «El vecino dio de baja su cuenta del portal. Para cargarle algo tiene que volver: reenviale el correo de activación con su conformidad.»
  - `MSG_LOGIN_DE_BAJA` (login del portal, clave correcta): «Tu cuenta está dada de baja. Si querés volver, usá «Ya estoy registrado» en la pantalla de registro.»
  - `MSG_CLAVE_BAJA` (baja, clave incorrecta): «La clave no coincide.»
  - `MSG_YA_DE_BAJA` (409): «La cuenta ya está dada de baja.»
  - Motivo de cancelación de turnos y entradas: «Baja de la cuenta del portal».

## Review Focus

1. **Dos toques seguidos en «Dar de baja»** (o vecino y administrador a la vez): una sola baja, un solo movimiento, un solo correo; el segundo recibe 409. → Task 2, caso `baja_doble_409`.
2. **Turno en curso** (estado `llamado`, la persona está siendo atendida) al dar la baja: no se cancela; solo los `reservado`. → Task 2, caso `turno_llamado_no_se_cancela`.
3. **Reapertura con un correo que ya usa otra cuenta activa** del municipio (otra persona se registró con ese correo durante la baja): no se reabre; el vecino recibe la respuesta genérica de siempre y el backoffice un 409. → Task 2, caso `reapertura_correo_tomado`.
4. **Encuesta pendiente creada antes de la baja**: el dispatcher no la manda y la deja `expirada` con motivo, no como error. → Task 5, caso `encuesta_pendiente_no_sale`.
5. **Funcionario que se da de baja como vecino**: su cuenta ZARIS y su login de ZARIS siguen intactos. → Task 2, caso `funcionario_conserva_zaris`.

---

### Task 1: Migración 152 — tablas, columna y texto modelo

**Files:**
- Create: `backend/migrations/152_baja_cuenta_privacidad.sql`
- Create: `backend/migrations/152b_privacidad_texto_modelo.sql`

**Interfaces:**
- Produces:
  - `ciudadano_credencial.baja_en TIMESTAMPTZ NULL`
  - `ciudadano_cuenta_movimiento (id_ciudadano_cuenta_movimiento SERIAL PK, id_ciudadano INT NOT NULL, tipo VARCHAR(12) CHECK IN ('baja','reapertura'), origen VARCHAR(12) CHECK IN ('vecino','municipio'), id_usuario INT NULL REFERENCES usuarios ON DELETE SET NULL, motivo TEXT NULL, detalle_jsonb JSONB NOT NULL DEFAULT '{}', + campos §10)`, FK compuesta `(id_municipio, id_ciudadano)` → `ciudadanos` como las demás tablas operativas; CHECK `origen = 'vecino' OR id_usuario IS NOT NULL`. Clase `operativo`, grupo `contactos`. Índice `(id_ciudadano, fecha_alta DESC)`.
  - `municipio_privacidad_version (id_municipio_privacidad_version SERIAL PK, resumen TEXT NOT NULL, texto TEXT NOT NULL, + campos §10)`. Clase `catalogo`, grupo `configuracion`. Índice `(id_municipio, id_municipio_privacidad_version DESC)`. La vigente = la de mayor id activa del municipio.
  - `152b`: una versión por cada municipio existente (también el modelo) con el texto modelo de abajo, solo si el municipio no tiene ninguna (re-aplicable).

Decisión del plan: `origen` es `vecino | municipio` (no `administrador`) porque la reapertura la puede pedir cualquier agente con el reenvío de activación (spec §5.3); la baja por el municipio la restringe el endpoint al nivel 1.

**Texto modelo** (marcador `{municipio}` = `municipio_nombre` de la configuración, reemplazado al leer; el corchete lo completa cada municipio):

- Resumen: «La {municipio} usa tus datos para atender tus reclamos, turnos, entradas y trámites, y para avisarte cómo avanzan. Podés verlos y corregirlos desde tu perfil, y dar de baja tu cuenta cuando quieras.»
- Texto completo (párrafos separados por línea en blanco):
  1. «Quién guarda tus datos. Los datos que cargás en el Portal del Ciudadano, o que cargás en una oficina municipal, los guarda la {municipio}, con domicilio en [completar: domicilio legal de la Municipalidad], que es la responsable de la base de datos.»
  2. «Para qué se usan. Para identificarte, atender tus reclamos, turnos, entradas, trámites y emergencias, avisarte cómo avanzan y medir la calidad de la atención. No se usan para otros fines ni se ceden a terceros, salvo a quienes el municipio contrate para prestar esos servicios o cuando una ley lo exija.»
  3. «Qué datos son obligatorios. Nombre, apellido, documento, CUIL, sexo, fecha de nacimiento, nacionalidad, domicilio, teléfono y correo son necesarios para registrarte: sin ellos no podemos atender tus pedidos. Los datos de salud solo se registran cuando te atendés en un servicio de salud municipal.»
  4. «Tus derechos. Podés ver todos tus datos y tus interacciones con el municipio en tu perfil; corregir tu teléfono y tu domicilio desde ahí, y los demás datos en cualquier oficina municipal; y dar de baja tu cuenta desde tu perfil. Ejercer estos derechos es gratuito (Ley 25.326).»
  5. «Qué pasa si das de baja tu cuenta. Tu cuenta se cierra y dejamos de escribirte. Los registros de tus reclamos, turnos y trámites se conservan, porque el municipio está obligado a guardarlos. Podés volver cuando quieras.»
  6. «La Agencia de Acceso a la Información Pública, órgano de control de la Ley 25.326, atiende las denuncias por incumplimiento de las normas de protección de datos personales.»

- [ ] **Step 1:** Verificar en local que `152` está libre (`ls backend/migrations | sort -V | tail`) y que `ciudadano_credencial` no tiene `baja_en` (`information_schema.columns`).
- [ ] **Step 2:** Escribir `152` (DDL + clasificación + RLS + permisos + política, re-aplicable con `IF NOT EXISTS`) y `152b` (seed). Sin DROP.
- [ ] **Step 3:** Aplicar en local con psql (`C:/Program Files/PostgreSQL/17/bin/psql`) y correr `python backend/smoke_barrera.py`. Esperado: verde (la tabla nueva tiene su política).
- [ ] **Step 4:** Verificar: `SELECT count(*) FROM municipio_privacidad_version` = cantidad de municipios; `SELECT tabla, clase, grupo FROM municipio_tabla_clase WHERE tabla IN ('ciudadano_cuenta_movimiento','municipio_privacidad_version')` devuelve `operativo/contactos` y `catalogo/configuracion`.
- [ ] **Step 5: Commit** — `feat(vecinos): mig 152 — baja de cuenta y versiones del aviso de privacidad`.

---

### Task 2: Servicio de baja y reapertura

**Files:**
- Create: `backend/app/services/baja_cuenta.py`
- Modify: `backend/app/services/cuenta_vecino.py` (`asegurar_cuenta_vecino`, `exigir_cuenta_vecino`, mensajes, `acepta_correos`)
- Modify: `backend/app/services/cuenta_zaris.py:136-150` (no reabrir)
- Create: `backend/smoke_baja_cuenta.py`

**Interfaces:**
- Consumes: Task 1 (tablas/columna); `confirmacion_turnos.cancelar_turno(db, id_turno, *, causa, motivo, uid, id_municipio)` y `cancelar_reserva(db, id_evento_reserva, *, causa, motivo, uid, origen, id_municipio)`.
- Produces:
  - `async def abierto_del_vecino(db, id_ciudadano: int, id_municipio: int) -> dict` → `{"turnos": [{id_turno, fecha, prestacion}], "entradas": [{id_evento_reserva, fecha, evento}], "reclamos": [{id_reclamo, nro_reclamo, estado}], "tramites": [{id_tramite, numero_expediente, estado}], "empresas": [{id_empresa, nombre}]}`. Turnos = `estado='reservado'` con fecha ≥ hoy; entradas = código `reservada` de eventos futuros; reclamos = no finales (fuera de `Resuelto`, `Cancelado`, `Auditado`, `En auditoría`); trámites = no cerrados del iniciador ciudadano; empresas = vinculaciones activas.
  - `async def dar_baja_cuenta(db, *, id_ciudadano: int, id_municipio: int, origen: Literal["vecino","municipio"], id_usuario: int | None, motivo: str | None, background_tasks: BackgroundTasks) -> dict` → `{"cancelados": {"turnos": [ids], "entradas": [ids]}}`. Toma la credencial con `FOR UPDATE`; sin credencial activa → `HTTPException(409, MSG_YA_DE_BAJA)` (o 404 si no hay credencial). Cancela turnos y entradas con causa `vecino` y el motivo fijo; credencial `activo=FALSE, baja_en=NOW()`; `ciudadano_canal_preferido.canal_email = canal_push = FALSE`; `ciudadano_push_subscription.activo = FALSE`; inserta el movimiento `baja` con `detalle_jsonb = cancelados`; encola el correo de confirmación `enviar_mail_baja_cuenta` (se crea en esta task en `services/email.py`, ver abajo). No commitea.
  - `enviar_mail_baja_cuenta(to, nombre, cancelados: dict, municipio_nombre, portal_url, municipio_logo_url, *, id_municipio)`, con `_build_template_app_vecinos`: título «Tu cuenta del portal está dada de baja»; párrafos: que la cuenta se cerró y no le vamos a escribir más; lista de turnos y entradas cancelados (si hay); «Tus reclamos y trámites siguen su curso, y sus registros se conservan porque el municipio está obligado a guardarlos.»; «Si querés volver, entrá al portal y usá «Ya estoy registrado».» con botón al portal. Sale siempre (no pasa por `acepta_correos`).
  - `asegurar_cuenta_vecino(..., reabrir: bool = False)`: con una credencial inactiva y `reabrir=False` devuelve `False` sin tocar nada; con `reabrir=True` controla que el correo no sea de otra credencial activa del municipio (si lo es, devuelve `False` y loguea), y si no, deja la credencial `activo=TRUE, activado=FALSE, password_hash=NULL, baja_en=NULL`, token nuevo, movimiento `reapertura` (`origen='vecino'` si `id_usuario_alta is None`, si no `'municipio'`) y encola el correo de activación. Conserva `numero_usuario`.
  - `async def acepta_correos(db, id_ciudadano: int) -> bool`: `True` sin credencial; `False` si la credencial está inactiva o `canal_email IS FALSE`.
  - `exigir_cuenta_vecino`: si existe una credencial inactiva → `HTTPException(422, MSG_CUENTA_DE_BAJA)`.
  - `async def cuenta_de_baja(db, id_ciudadano: int) -> bool` (credencial existente e inactiva).

- [ ] **Step 1: Escribir el smoke (rojo).** `smoke_baja_cuenta.py`, patrón de `smoke_publico_push.py` (prepara datos con `SesionSistema`, vecino de prueba propio del municipio 1 con credencial activada, limpia al final). Casos de esta task, llamando al servicio directo:
  - `baja_basica`: tras `dar_baja_cuenta` → credencial `activo=False` y `baja_en` no nulo; canales `False`; suscripciones push inactivas; 1 movimiento `baja` con `origen='vecino'`; la ficha sigue `activo=True`.
  - `cancela_futuros`: un turno `reservado` de mañana y una reserva `reservada` de un evento futuro quedan `cancelado` con `causa_cancelacion='vecino'` y `motivo_cancelacion='Baja de la cuenta del portal'`; sus ids están en `detalle_jsonb`.
  - `turno_llamado_no_se_cancela`: un turno en `llamado` sigue `llamado`.
  - `reclamo_sigue`: un reclamo `En gestión` del vecino no cambia de estado.
  - `baja_doble_409`: segunda llamada → 409 `MSG_YA_DE_BAJA`; sigue habiendo 1 movimiento.
  - `exigir_de_baja`: `exigir_cuenta_vecino` → 422 con `MSG_CUENTA_DE_BAJA`.
  - `asegurar_no_reabre`: `asegurar_cuenta_vecino(..., reabrir=False)` → `False`, credencial sigue inactiva, ningún correo encolado.
  - `reapertura`: `asegurar_cuenta_vecino(..., reabrir=True, id_usuario_alta=None)` → `True`; credencial `activo=True, activado=False, password_hash IS NULL, baja_en IS NULL`, mismo `numero_usuario`; movimiento `reapertura` con `origen='vecino'`.
  - `reapertura_correo_tomado`: con otra credencial activa del municipio con el mismo correo → `False` y la credencial sigue inactiva.
  - `funcionario_conserva_zaris`: vecino con `usuarios.id_ciudadano` vinculado → tras la baja, la fila de `usuarios` no cambia (`activo`, `fecha_modif` excluida: cambia con cada login).
  - `acepta_correos`: `True` sin credencial, `False` tras la baja, `False` tras la reapertura sin activar.
- [ ] **Step 2:** `cd backend; $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_baja_cuenta.py` → FAIL (ImportError de `app.services.baja_cuenta`).
- [ ] **Step 3:** Implementar `baja_cuenta.py` y los cambios de `cuenta_vecino.py`; en `cuenta_zaris.py` pasar `reabrir=False` explícito.
- [ ] **Step 4:** Correr el smoke con `DB_BARRERA=true` y `false` → todos OK.
- [ ] **Step 5:** `pyflakes app | grep "undefined name"` → vacío.
- [ ] **Step 6: Commit** — `feat(vecinos): servicio de baja y reapertura de la cuenta del portal`.

---

### Task 3: Rutas del vecino — baja, login y reapertura

**Files:**
- Create: `backend/app/api/routes/publico_cuenta.py` (registrar en `backend/app/main.py` junto a los `publico_*`)
- Modify: `backend/app/api/routes/publico_auth.py:381` (login) y la activación (`/activar`, donde pone `activado = TRUE`)
- Modify: `backend/app/api/routes/publico_alta.py:461` (`activar-existente` → `reabrir=True`)
- Modify: `backend/smoke_baja_cuenta.py`

**Interfaces:**
- Consumes: Task 2.
- Produces (prefijo `/api/v1/publico/cuenta`, guard `get_current_ciudadano`, rate limit `cuentapub:`):
  - `GET /baja/previa` → `abierto_del_vecino` del vecino del token.
  - `POST /baja` body `{"password": str}` → 200 `{"cancelados": {...}}`; clave incorrecta → 422 `MSG_CLAVE_BAJA` (no suma intentos fallidos del login); llama `dar_baja_cuenta(origen="vecino", id_usuario=None, motivo=None)` y commitea.
  - Login: credencial inactiva **con clave correcta** → 403 `MSG_LOGIN_DE_BAJA`; clave incorrecta o sin clave → el 401 «Credenciales inválidas» de siempre (sin tocar el lockout).
  - `/activar`: en la misma transacción, `UPDATE ciudadano_canal_preferido SET canal_email = TRUE` del vecino.

- [ ] **Step 1: Sumar casos al smoke (rojo)**, por HTTP in-process (`httpx.AsyncClient(transport=ASGITransport(app))`, token con `crear_token_ciudadano`):
  - `previa_lista_abierto`: `GET /baja/previa` trae el turno y la reserva preparados.
  - `baja_clave_mala_422`: `POST /baja` con clave errónea → 422 y la credencial sigue activa.
  - `baja_ok`: con la clave buena → 200; el mismo token en `GET /api/v1/publico/auth/me` → 401.
  - `login_de_baja_403`: login con la clave buena → 403 con `MSG_LOGIN_DE_BAJA`; con una mala → 401 «Credenciales inválidas».
  - `activar_existente_reabre`: `POST /api/v1/publico/alta/activar-existente` → 200 genérico y la credencial queda activa sin activar; `POST /api/v1/publico/auth/activar` con el token → 200 y `canal_email = TRUE`.
  - `ruta_greedy_intacta`: las rutas nuevas no rompen `GET /api/v1/publico/auth/me` (200 con un vecino activo).
- [ ] **Step 2:** Correr → FAIL (404 en `/publico/cuenta/baja/previa`).
- [ ] **Step 3:** Implementar. El `POST /baja` lleva `responses={422: {"description": "La clave no coincide"}}` como marcador OpenAPI (CLAUDE.md §9).
- [ ] **Step 4:** Smoke verde con barrera `true` y `false`; `smoke_publico_auth.py` y `smoke_alta_portal_links.py` siguen verdes.
- [ ] **Step 5: Commit** — `feat(vecinos): el vecino da de baja su cuenta y vuelve con «Ya estoy registrado»`.

---

### Task 4: Rutas del backoffice — baja por administrador y estado en la ficha

**Files:**
- Modify: `backend/app/api/routes/buc.py` (`estado_cuentas_ciudadano` ~l. 770; `POST /ciudadanos/{id}/cuenta-vecino` ~l. 709 → `reabrir=True`; rutas nuevas)
- Modify: `backend/app/schemas/buc.py` (`CuentaVecinoEstado`)
- Modify: `backend/smoke_baja_cuenta.py`

**Interfaces:**
- Consumes: Task 2.
- Produces:
  - `GET /api/v1/buc/ciudadanos/{id}/cuenta-vecino/baja/previa` (nivel 1) → `abierto_del_vecino`.
  - `POST /api/v1/buc/ciudadanos/{id}/cuenta-vecino/baja` (nivel 1; 403 para el resto) body `{"motivo": str}` (5-500 caracteres) → `dar_baja_cuenta(origen="municipio", id_usuario=current_user["id_usuario"], motivo=...)`. Ciudadano de otro municipio → 404.
  - `CuentaVecinoEstado.estado` suma `"baja"`, con `baja_en: datetime | None`, `baja_origen: Literal["vecino","municipio"] | None`, `baja_por: str | None` (nombre y apellido del usuario si fue el municipio). La consulta de la credencial deja de filtrar `cc.activo = TRUE`.
  - `POST /cuenta-vecino` sobre una cuenta de baja: con `reabrir=True`. Como `asegurar_cuenta_vecino` devuelve `False` tanto para «ya activada» como para «correo tomado», el endpoint mira `cuenta_de_baja` después de llamarlo: si sigue de baja, el correo estaba tomado → 409 «Ese correo ya es de otra cuenta del portal. Corregí el correo de la ficha.».

- [ ] **Step 1: Casos al smoke (rojo):** `admin_da_baja` (nivel 1 → 200, movimiento `origen='municipio'` con `id_usuario` y motivo), `nivel2_403`, `motivo_corto_422`, `otro_municipio_404`, `cuentas_estado_baja` (`GET /cuentas` → `estado="baja"`, `baja_origen`, `baja_por`), `reenvio_reabre` (`POST /cuenta-vecino` con un nivel 3 → reabre, movimiento `origen='municipio'`), `put_ficha_no_reabre` (`PUT /buc/ciudadanos/{id}` con la cuenta de baja → credencial sigue inactiva y ningún correo encolado), `reenvio_correo_tomado_409`.
- [ ] **Step 2:** Correr → FAIL.
- [ ] **Step 3:** Implementar; el guard de nivel 1 compara contra el nivel efectivo (CLAUDE.md §3).
- [ ] **Step 4:** Smoke verde (barrera `true`/`false`); `smoke_cuentas_funcionario.py` y `smoke_registro_previo.py` verdes.
- [ ] **Step 5: Commit** — `feat(buc): un administrador da de baja la cuenta del portal a pedido del vecino`.

---

### Task 5: Silencio después de la baja — correos, avisos, encuestas y barrido

**Files:**
- Modify: `backend/app/services/push.py` (`notificar_alta_reclamo_agente` ~l. 230, `notificar_retrabajo_auditoria` ~l. 280)
- Modify: `backend/app/services/tramites/ciclo_vida.py` (`_avisar_vecino`, correo al iniciador ciudadano)
- Modify: `backend/app/services/notificaciones.py` (`notificar_inicio_a_iniciador` y `notificar_estado_final`, destino ciudadano)
- Modify: `backend/app/services/avisos_turnos.py` (antes de `enviar_mail_aviso_vecino`)
- Modify: `backend/app/services/encuestas_service.py` (`enviar_email_encuesta` ~l. 826; y los cuatro `crear_envio_para_*`)
- Modify: `backend/app/services/avisos.py` (`registrar_aviso_ciudadano`)
- Create: `tools/barrido_correos_vecino.py`
- Modify: `backend/smoke_baja_cuenta.py`

**Interfaces:**
- Consumes: `acepta_correos` (Task 2).
- Produces:
  - Cada envío al vecino pregunta `acepta_correos(db, id_ciudadano)` antes de mandar; con `False` no manda y loguea «cuenta dada de baja».
  - `registrar_aviso_ciudadano`: el INSERT suma `AND NOT EXISTS (SELECT 1 FROM ciudadano_credencial k WHERE k.id_ciudadano = c.id_ciudadano AND NOT k.activo)`.
  - Encuestas: `crear_envio_para_*` no crea el envío si `not acepta_correos`; `enviar_email_encuesta` con un envío pendiente de un vecino que ya no acepta → `estado='expirada'`, `ultimo_error_envio='Cuenta del portal dada de baja'`, sin sumar `intentos_envio`.
  - Lo que va a la casilla de una empresa no cambia; los vinculados ya salen de `destinatarios.vinculados_con_cuenta` (filtra `cc.activo`).
  - `tools/barrido_correos_vecino.py`: recorre `backend/app/**/*.py` fuera de `services/email.py`; cada llamada a `enviar_mail`, `enviar_mail_raise` o `enviar_mail_*` tiene que estar en `CLASIFICADOS: dict[str, str]` con clave `"<archivo relativo>::<función que la contiene>"` y valor `"vecino"`, `"interno: <motivo>"` o `"empresa: <motivo>"`. Las `"vecino"` tienen que contener `acepta_correos` en el cuerpo de la función que las contiene **o** en el de su llamador directo listado en `GATE_EN_LLAMADOR` (caso de `_enviar_mail_y_marcar`, `_mail_vecino`). Exit 1 con `archivo:línea` si hay una sin clasificar o una `"vecino"` sin gate. Modelo de estructura: `tools/barrido_sistema.py`.

- [ ] **Step 1: Casos al smoke (rojo)**, con el envío de correo parcheado para contar (`app.services.email.enviar_mail` reemplazado por un contador en el proceso): `reclamo_alta_sin_correo` (notificar el alta de un reclamo cargado por agente a nombre del vecino de baja → 0 correos), `retrabajo_sin_correo`, `tramite_sin_correo` (`notificar_inicio_a_iniciador` de un trámite del vecino → 0), `aviso_turno_sin_correo`, `encuesta_pendiente_no_sale` (envío `pendiente` creado antes de la baja → `expirada` + motivo, 0 correos), `encuesta_no_se_crea`, `sin_avisos_bandeja` (`registrar_aviso_ciudadano` → None y 0 filas nuevas), `push_no_sale` (`enviar_push_ciudadano` → 0 envíos: canal apagado), y el control `vecino_activo_si_recibe` (el mismo alta de reclamo a un vecino activo → 1 correo).
- [ ] **Step 2:** Correr el smoke → FAIL; `python tools/barrido_correos_vecino.py` → exit 1 (todavía no existe → crearlo primero con `CLASIFICADOS` vacío y ver la lista de llamadas sin clasificar).
- [ ] **Step 3:** Poner el gate en cada sitio y completar `CLASIFICADOS`.
- [ ] **Step 4:** Smoke verde (barrera `true`/`false`); barrido exit 0; `smoke_avisos_turnos.py`, `smoke_encuestas_circuitos.py`, `smoke_tramites_ciclo_vida.py`, `smoke_reclamo_alta_mail.py` verdes.
- [ ] **Step 5:** Sumar el barrido a los que ya corren antes de pushear (donde se listan `barrido_links_mail.py` y `barrido_sistema.py`: grep `barrido_links_mail` en `.github/` y `tools/hooks/`).
- [ ] **Step 6: Commit** — `feat(vecinos): ningún correo ni aviso a una cuenta dada de baja`.

---

### Task 6: Aviso de privacidad — backend y correos

**Files:**
- Create: `backend/app/services/privacidad.py`
- Modify: `backend/app/api/routes/publico_identidad.py` (ruta pública)
- Modify: `backend/app/api/routes/config_identidad.py` (o router nuevo `config_privacidad.py` bajo `/api/v1/config/privacidad`, registrado antes de cualquier greedy)
- Modify: `backend/app/services/municipios/alta.py` (copia de la vigente)
- Modify: `backend/app/services/email.py` (`_build_template_app_vecinos` + correo de activación + `enviar_mail_baja_cuenta`)
- Create: `backend/smoke_privacidad.py`

**Interfaces:**
- Produces:
  - `async def privacidad_vigente(db, id_municipio: int) -> dict` → `{"resumen": str, "texto": str, "vigente_desde": datetime | None, "id_version": int | None}` con `{municipio}` reemplazado por `municipio_nombre` (`leer_configs`). Sin versión → el texto modelo de Task 1 (constante `TEXTO_MODELO` en el servicio) con `vigente_desde=None`.
  - `GET /api/v1/publico/privacidad` (sin token, `municipio_de_origen`; acepta `?m=` como el alta) → `privacidad_vigente`.
  - `GET /api/v1/config/privacidad` (nivel 1) → `{"vigente": {...sin reemplazar el marcador}, "versiones": [{id_version, fecha_alta, usuario}]}`; `GET /api/v1/config/privacidad/{id_version}` → una versión.
  - `POST /api/v1/config/privacidad` (nivel 1) body `{"resumen": str (20-600), "texto": str (100-20000)}` → crea una versión nueva (nunca UPDATE). Responde 201 con la vigente.
  - Alta de municipio: después de copiar los catálogos, `INSERT` de la vigente del modelo (una sola fila) al municipio nuevo.
  - `_build_template_app_vecinos(..., privacidad_url: str | None = None)`: con URL, pie «Cómo usamos tus datos: <enlace>» (también en texto plano). Todas las funciones de correo al vecino que ya reciben la URL del portal pasan `f"{portal}/privacidad"`.
  - El correo de activación suma el `resumen` vigente arriba del botón (con `privacidad_vigente` del municipio del vecino).

- [ ] **Step 1: Smoke (rojo)** `smoke_privacidad.py`: `publica_vigente` (200, `{municipio}` reemplazado, sin corchete de marcador sin reemplazar salvo el de domicilio), `publica_sin_version_usa_modelo` (municipio de prueba sin filas → texto modelo, `vigente_desde=None`), `config_nivel1_crea_version` (POST → 201; el GET público devuelve la nueva; la anterior sigue en la base), `config_nivel2_403`, `config_valida_largos_422`, `versiones_otro_municipio_404`, `alta_copia_vigente` (llamando a la función de copia del alta contra un municipio de prueba → 1 fila igual a la vigente del modelo), `correo_activacion_trae_resumen_y_enlace` (MOCK: capturar el HTML del correo de activación y buscar el resumen y `/privacidad`), `correo_baja_trae_enlace` (capturar `enviar_mail_baja_cuenta` y buscar «Ya estoy registrado» y `/privacidad`).
- [ ] **Step 2:** Correr → FAIL.
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** Smoke verde (barrera `true`/`false`); `smoke_alta_municipio.py` y `smoke_alta_portal_links.py` verdes; `python tools/barrido_links_mail.py` exit 0 (la URL de privacidad sale de `url_portal_vecino`).
- [ ] **Step 5: Commit** — `feat(vecinos): aviso de privacidad por municipio con versiones`.

---

### Task 7: Backoffice — chip de la ficha, baja por administrador y editor de privacidad

**Files:**
- Modify: `web-app/src/modules/ciudadanos/components/CuentasChips.tsx`
- Create: `web-app/src/modules/ciudadanos/components/BajaCuentaVecinoModal.tsx`
- Modify: la API del módulo ciudadanos donde vive `GET /cuentas` (grep `cuentas` en `web-app/src/modules/ciudadanos/`)
- Create: `web-app/src/modules/config/views/PrivacidadView.tsx` (montada dentro de `IdentidadView.tsx`, como sección)
- Modify: `web-app/src/modules/config/api/configApi.ts`

**Interfaces:**
- Consumes: Task 4 (`estado: "baja"`, `baja_en`, `baja_origen`, `baja_por`; rutas `/cuenta-vecino/baja/previa` y `/cuenta-vecino/baja`) y Task 6 (`/config/privacidad`).
- Produces:
  - Chip «Portal: dada de baja» con «por el vecino» o «por <baja_por>» y la fecha; botón «Reenviar correo de activación» visible también en ese estado, con un texto de confirmación «Hacelo solo con la conformidad del vecino.».
  - Botón «Dar de baja la cuenta del portal» solo con `esAdministrador(nivel)` y estado `activa`/`pendiente`: abre el modal, que pide la previa al abrir (no antes) y muestra lo abierto con su destino («se cancela» / «sigue su curso, sin avisos» / «queda como está»), motivo obligatorio (5-500), y cierra al confirmar con el resultado por toast (CLAUDE.md §23 «cerrar al confirmar»; reset de campos al abrir).
  - Sección «Aviso de privacidad» en Identidad: dos textareas (resumen, texto completo) con el contador de largo, vista previa con `{municipio}` reemplazado, aviso visible si el texto contiene `[completar`, «Guardar como versión nueva» y la lista de versiones (fecha, usuario, «Ver»). Solo `esAdministrador`.

- [ ] **Step 1:** Implementar.
- [ ] **Step 2:** `cd web-app; pnpm typecheck` → sin errores; `python tools/barrido_guards_nivel.py` → exit 0.
- [ ] **Step 3:** Verificar navegando en local (shell vanilla `http://localhost:8080` + backend local, CLAUDE.md §41): ficha de un vecino de prueba → dar de baja con motivo → chip «dada de baja» → reenviar activación; Configuración → Identidad → guardar una versión nueva y ver la anterior. En modo claro y oscuro. Con un nivel 2, el botón de baja no aparece.
- [ ] **Step 4: Commit** — `feat(web-app): baja de la cuenta del portal desde la ficha y editor del aviso de privacidad`.

---

### Task 8: Portal del vecino (`zaris-vecinos`)

**Files (repo `c:/Users/Cesar/Documents/ZARIS/Desarrollo/zaris-vecinos`):**
- Create: `src/lib/cuenta.ts`, `src/lib/privacidad.ts`
- Create: `src/pages/PrivacidadPage.tsx`, `src/pages/BajaCuentaPage.tsx`
- Modify: `src/App.tsx` (rutas `/privacidad` pública, como `/activar`; `/configuracion/baja` protegida)
- Modify: `src/pages/ConfiguracionPage.tsx` (al pie: «Privacidad» y «Dar de baja mi cuenta»)
- Modify: `src/pages/RegistroPage.tsx` (resumen arriba del botón final + enlace «Cómo usamos tus datos»)
- Modify: `src/pages/LoginPage.tsx` (mostrar `MSG_LOGIN_DE_BAJA` del 403 con enlace a `/registro`)

**Interfaces:**
- Consumes: Task 3 (`GET /publico/cuenta/baja/previa`, `POST /publico/cuenta/baja`, 403 del login) y Task 6 (`GET /publico/privacidad`).
- Produces:
  - `getPrivacidad(): Promise<{resumen, texto, vigente_desde}>`, `getBajaPrevia()`, `darDeBaja(password: string)`.
  - `PrivacidadPage`: título «Cómo usamos tus datos», el texto en párrafos, «Actualizado el <fecha>» si hay fecha. Accesible sin sesión y con sesión (con el encabezado del portal si hay sesión).
  - `BajaCuentaPage`: qué pasa al darse de baja (los cinco puntos del spec §5.1 en lenguaje del vecino) con enlace a `/privacidad`, lo abierto con su destino, campo de clave con ver/ocultar, botón «Dar de baja mi cuenta» (estilo de peligro). 422 → error bajo el campo. 200 → limpiar la sesión local y mostrar la pantalla final «Tu cuenta está dada de baja» con «Te mandamos un correo con el detalle.» y el botón «Volver al inicio» (bienvenida). Funciona en el teléfono y en escritorio (corte de 900 px, `lib/layout.ts`).

- [ ] **Step 1:** Implementar.
- [ ] **Step 2:** `pnpm typecheck` (o `pnpm build`) en `zaris-vecinos` → sin errores.
- [ ] **Step 3:** Verificar navegando en local (`http://localhost:5174` contra el backend local) a 390 px y 1280 px: registro con el resumen y el enlace; `/privacidad` sin sesión; Configuración → Privacidad; Configuración → Dar de baja con clave mala (error, sigue logueado) y buena (pantalla final, sesión cerrada); login después de la baja (mensaje + enlace); «Ya estoy registrado» → correo de activación (MOCK en el log) → `/activar` → entra.
- [ ] **Step 4: Commit** en `zaris-vecinos` — `feat(cuenta): baja de la cuenta y aviso de privacidad`.

---

### Task 9: Documentación, prod y verificación

**Files:**
- Modify: `docs/contrato_api_publica.md` (sección nueva: `/publico/cuenta/*`, `/publico/privacidad`, 403 del login)
- Modify: `.claude/skills/modulo-app-vecinos/SKILL.md` (baja y reapertura, `acepta_correos`, barrido), `.claude/skills/modulo-usuarios/SKILL.md` (chip y baja desde la ficha)
- Modify: `CLAUDE.md` §21 (línea de la mig 152) y §2 (una línea: «Toda vía que mande un correo al vecino pregunta `acepta_correos`; `tools/barrido_correos_vecino.py` lo controla»)
- Modify: `HISTORIAL_MIGRACIONES.md`, `ESTADO.md`, `zaris-vecinos/ESTADO.md`

- [ ] **Step 1:** Escribir la documentación.
- [ ] **Step 2:** Prod: verificar por MCP (`execute_sql`) que 152 sigue libre y el drift de `ciudadano_credencial`, `ciudadano_canal_preferido` y `encuesta_envio` (columnas usadas); aplicar 152 y 152b por `apply_migration` (son dos llamadas: si la 152b falla no revierte la 152). Verificar con las mismas consultas de Task 1 Step 4.
- [ ] **Step 3:** Push de `zaris-zge` a `main`; esperar `/api/health` con el commit nuevo y `/openapi.json` con `/api/v1/publico/cuenta/baja` y `/api/v1/publico/privacidad`; `https://zge.zaris.com.ar/version.json` con el commit.
- [ ] **Step 4:** Push de `zaris-vecinos`; verificar el bundle de `https://vecinos.zaris.com.ar` (texto «Cómo usamos tus datos»).
- [ ] **Step 5:** Verificación en prod sin cuentas reales: `curl https://zaris-api-production-bf0b.up.railway.app/api/v1/publico/privacidad -H "Origin: https://vecinos.zaris.com.ar"` → 200 con el texto de San Andrés; `POST /api/v1/publico/cuenta/baja` sin token → 401. Lo que pide cuentas reales (baja de punta a punta, editor) queda anotado para César en ESTADO.md, con el recordatorio de completar el domicilio legal en el texto.
- [ ] **Step 6: Commit** — `docs: baja de cuenta y aviso de privacidad`.
