# Reglas Mandatorias de Desarrollo — ZARIS

> **⚠️ REGLA RECTORA #0 — NUNCA ASUMIR, VERIFICAR SIEMPRE (mandatoria, de por vida, para TODOS los colaboradores):** antes de afirmar, opinar o recomendar cualquier cosa sobre el código, la DB, la infra o el estado del proyecto, **verificarlo contra la realidad** — DB con `execute_sql`, código con `Read`/`Grep`, runtime con `curl`, navegador con browser-mcp, historia con `git log`. **No deducir de esta doc ni de la memoria** (pueden estar atrás). Una afirmación sin verificar es un error aunque suene plausible. Si algo NO se puede verificar (ej. logs/env vars que no se ven), decirlo explícito como "no verificado", nunca presentarlo como hecho. Distinguir siempre "lo verifiqué y es X" de "probablemente sea X" — y en el segundo caso, ir a verificar antes de cerrar. El usuario (Cesar) lo declaró regla permanente el 2026-05-23; aplica a todas las interacciones y a todo colaborador (Cesar, Roy, futuros). Esta regla gobierna a todas las demás secciones de este documento.

> **Mantenimiento de este documento:** acá van *reglas* (qué hacer siempre), no *bitácora* (qué pasó una vez). El detalle histórico de migraciones aplicadas vive en [`HISTORIAL_MIGRACIONES.md`](HISTORIAL_MIGRACIONES.md) — al cerrar una migración, su bitácora va ahí, no acá. La numeración de secciones (`§N`) tiene huecos históricos (§8/§16/§25): **no renumerar** (hay cientos de refs cruzadas). Criterio completo en memoria `feedback_mantenimiento_doc_y_memorias`.

> **Dónde van los .md (César, 2026-12-09):** en la raíz quedan solo `CLAUDE.md`, `ESTADO.md`, `HISTORIAL_MIGRACIONES.md`, `CONTRIBUTING.md` y `ONBOARDING.md`. Todo plan o diseño nuevo (`PLAN_*.md`) va en **`planes/`**, y lo histórico que ya nadie consulta (prompts viejos, reportes de QA cerrados) en `planes/archivo/`. **Nunca en `docs/`**: esa carpeta se publica en `zge.zaris.com.ar` (`tools/cloudflare_pages_build.sh`) y `planes/` no. Al citar un plan se usa la ruta desde la raíz (`planes/PLAN_X.md`). **Los specs y planes de las skills de superpowers** (que por defecto escriben en `docs/superpowers/`) van en **`planes/superpowers/specs/`** y **`planes/superpowers/plans/`** (movidos el 2026-12-09).

> **Gestión autónoma de memorias (autorizado por el usuario 2026-06-02):** puedo **crear, editar, reescribir `MEMORY.md` y borrar archivos de memoria sin pedir autorización previa**. Incluye descartar memorias que ya no tienen reuso futuro (incidentes puntuales resueltos sin patrón reutilizable, duplicados, o cosas absorbidas en CLAUDE.md) para mantener `MEMORY.md` bajo 24KB. Permisos de herramienta ya en `settings.local.json` (Write/Edit/Read/rm sobre `…/memory/`). Sigo **informando** qué borré, pero no consulto antes. No aplica a `git rm`/borrado fuera de `memory/`.

## 1. Autenticación JWT (SSO)

- **Login:** `POST /api/v1/auth/login` — body `{ identificador, password }` → `{ access_token, token_type, user }`. Vigencia: 24 h. **`identificador` = email O número de documento** (mig 110, 2026-10-12): con `@` busca `usuarios.email` exacto; solo dígitos (7-8) resuelve por la persona de la BUC vinculada (`usuarios.id_ciudadano → ciudadanos.doc_nro`) con fallback a `agentes.dni` (regla 1:1), y más de una coincidencia = 401 genérico. El backend sigue aceptando `email` como alias (clientes con una versión cacheada); desde 2026-10-22 los tres logins —shell vanilla, shell React dev, app de agentes— mandan solo `identificador`.
- **Me:** `GET /api/v1/auth/me` — usuario autenticado actual.
- **Municipio en el token (IT-01, desde F2):** el JWT del funcionario y el del vecino llevan el claim `mun` (municipio de la cuenta). Un token sin `mun` (emitido antes del corte) da 401 «Sesión vencida» y la persona vuelve a ingresar. Si la request trae `Origin` de un municipio (`<sub>.zge|vecinos|agentes.zaris.com.ar`), `mun` tiene que coincidir con ese municipio. **Ningún router lee el municipio de un query param, del body ni de un header propio:** `municipio_actual` (funcionario), `municipio_vecino` (vecino), `municipio_de_origen` (público sin token) o `municipio_por_slug` (`?m=`), en `app/core/municipio.py`; con token en la URL, el de la fila del token. Reglas R1-R11 en [`planes/PLAN_MULTI_MUNICIPIO_F1_F2.md`](planes/PLAN_MULTI_MUNICIPIO_F1_F2.md).
- **Estado del municipio (IT-01 F4):** `municipios.estado` ∈ `puesta_en_marcha` | `produccion` | `demo` | `modelo` | `baja`; `activo` lo deriva un trigger y **ningún código nuevo decide por `activo` ni por `direccion_base`** (esta queda solo para resolver las direcciones sin prefijo y, por decisión de César del 2026-10-27, para que ese municipio no se pueda vaciar aunque esté en `demo`). Operan (login, páginas públicas, procesos) los de `ESTADOS_OPERABLES`; el `modelo` (uno solo) no tiene cuentas ni dirección: lo edita el super eligiéndolo en «Operando en», y de él copia cada alta. `fue_produccion` no vuelve a false y apaga el vaciado para siempre. Alta, estados, módulos, tope, exportación y vaciado: módulo «Municipios» (`/api/v1/super/*`), reglas en [`planes/PLAN_MULTI_MUNICIPIO_F4_F5.md`](planes/PLAN_MULTI_MUNICIPIO_F4_F5.md).
- **Módulos por municipio (IT-01 F4):** `municipio_modulo` dice qué módulos tiene cada municipio y con qué nivel mínimo. **Todo router de un módulo deshabilitable lleva `modulo_habilitado(<codigo>)`** (404 si el municipio no lo tiene; ver `MODULOS_POR_ROUTER` en `services/municipios/modulos.py`), y todo efecto fuera de una request (cron, dispatcher, avisos, autoasignación) mira `modulo_esta_habilitado` antes de actuar. Los fijos (`MODULOS_FIJOS`) no se deshabilitan; las dependencias (`DEPENDENCIAS_MODULOS`) dan 422 «{modulo} necesita {dependencia} habilitado.».
- **Super administrador (IT-01 F3):**
  - **Cuenta:** nivel 0 sin municipio. Entra por el login de siempre desde cualquier dirección: si el email no es de una cuenta del municipio de origen, se busca entre las de nivel 0. Su token lleva `sa: true` y no lleva `mun`, vence a las **8 h** (`SUPER_ADMIN_TOKEN_MINUTES`, decisión de César, definitiva desde F3b) y vale mientras la cuenta siga siendo de nivel 0 sin municipio.
  - **Municipio:** sale del header **`X-Municipio`**, que lo lee **solo** `municipio_actual` y **solo** para el super administrador; a cualquier otra cuenta se le ignora.
  - **Registro:** cada request suya sobre un municipio deja una fila en `super_admin_acceso` antes de que corra el handler. Si el registro falla, 503: sin registro no hay acceso. El login, los parámetros globales y la edición de municipios quedan con `id_municipio NULL`. **Un cambio suyo se registra en la misma transacción que el cambio** (`registrar_acceso_super_en`): si no se puede registrar, el cambio no queda.
  - **Pestañas:** el municipio elegido vive en `localStorage['zaris_municipio_activo']`; `menu.js` escucha el evento `storage` y las otras pestañas lo siguen (selector, identidad y módulo recargado).
  - **Emails reservados:** los de nivel 0 no los puede usar ninguna cuenta de un municipio (409). La primera cuenta se crea con `backend/seed_super_admin.py`.
  - **Sus mails salen como ZARIS**, nunca con la identidad del municipio de la dirección desde la que se piden: no es de ningún municipio. Hoy el único es el de «Olvidé mi contraseña» (`recuperar_password` → `enviar_mail_recovery_usuario_interno(..., super_admin=True)`); un mail nuevo que pueda llegarle, igual.
  - Plan: [`planes/PLAN_MULTI_MUNICIPIO_F3.md`](planes/PLAN_MULTI_MUNICIPIO_F3.md).
- **Segundo factor (IT-01 F3b):** los niveles **0 y 1** entran con la clave **más** el código de 6 dígitos de una app de autenticación (TOTP).
  - **Login:** a esas cuentas `POST /auth/login` no les da token: responde `requiere_segundo_factor` con un desafío de 5 min y el estado (`codigo` | `vincular` | `sin_habilitar`). El token sale de `/auth/segundo-factor/verificar` o `/vinculacion/confirmar` y lleva el claim `sf` e `iat`. Un cliente nuevo que hable con el login tiene que manejar las dos formas de respuesta.
  - **Guard:** `get_current_user` da 401 a una cuenta de nivel 0/1 cuyo token no trae `sf`, y a **cualquier cuenta** cuyo `iat` es anterior a `usuarios.sesiones_validas_desde` (IT-01 F6.1).
    - **La marca se pone con `cortar_sesiones`** (`core/auth.py`), en la misma transacción del cambio: vincular o restablecer el segundo factor, cambiar la propia clave, restablecerla por el link del mail y cuando un administrador la cambia. `POST /auth/cambiar-password` devuelve `access_token` (`token_nuevo_para`), y los tres clientes lo adoptan.
    - **Vía nueva que cambie la clave o marque `debe_cambiar_password` sobre una cuenta existente ⇒ llamar a `cortar_sesiones`.**
    - **Clave temporal:** con `debe_cambiar_password`, la sesión solo sirve para `RUTAS_CON_CLAVE_TEMPORAL` (`/auth/me` y `/auth/cambiar-password`). Cualquier otra ruta da 403 `CLAVE_TEMPORAL`. Los niveles con segundo factor están en `NIVELES_CON_SEGUNDO_FACTOR` (`core/auth.py`). **Ningún token de sesión se valida fuera de `get_current_user`**: un endpoint con autenticación propia lo llama (como `demo_datos._autorizar`). La única otra decodificación es la del desafío, en `leer_desafio` (`routes/segundo_factor.py`), que también rechaza un desafío anterior a la marca.
  - **Vincular la app** solo se puede en las 24 h siguientes a que el super la habilite: Usuarios → «Restablecer y habilitar vinculación», o `backend/habilitar_segundo_factor.py` para el nivel 0. Un código de emergencia obliga a vincular de nuevo, y la app vieja vale hasta que se confirma la nueva.
  - **Configuración:** `SEGUNDO_FACTOR_CLAVE` (Fernet, cifra los secretos; sin ella, 503 para nivel 0/1) y `SEGUNDO_FACTOR_OBLIGATORIO` (por defecto `true`; solo `.env.local` lo pone en `false` para los smokes, y fuera de local el backend **no arranca** con `false`). Las dos están en `backend/.env.example`. Los smokes del segundo factor lo prenden in-process (`smoke_segundo_factor.py`).
  - **Bloqueo:** cada intento de código toma la fila de la cuenta con `FOR UPDATE` hasta su commit, así los intentos en paralelo no pasan el bloqueo de 5 fallos.
  - **Scripts contra prod con un administrador:** usar `backend/_login_interno_prod.py` (`login_interno` / `intentar_login_interno`), que pide el código por consola.
  - Diseño y plan: [`planes/PLAN_MULTI_MUNICIPIO_F3B_DISENO.md`](planes/PLAN_MULTI_MUNICIPIO_F3B_DISENO.md), [`planes/PLAN_MULTI_MUNICIPIO_F3B.md`](planes/PLAN_MULTI_MUNICIPIO_F3B.md).
- **Storage:** `localStorage` clave `zaris_session` — un solo objeto que mantiene **dos shapes en la misma key**: el plano `{ access_token, user }` que leen los módulos vanilla, y `{ state: { accessToken, user }, version: 0 }` que escribe `zustand/persist` en los módulos React. Tanto `frontend/login.html` como el storage custom de `web-app/src/stores/auth.ts` mantienen ambas formas sincronizadas. Detalle en §29.
- **Requests:** header `Authorization: Bearer <token>` en todo endpoint protegido. En módulos React, `web-app/src/lib/api.ts` lo hace automáticamente leyendo `state.accessToken ?? access_token`. En módulos vanilla, cada módulo lo agrega manualmente.
- **Guard módulos vanilla:** verificar `localStorage.getItem('zaris_session')` al inicio; si no existe, redirigir al login del shell vanilla.
- **Guard módulos React:** `AppShell` redirige a `/login` (interno del shell React) si no hay sesión — útil solo en `localhost:5173` standalone. En producción, el módulo React vive en iframe del shell vanilla, que ya garantizó sesión antes de cargarlo.
- **Hashing:** `bcrypt` 5.x directo — `bcrypt.hashpw(password.encode(), bcrypt.gensalt())`. No usar `passlib` (incompatible con bcrypt 4.x+ en Python 3.14+).
- **Seed local:** `cd backend && $env:ENV_FILE=".env.local"; python seed_auth.py`. Password dev: `123456`.
- **Prohibido:** endpoints de auth por módulo, passwords en texto plano.

## 2. Base Única de Ciudadanos (BUC)

Todo módulo con individuos (pacientes, clientes, solicitantes) **debe** referenciar `ciudadanos` via `id_ciudadano`.

- **Prohibido:** tablas propias para datos maestros de personas (DNI, nombre, teléfonos).
- **Obligatorio:** el individuo existe primero y únicamente en la BUC; datos específicos de negocio se referencian externamente.
- **Búsqueda:** `GET /api/v1/buc/ciudadanos/buscar?q=&limit=&offset=` acepta DNI, CUIL, teléfono (todos normalizados a digits-only — matchea "(11) 6429-5018" con "1164295018"), email o texto libre. En texto libre hace **AND multi-palabra**: cada token debe matchear en alguno de `apellido | nombre | email`. Devuelve header `X-Total-Count` para que el frontend pueda mostrar "y N más". El `Access-Control-Expose-Headers: X-Total-Count` está incluido — necesario para que el frontend pueda leer el header desde otro origen (GitHub Pages → Railway).
- **Listado del padrón (2026-10-22):** `GET /api/v1/buc/ciudadanos` y `GET /api/v1/buc/empresas` aceptan `q` (AND multi-palabra; ciudadanos: apellido, nombre, email, documento, CUIL; empresas: nombre, email, CUIT con o sin guiones), `desde`/`hasta` (fecha de alta), `orden`/`dir` (lista cerrada, §23) y `limit`/`offset`, con `X-Total-Count`. Sin parámetros siguen devolviendo lo mismo que antes (el más reciente primero), así que la vista previa no cambió. **Nunca traer el padrón entero para filtrar en pantalla.**

**Registro previo (César, 2026-11-21 y 2026-11-23):** toda transacción (reclamo, turno, entrada, trámite) empieza por el registro de la persona y, si corresponde, de su empresa, igual en la autogestión que cuando atiende un agente o el call center. **La cuenta del vecino es requisito** (opción B) y toda cuenta interna tiene su ficha de persona: ninguna transacción es válida sin un remitente identificado (en un relevamiento, la persona de quien lo carga). **Única excepción: las emergencias.** Prohibido crear personas con solo el DNI y datos de relleno (las dos páginas públicas que lo hacían responden 410 desde el 2026-11-23). **Toda vía del backoffice que cargue algo a nombre de un vecino llama a `exigir_cuenta_vecino` (`services/cuenta_vecino.py`), y su pantalla usa `CiudadanoSearch` con `exigirCuenta`** (F2, 2026-11-24): registra o completa al vecino en una ventana, sin perder lo cargado. Plan y estado en [`planes/PLAN_REGISTRO_PREVIO.md`](planes/PLAN_REGISTRO_PREVIO.md).

**Baja de la cuenta del portal (Ley 25.326, 2026-12-10):** la baja es lógica (credencial `activo = FALSE`; la ficha y sus registros no se tocan) y la reabre solo la persona («Ya estoy registrado» o el reenvío de activación desde la ficha, `asegurar_cuenta_vecino(..., reabrir=True)`). **Todo correo nuevo a un vecino pregunta `acepta_correos` (`services/cuenta_vecino.py`)**; `tools/barrido_correos_vecino.py` falla si aparece un envío sin clasificar o un envío al vecino sin ese control. El aviso de privacidad de cada municipio se lee con `services/privacidad.py`.

**Transacción ≠ canal:** reclamo, relevamiento, turno, entrada y trámite son tipos de transacción; el canal (`canal_origen`) es la interfaz de registro (call center, app del vecino, portal del vecino, app de agentes). Nunca llamar «origen» al tipo.

**Historial de una persona o empresa (Vecino 360, 2026-12-05):** sale solo de `services/interacciones` (`resolver_alcance` + `listar_interacciones`; endpoints `/api/v1/interacciones/*`). Cada tipo reutiliza el helper de alcance de su módulo (no lo copia), y lo que el usuario no ve en el módulo no se nombra ni se cuenta. Un tipo nuevo de transacción se suma ahí, como una fuente más en `fuentes.py`; nunca una consulta propia por pantalla. Spec: [`planes/superpowers/specs/2026-11-24-vecino-360-design.md`](planes/superpowers/specs/2026-11-24-vecino-360-design.md).

## 3. Roles y Permisos

`nivel_acceso` en `usuarios` (mig 92, 2026-07-02; el 0, mig 127): 0 = **Super administrador** (IT-01 F3, sin municipio; ver §1) · 1 = Administrador (ve todo) · 2 = Supervisor (gestiona, **scopeado a la subárea de su agente**) · 3 = **Atención** (ex Operador — ventanilla: ve TODOS los reclamos para consultas de vecinos, crea/edita, avisa al supervisor, no cambia estados) · 4 = **Gestión** (agente de OT — listados de reclamos **solo de su subárea**, trabaja sus OTs, avisa al supervisor, NO crea reclamos) · 5 = Consultor (solo lectura, ex nivel 4).

El scoping por subárea lo impone el **backend** (`_subarea_scope_listado` en `reclamos.py`; `_subarea_forzada_supervisor` + `_validar_scope_supervisor_ot` en `ordenes_trabajo.py`) leyendo `agentes.id_subarea` vía la regla 1:1 (§39) — **NO `usuarios.id_subarea`** (pueden divergir; el agente es la fuente). El detalle por id de LECTURA queda sin scope a propósito (subreclamos cross-área, consulta por número). **Desde 2026-07-18 las MUTACIONES también scopean** (2ª ronda de la auditoría, commit `a7d8776`): OT tomar/estado + guard espejo del auditor, Turnos (mismo alcance que la lectura), Agenda (10 mutaciones + espacios/disponibilidad/novedades), Trámites (anti-Consultor + comentar + nivel 2 a su colectivo en tomar/liberar/resultado; **desde 2026-07-19 también en operar/quien_puede/visados** — `es_admin` de Trámites = nivel 1, cierre del último residuo de la auditoría), Emergencias (fuente corregida a agentes) — **el detalle de cada guard vive en la skill del módulo**; toda mutación nueva DEBE llamar al guard de su módulo. **Padrón (2026-11-24):** toda mutación de `buc.py` lleva `dependencies=ESCRITURA_PADRON` (niveles 1 a 4): el módulo lo ven los cinco niveles, el sidebar no alcanza. **Datos (2026-11-24):** los tres routers de `/bi` exigen `require_modulo("bi")`; un tablero nuevo también (`smoke_bi_acceso.py` toma sus rutas de OpenAPI). **Datos y Encuestas (César, 2026-12-05, mig 147):** el administrador y el supervisor **jerárquico** (nivel 2 con `usuarios.es_jerarquico`, tilde que marca un administrador en Usuarios) ven los dos de todo el municipio; el supervisor sin el tilde ve Datos **solo de su gestión** y de Encuestas **solo los pedidos de contacto de los reclamos de su gestión** (mig 148; el resto del router lo frena `_RUTAS_SUPERVISOR` de `encuestas_admin.py`, que es una lista cerrada); los niveles 3 a 5, ninguno. El correo del pedido de contacto va a los jerárquicos y, si es un reclamo, a los supervisores de su gestión (sin ninguno, a los administradores). Una sola fuente: `services/alcance_datos.py`; los tres routers de Datos lo aplican con la dependencia `alcance_bi`, y **toda consulta nueva de Datos que no pase por los armados de condiciones (`_aplicar_extras`, `_where_ej`, `_where_*` de Atención) suma `cond_alcance_reclamo` o `cond_alcance_subarea`** (`smoke_alcance_datos.py` recorre todas las rutas de `/bi` con una gestión vacía). Guards de nivel: crear/editar reclamos = `NIVELES_GESTION {1,2,3}` · avisar = `{1,2,3,4}` · operar OT/turnos/agenda = `≤ 4` · Consultor (5) solo lectura.

**El nivel 0 se ve como nivel 1 ante los guards** (IT-01 F3): `get_current_user` le devuelve `nivel_acceso = 1` (nivel efectivo) más `es_super_admin = True` y `nivel_real = 0`, así que todo guard de administrador lo deja pasar sin tocarlo.
- **Lo que lo distingue a propósito, y solo esto:**
  - la historia clínica, que le pide motivo (`permiso_historia_clinica`);
  - lo exclusivo del super administrador (`require_super_admin`): municipios, parámetros globales, catálogo de módulos y Maestros globales;
  - los módulos de `min_nivel_acceso = 0` (`modulos_permitidos` con `nivel_real`).
- **Guard nuevo:** compara contra el nivel efectivo, y si algo tiene que ser solo del super administrador, usa `es_super_admin`. Nunca `nivel_acceso == 0`.
- **Frontend:** la sesión del super trae el nivel real (0). «Es administrador» = `esAdministrador(nivel)` de `web-app/src/stores/auth.ts` (o `hasPermission(1)`), **nunca `nivel === 1`**: la igualdad lo deja afuera sin ningún error. El barrido `tools/barrido_guards_nivel.py` falla si aparece una; una excepción a propósito se marca en la línea con `// solo nivel 1:` y el motivo (caso: Reclamos → Tomar, que exige agente).
- **Lecturas del nivel desde la base** (no desde `current_user`): ven el 0. Las consultas de destinatarios (avisos, autoasignación) lo dejan afuera, y está bien, porque no es administrador de ningún municipio.

Usar `get_current_user` de `app/core/auth.py` en todo endpoint que requiera identidad o permisos.

## 4. Stack Tecnológico

**ZARIS tiene UN SOLO shell de aplicación: el shell vanilla** (`index.html` + `frontend/`). Es el contenedor principal del producto: sidebar de navegación, topbar con usuario, iframe central donde se cargan módulos. Todo lo que ve el usuario en producción vive dentro de este shell.

Los módulos que ese shell carga pueden estar implementados en dos stacks:

| Stack del módulo | Directorio | Cuándo usarlo |
|---|---|---|
| **Vanilla** (HTML/JS/CSS) | `frontend/<modulo>.html` | Módulos legacy y módulos simples nuevos |
| **React** (build de Vite) | `web-app/src/modules/<modulo>/` | Módulos nuevos complejos (forms con estado, DnD, timeline interactivo) |

El directorio `web-app/` contiene un **shell React contenedor** (`AppShell` + sidebar + topbar propios) que **solo se usa en desarrollo local** (`localhost:5173`) para iterar módulos React sin tener que levantar el shell vanilla. **En producción, ese AppShell se auto-oculta** (regla §14) y el módulo React vive embebido en el iframe del shell vanilla. **No hay dos shells en producción** — hay uno solo (vanilla) que carga módulos de distintos stacks. **Desde 2026-08-31 el AppShell standalone CLONA visualmente el shell vanilla de prod** (grid 52/1fr/30, topbar con brand+municipio+contexto de usuario, sidebar `.nav-flat`, statusbar — pedido de César para que la vista previa dev refleje la interfase real): si cambiás el look del shell vanilla (`index.html`/`frontend/css/menu.css`), replicá el cambio en `web-app/src/shell/*` para que dev no vuelva a divergir.

> Si en algún momento te encontrás pensando "el shell React debería tener su propio sidebar/topbar/notificaciones en prod", **estás equivocado**. Esa función es del shell vanilla. El AppShell del shell React es andamiaje de desarrollo, no UI de producción.

> **Reportes visuales del usuario: PRIMERO preguntar/verificar en qué shell lo vio.** Si el usuario dice "veo X pantalla rara / estilo viejo / sidebar distinto", la primera pregunta es **dónde** lo vio — `localhost:5173` (shell React standalone, solo dev), `localhost:8080/index.html` (shell vanilla local, producto real), `cesarzeta.github.io/zaris-zge/` (prod), o un iframe interno. Las tres superficies se ven distinto y NO es el mismo bug en cada una. Confundirlas hace que audites el archivo equivocado. Caso real sesión 2026-05-12: el usuario reportó "pantalla de logueo anterior" y se asumió que era un legacy puro; era la divergencia entre `frontend/login.html` (vanilla, oficial) y `web-app/src/app/LoginPage.tsx` (shell React, dev), ambos en DS nuevo pero con look distinto.

- **Tipografía módulo React:** Space Grotesk + Fraunces + JetBrains Mono. Fuentes en `web-app/src/assets/fonts/`, tokens en `src/styles/tokens.css`.
- **Tipografía módulo vanilla:** Google Fonts — Inter + JetBrains Mono.
- **Iconos:** Lucide React (módulos React) o SVG inline (módulos vanilla). `stroke-width="1.5"`, `currentColor`.
- **Mapas (módulos React):** **Leaflet 1.9 vanilla** (`leaflet` + `@types/leaflet`, sin `react-leaflet`). React 19 + react-leaflet v5 tuvo bugs de compat al cierre 2026-05-12; el patrón usado es montar el mapa en `useEffect` con `useRef<L.Map>` y mantener `onChange` estable vía `useRef` callback. Referencia: `web-app/src/modules/reclamos/components/MapaPicker.tsx`. Workaround obligatorio para iconos del marker (Vite rompe los paths default): import explícito de los PNG (`marker-icon-2x.png`, `marker-icon.png`, `marker-shadow.png`) y `L.Marker.prototype.options.icon = L.icon({...})`.
  - **Elegir tile basemap según uso:**
    - **Pin manual / formularios** (`MapaPicker` Reclamos B4): OSM Standard `https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png`. Tile colorinche pero útil para reconocer calles al picar pin.
    - **Dashboards / mapas con markers** (`DashboardMap`, `EmergenciasMap`): **Esri World Light Gray Base** `https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}` (sin subdominios, **`maxNativeZoom: 16` + `maxZoom: 20`** — Esri no tiene tiles nativos más allá de z16 en la zona, Leaflet escala). Gris claro minimal, gratis, sin API key. Atribución: `© Esri © OpenStreetMap`. **NO usar CartoDB Positron/Dark Matter (`basemaps.cartocdn.com`): desde 2026-08-30 sirven los tiles con marca de agua "API KEY REQUIRED"** (cazado en prod por César; si algún día se quiere volver a CARTO hay que crear una API key en carto.com).
  - **Markers custom por estado:** `L.divIcon` con `<div>` inline (círculo de color + borde blanco + box-shadow) en lugar de PNG. Permite color dinámico y se renderiza más nítido en retina.
  - **Colores de estado: fuente única `ESTADO_COLOR` de `DashboardMap.tsx`, no inventar.** Decisión de César 2026-10-19: `Sin asignar=#c62828` rojo, `En gestión=#29b6f6` celeste, `En espera=#fbc02d` amarillo, `En auditoría=#6a1b9a` violeta (resuelto, pendiente del auditor — mig 112; `Auditado` es cierre y no va al mapa). NUNCA usar naranja para estado porque choca con `--zaris-orange` `#f54e00` del brand (item activo del sidebar, bordes de cards, máscara del municipio).
  - **Markers del mapa del inicio (2026-10-19): punto de 13 px, CONTORNO = tipo** (`CAPA_COLOR`: reclamo pizarra, emergencia rojo, espacio azul, trámite marrón) **y CENTRO = estado** (las emergencias se agrupan en los mismos estados, `estadoMapaEmergencia`). La leyenda de estados es también el filtro.
  - **Límite del municipio: se sombrea lo de AFUERA** (polígono-máscara con el municipio como hueco, naranja ZARIS al 18 %), el municipio queda limpio. El contorno vive en `configuracion_general.geo_limite_geojson` (mig 111, leído por `services/geo_limite.py`; Polygon o MultiPolygon, con huecos); el generador demo descarta los puntos que caen afuera. **El contorno se guarda SOLO con `services/contorno.py`** (`normalizar_contorno` → `guardar_contorno`): depura el archivo o el oficial del IGN, guarda su origen (`geo_limite_origen`) y deriva la zona de búsqueda. Nunca a mano ni por Maestros (`admin_tablas` responde 422). Se carga desde el alta, la ficha del municipio o Configuración → Sistema; diseño en [`planes/PLAN_CONTORNO_MUNICIPIO_DISENO.md`](planes/PLAN_CONTORNO_MUNICIPIO_DISENO.md). **Encuadre: el municipio SIEMPRE entero, lo más grande posible y con el norte exactamente arriba (sin rotar el mapa — decisión de César)**: `Overview` mide en vivo el panel de tarjetas y la leyenda y le ofrece al mapa las zonas libres (`encuadresLibres`); el mapa elige la de mayor zoom (fraccionario, 0.1), descuenta lo recortado por ancestros con overflow (`areaVisible`) y re-encuadra al cambiar el tamaño, salvo que el usuario haya movido el mapa (botón «Ver el municipio completo» lo restablece). **Mapa angosto (< 900 px, `ANCHO_COMPACTO`) → modo compacto**: las 6 tarjetas pasan a una fila de chips (ícono + número, nombre en tooltip) y la leyenda se pliega tras el botón «Capas» — sin eso el panel tapa el municipio.
- **Backend:** FastAPI (Python 3.10+), SQLAlchemy async + asyncpg, PostgreSQL (Supabase prod / `zaris_dev` local).

### Estado real de cada módulo (verificado 2026-05-12)

No suponer paridad entre stacks. Hoy:

| Módulo | Vanilla (`frontend/`) | React (`web-app/src/modules/`) | Producción carga |
|---|---|---|---|
| Login | `login.html` | `LoginPage` (solo en `localhost:5173`) | vanilla |
| Shell del producto | `index.html` | `AppShell` (solo dev) | vanilla |
| **BUC ciudadanos** | — (borrado 2026-05-12) | **`modules/ciudadanos/`** | **React** (publicado) |
| **Empresas** | — (borrado 2026-05-12) | **`modules/empresas/`** | **React** (publicado) |
| **Reclamos** | — (borrado 2026-05-12) | **`modules/reclamos/`** (Fases A + B1+B2 + B3) | **React** (publicado) |
| **Usuarios** | — (borrado 2026-07-16) | **`modules/usuarios/`** (Maestro de cuentas con los permisos por usuario integrados en el detalle — sub-tab Datos\|Permisos — + tab Catálogo de módulos; movidos desde Config) | **React** (publicado) |
| Admin tablas | `admin_tablas.html` | — | vanilla |
| **Agenda** | — (legacy borrado 2026-05-12) | **`modules/agenda/`** (Fase 3.A + 3.B drag&drop + B1+B2 espacios/disponibilidad) | **React** (publicado) |
| **Turnos** | — | **`modules/turnos/`** (5 tabs: Turnos / Agenda solo-turnos / Atendidos+PDF / Consultas por ciudadano / Prestaciones; historia de atención mig 86; autoservicio público; filtros prestación/recurso/ciudadano; scoping por nivel; cumplir dispara encuesta CSAT de turnos §42) | **React** (publicado) |
| **Entradas** | — | **`modules/entradas/`** (backoffice completo 2026-05-14 — lista de eventos con espacio + gestión de reservas reusando `ReservaModal` de Agenda; autoservicio ya funciona vía flujo público de eventos) | **React** (publicado) |
| **Dashboard** | — | **`modules/dashboard/`** ("Resumen de actividad municipal" 2026-07-02: título con logo/nombre del municipio, 6 tarjetas — emergencias/reclamos/espacios/turnos/entradas/trámites — + mapa Leaflet multicapa con markers-icono y toggles; un solo endpoint agregado `GET /api/v1/dashboard/resumen`) | **React — HOME del iframe** desde 2026-05-13 (se carga al entrar al shell y al hacer click en INICIO desde cualquier módulo) |
| **OT (3 mesas)** | — (borrado, era `ot_supervisor.html`/`ot_agente.html`/`ot_auditoria.html`) | **`modules/ot/`** (Supervisor / Agente / Auditoría + drawer detalle compartido) | **React** (publicado) |
| **Trámites** | — | **`modules/tramites/`** (backend Fase 1+2 + frontend Fase 3 completo — bandeja, detalle, acciones, timeline, adjuntos, pase, relacionar; 2026-05-16) | **React** (publicado) |
| **Datos (BI)** | — | **`modules/bi/`** (landing DATOS → Operativo + Ejecutivo sobre reclamos, páginas únicas 2026-08-30 + **Atención** — turnos/colero/Guardia/eventos por gestión, F6 2026-09-19 + **Vecino 360** — vecinos y empresas que interactúan, 2026-12-05. Detalle en la skill `modulo-bi`) | **React** (publicado) |
| **Noticias** | — | **`modules/noticias/`** (noticias del municipio para el portal del vecino: listado ordenable, formulario con foto, texto con marca mínima y vista previa; mig 156, 2026-12-11. Publicar no manda avisos. Spec `planes/superpowers/specs/2026-12-11-noticias-portal-design.md`) | **React** (publicado) |
| **Emergencias (COM)** | — | **`modules/emergencias/`** (Tablero dispatcher polling 30s + Recepción de llamado + Detalle FSM/historial; 2026-06-10, §44) | **React** (publicado — **PRIMER ítem del sidebar**) |
| Config (sistema/identidad — permisos y catálogo de módulos se mudaron a Usuarios 2026-07-16) | — | `modules/config/` | React |
| **Mi perfil** (usuario logueado: datos/foto, QR + link de la App del vecino, cambio voluntario de clave; 2026-09-26) | — | **`modules/perfil/`** (`#/perfil`, `hideFromSidebar`, **sin `moduloCodigo` ni `data-modulo`** — lo ve cualquier autenticado; se entra desde el menú del avatar §14) | **React** (publicado) |

**Implicaciones:**
- Si te piden "imitar el módulo X en React", verificar primero si existe ahí. Hoy casi todo el producto está en React en producción (ver la tabla de arriba: Dashboard, Agenda, Ciudadanos, Empresas, Reclamos, OT, Trámites, Config, **Usuarios**, Turnos, Entradas, Emergencias, Datos/BI). **El único módulo que sigue en vanilla es Admin Tablas** (`frontend/admin_tablas.html`); Usuarios se migró a React el 2026-07-16 (`frontend/usuarios.html` fue borrado).
- Componentes UI compartidos React: `web-app/src/ui/index.tsx` (Button, IconButton, Pill, Badge, Input, Card, EmptyState, Skeleton, Table). **No hay** modal base, datepicker, dropdown, drawer — se construyen en cada módulo o se promueven a `ui/` cuando son maduros.
- Helper `web-app/src/lib/api.ts` soporta GET/POST/PUT/PATCH/DELETE + opciones `{ params, withHeaders }`. `getWithHeaders` devuelve `{ data, headers }` para leer `X-Total-Count`.

## 5. Convenciones de Código

- SQL: snake_case.
- API: prefijo `/api/v1/<nombre_modulo>`.
- Archivos frontend: minúsculas con guiones o guiones_bajos.
- Timestamps: UTC.
- Bajas lógicas: `activo = false`, nunca DELETE físico.
- **CORS:** agregar nueva URL a `allow_origins` en `backend/app/main.py`. No duplicar el parámetro — Python lanza `SyntaxError`.
- **Quirks de columnas legacy de auditoría** (verificado en prod 2026-05-10, no renombrar):
  - **Estándar §10 (`fecha_modificacion`):** la mayoría de tablas (21).
  - **Legacy `fecha_modif`:** `usuarios`, `empresas`. `ciudadanos` tiene **ambas** (legacy + nueva) — usar `fecha_modificacion` como fuente.
  - **Legacy `modificado_en`:** `lugares_atencion`, `servicios` (las únicas con esta forma post mig 39). `agenda_clase` y `agenda_feriado` fueron estandarizadas en mig 39; el resto de `agenda_*` legacy y `areas` fueron dropeadas. La tabla legacy `turnos` fue dropeada en mig 39, pero **mig 45 creó una `turnos` nueva** (estándar §10 completo) para el módulo Turnos — no confundir.
  - Antes de escribir un UPDATE con `fecha_modificacion = NOW()`, verificar que la tabla tenga esa columna (`information_schema.columns`). Migración 26 falló por esto en `lugares_atencion`.
- **PK legacy `id` (no `id_<tabla>`) en tablas viejas:** la convención §5 dice `id_<tabla>`, PERO varias tablas legacy usan PK simple **`id`**: `actividades`, `nacionalidades`, `tipo_representacion`, `ciudadano_empresa`. Cazado 2026-06-01: un `SELECT id_actividad FROM actividades` dio 500 (la columna es `id`; `empresas.id_actividad` es la FK, no la PK del destino). **Antes de escribir un SELECT/JOIN contra una tabla de catálogo legacy, verificar el nombre real de su PK** (`information_schema.columns`), no asumir `id_<tabla>`. Familia de §28 (PKs y nombres de columnas). Variante abreviada: `disponibilidad_recurso.id_disponibilidad` (no `id_disponibilidad_recurso`; cazado 2026-09-22 con un `42703` en prod).
- **CORS y headers custom:** cuando un endpoint devuelve un header custom (ej. `X-Total-Count`), agregar también `response.headers["Access-Control-Expose-Headers"] = "NombreHeader"`. Sin esto, navegadores cross-origin lo bloquean. Ejemplo en `GET /buc/ciudadanos/buscar`.
- **`check_rate_limit` clavea por el STRING pelado** (`middleware/rate_limit.py`): los endpoints públicos viejos pasan la IP a secas, así que **comparten bucket entre endpoints** (ej. 6 búsquedas geo pueden agotar el cupo del POST de emergencias de esa IP). Endpoint nuevo → **prefijar la clave**: `check_rate_limit(f"miflujo:{ip}", ...)` como `adjpub:`/`turnovec:` (2026-06-11). Los routers viejos quedan como están hasta decisión explícita.
- **Un query param que el endpoint NO declara, FastAPI lo IGNORA en silencio** (no da 422). El frontend manda el filtro, la request sale 200 y el listado viene **sin filtrar** — parece que "el filtro no anda" pero no hay ningún error en ningún lado, y el typecheck del front no lo ve porque el tipo TS lo definís vos. **Antes de agregar un filtro nuevo en el frontend, leé la firma del handler** y confirmá que ese param exista ([[feedback_verificar_firmas_api_antes_de_consumir]]). Cazado 2026-09-06: el panel del colero filtraba por `fecha` y `GET /turnos` sólo acepta `fecha_desde`/`fecha_hasta` → habría listado los turnos de todos los días.
- **Token UUID por path en endpoint PÚBLICO: validarlo con `uuid.UUID(...)` ANTES de la query.** Un `CAST(:tok AS uuid)` con basura tira `invalid input syntax for type uuid` = **500** en una ruta que cualquiera puede llamar sin auth (logs llenos de excepciones a discreción de un tercero). Token inválido e inexistente son el mismo caso para quien mira: **404**. Cazado en prod 2026-09-06 en `/turnos/publico/pantalla/{token}` — el token válido daba 200 y el inexistente 404, pero `no-es-un-uuid` daba 500. Aplica a `token_turno`, `token_reserva`, `token_publico`, `token_pantalla` y cualquier token nuevo.
- **Links en mails: cada uno con el setting de SU destino, y verificado con `curl` sobre el URL de prod.** `FRONTEND_BASE_URL` = páginas del shell (Cloudflare Pages, estático: `/api/...` ahí da 404) · `APP_VECINOS_FRONTEND_URL` = PWA del vecino · **`API_PUBLIC_BASE_URL`** = endpoints del backend (default la URL de Railway). Cazado 2026-10-10: el link de verificación del autoregistro usaba `FRONTEND_BASE_URL` y dio 404 en prod durante 4 meses — ningún smoke sigue el link que arma el mail. Al tocar un mail: capturar el link generado y hacerle GET. **Ojo: `.env.local` tiene una API key real de Resend** — los flujos con mail se prueban in-process con `settings.RESEND_API_KEY = ""` (modo MOCK). Memoria `feedback_link_de_mail_verificar_con_curl`. **Las URLs públicas se arman SOLO con los helpers de `app/core/urls.py`** — `base_app(db, id_municipio, app)` y los que la usan (`url_portal_vecino`, `url_login_backoffice`, `url_alta_publica`): dan `https://<sub>.<app>.zaris.com.ar` del municipio (o el dominio sin prefijo para el de `direccion_base`), fail-closed (`""` y la UI no muestra nada). **Todo link de un mail, aviso o QR va con el municipio del destinatario**, nunca concatenando settings a mano (IT-01 F4). `tools/barrido_links_mail.py` falla si aparece uno armado fuera de los helpers.
- **Orden de routers FastAPI con `{param}` greedy en main.py:** si registrás un router nuevo bajo un prefix cuyo tronco lo comparte otro router que usa `/{param}` greedy (como `admin_tablas` con `/{tabla}` y `/{tabla}/{id}`), el router específico **debe registrarse ANTES** del genérico. Sino FastAPI matchea por orden de registro y atrapa la ruta nueva como si fuera `{tabla}='lo-que-sea'`. Síntoma: 422 con `int_parsing` en `{id}` (porque `{id}` no es int). Caso real sesión 2026-05-12: `admin_permisos` bajo `/api/v1/admin/permisos/*` atrapado por `admin_tablas` con `{tabla}='permisos'`, `{id}='modulos'`. Fix: invertir el orden en `main.py`.
  - **Dentro de un mismo router, el greedy `/{param}` atrapa exactamente UN segmento** (verificado con `starlette.routing.compile_path`: `^/prefix/(?P<param>[^/]+)$`, 2026-09-13). Una ruta nueva de un solo segmento (`/turnos/historia`) declarada después de `GET /{id_turno}` da 422 `int_parsing`; una de dos o más (`/turnos/atenciones/historia`) no colisiona. Regla: **ruta fija nueva → dos segmentos o más, y declarada ANTES del greedy igual** (convención del archivo); probar `GET /prefix/<id-existente>` después para confirmar que el greedy sigue vivo. Caso F5.
- **Query param que se persiste en una columna `INTEGER` → acotarlo con `le=2_147_483_647`** (y `offset` con un `le` razonable). `Query(..., ge=1)` acepta cualquier entero de Python; asyncpg lo bindea como int4 y con `3000000000` el INSERT tira `DataError: value out of int32 range` = **500** — y si ese INSERT era el registro de auditoría, el intento **no queda registrado**. Con la cota es 422 antes de tocar nada. Cazado por el smoke de F5 (2026-09-13) en `historia_clinica_acceso.id_ciudadano`.
- **asyncpg + multi-statement SQL (quirk crítico para scripts de seed/migración):** asyncpg **no acepta** múltiples statements en una sentencia preparada. Si pasás un archivo `.sql` con varios `CREATE`/`INSERT`/`ALTER` a `AsyncSession.execute(text(sql))`, falla con `"no se pueden insertar múltiples órdenes en una sentencia preparada"`. Solución verificada en `seed_agenda.py`:

  ```python
  async with engine.connect() as conn:
      raw = await conn.get_raw_connection()
      asyncpg_conn = raw.driver_connection   # conexion asyncpg real
      await asyncpg_conn.execute(sql)        # acepta scripts multi-statement
  ```

  Alternativas si no querés tocar la conexión cruda: partir el SQL por `;` en Python (cuidado con BEGIN/COMMIT, comentarios, `$$` de funciones) o usar el cliente `psql` por subprocess. La opción `driver_connection` es la más limpia para correr archivos `.sql` enteros desde Python.

- **Ortografía (César, 2026-11-23):** todo texto que ve una persona —pantallas, mensajes del backend, mails, catálogos, seeds, datos de demostración, documentos— lleva sus acentos, también en mayúsculas («GESTIÓN ESTADO»). Si aparece uno mal, se corrige en el momento, sin preguntar. Al corregir datos: solo filas activas, nunca claves ni códigos, y antes `grep` de seeds y smokes que busquen por ese nombre (un seed por nombre lo duplica).

## 6. URLs del Proyecto

Monorepo: `github.com/CesarZeta/zaris-zge`.

| Entorno | Servicio | URL / Comando |
|---|---|---|
| Prod | API | `https://zaris-api-production-bf0b.up.railway.app` |
| Prod | Health | `/api/health`, `/health`, `/healthz` (los 3 alias del mismo endpoint, devuelven `{status:"ok",...}`) |
| Prod | Swagger | `https://zaris-api-production-bf0b.up.railway.app/docs` |
| Prod | Shell del producto (entrada) | `https://zge.zaris.com.ar/` (Cloudflare Pages, proyecto `zaris-zge`, branch `main`; desde el corte A de IT-01 F4+F5, 2026-10-27; antes GitHub Pages, apagado) |
| Prod | Login del shell | `https://zge.zaris.com.ar/frontend/login.html` (Pages lo sirve como `/frontend/login`: redirige los `.html` a la ruta sin extensión conservando el query string) |
| Prod | Bundle React (embebido en iframe) | `https://zge.zaris.com.ar/web-app/dist/#/<modulo>/<ruta>` — accedés vía links del shell, no directamente |
| Prod | **Hosting de los tres frontends** | **Cloudflare Pages** (proyectos `zaris-zge`, `zaris-vecinos`, `zaris-agentes`; buildean en cada push a `main`, vista previa por rama en `<rama>.<proyecto>.pages.dev`). Configuración, límites y términos en [`docs/cloudflare_pages.md`](docs/cloudflare_pages.md); dominios de un municipio con `tools/dominios_municipio.py` (token en `credenciales-testing/`) |
| Local | API | `http://127.0.0.1:8000` — `$env:ENV_FILE=".env.local"; uvicorn app.main:app --host 127.0.0.1 --port 8000` (desde `backend/`) |
| Local | Shell React standalone (solo dev) | `http://localhost:5173` — `cd web-app && pnpm dev`. Muestra AppShell con sidebar+topbar propios para iterar módulos React sin levantar el shell vanilla. |
| Local | Shell del producto + módulos vanilla | `http://localhost:8080` — `python -m http.server 8080` (raíz del repo) |
| Prod | PWA App Vecinos | `https://vecinos.zaris.com.ar` (Cloudflare Pages, proyecto `zaris-vecinos`, repo `CesarZeta/zaris-vecinos`, branch `main`) |
| Local | PWA App Vecinos | `http://localhost:5174` — `cd zaris-vecinos && pnpm dev` (repo separado, scaffold Etapa 1 creado 2026-05-19) |
| Prod | App de agentes (PWA interna, login con credenciales de ZARIS) | `https://agentes.zaris.com.ar` (Cloudflare Pages, proyecto `zaris-agentes`, repo privado `CesarZeta/zaris-agentes`, branch `main`). La URL que muestra «Mi perfil» sale de la env var `APP_AGENTES_FRONTEND_URL` de Railway (default vacío = tarjeta «no configurada») |
| Local | App de agentes | `http://localhost:5175` — `cd zaris-agentes && pnpm dev` (repo separado, creado 2026-09-26) |
| Prod | **Dominios por municipio** (IT-01 F4) | `<sub>.zge|vecinos|agentes.zaris.com.ar`: CNAME proxied a los mismos proyectos de Cloudflare Pages. Se crean y se quitan con `tools/dominios_municipio.py <sub> [--quitar]` (token de la API de Cloudflare en `credenciales-testing/`, nunca en el repo ni en Railway); la ficha del municipio los verifica (DNS + HTTPS). CORS por `ORIGEN_ZARIS_REGEX` en `main.py` |
| Prod | **DNS de `zaris.com.ar`** | **Cloudflare** (NS `aria`/`rajeev.ns.cloudflare.com`, verificado 2026-09-27). Cada subdominio (`zge`, `vecinos`, `agentes`) es un CNAME **proxied** a `<proyecto>.pages.dev`, asociado ANTES al proyecto de Pages (si no, 522). «Browser Cache TTL» de la zona = **Respect Existing Headers** (con 4 h pisaba el `max-age=0` de `sw.js`, 2026-10-27). El login de Cloudflare NO funciona en el navegador integrado de VS Code (Turnstile no corre ahí): hacerlo desde Chrome/Edge o con un API token `Zone:DNS:Edit` guardado en `credenciales-testing/` |
| Local | DB | `postgresql://postgres:145236@127.0.0.1:5432/zaris_dev` |

## 7. Workflow de Desarrollo

1. Aplicar cambios en local.
2. Verificar visualmente en local antes de cualquier push:
   - Frontend: `python -m http.server 8080` (desde la raíz del repo) → `http://localhost:8080`
   - Backend: `$env:ENV_FILE=".env.local"; uvicorn app.main:app --host 127.0.0.1 --port 8000` (desde `backend/`)
3. Hacer `git push` **solo cuando el usuario lo pida explícitamente**, o cuando sea operativamente necesario (ej: Railway necesita el código para funcionar).
4. No preguntar si hacer push después de cada tarea — indicar cómo testear local y esperar instrucción.

### Gate de typecheck (pre-commit hook)

Desde 2026-05-13 hay un hook `pre-commit` que corre `tsc -b --noEmit` cuando el commit toca `web-app/**/*.{ts,tsx,json}`. Sino, exit 0 inmediato (no penaliza commits que solo tocan `backend/` o `frontend/`).

- **Script npm:** `pnpm typecheck` (en `web-app/`) → `tsc -b --noEmit`. Útil para correrlo a mano sin commitear.
- **Hook fuente:** versionado en `tools/hooks/pre-commit`. `.git/hooks/` no entra a git por diseño — tras clonar el repo, instalar con `bash tools/hooks/install.sh` (idempotente).
- **Backend (2026-11-23):** tras un barrido que toca muchos handlers, `pyflakes backend/app | grep "undefined name"` tiene que dar vacío antes de pushear (dos `NameError` vivieron en prod desde F6 en endpoints públicos sin smoke). Un endpoint público que se toca lleva su caso en un smoke.
- **Bypass puntual:** `git commit --no-verify`. No usar como hábito; el hook existe porque el build ya corre `tsc -b` (ver `build` en `web-app/package.json`) y queremos cazar errores de tipo antes del push, no en el build de Cloudflare Pages.
- **Costo:** ~5s con cache TS caliente, ~10s en frío. Cero costo si el commit no toca `web-app/`.

## 9. Deploy Railway

- **Proyecto:** `inspiring-empathy` → servicio `zaris-api`, branch `main`, root `/backend`.
- **Start command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- El Custom Start Command tiene prioridad sobre el `Procfile`. Si se mueve `main.py`, actualizar en Railway → Settings → Deploy.

### El autodeploy de Railway NO es confiable — verificar prod después de cada push backend

Cazado 2026-05-20: se pushearon dos commits backend a `main` y prod siguió sirviendo código viejo (endpoint nuevo daba 404, allowlist CORS vieja). **No era el código.** Dos causas que se dieron en la misma sesión:

1. **El servicio estaba caído** — el usuario tuvo que levantarlo manualmente desde el dashboard para que tomara el commit.
2. **Incidente de plataforma "builds slow to progress"** — Railway encoló el build por horas (banner amarillo en el dashboard).

**Regla operativa:** tras pushear backend, NO asumir que prod ya tiene el código. Verificar con `curl /openapi.json` (¿aparece el path nuevo?) o un preflight del header esperado. Si no aplica en ~5 min, **pedirle al usuario que mire el dashboard Railway** (servicio `zaris-api` → Deployments): banner de incidente, deploy en Failed/Building, o servicio caído. El status 200 de `/api/health` no prueba que el commit nuevo aplicó (puede ser el deploy VIEJO). **Desde 2026-11-19 `/api/health` devuelve `commit` (los 7 primeros caracteres de `RAILWAY_GIT_COMMIT_SHA`) y `version`: comparar ese `commit` con el pusheado es la verificación directa.** Del lado de Cloudflare Pages, lo mismo con `https://zge.zaris.com.ar/version.json` (planes/PLAN_VERSIONADO.md).

**Cómo distinguir "deploy viejo en prod" de "mi test CORS está mal hecho"**: usar un origen que YA estaba permitido hace tiempo (`https://zge.zaris.com.ar`) como control. Si el preflight `OPTIONS` con ese origen devuelve `Access-Control-Allow-Origin` pero el origen nuevo no, es deploy viejo (no test roto). Comando: `curl -s -i -X OPTIONS -H "Origin: https://zge.zaris.com.ar" -H "Access-Control-Request-Method: GET" <url> | grep -i access-control-allow-origin`.

**Commit de solo-comportamiento (sin rutas nuevas): dejar un marker verificable en OpenAPI.** Sumar al decorador de un endpoint tocado un `responses={409: {"description": "..."}}` (o 403) — es documentación OpenAPI pura, no cambia comportamiento, y aparece en `/openapi.json` público → el poller post-push confirma que el commit aplicó chequeando ese marker. Usado 2026-07-18 (migs 95 y 97: `/turnos/publico/reservar` 409 y `/emergencias/eventos/{id}/cerrar` 403).

**Cambio de contrato de REQUEST de un endpoint que consumen frontends con deploy independiente (Cloudflare Pages): el front manda el campo viejo Y el nuevo hasta que el backend lo tenga.** Pages publica en 1-3 min; Railway tarda más (o no autodeploya, arriba). Si el front deja de mandar el campo viejo, hay una ventana en la que el backend viejo responde 422 y nadie puede loguear. Caso 2026-10-12: `identificador` (email o DNI) en `/auth/login` — `login.html`, `LoginPage` dev y la app de agentes mandan `identificador` + `email`; el backend nuevo acepta ambos. Quitar el campo viejo recién en una sesión posterior, verificando `/openapi.json` de prod (hecho el 2026-10-22: los fronts mandan solo `identificador`, el backend conserva el alias).

**Campo nuevo en el body que cambia QUÉ hace un endpoint (ej. `modulos` de `/demo/poblar`): un deploy viejo lo IGNORA en silencio** — Pydantic descarta los campos desconocidos y la llamada devuelve 200 haciendo lo de ANTES. Antes de disparar un cron/dispatch/script que dependa del campo nuevo, confirmar en `/openapi.json` que el schema del body ya lo incluye (`components.schemas.<Modelo>.properties`). Cazado 2026-09-19: sin ese chequeo, el backfill de atención habría regenerado seis meses de reclamos demo sobre los ya cargados.

**El edge de Railway corta TODA respuesta a los ~300 s (502 "upstream error") aunque el proceso siga corriendo.** Un endpoint que pueda tardar más — generadores demo, backfills, exports pesados, cualquier cosa con cientos de queries encadenadas (el generador demo es el caso real) — tiene que ser **asíncrono**: validar, encolar en `BackgroundTasks` con sesión SQL propia (`AsyncSessionLocal`, memoria `feedback_background_tasks_sesion_nueva`), responder **202** con un id y exponer un `GET` de estado para que el workflow haga polling. Y al revés: **un `failure` de un workflow que ESCRIBE datos NO prueba que no escribió nada** — verificar en la DB (timestamps de las filas dentro de la ventana del run) ANTES de re-dispatchar. Patrón de referencia: `POST /demo/poblar` + `GET /demo/poblar/{id_corrida}` + `.github/workflows/demo-datos.yml` (2026-09-22; el run del 2026-09-21 quedó en `failure` con los 4 pasos commiteados).

### Región: Railway ya está co-locado con Supabase — NO proponer "mover a São Paulo" (medido 2026-09-26)

Railway `zaris-api` y Supabase `us-east-1` están en la misma zona: sobre una conexión reutilizada, `/api/health` (sin DB) tarda 150 ms y `/config/identidad` (BEGIN + 2 queries + ROLLBACK) 172 ms ⇒ **round-trip Railway↔Supabase de 4-5 ms**; la DB ejecuta las queries triviales en 1-3 ms (`pg_stat_statements`, 141 días, 1,7 ms de media). El piso de ~150 ms por request que ve un usuario en Argentina es el tramo internacional edge `gru1` (São Paulo) ↔ origen en Virginia, y **Railway no ofrece región en Sudamérica** (us-west2, us-east4, europe-west4, asia-southeast1). Consecuencias: (1) mover SOLO la DB a `sa-east-1` **empeora** (120 ms por query); (2) bajar ese piso exige backend **y** DB en São Paulo = salir de Railway + proyecto Supabase nuevo, decisión descartada por César el 2026-09-26; (3) un endpoint "lento" en prod NO se explica por la distancia a la DB: buscar N+1, CPU del contenedor o inserts masivos. Cómo medir sin engañarse: conexión reutilizada (httpx.Client o `curl` con varias URLs en una invocación), varias rondas, comparar un endpoint sin DB contra uno con N queries; `curl` con conexión nueva por request tuvo un episodio de 1,4 s por request que no se repitió. Detalle en la memoria `project_migrar_region_sao_paulo`.

> **CORS de FastAPI no acepta wildcards** — `allow_origins` es lista de strings exactos. `*.vercel.app` NO funciona; hay que poner la URL exacta del deploy. Ver §6 (App Vecinos).

## 10. Campos Estándar por Tabla

Toda tabla nueva debe incluir al final:

| Campo | Tipo | Descripción |
|---|---|---|
| `activo` | `BOOLEAN DEFAULT TRUE` | Baja lógica |
| `id_municipio` | `INTEGER NOT NULL REFERENCES municipios(id_municipio)` | Municipio de la fila. **Sin DEFAULT** desde la mig 126: todo INSERT lo manda (el de la request, o el de su fila padre) |
| `id_subarea` | `INTEGER` | FK futura → `subareas` |
| `fecha_alta` | `TIMESTAMPTZ DEFAULT NOW()` | Creación |
| `fecha_modificacion` | `TIMESTAMPTZ DEFAULT NOW()` | Última modificación — no llamar `fecha_actual` |
| `id_usuario_alta` | `INTEGER REFERENCES usuarios(id_usuario) ON DELETE SET NULL` | Usuario creador |
| `id_usuario_modificacion` | `INTEGER REFERENCES usuarios(id_usuario) ON DELETE SET NULL` | Usuario modificador |

`id_usuario_alta` e `id_usuario_modificacion` los inyecta el backend desde el JWT — no vienen del frontend.

**Toda tabla nueva se clasifica en `municipio_tabla_clase`** (`global` | `catalogo` | `operativo` | `mixta`) **y, si no es `global`, con su `grupo`** (`operativo` | `contactos` | `maestros` | `usuarios` | `configuracion`: el vaciado y la exportación lo usan; sin grupo la migración falla por `ck_municipio_tabla_clase_grupo_requerido`) en la misma migración (IT-01, migs 125 y 130b). `catalogo`/`operativo` nacen con `id_municipio NOT NULL` + FK, sus únicos son por municipio y sus referencias a otra tabla del municipio llevan **FK compuesta** `(id_municipio, col)` (mig 125d). **Una referencia sin FK la copia el clonador del alta tal cual y queda apuntando al otro municipio** (solo `id_subarea`/`id_area` se reapuntan sin FK): toda referencia nueva lleva su FK, simple y compuesta, en local Y prod; el alta corre `contar_cruces` (`services/municipios/cruces.py`) y no se hace si queda alguna (mig 133). **Un id guardado DENTRO de un JSON de catálogo no tiene FK que lo frene:** toda referencia nueva dentro de un JSON se declara en `REFERENCIAS_JSON` (`services/municipios/cruces.py`), que usan el clonador y `contar_cruces`, y se valida contra el municipio al guardarla (caso: las transiciones de trámites, mig 134; código desde 2026-11-06). Lo que una copia no trae se quita sin ampliar permisos: en `quien_puede_jsonb` la clave queda con la lista vacía, que deniega; `{}` abriría a cualquier operador. `global` no lleva la columna. Las consultas filtran la tabla raíz por el municipio de la request, sin `OR id_municipio IS NULL`; un id de otro municipio responde 404 como uno inexistente y en el body 422 «<entidad> inexistente». La configuración por municipio se lee y se guarda **solo** con `leer_config`/`leer_configs`/`guardar_config` (`app/core/config_municipio.py`), nunca con `FROM configuracion_general` a mano. Los procesos sin request (cron, dispatcher) recorren los municipios con `por_cada_municipio`. Reglas R1-R11 en [`planes/PLAN_MULTI_MUNICIPIO_F1_F2.md`](planes/PLAN_MULTI_MUNICIPIO_F1_F2.md).

**Segunda barrera (IT-01 F6, migración 138; en prod desde F6.3).** Con `DB_BARRERA=true` el backend entra como `zaris_app`, sin permiso para saltear RLS. Las políticas comparan `id_municipio` con `app.id_municipio`, y sin municipio fijado una tabla de municipio no devuelve filas (diseño en [`planes/PLAN_MULTI_MUNICIPIO_F6_DISENO.md`](planes/PLAN_MULTI_MUNICIPIO_F6_DISENO.md)).
- **Toda tabla nueva** recibe en su misma migración, además de la clasificación, la política `barrera_municipio` (o `barrera_global`) `TO zaris_app`, con el patrón de la 138. `smoke_barrera.py` falla si una tabla clasificada no la tiene.
- **El municipio de la sesión lo fijan las entradas, nunca un handler:** `get_current_user`, `get_current_ciudadano`, `municipio_actual`, el origen, el slug, los tokens públicos (`sistema.fijar_por_token`) y `por_cada_municipio`, todas con `fijar_municipio`. Las sesiones de segundo plano de una request lo heredan solas. Fuera de una request se abre `sesion_municipio(id)`, nunca `AsyncSessionLocal()` a secas.
- **La conexión sin barrera solo existe en `app/core/sistema.py`** (`SesionSistema`, `get_db_sistema`): login, sesión y registro del super, tokens públicos → municipio, alta de municipios, pantallas globales del super, tareas y vaciado. `tools/barrido_sistema.py` falla si se importa desde un archivo fuera de su lista, y cada archivo de la lista dice cuál de esas excepciones lo justifica.
- Los smokes y los scripts de mantenimiento preparan datos como dueño de la base (`SesionSistema`), y se corren con `DB_BARRERA=true` y con `false`.

**Archivos por municipio (IT-01 F6.4).** Todo archivo nuevo de Storage se guarda en la carpeta de su municipio: la ruta se arma **solo** con `storage.ruta_de_municipio(id_municipio, "<ruta de siempre>")` (`m{id}/…`; `global/…` para lo que no tiene municipio, como la cuenta del super). Los archivos viejos no se mueven: lo que lee, firma o borra un archivo usa la ruta **guardada** en la base, nunca una recalculada. Una validación que compara rutas acepta los dos formatos (`storage.es_avatar_de` es el ejemplo), y el vaciado solo borra lo de la carpeta de su municipio o lo viejo sin carpeta (`archivo_del_municipio`).

**Crons por municipio (IT-01 F6.4).** Un endpoint de cron que recorre municipios con `por_cada_municipio` devuelve además `**await resumen_municipios(db, por_municipio)` (`app/core/municipio.py`), y su workflow corre `python3 tools/ci/resumen_cron.py "$BODY"` (con `actions/checkout` de `tools/ci`): el log muestra una línea por municipio y el paso falla con el nombre del que dio error. Un error que el cron se traga para seguir (best-effort) igual se informa con la clave `error` en el resultado de ese municipio. **El log de Actions es público:** todo texto de error que vuelve en la respuesta de un cron se arma con `error_publico(e)` (tipo + primera línea), nunca con `str(e)`, que en un error de la base trae la consulta y sus parámetros (datos de vecinos).

## 11. Horario en Tablas de Servicio

Tablas con horario de atención (`equipos`, `servicios`, etc.) deben incluir:

| Campo | Tipo | Ejemplo |
|---|---|---|
| `dias_semana` | `TEXT` | `"lunes,martes,miércoles,jueves,viernes"` |
| `hora_inicio` | `TIME` | `09:00` |
| `hora_fin` | `TIME` | `16:00` |

## 12. Agregar un módulo React al producto

Módulos React en `web-app/src/modules/<nombre>/`, build Vite (lo corre Cloudflare Pages) → cargados en el iframe del shell vanilla. **Antes de empezar leer §4 y §14.**

> **Procedimiento de alta (pasos mecánicos: crear manifest, registrarlo, exponerlo en el sidebar, build/publish) en la skill `nuevo-modulo-react`** (`.claude/skills/nuevo-modulo-react/`).

### Reglas que un módulo React DEBE respetar (criterio — no se delegan a la skill)

- **Router:** `createHashRouter`, NUNCA `createBrowserRouter`. El shell no tiene HTML5 routing (Pages lo sirve como sitio estático con `404.html`); el F5 daría 404. URLs quedan `…/web-app/dist/index.html#/<ruta>`.
- **API base:** `import.meta.env.VITE_API_BASE` (`.env.development` → `127.0.0.1:8000`, `.env.production` → Railway).
- **Sesión:** usar `useAuthStore` (`web-app/src/stores/auth.ts`, `dualShapeStorage`, §29). No leer `localStorage` a mano.
- **Iframe:** el `AppShell` se auto-oculta cuando `window.self !== window.top`. **NO agregar UI de navegación propia** (sidebar/topbar/notificaciones) al shell React — eso vive en el shell vanilla (§14).
- **Navegar a otro módulo:** `window.parent?.shellNavigate?.('frontend/<otro>.html')`. Nunca `window.location.href` absoluto (rompe bajo `/zaris-zge/`, §32).
- **Estilos:** tokens del DS (`var(--zaris-orange)`, `var(--fg-1)`…), nunca hex hardcodeado. El shell React solo importa tokens, NO los componentes `*-zaris` (§13).
- **`data-modulo="<codigo>"` exige fila en la tabla `modulos`** (§30) o el ítem queda oculto para TODOS. Migración formal en local Y prod. Módulo informativo para cualquiera → sin `data-modulo` (ej. Mi perfil). Cazado con Encuestas (mig 61), [[feedback_modulo_react_necesita_fila_en_modulos]].

## 13. Design System Visual — Obligatorio

El estilo oficial de ZARIS vive en `design-system/`. Tokens en `colors_and_type.css`, componentes en `design-system/components/*.css` (agrupados por `design-system/components.css`). **Prohibido** inventar variables propias, copiar valores hex literales, o agregar archivos como el legacy `frontend/styles.css` (que fue eliminado el 2026-05-12 junto a sus clases `.z-*` y vars `--z-*`).

> **Estado:** `admin_tablas.html` ya usa tokens DS directos (0 `var(--z-*)` desde commit `0586114`, 2026-05-13). Conserva clases internas ad-hoc (`.btn-primary`, `.field`, `.modal`) **a propósito** — renombrarlas a `*-zaris` colisionaría con el DS sin ganancia funcional. No carga ningún CSS legacy. Cualquier módulo nuevo debe usar el DS directo.

> **Antes de crear un componente nuevo del DS o adoptar un naming nuevo:** `grep -rn "<naming-propuesto>" design-system/` para evitar dos namings paralelos. Sesión 2026-05-12 evitó duplicar `btn-zaris` con un hipotético `ds-btn` al detectar 3 huérfanos pre-existentes en `colors_and_type.css`. Aplica también a variables CSS (`--<nombre>`).

### Modo oscuro — `[data-theme="dark"]` (desde 2026-06-12)

El DS tiene paleta dark: overrides de superficies/foregrounds/bordes/sombras bajo `:root[data-theme="dark"]` en `colors_and_type.css` (espejados en `web-app/src/styles/tokens.css`). Los tokens de marca (`--zaris-orange`, `--color-*`, `--prio-*`) NO cambian. Reglas:

- **Persistencia**: `localStorage` clave **`zaris_theme`** (`'dark'` | `'light'`/ausente). El toggle vive SOLO en el dropdown de usuario del shell (`menu.js`), que además propaga el cambio en vivo al documento del iframe.
- **Todo documento del backoffice lee el tema en un script inline de `<head>`, ANTES de los CSS** (evita flash claro): `index.html`, `web-app/index.html`, `frontend/{login,admin_tablas}.html`. **HTML interno nuevo ⇒ copiar ese snippet.** Las páginas públicas del vecino (`alta-vecino.html`, `encuesta.html`) quedan SIEMPRE claras a propósito.
- **No hardcodear superficies claras**: usar tokens. Para overlays semitransparentes sobre mapas/imágenes existe `--surface-overlay` (claro u oscuro según tema — caso Dashboard). Los rgba claros que el shell necesita literales tienen su override en el bloque `[data-theme="dark"]` al final de `menu.css`.
- **Mapas Leaflet**: en dark usar **Esri World Dark Gray Base** (`Canvas/World_Dark_Gray_Base`, misma URL base y `maxNativeZoom` que el light de §4 — CARTO `dark_all` quedó descartado por la API key). **El tema cambia en vivo dentro del iframe** (menú del shell): todo lo que pinta con valores literales (Leaflet, SVG, canvas) lo sigue con `useTemaOscuro()` de `web-app/src/lib/tema.ts`, no leyéndolo una vez al montar. `DashboardMap.tsx` es la referencia (2026-12-10): fondo, contornos (`coloresCapa`), halo de los puntos, sombreado del municipio, y controles y popups oscuros en `DashboardMap.css`. El fondo del contenedor en oscuro tapa la rendija entre imágenes que deja el zoom fraccionario.
- El avatar del topbar usa texto `#26251e` fijo (no `--fg-1`) porque el fondo durazno no cambia entre temas.

### CSS a incluir en todo HTML frontend (vanilla)

La ruta depende de dónde vive el archivo:

```html
<!-- Módulos en frontend/ (un nivel de profundidad): -->
<link rel="stylesheet" href="../design-system/fonts/fonts.css">
<link rel="stylesheet" href="../design-system/colors_and_type.css">
<link rel="stylesheet" href="../design-system/components.css">

<!-- Archivos en la raíz (index.html): -->
<link rel="stylesheet" href="design-system/fonts/fonts.css">
<link rel="stylesheet" href="design-system/colors_and_type.css">
<!-- OJO: el shell raíz (index.html) carga SOLO fonts + tokens, NO components.css.
     Sus componentes (sidebar/topbar/dropdown) se estilan en frontend/css/menu.css.
     Un HTML de MÓDULO nuevo en la raíz que use clases *-zaris del DS sí debe sumar:
     <link rel="stylesheet" href="design-system/components.css"> -->
```

> `welcome.html` fue borrado el 2026-05-13. La home del shell ahora es el módulo Dashboard React, cargado directamente en el iframe. Cualquier referencia legacy a `shellNavigate('frontend/welcome.html')` debe usar `shellNavigate('web-app/dist/index.html#/dashboard')`. Lo mismo aplica al `src` por defecto del iframe.

### CSS del DS que llega al shell React (módulos en `web-app/`)

**Atención:** el shell React **NO carga `design-system/components.css`**. Solo importa los tokens via `web-app/src/styles/tokens.css` (que duplica/espeja las CSS variables de `colors_and_type.css`). Esto significa:

- ✅ Las **CSS variables** `var(--zaris-orange)`, `var(--fg-1)`, `var(--surface-100)`, `var(--font-display)`, etc. funcionan dentro de cualquier módulo React sin importar nada extra.
- ❌ Las **clases `.btn-zaris`, `.card-zaris`, `.menu-card-zaris`, etc. NO estilan nada** dentro de los módulos React. Si las usás, vas a obtener un `<button>` sin estilos.

**Patrón para módulos React:** usar CSS Modules locales (`*.module.css`) con tokens del DS. Mirá `web-app/src/modules/contactos/pages/Overview.module.css` o `web-app/src/modules/dashboard/pages/Overview.module.css` como referencia. Para una landing con tarjetas estilo "menu-card", **NO se puede importar `menu-card.css` del DS** — replicar el estilo localmente (~50 líneas).

> **Si vas a copiar visualmente un componente del DS dentro de un módulo React:** abrí su archivo `design-system/components/<componente>.css`, copiá el bloque que necesitás a tu `.module.css` local, y reemplazá los selectores `.foo-zaris` por nombres locales `.foo`. Toma 2 min, evita el bug silencioso de "¿por qué no aplica?".

> **Alternativa rechazada:** importar `components.css` desde `main.tsx`. Hoy el shell React es un build estático que también vive embebido en iframe — sumar todo el DS al bundle ahorra ~50 LOC repetidas pero pesa más, y obliga a cuidar colisiones con CSS Modules. Hasta que tengamos un módulo React que necesite la mayoría del DS visual, mantener el patrón de "tokens sí, componentes locales".

### Componentes del DS — naming `*-zaris`

| Componente | Clase base | Modificadores |
|---|---|---|
| Botón | `.btn-zaris` | `--primary`, `--accent`, `--ghost`, `--outline`, `--danger`, `--success`, `--pill`, `--pill-active`, `--xs`, `--sm`, `--lg`, `--full`, `--icon` |
| Card | `.card-zaris` | `--elevated`, `--ambient`, `--featured`, `--interactive` + `__header` / `__title` / `__body` / `__footer` |
| Input/Select/Textarea | `.input-zaris`, `.select-zaris`, `.textarea-zaris` | `--error`, `--success` |
| Form layout | `.form-zaris-group`, `.form-zaris-row` | `--2`, `--3`, `--4`, `--1-2`, `--2-1` |
| Label | `.label-zaris` | `--required` |
| Hint/error | `.input-hint-zaris`, `.input-error-zaris` | + `.visible` para mostrar error |
| Checkbox | `.checkbox-zaris` | + `__label` |
| Modal | `.modal-zaris-overlay`, `.modal-zaris` | `--lg`, `--xl` + `__header` / `__title` / `__close` / `__body` / `__footer` |
| Alert | `.alert-zaris` | `--success`, `--error`, `--warning`, `--info` |
| Toast | `.toast-zaris-container`, `.toast-zaris` | `--success`, `--error`, `--warning`, `--info` + `__icon` / `__message` |
| Badge | `.badge-zaris` | `--success`, `--error`, `--warning`, `--info`, `--neutral`, `--sm` |
| Spinner | `.spinner-zaris` | `--sm`, `--lg` |
| Menu card | `.menu-grid-zaris`, `.menu-card-zaris` | + `__icon` / `__title` / `__desc` |
| Section title | `.section-title-zaris` | — |
| Panel expandible | `.panel-expand-zaris` | + `.open` para abrir |
| Search panel celeste (§15) | `.search-panel-zaris` | + `__title` / `__row` / `__input` |
| Search box | `.search-box-zaris` | — |
| Preview row maestros | `.preview-row-zaris` | + `__nombre` / `__meta` / `__estado--activo|inactivo` / `__cta` |
| Listado wrap | `.listado-wrap-zaris`, `.listado-header-zaris`, `.listado-count-zaris` | — |

Las clases con prefijo `.zaris-*` (breadcrumb, body-serif, micro, h1-h4, etc.) siguen viviendo en `colors_and_type.css`. Las nuevas en `components/*.css`.

### Tokens CSS — no inventar variables propias

| Uso | Token | Valor |
|---|---|---|
| Fondo de página | `var(--zaris-cream)` | `#f2f1ed` |
| Sidebar / nav | `var(--surface-300)` | `#ebeae5` |
| Cards, modales | `var(--surface-100)` | `#f7f7f4` |
| Superficie sutil | `var(--surface-400)` | `#e6e5e0` |
| Texto primario | `var(--fg-1)` | `#26251e` |
| Texto secundario | `var(--fg-2)` | `rgba(38,37,30,.7)` |
| Texto terciario | `var(--fg-3)` | `rgba(38,37,30,.55)` |
| Borde sutil | `var(--border-primary)` | `rgba(38,37,30,.1)` |
| Borde medio | `var(--border-medium)` | `rgba(38,37,30,.2)` |
| Acento naranja | `var(--zaris-orange)` | `#f54e00` |
| Error / hover | `var(--color-error)` | `#cf2d56` |
| Tipografía display | `var(--font-display)` | Space Grotesk |
| Tipografía mono | `var(--font-mono)` | JetBrains Mono |

### Layout shell (sidebar + topbar)

- **Grid:** `display: grid; grid-template-columns: 232px 1fr; grid-template-rows: 52px 1fr; height: 100vh`
- **Topbar:** `height: 52px`, `background: rgba(242,241,237,.88)`, `backdrop-filter: blur(12px)`
- **Sidebar:** `width: 232px`, `background: var(--surface-300)`, `border-right: 1px solid var(--border-primary)`

### Logo y marca

- Marca: **única variante** es `design-system/assets/zaris-mark-flat.svg` (`stroke="currentColor"`, sin fondo). En React inyectar inline con `?raw` para heredar color; en HTML vanilla usar SVG inline (`frontend/login.html` es el patrón canónico). Las variantes `zaris-mark.svg`/`-white`/`-inverse`/`zaris-logo.svg` fueron eliminadas el 2026-05-12 porque no se usaban — cualquier color se logra con CSS sobre el `flat`. Ver `design-system/assets/BRAND-USAGE.md`.
- **Prohibido:** emoji en la UI del producto.

## 14. Shell del producto — iframe único, sidebar y topbar exclusivos del shell

El shell del producto (`index.html` raíz) carga TODOS los módulos dentro de un `<iframe id="module-frame">`. El sidebar y el topbar siempre permanecen visibles y son responsabilidad EXCLUSIVA del shell. **Esta regla aplica por igual a módulos vanilla y a módulos React** — no hay excepciones.

### Regla universal: ocultar navegación propia cuando `window.self !== window.top`

Si el módulo (de cualquier stack) tiene su propio header, sidebar o topbar interno, **debe** ocultarlos al detectar que corre en iframe. Garantiza que el usuario nunca ve doble navegación.

**Módulos vanilla** — agregar en `<head>` del HTML, **antes** de los CSS:

```html
<!-- Sin sidebar propio (mayoría): -->
<script>if (window.self !== window.top) { var s = document.createElement('style'); s.textContent = '.z-header{display:none!important}'; document.head.appendChild(s); }</script>

<!-- CON sidebar interno que SÍ debe verse en iframe (ej. admin_tablas.html — selector de tablas): -->
<script>
if (window.self !== window.top) {
  // Solo ocultamos el header interno. El sidebar interno se mantiene porque
  // es el UNICO selector para cambiar de tabla. Reajustamos top/height del
  // sidebar porque su offset asumía que el header propio ocupaba 64px.
  var st = document.createElement('style');
  st.textContent = '.z-header{display:none!important}'
                 + '.layout{min-height:100vh!important}'
                 + '.sidebar{top:0!important;height:100vh!important}';
  document.head.appendChild(st);
}
</script>
```

**Excepción: doble sidebar permitido cuando el módulo tiene MUCHOS sub-items.** El shell vanilla muestra los módulos (sidebar plano `.nav-flat`); el módulo interno (admin_tablas) muestra el selector de sub-recursos (17 tablas agrupadas). Es feo si el sidebar interno tiene 1-3 items (poner tabs en lugar), pero válido cuando son 10+.

**Módulos React (shell React contenedor)** — el `AppShell` (`web-app/src/app/AppShell.tsx`) detecta el iframe al montar y renderiza solo `<Outlet>` + `<Notifications>`, sin sidebar/topbar/CommandMenu:

```ts
const isEmbedded = typeof window !== 'undefined' && window.self !== window.top
// ...
if (isEmbedded) {
  return (
    <main className={s.embeddedContent}>
      <Outlet />
      <Notifications />
    </main>
  )
}
// modo standalone (solo dev local en localhost:5173): renderiza sidebar+topbar+contenido
```

**Regla operativa al pensar un nuevo componente:** si pensaste "esto va al topbar/sidebar del shell React", PARÁ. Si va a vivir embebido, el topbar/sidebar son del shell vanilla. El componente va a `index.html` y `frontend/css/menu.css`. El shell React solo lo replica para que el módulo se vea coherente en `localhost:5173` durante desarrollo.

### Navegar entre módulos desde dentro del iframe

```js
// Desde un módulo vanilla:
(window.parent.shellNavigate || function(){ window.location='../index.html'; })('frontend/mi-modulo.html');

// Desde un módulo React (TypeScript):
declare global { interface Window { shellNavigate?: (url: string) => void } }
window.parent?.shellNavigate?.('frontend/mi-otro-modulo.html')
```

Usar este patrón en breadcrumbs, botones "← Inicio" y cualquier enlace inter-módulo. Nunca usar `window.location.href` directo — rompe el shell.

**Cambios sin guardar (2026-12-11):** el menú lateral y `shellNavigate` cambian el `#` del iframe desde afuera, y `useBlocker` de React Router no puede frenar ese salto. Un módulo con un formulario sin guardar publica en su documento `window.zarisConfirmarSalida(seguir)` mientras haya cambios (y la borra al guardar o al desmontar): el shell (`_salirDelModulo` de `menu.js`) la llama antes de cambiar el iframe, el módulo muestra su propia confirmación y llama a `seguir` solo si la persona acepta. Las salidas internas del módulo siguen con `useBlocker`. Referencia: `web-app/src/modules/noticias/views/FormView.tsx`. Desde 2026-12-05 `shellNavigate` también marca en el menú lateral el ítem del módulo de destino (`_marcarItemDe` de `menu.js`, el mismo criterio que los links profundos): un salto como «Abrir» desde Interacciones deja marcado Reclamos, Trámites o Emergencias. Si se edita `menu.js`, bumpear su `?v=` en `index.html`.

### Guard de sesión del shell — DEBE ir en `<head>`, ANTES del iframe

El shell `index.html` redirige a `frontend/login.html` si no hay `zaris_session` en localStorage. El script **DEBE ejecutarse en `<head>` antes de que el navegador empiece a cargar el `<iframe>`**, no al final del body. Si va abajo, el iframe arranca primero, el bundle React monta sin sesión, hace requests al backend, recibe 401, y el handler de 401 redirige el iframe — en producción bajo `/zaris-zge/` ese redirect termina en `cesarzeta.github.io/login` → **404 de GitHub Pages dentro del iframe** mientras el shell padre se ve OK.

Patrón obligatorio en `index.html`:
```html
<head>
  <!-- ... CSS, lucide, etc ... -->

  <!-- Guard de sesion — DEBE ir antes del iframe para que nunca monte sin sesion -->
  <script>
    if (!localStorage.getItem('zaris_session')) {
      window.location.replace('frontend/login.html');
    }
  </script>
</head>
```

**Links profundos al shell (links de mails, 2026-10-22).** El shell abre en el iframe el destino que trae la URL: `/#/<ruta React>` (lo que arman los mails con `APP_BASE_URL`, p. ej. `/#/tramites/<numero>`, `/#/reclamos/<id>`, `/#/emergencias/evento/<id>`) o `?modulo=<ruta>`. El mismo `<script>` del guard lo guarda en `sessionStorage['zaris_destino']` **antes** del redirect al login, así sobrevive al login; `menu.js` lo valida con su whitelist, lo abre y marca el ítem del sidebar. Con el token vencido el destino NO se borra (el módulo da 401 → login → vuelve al shell y recién ahí se abre). Un link abierto en la misma pestaña del shell solo cambia el hash: lo toma el listener `hashchange`. Un mail nuevo con link al backoffice ⇒ usar una de esas dos formas, nunca la URL del bundle (`web-app/dist/...`) directa.

### Guard vanilla en iframe
Si un módulo vanilla quiere doblar el check (defensa en profundidad por si alguien abre el HTML standalone), patrón estándar:
```js
if (!localStorage.getItem('zaris_session')) {
    if (window.self !== window.top) {
        window.parent.location.href = '../index.html';
    } else {
        window.location.href = '../index.html';
    }
}
```
El shell `index.html` detecta que no hay sesión y redirige a `frontend/login.html`.

### Manejo de 401 en módulos vanilla

Cuando un fetch devuelve 401 (token expirado o inválido), el módulo debe limpiar la sesión y redirigir. Patrón estándar con `_handleUnauth()`:

```js
function _handleUnauth() {
  localStorage.removeItem('zaris_session');
  if (window.self !== window.top) {
    window.parent.location.href = '../index.html';
  } else {
    window.location.href = '../index.html';
  }
}

// En cada fetch protegido:
const res = await fetch(url, { headers: _authHeaders() });
if (res.status === 401) { _handleUnauth(); return; }
if (!res.ok) throw new Error(`HTTP ${res.status}`);
```

**Implementado en:** `admin_tablas.html` (todas las llamadas a la API).

### Sidebar plano — `.nav-flat` (estilo shell React)

Desde 2026-05-12 jornada 4, el sidebar del shell vanilla (`index.html`) usa diseño **plano de 1 nivel** con icono + label, sin acordeones. Reemplaza la versión anterior `.nav__group/.nav__panel/.nav__sub` con 3 niveles colapsables. Clona el estilo del `Sidebar.tsx` del shell React.

**Estructura:**

```html
<aside class="sidebar" aria-label="Menú principal">
  <nav class="nav-flat" id="nav" aria-label="Navegación principal">
    <a class="nav-flat__item" href="web-app/dist/index.html#/reclamos" data-modulo="reclamos">
      <svg class="nav-flat__icon" viewBox="0 0 24 24" ...>...</svg>
      <span>reclamos</span>
    </a>
    <!-- Item que cubre múltiples permisos: ver §30 data-modulo-fallback -->
    <a class="nav-flat__item" href="..." data-modulo="ot_supervisor" data-modulo-fallback="ot_agente,ot_auditoria">
      <svg ...>...</svg><span>OT</span>
    </a>
  </nav>
  <footer class="sidebar__foot">zaris-zge · v0.1</footer>
</aside>
```

**Reglas:**
- 1 item por módulo (no acordeones). Si un módulo necesita sub-vistas (OT con 3 mesas, Agenda con 4 vistas), las tabs internas del módulo manejan eso.
- **Iconos SVG inline** copiados de Lucide (`stroke-width="1.5"`, `currentColor`). NO cargar Lucide UMD via `<script>` — suma 200KB+ al shell.
- Estado activo: borde naranja a la izquierda (`box-shadow: inset 3px 0 0 var(--zaris-orange)`) + fondo `var(--surface-400)`.
- Si un módulo grande necesita un selector de sub-recursos (ej: admin_tablas con 17 tablas), ese módulo expone su PROPIO sidebar interno cuando corre en iframe. Doble sidebar permitido — ver "Excepción" arriba.

**CSS:** `frontend/css/menu.css` bloque `.nav-flat*`. Las clases legacy `.nav__group/.nav__panel/.nav__sub` quedan en el archivo sin uso (deuda cosmética, no urgente).

**JS:** `frontend/js/menu.js` selecciona ambos (`.nav-flat__item, .nav__link`) por compat retro.

### Topbar — layout (izquierda · derecha) + Statusbar inferior

Desde 2026-05-13 el topbar tiene bloques fijos; desde 2026-06-12 hay además una **statusbar inferior** (espejo del topbar al pie, fila 3 del grid `52px 1fr 30px`). **El shell NUNCA scrollea**: `menu.css` resetea `html, body { margin:0; overflow:hidden }` (el margin default de 8px del body corría el grid 100vh y la statusbar caía bajo el borde — fix 2026-06-12; scrollean solo los módulos dentro del iframe):

| Barra · Posición | Contenido | IDs/clases |
|---|---|---|
| **Topbar · Izquierda** | `ZARIS` (logo+wordmark, link a inicio) · "GESTIÓN ESTADO" (hardcoded, NO editable) · separador vertical · logo municipio (opcional, `<img>` hidden si no hay URL) · nombre municipio · **selector «Operando en»** (solo el super administrador, IT-01 F3: municipios activos, arranca en el de `direccion_base`, cada elección va a `POST /super/seleccion` y recarga el módulo; clave `localStorage` `zaris_municipio_activo`, que leen `web-app/src/lib/municipioActivo.ts` y `admin_tablas.html` para mandar `X-Municipio`) | `.brand` `.brand__name` `.brand__app` `.topbar__sep` `.muni` `#topbar-muni-logo` `#topbar-muni-nombre` `#topbar-municipio` |
| **Topbar · Derecha** | Campana de notificaciones (cada ítem con botón ✓ que marca leída sin navegar + «Marcar todas como leídas» en el header, deshabilitado sin pendientes — 2026-10-20) · contexto de usuario en 2 líneas ("Nombre · Rol" + "Cargo: X · Gestión"; tooltip con secretaría, gestión y equipos — `cargo_nombre`/`subarea_nombre`/`area_nombre`/`equipos` de login/me) · avatar (foto `usuarios.foto_url` mig 88, o iniciales) · dropdown usuario (ver abajo) | `.topbar__bell` `.topbar__context-cargo` `.topbar__avatar` `.user-menu` |
| **Statusbar · Izquierda** | Estado del servidor: dot gris/verde/rojo + label ("Servidor operativo" / "Sin conexión…"), ping `GET /api/health` cada 60s + al volver de background | `.statusbar__api` `#statusbar-api` `#statusbar-api-label` |
| **Statusbar · Centro** | Fecha+hora "mar 13 may, 14:32", refresca cada 30s (**movida desde el centro del topbar**) | `.statusbar__clock` `#statusbar-clock` |
| **Statusbar · Derecha** | Versión de la publicación (`zaris-zge · v2026.11.19.1544`): la escribe el build en `frontend/js/version.js` (en el repo dice `dev`), nunca a mano. Con `/version.json` distinto, `menu.js` muestra el aviso «Actualizar» (no recarga sola) | `.statusbar__version` `#statusbar-version` |

La statusbar está pensada para crecer con más indicadores de estado (contenido a definir). **Los labels del sidebar van con mayúscula inicial** ("Reclamos", "Trámites" — pedido del usuario 2026-06-12); no hay `text-transform`, la capitalización vive en el HTML.

**"GESTIÓN ESTADO" es interno del producto.** Vive hardcoded en el HTML como `<span class="brand__app">GESTIÓN ESTADO</span>`. NO se puede editar desde UI ni se persiste en DB. Backend lo expone en `GET /api/v1/config/identidad` solo por compat con el shell vanilla. Si en el futuro alguien tiene que cambiar el nombre del producto, edita `index.html` y `backend/app/api/routes/config_identidad.py` (constante `APP_NOMBRE`).

**El nombre y logo del municipio SÍ son editables** desde el módulo Config → Identidad (ver §21 para las claves y §32 Quirk 13 para el flujo de upload). `menu.js` los carga al boot llamando a `GET /api/v1/config/identidad` (público).

**Cache-bust `?v=`:** los assets del shell (`menu.css`, `menu.js`) se cargan con `?v=YYYY-MM-DDx`. Bumpear ese sufijo cuando los edites o el navegador puede servir la versión vieja por días. Aplica también a JS/CSS de cualquier módulo vanilla.

### Topbar — menú de usuario (foto · modo oscuro · guías · logout)

El topbar del shell (`index.html`) tiene un dropdown al hacer clic en el nombre/avatar (rediseñado 2026-06-12):
- **Header**: avatar grande (foto o iniciales) + nombre completo + rol + "Cargo: X" (si el agente vinculado tiene cargo) + en letra chica secretaría, "Gestión: X" y "Equipo(s): X" (2026-10-20; la misma info en «Mi perfil» y en la app de agentes). **Clickeable: lleva a «Mi perfil»** (2026-09-26).
- **Mi perfil** (primer ítem, 2026-09-26): `shellNavigate('web-app/dist/index.html#/perfil')` — vista React con cabecera (foto/nombre/rol/cargo/gestión), tarjeta «App de agentes» (QR ≥ 200 px + link + «Copiar link» + pasos de instalación Android/iPhone; la URL viene de `GET /config/identidad.app_agentes_url` = `settings.APP_AGENTES_FRONTEND_URL`, env var en Railway). **Canales de instalación (decisión de César 2026-09-27): el funcionario instala la app de agentes desde «Mi perfil»; el vecino instala la del vecino desde su perfil en el portal del vecino (`zaris-vecinos` → Configuración), NO desde ZARIS** — la tarjeta del vecino que hubo acá hasta esa fecha se quitó, cambio **voluntario** de clave (`POST /auth/cambiar-password`, **fetch directo y NO `api.post`**: el helper trata todo 401 como sesión vencida y acá 401 = «la actual no coincide») y «Módulos a los que accedés» (solo lectura). **El shell escucha el evento `storage` de `zaris_session`** (`menu.js`) y re-renderiza topbar/dropdown cuando el iframe refresca la sesión (foto nueva sin recargar) — no es un canal iframe→shell nuevo, es el storage compartido §29.
- **Cambiar foto…**: file picker PNG/JPG ≤2MB → `POST /auth/me/foto-upload-url` (URL firmada, bucket público `config-assets`, paths `m{id_municipio}/usuarios/{id}/avatar-{uuid}.{ext}`; el super, sin municipio, en `global/usuarios/…`; las fotos viejas sin carpeta siguen valiendo) → PUT del binario directo a Storage → `PUT /auth/me/foto` persiste `usuarios.foto_url` (mig 88). Mismo flujo que el logo del municipio (§26). El feedback (Subiendo…/Foto actualizada/error) se muestra en el label del propio botón.
- **Modo oscuro**: toggle con switch — ver "Modo oscuro" en §13.
- **Ayuda**: abre el panel de la base de conocimiento (§36), igual que la lupa de la barra superior (`#topbar-ayuda`, a la izquierda de la campana).
- **Acerca de ZARIS** (2026-11-19): modal con la versión del sitio y la del servidor (`/api/health`), «© ZARIS. Todos los derechos reservados.» y el enlace a `zaris.com.ar` (texto aprobado por César). Las dos apps tienen el mismo texto en su «Acerca de».
- **Cerrar sesión**: `localStorage.removeItem('zaris_session')` + redirect a `frontend/login.html`.
- **Cierre por inactividad (10 min, `menu.js`): la inactividad es de toda la aplicación, no de cada pestaña.** Las pestañas comparten la sesión, así que cada una anota su actividad en `localStorage['zaris_ultima_actividad']` y, al vencer su temporizador, mira la de todas antes de cerrar; y si la sesión se borra en cualquier documento, las otras pestañas del shell van al login (evento `storage`). Contándola por pestaña, la que nadie miraba cerraba la sesión de la que estaba en uso, sin ningún 401 (2026-12-10).
- CSS en `frontend/css/menu.css` bajo `.user-menu*`; lógica en `frontend/js/menu.js` (`_renderUserUI()` re-renderiza topbar+dropdown tras subir foto; el refresh contra `/me` también se dispara si la sesión vieja no trae `cargo_nombre`).

IDs relevantes: `#user-menu-trigger`, `#user-menu-dropdown`, `#btn-perfil`, `#btn-logout`, `#btn-foto`, `#input-foto`, `#btn-theme`, `#theme-switch`, `#btn-ayuda`, `#topbar-ayuda`, `#topbar-avatar`, `#topbar-context`, `#user-menu-info`.

### Login vanilla
El shell redirige a `frontend/login.html` si no hay `zaris_session` en localStorage.  
Credenciales dev: email `<username>@municipio.gob.ar`, password `123456` (generadas con `seed_auth.py`).

## 15. Admin Tablas — CRUD Genérico de Maestros

`frontend/admin_tablas.html` es el módulo genérico para todas las tablas de configuración. Se activa via `?tabla=<nombre>` en la URL.

> **Cuerpo del módulo movido a la skill `modulo-admin-tablas`** (`.claude/skills/modulo-admin-tablas/SKILL.md`), que carga on-demand. El procedimiento "Agregar una tabla nueva" (`TABLE_CONFIG` + sidebar + `SCHEMAS` + shell), las tablas configuradas, el READ-ONLY de `usuarios` y los forms INLINE de `agentes`/`equipos` (`tipo_grupo`, horario, integrantes) viven ahí. Ancla §15 conservada para las refs cruzadas. **El "Estándar visual obligatorio — panel de búsqueda" de abajo es transversal y QUEDA acá** (aplica a TODO frontend de tabla maestra, no solo admin_tablas).

### Estándar visual obligatorio — panel de búsqueda

Todo frontend de tabla maestro (admin_tablas y módulos independientes como usuarios) **debe** incluir el panel celeste de búsqueda como primer elemento visible después del título:

```html
<div class="search-panel">
  <div class="search-panel__title">Buscar {Entidad} existente</div>
  <div class="search-panel__row">
    <input class="search-panel__input" placeholder="Ingresá nombre o descripción..." ...>
    <button class="btn-primary">Buscar</button>
    <button class="btn-primary">+ Nuevo</button>
    <button class="btn-outline">Listado</button>
  </div>
</div>
```

Debajo del panel van los últimos registros ingresados (vista previa). El patrón está implementado en `admin_tablas.html` (`renderVistaPrevia`) y, en React, en `web-app/src/modules/usuarios/views/MaestroView.tsx`. **No** usar solo botones sueltos — siempre agrupar en el panel celeste.

## 17. Slash Commands del Proyecto

Comandos disponibles en `.claude/commands/` — invocar con `/nombre`:

| Comando | Descripción |
|---|---|
| `/deploy-railway` | Commit + push + polling health check Railway |
| `/check-api-health` | Verifica todos los endpoints críticos en prod |
| `/run-migration` | Aplica SQL pendiente en local o Supabase prod |
| `/seed-table` | Inserta datos demo en tablas vacías (idempotente) |
| `/audit-shell` | Verifica nav__links, guards, patrones iframe y SCHEMAS |
| `/push-and-verify` | Ciclo completo: commit → push → deploy → verificación |
| `/verify-prod-schema` | Preflight: chequea que tablas/columnas existan en prod antes de codear |
| `/qa-report-template` | Convención y plantilla para reportes QA (`reporte_pruebas_<bloque>_YYYY-MM-DD.md` en raíz) |
| `/migrate-vanilla-to-react` | Receta de 10 pasos para migrar un módulo vanilla a React embebido. Validada con Agenda + Ciudadanos. |
| `/backup-prod` | Dump completo de la DB de prod (Supabase Free sin backups automáticos) a `backups/*.sql` local |

### Scripts de mantenimiento

| Script | Uso |
|---|---|
| `backend/seed_auth.py` | Aplica migración 11 (email en usuarios) + setea passwords `123456` |
| `backend/seed_demo.py` | Seed local — tablas vacías contra `http://127.0.0.1:8000` |
| `backend/seed_prod.py` | Seed prod — tablas vacías contra Railway (confirmar antes de usar) |
| `backend/seed_reclamos_prod.py` | Inserta 20 reclamos demo en prod; detecta automáticamente si el constraint de estado usa tildes |
| `backend/seed_geo_argentina.py` | Carga provincias / partidos / localidades AR (idempotente vía UPSERT) — usar tras migración 22 |
| `backend/seed_demo_bi.py` | Datos demo de los tableros BI en LOCAL, mes a mes: reclamos (`services/demo_datos.py`) y atención (`services/demo_atencion.py`: turnos/colero/Guardia/eventos) y trámites (`services/demo_tramites.py`), con cierres 60-85 % dentro del SLA por mes (`services/demo_sla.py`, 2026-10-21), `--modulos reclamos,atencion,tramites` `--semilla`. En prod NO se usa: `POST /api/v1/demo/poblar` (cron DIARIO del workflow `demo-datos.yml` desde 2026-10-21: genera hasta ayer y saltea los días ya generados; `modo=cerrar_atraso` cierra lo viejo abierto, con dry-run) por chunks ≤ 45 días — desde 2026-09-22 responde **202** y el workflow hace polling de `GET /demo/poblar/{id_corrida}` porque el edge de Railway corta toda respuesta a los ~300 s (skill `modulo-bi`) |

## 18. Módulo Reclamos

> **Movido a la skill `modulo-reclamos`** (`.claude/skills/modulo-reclamos/SKILL.md`), que carga on-demand junto con §22 y §26 (mismo módulo). Tablas y triggers, CHECK constraints, FSM de estados (grafo + cierre directo sin OT + guard de subárea), endpoints de reclamos/OT/adjuntos, configuración general y el patrón XSS BUC viven ahí. Ancla §18 conservada para las refs cruzadas.

## 19. Patrón de Baja Lógica — API y Frontend

### Backend
Endpoint estándar de soft-delete (implementado para `usuarios`, `ciudadanos`, `empresas`):
```
PUT /api/v1/buc/{entidad}/{id}/estado?activo=false   → dar de baja
PUT /api/v1/buc/{entidad}/{id}/estado?activo=true    → reactivar
```
Nunca DELETE físico. El endpoint devuelve el objeto con `activo` actualizado.

### Frontend vanilla
En el bloque de resultado de búsqueda (`#result-actions`), agregar botón de baja:
```html
<button class="z-btn z-btn--sm z-btn--danger" id="btn-baja-encontrado" style="display:none;">
    Dar de baja
</button>
```
Mostrarlo en `mostrarResultadoUnico()` y conectarlo a una función `darBaja{Entidad}()` que llame al endpoint con `method: 'PUT'`.

## 20. Modelos SQLAlchemy — Stubs para Tablas sin Modelo Propio

SQLAlchemy valida en startup que toda tabla referenciada en un `ForeignKey()` exista en su metadata. Si una tabla vive en la DB pero no tiene modelo Python, la app crashea con `NoReferencedTableError`.

**Regla:** toda tabla referenciada por FK en un modelo debe tener al menos un stub en Python.

Los stubs actuales están al inicio de `backend/app/models/reclamos.py`:

```python
class Agente(Base):
    __tablename__ = "agentes"
    __table_args__ = {"extend_existing": True}
    id_agente = Column(Integer, primary_key=True, autoincrement=True)

class Area(Base):
    __tablename__ = "area"
    __table_args__ = {"extend_existing": True}
    id_area = Column(Integer, primary_key=True, autoincrement=True)

class Subarea(Base):
    __tablename__ = "subarea"
    __table_args__ = {"extend_existing": True}
    id_subarea = Column(Integer, primary_key=True, autoincrement=True)

class Equipo(Base):
    __tablename__ = "equipos"
    __table_args__ = {"extend_existing": True}
    id_equipo = Column(Integer, primary_key=True, autoincrement=True)
```

**Cuándo agregar un stub:** al crear un modelo con `ForeignKey("tabla_sin_modelo.id_campo")`, agregar el stub correspondiente en el mismo archivo antes de usarlo. `extend_existing=True` evita conflictos si la tabla ya fue declarada en otro modelo.

## 21. Estado de Migraciones en Prod (Supabase)

> **El detalle histórico de cada migración (qué hace, cuándo se aplicó, snapshots de backup) vive en [`HISTORIAL_MIGRACIONES.md`](HISTORIAL_MIGRACIONES.md)** (raíz del repo). Acá queda solo el resumen vigente. **No confiar en esta doc como fuente de verdad** — antes de codear algo schema-dependent, verificar el estado real con `execute_sql` (regla §24).

**Estado general:** migraciones 20-107b aplicadas en local Y prod (Supabase) sin divergencia conocida (95 = anti-carrera turnos/reservas; 96 = renovación de credenciales `password_actualizada_en`; 97 = alerta de pánico `es_panico`; 98+98b = encuestas de Entradas — todas 2026-07-18; 99 = bandeja de avisos del vecino `ciudadano_aviso`; 100 = `ciudadanos.telefono` a VARCHAR(15) en prod, drift cazado; 101+101b = ciclo de vida del trámite hacia el vecino (SLA, `espera_iniciador`, desistimiento, encuestas de trámites); 102 = foto de perfil del vecino `ciudadanos.foto_path` — las cuatro 2026-08-30; 103 = ubicación de atención en prestaciones/turnos, 2026-09-01; 104 = `tipo_tramite.id_subarea` (gestión responsable del tipo) + área 1 renombrada a «Secretaría de Gobierno», 2026-09-06). La numeración 51 está duplicada (`51_notificaciones.sql` + `51_tramites_tipo_dato_direccion.sql`, ambas aplicadas) — 104 = `tipo_tramite.id_subarea`; 105 = ciclo de llamado + colero de Turnos, 2026-09-06) — 106 + 106b = Guardia (`emergencia_atencion`, tipos `DERIVACION_GUARDIA`/`ATENCION_GUARDIA` en el CHECK del log; seed de subárea "Emergencias" bajo Secretaría de Salud + espacio "Guardia" + clave `id_espacio_guardia`), 2026-09-06 — 107 + 107b = historia clínica F5 (log de accesos `historia_clinica_acceso` append-only + clave `id_area_salud` por nombre del área activa "Secretaría de Salud", 56 local / 57 prod), 2026-09-13 — **108 = `usuario_push_subscription` (Web Push de usuarios internos para la App de agentes `zaris-agentes`, 2026-09-26; router `/api/v1/auth/push/*` + hook `notificar_ot_asignada`) — 109 = toda prestación de atención de la gestión Salud con `registra_atencion=true` (solo datos, 2026-10-10; la regla vive en `turnos.py::_registra_atencion_efectivo`) — 110 = `ciudadanos.es_funcionario` + `usuarios.id_ciudadano` (UNIQUE parcial) + backfill por email (1 fila en prod): circuito de alta de cuentas ZARIS desde la ficha del ciudadano (`POST /buc/ciudadanos/{id}/cuenta-zaris`, `services/cuenta_zaris.py`, 2026-10-12; plan en `planes/PLAN_CUENTAS_FUNCIONARIO.md`, reglas en la skill `modulo-usuarios`) — 111 = clave `geo_limite_geojson` (contorno del municipio demo San Andrés = Vicente López + San Isidro; solo datos, 2026-10-19; mapa del inicio + generador demo) — 112 = auditoría de reclamos POSTERIOR al cierre (estado «Auditado», columnas de auditoría en `reclamos`, `observada` en el CHECK de OT, #36 de prod pasado a Resuelto; 2026-10-20; reglas en la skill `modulo-reclamos`) — 113 = módulo `agentes_gestion` (min nivel 2: el supervisor entra a Maestros → Agentes de su gestión; solo datos, 2026-10-20; reglas en las skills `modulo-admin-tablas` y `modulo-usuarios`) — 114 = autoasignación de reclamos por gestión (`subarea.asignacion_automatica`, `ordenes_trabajo.id_supervisor_asigna` nullable + `asignacion_automatica`; 2026-10-20; reglas en la skill `modulo-ot`) — 115 = baja de la subárea «Emergencia Climática»: sus 22 tipos de reclamo a Arbolado/Pluviales/Alumbrado/Mant. general/Luminaria - interno/Obras Particulares/Punto Seguro y sus 2 agentes a Arbolado (solo datos, por nombre, 2026-10-21; backup `_backup_emergencia_climatica_2026_10_21` en prod) — 116 = coherencia usuario ↔ agente: `usuarios.id_subarea` ← la del agente (75 en prod) y `agentes.email` ← el de la cuenta para quien no tiene ficha (91), + baja de 3 tipos «Tipo Reclamo Test QA» sin reclamos (solo datos, 2026-10-21; backup `_backup_coherencia_2026_10_21`) — 117 = `reclamos.resolucion` (texto de resolución que ve el vecino; tomar/resolver desde Reclamos, 2026-10-21; reglas en la skill `modulo-reclamos`) — 118 = ficha DEMO en la BUC para los 91 funcionarios sin ficha (DNI en el rango reservado 99.000.000 + id_agente, CUIL válido, sexo OTROS; usuario vinculado y agente sincronizado desde la ficha; solo datos, 2026-10-21; backup `_backup_fichas_funcionarios_2026_10_21`; desde 2026-10-22 esas fichas no reciben cuenta de App Vecinos por ninguna vía, `es_ficha_demo` en `services/cuenta_vecino.py`) — 119 = FK `usuarios.id_subarea`/`agentes.id_subarea` → `subarea` + `idx_agentes_subarea` (drift: existían solo en local; 2026-10-22) — 120 + 120b = SLA de los tipos de reclamo en minutos (`tipo_reclamo.sla_minutos` es la fuente; `sla_dias` lo deriva el trigger `trg_tipo_reclamo_sla_sync` y queda solo por compatibilidad, no escribirlo; vencimiento y % del BI exactos en minutos, días corridos; 2026-10-23) — 121 + 121b = asignación automática GENERAL del municipio (clave `reclamos_asignacion_automatica`, Configuración → Sistema) + excepción por gestión `subarea.asignacion_manual` («Asigna a mano»); desde el 2026-10-23 asignan solas las 18 gestiones con agentes de nivel Gestión (reglas en las skills `modulo-ot` y `modulo-reclamos`) — 122 = borra `subarea.asignacion_automatica` y `tipo_reclamo.duracion_estimada_min` (sin uso), aplicada en local y en prod (en prod, por César desde el SQL Editor de Supabase: el permiso del MCP rechaza `DROP`, 2026-10-23) — 123 = `tipo_accion` aprobar/rechazar en las transiciones finales de los trámites, para que el cierre selle el resultado, avise al vecino y dispare la encuesta (solo datos, 2026-10-23; reglas en la skill `modulo-tramites`) — 124 = lo mismo en las 8 decisiones intermedias, para colorear los botones del agente (solo datos, 2026-10-23) — 125 + 125b + 125c + 125d + 126 = **IT-01 multi-municipio** (F1: `municipio_tabla_clase`, `id_municipio` NOT NULL + FK en catálogo/operativo, únicos por municipio, numeración `REC-<codigo_corto>-…`, FK compuestas; F2: sin DEFAULT de municipio y trigger de compatibilidad inerte) — 125-126 aplicadas en local (2026-10-24) y en prod (corte del 2026-10-25 por MCP, de a una: 125-125d antes del deploy del código, 126 después; todos volvieron a ingresar) — 127 + 127b = **IT-01 F3, super administrador**:
  - 127: CHECK de nivel 0-5 en `usuarios` y en `modulos`; `usuarios.id_municipio` nullable con `ck_usuarios_municipio_nivel`, que solo deja el municipio vacío al nivel 0. Lleva DROP: en prod la corre César en el SQL Editor.
  - 127b: `super_admin_acceso`, append-only, clase `mixta`; módulo `municipios` (min 0); `password_renovacion_dias` pasa a global.
  - 127c: trigger `configuracion_general_clave_global`: una fila de un municipio no puede tener la clave de un parámetro global (leer_config la priorizaría y lo anularía). La API responde 422 antes (`admin_tablas._rechazar_clave_global`). Sin DROP, por MCP, después de la 127b.
  - Estado: 127 y 127b aplicadas en local el 2026-10-25, la 127c el 2026-10-26; **en prod, las tres el 2026-10-26** (corte de F3: la 127 por César en el SQL Editor, 127b y 127c por MCP). Reglas en §1/§3 y en [`planes/PLAN_MULTI_MUNICIPIO_F3.md`](planes/PLAN_MULTI_MUNICIPIO_F3.md). **La 125c no se re-aplica después de la 127.**
  — 128 + 128b = **IT-01 F3b, segundo factor**:
  - 128: CHECK de `super_admin_acceso.accion` con `segundo_factor`. Lleva DROP: en prod la corre César en el SQL Editor.
  - 128b: `usuarios.sesiones_validas_desde` y las tablas `usuario_segundo_factor` (secreto cifrado, bloqueo, habilitación), `usuario_codigo_emergencia` (bcrypt) y `usuario_segundo_factor_evento` (append-only), las tres `mixta`.
  - Estado: aplicadas en local y **en prod el 2026-10-26** (corte de F3b: la 128 por César en el SQL Editor, la 128b por MCP). Plan en [`planes/PLAN_MULTI_MUNICIPIO_F3B.md`](planes/PLAN_MULTI_MUNICIPIO_F3B.md).
— 129 + 129b = **IT-01, lote de limpieza**, en local y en prod el 2026-10-26: la 129 (MCP) suma el único del username de las cuentas sin municipio; la 129b (César, SQL Editor) borra los 13 únicos globales viejos (quedan los `uqmun_*`: el mismo DNI, CUIT o clave de configuración puede estar en dos municipios), las tablas `legado` y el `id_municipio` de las tablas `global`. Detalle en el historial.
— 130 + 130b + 130c = **IT-01 F4+F5, alta de municipios** (estado del municipio, `paises`, `municipio_modulo`, áreas fijas `area.es_sistema`, `grupo` en `municipio_tabla_clase`, `usuario_invitacion`, `municipio_tarea`, claves `id_nacionalidad_defecto`/`id_tipo_representacion_defecto`): **aplicadas en local y en prod el 2026-10-27, en el corte B** (la 130 la corrió César en el SQL Editor; 130b y 130c por MCP), con el bucket privado `exportaciones` en Supabase. — 131 = código corto de 4 letras para los municipios nuevos (`codigo_corto` VARCHAR(4); San Andrés conserva SAN), números de reclamo/OT/emergencia a VARCHAR(24) y un municipio vigente por partido (`uq_municipios_partido_vigente`): local y prod el 2026-10-27, por MCP.
— 132 + 132b = catálogo de gobiernos locales: `partidos` con los 2.082 de Georef (`codigo_georef`, `categoria`, `nombre_completo`) y `provincias.codigo_georef`; la 132b la genera `tools/georef_catalogo.py` desde la instantánea versionada en `backend/data/`. Local y prod el 2026-10-28 (la 132 por MCP; la 132b, de 327 KB, por conexión directa; backups `_backup_{partidos,localidades,provincias}_2026_10_28`).
— 133 + 133b = referencias que cruzaban de municipio (cazadas en la prueba de cierre de F4+F5): en prod nunca existieron las FK de `tipo_reclamo.id_subarea` y `subarea.id_area` (en local sí), y el clonador copió el modelo y el Municipio de Prueba con sus gestiones y tipos colgando de San Andrés. La 133 los reapunta por nombre; la 133b crea esas FK más `agentes.id_cargo` y `equipos.id_subarea`, simples y compuestas. Local (sin cambios) y prod el 2026-10-30, por MCP; backups `_backup_cruces_{subarea,tipo_reclamo}_2026_10_30`.
— 134 = ids de gestiones guardados DENTRO de los JSON de las transiciones de trámites (`destino_automatico_jsonb`, `quien_puede_jsonb`) que apuntaban a San Andrés en el modelo y el Municipio de Prueba (el clonador copia los JSON tal cual): reapuntados por nombre; local y prod el 2026-11-02, por MCP; backup `_backup_cruces_transicion_2026_11_02`.
— 135 = las plantillas de encuestas pasan al grupo `configuracion`: el vaciado no las toca (solo datos; local y prod el 2026-11-03, por MCP).
— 136 = encuestas con todas las ramas en los cuatro circuitos, con los mismos valores de respuesta (solo datos, modelo y San Andrés; local y prod el 2026-11-06, por MCP).
— 137 = opciones de 6 campos de trámites de `{"opciones": […]}` a `[{valor, etiqueta}]`, el formato del validador (solo datos, todos los municipios; local y prod el 2026-11-06, por MCP; backup `_backup_tramite_campo_opciones_2026_11_06`).
— 138 = segunda barrera por municipio (IT-01 F6): permisos de `zaris_app` y políticas `barrera_*` desde `municipio_tabla_clase`. Local y prod el 2026-11-20; en prod la corrió César en el SQL Editor (lleva `DROP POLICY IF EXISTS`), y desde ese día prod corre con `DB_BARRERA=true`.
— 139 + 139b = trámites del vecino, fase 1 backend: el vecino como actor (`id_ciudadano_actor`/`id_ciudadano_subio`, el agente admite NULL), `tipo_tramite.ofrecer_al_vecino`/`exige_identidad_validada`, `ciudadano_identidad_validacion` y `tramite_pedido_iniciador`; la 139 (con `DROP`) la corrió César en el SQL Editor y la 139b por MCP, local y prod el 2026-11-22 (reglas en la skill `modulo-tramites`).
— 140 = nombre del tipo «Inscripción profesional» en San Andrés (solo datos; local y prod el 2026-11-22, por MCP).
— 141 = relevamientos: `reclamos.es_relevamiento` (sin ciudadano, CHECK), numeración `REL-` con contador propio (local y prod el 2026-11-22; en prod la corrió César en el SQL Editor; reglas en la skill `modulo-reclamos`).
— 142 = `ck_reclamos_canal` admite `app_agentes`, el canal de los relevamientos (local y prod el 2026-11-23; en prod la corrió César en el SQL Editor).
— 143 = `ciudadano_credencial.numero_usuario` (número de usuario del vecino, 6 dígitos, único por municipio; lo asigna `asignar_numero_usuario` al activar la cuenta; local y prod el 2026-11-24, por MCP).
— 144 = avisos de turnos y entradas (`recordado_en`, tipos `turno` y `entrada`; local y prod el 2026-11-24; en prod la corrió César en el SQL Editor).
— 145 + 145b = catálogo de emergencias del vecino (`emergencia_grupo_vecino`, `emergencia_opcion_vecino`, `emergencia_evento.clasificacion_vecino`, tipos «Alerta de pánico» y «Violencia familiar o de género»; local y prod el 2026-11-24, por MCP; reglas en la skill `modulo-emergencias`).
— 146 = «Objeto dudoso / peligroso» en P2 (solo datos; local y prod el 2026-11-24, por MCP).
— 147 + 147b = quién ve Datos y Encuestas: `usuarios.es_jerarquico` y Datos desde el nivel 2 (local y prod el 2026-12-05; la 147 antes del código, la 147b después; detalle en el historial).
— 148 = Encuestas desde el nivel 2: el supervisor ve los pedidos de contacto de los reclamos de su gestión (solo datos; local y prod el 2026-12-05, después del código).
— 149 + 149b = confirmación de turnos y entradas, causa de cancelación y desistimiento (columnas `confirmacion_pedida_en`/`confirmacion_reiterada_en`/`confirmado_en`/`cancelado_en`/`causa_cancelacion`/`motivo_cancelacion` en `turnos` y `evento_reservas`, CHECK de la causa, índices parciales y backfill de lo no demo; spec 2026-12-07): local el 2026-12-07 y prod el 2026-12-09, por MCP.
— 150 + 150b = trámites de empresa desde el portal: `tipo_representacion.puede_actuar` (Representante Legal y Apoderado Especial, por nombre), `tipo_tramite.exige_representacion_validada`, tabla `ciudadano_empresa_validacion` (una activa por vinculación), `tramite_pedido_iniciador.id_ciudadano_responde` y los 5 tipos solo de empresa ofrecidos en el portal (spec 2026-12-09): local y prod el 2026-12-09, por MCP, antes del código.
— 151 = una sola vinculación activa por persona y empresa (`uq_ciudadano_empresa_activa`, índice único parcial; la API da 409): local y prod el 2026-12-10, por MCP, antes del código.
— 152 + 152b = baja de la cuenta del portal y aviso de privacidad (Ley 25.326): `ciudadano_credencial.baja_en`, `ciudadano_cuenta_movimiento` (append-only, `operativo`/`contactos`) y `municipio_privacidad_version` (`catalogo`/`configuracion`, una fila por versión) + el texto modelo en cada municipio (spec `planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md`): local y prod el 2026-12-10, por MCP, antes del código.
— 153 + 153b = base de conocimiento de ayudas: `ayuda_pregunta_global` (`global`, la edita solo el super) y `ayuda_pregunta` (`catalogo`/`configuracion`, no se copia en el alta), función `ayuda_plegar` y columna generada `busqueda`; la 153b carga las 66 preguntas de ZARIS para el vecino (spec `planes/superpowers/specs/2026-12-10-base-conocimiento-design.md`): local y prod el 2026-12-10, por MCP, antes del código.
— 154 + 154b = ayuda del personal (base de conocimiento, fase 2): listas de temas y pantallas por audiencia (las del personal empiezan con `bo_`) y 200 preguntas de ZARIS para el personal; local y prod el 2026-12-10 (la 154 por MCP, la 154b por César en el SQL Editor), antes del código.
— 155 + 155b = ayuda de la app de agentes (base de conocimiento, fase 3): audiencia `agentes` con sus temas y pantallas (`ag_`) en los CHECK, y 42 preguntas de ZARIS para la app; local y prod el 2026-12-11, por MCP, antes del código.
— 156 + 156b + 156c = noticias del municipio en el portal: tabla `noticia` (`operativo`/`operativo`, foto en `config-assets` bajo `m{id}/noticias/`), módulo `noticias` (nivel 1), pantallas de las noticias en los CHECK de la ayuda y 8 preguntas; local y prod el 2026-12-11, por MCP (156 y 156b antes del código).
— 157 = CUIL de ciudadanos y CUIT de empresas solo con dígitos: normaliza las filas viejas con guiones (prod 600 + 1, local 437 + 1; respaldo `_backup_cuil_cuit_2026_12_11`) y suma `ck_ciudadanos_cuil_digitos` y `ck_empresas_cuit_digitos` (este solo para `doc_pais = 'AR'`): los controles de CUIL repetido comparan exacto. Local y prod el 2026-12-11, por MCP. **Un seed o una vía nueva guarda CUIL/CUIT solo con dígitos**; la pantalla los formatea.
— 158 + 158b = redes sociales del municipio: 2 preguntas de ayuda (vecino e interno) y redes de DEMOSTRACIÓN en el municipio de la dirección base en demo (San Andrés en prod), a reemplazar por las reales desde Configuración → Identidad; solo datos (claves `municipio_red_<red>` en `configuracion_general`, lista y validación en `services/redes.py`). Local y prod el 2026-12-11, por MCP.
— 159 = datos para la demostración (pedido de César): texto de ayuda de «Violencia familiar o de género» con las líneas nacionales REALES 911, 144 y 137 en todos los municipios vigentes y el modelo (solo donde estaba vacío), y domicilio legal FICTICIO en una versión nueva del aviso de privacidad del municipio demo (San Andrés en prod). Local y prod el 2026-12-11, por MCP.
— 160 + 160b = pantalla «Accesos a historias clínicas» (Usuarios, solo el administrador) en los CHECK de la ayuda y 2 preguntas; local y prod el 2026-12-11, por MCP, antes del código.
— 161 = claves de redes sociales VACÍAS en el municipio modelo (faltaban desde la 158b y el alta exige que el modelo tenga todas las claves del base); solo datos, local y prod el 2026-12-12, por MCP.
— 162 = índice único `lower(email)` de las cuentas sin municipio (super administradores), segunda barrera del 409 del código; local y prod el 2026-12-12, por MCP (0 duplicados antes).
— cualquier mig nueva debe usar 163+ y clasificar sus tablas nuevas en `municipio_tabla_clase` con su `grupo`** (un catálogo que no se puede volver a crear desde la aplicación va en `configuracion`, para que ningún vaciado lo borre). El número se asigna al APLICAR, no al planificar (la 104 "reservada" para el colero la tomó Trámites).

**Reglas vivas de migración:**
- **Entidad de negocio que el código necesita ubicar (el área "Salud", el espacio "Guardia", el bbox del municipio) → clave en `configuracion_general` sembrada POR NOMBRE en la mig, leída POR ID en runtime.** Nunca `ILIKE '%nombre%'` en el código: en local `'%salud%'` matchea 4 áreas (3 inactivas, una con subárea ACTIVA donde cuelga un supervisor) y los ids difieren entre entornos (Salud 56 local / 57 prod). El seed exige `activo = TRUE`, el `ON CONFLICT` NO pisa `valor` (respeta lo que el admin cambió en Config → Sistema) y el lector es fail-closed si la clave falta/apunta a algo inactivo (`CASE WHEN valor ~ '^[0-9]{1,9}$'`, sin 500 por basura). Patrón: `id_espacio_guardia` (106b), `id_area_salud` (107b), `geo_bbox_*` (87). Cazado en F5 (2026-09-13).
- **El número de migración se asigna al APLICARLA, no al planificarla.** Un `planes/PLAN_*.md` puede reservar números para fases futuras, pero si otra tarea aplica una migración antes, esa se queda con el número y **hay que renumerar el plan** (no dejar dos migs con el mismo número ni saltear). Caso 2026-09-06: la 104 estaba reservada para el colero de Atención y la tomó `tipo_tramite.id_subarea` → el colero pasó a 105 y la guardia a 106.
- **Toda tabla nueva debe nacer con `ALTER TABLE ... ENABLE ROW LEVEL SECURITY`** (sin políticas = deny-all §26; el backend conecta como `postgres` dueño y bypassea RLS). Sino el advisor de Supabase la marca (`rls_disabled_in_public`, caso mig 80).
- **Columna nueva que el código lee: la migración va a prod ANTES del push del código.** Un SELECT que la nombra da 500 en el primer request (caso mig 141: los avisos y la encuesta de TODOS los reclamos leían `es_relevamiento`). Si la mig lleva DROP y la corre César, commitear el código en local y pushear recién cuando la mig esté verificada en prod por MCP.
- **Borrar o cambiar de tipo una columna en prod:** primero se publica el código que deja de leerla (un modelo ORM que la mapea da 500 apenas se borra) y después el DDL. Y aun así, la primera consulta preparada que ya la traía (un `SELECT *`) da **un 500** (`InvalidCachedStatementError` de asyncpg); SQLAlchemy invalida la caché del proceso y las siguientes andan. Tras el DDL, hacer un GET de cada tabla tocada para que ese 500 no le toque a un usuario. Caso: lote de limpieza, `nacionalidades` (2026-10-26).
- **Seeds/INSERTs separados del DDL** en archivo aparte (`75b` es el patrón): `apply_migration` es atómico — un INSERT que falla revierte también los CREATE ([[feedback_apply_migration_parcial_aborta_todo]], incidente mig 69).
- **CHECK `NOT VALID` igual se evalúa al UPDATE de filas viejas** — backfillar en el mismo UPDATE ([[feedback_check_not_valid_se_evalua_al_update]], caso mig 71).
- **INSERT a `configuracion_general` SIEMPRE con `activo` (y `tipo`, si la columna existe) explícitos** — prod las tiene NOT NULL SIN default (`tipo` ∈ string|boolean|integer; local sí tiene default en `activo`). Drift §24 que ya mordió en las migs 75b y 96 (2026-07-18).
- En prod no hay `.env.prod`: aplicar por MCP (`apply_migration`/`execute_sql`).

**Dónde vive la regla de cada mig reciente:** 62-64 y 77-78 (usuarios/agentes/integridad) §39 · 65 (BI) §43 · 66/68/73/74/75 (Trámites) §35 · 67 (tipo_grupo equipos) §15 · 69-71 y 86 (Turnos) §33 · 72 (encuesta de turnos) §42 · 76/79 (alta vecinos) §38 · **81-85 (Emergencias) §44** · 93 (espacios lat/lon, Dashboard) §27-espacios/§4 · **95 (anti-carrera turnos/reservas) → skills `modulo-turnos-entradas` y `modulo-agenda`** (locks obligatorios + IntegrityError→409 en toda vía nueva de escritura) · 96 (renovación de credenciales) → skill `modulo-usuarios` · 97 (alerta de pánico) → skill `modulo-emergencias` · 98 (encuestas de Entradas) → skill `modulo-encuestas` · 103/105/106 (ubicación, colero, Guardia) y **107/107b (historia clínica: guard Salud + registro de accesos) → skill `modulo-turnos-entradas`** (106 y 107 también en `modulo-emergencias`; plan en `planes/PLAN_MODULO_ATENCION.md`). Bitácora por mig en `HISTORIAL_MIGRACIONES.md` ("Migraciones 61-79 — resumen consolidado" + entradas propias).

**Tablas que YA existen en prod y NO deben re-crearse:** `reclamos`, `reclamo_historial`, `tipo_reclamo`, `estado_reclamo`, `ordenes_trabajo`, `estado_ot` (5 seeds), `equipo_agentes`, `configuracion_general`, todas las de Agenda (migs 30-43), Turnos (45-46), permisos (38/44), trámites (47-50, 56), notificaciones (51), encuestas (57-58, 60-61), auth público de ciudadanos (52-53), adjuntos de OT (54), `usuarios.id_subarea`/`es_externo` (55), `usuario_login_log` (62). Detalle por mig en `HISTORIAL_MIGRACIONES.md`.

**Estados de reclamos en prod** (migrados 2026-05-04): `Ingresado→Sin asignar`, `En revisión→En gestión`, `Cerrado→Resuelto`, `Rechazado→Cancelado`. CHECK `ck_reclamo_estado`: `('Sin asignar','En gestión','En espera','En auditoría','Resuelto','Cancelado','Auditado')` (mig 112). **Desde 2026-10-20 la auditoría es POSTERIOR al cierre:** `Resuelto` = fin de la gestión y de los tiempos (`fecha_cierre` no cambia nunca después); `En auditoría` = resuelto reabierto a pedido de un supervisor, pendiente del auditor; `Auditado` = cierre de la auditoría (aprobado = cierre definitivo | observado; al observar, un pop-up pregunta si se inicia un reclamo NUEVO de retrabajo). Para el vecino, el BI y el inicio los dos estados de auditoría son cierres, no pendientes; **el retrabajo, en cambio, el vecino SÍ lo ve** (aviso + mail genérico sin la observación del auditor, encuesta al resolverse sin anti-fatiga — F4, 2026-10-20). Reglas en la skill `modulo-reclamos`.

**Implicaciones vivas (no son bitácora — son reglas):**
- **`ciudadanos`/`empresas` YA tienen `latitud`/`longitud`** (`NUMERIC(10,7) NULL`, sin migración formal — drift manual viejo). Si piden "agregar lat/lon", NO redactar `ADD COLUMN`: verificar con `execute_sql` y solo tocar schemas Pydantic + frontend. Ver [[reference_buc_lat_lon_columnas_existentes]].
- **Mig 27 dropeó `tipo_reclamo.id_area`** pero `reclamos.id_area`/`reclamos.id_subarea` **siguen existiendo con NULL** para filas viejas. Cualquier filtro `WHERE r.id_area=:x` o JOIN deja invisibles reclamos legacy. Usar siempre `s.id_area` / `tr.id_subarea` (derivados vía JOIN). Ver [[feedback_filtros_legacy_post_mig27]] y §27.
- **Trigger `trg_nro_ot`** lo creó mig 59 (NO existía pese a estar documentado antes). Si tocás numeración de OT, verificá el trigger con `pg_trigger`. Ver [[feedback_verificar_trigger_existe_no_confiar_doc]].

## 22. Geolocalización, Activos y Adjuntos (Reclamos)

> **Movido a la skill `modulo-reclamos`** (`.claude/skills/modulo-reclamos/SKILL.md`), que carga on-demand. Árbol geo AR (provincias/partidos/localidades), activos físicos, geolocalización en `reclamos`, el proxy Nominatim `/geo/buscar` (filtrado de POIs), subreclamos, campos CRM (SLA/fechas) y adjuntos viven ahí. Ancla §22 conservada para las refs cruzadas.

## 23. Patrones de UI ya validados — usar como default

Estos patrones se decidieron en sesiones anteriores y **deben reutilizarse** en lugar de inventar variantes. Si necesitás algo distinto, justificá por qué este no aplica.

### Direcciones: normalizar por OSM + geoposicionar con mapa y pin (REGLA DE DISEÑO)

**Todo formulario que cargue una dirección que deba quedar normalizada y georreferenciada debe ofrecer las DOS vías**, como la sección Ubicación del form de Reclamos (`web-app/src/modules/reclamos/views/FormView.tsx` — referencia canónica):

1. **Buscador OSM**: `GeocodingSearch` (acepta POIs — "frente al club X") o `AddressSearch` con `solo_direcciones=true` (solo calles). El pick normaliza el texto Y captura lat/lon.
2. **Mapa con pin manual**: `MapaPicker` de Reclamos (tile OSM Standard, §4) debajo del buscador. Click en el mapa o drag del pin fija/ajusta las coordenadas.

El input de dirección queda **editable sin borrar las coordenadas** (el pin del mapa es la fuente geo explícita y sigue visible), con hint mono que muestra las coords y botón "Quitar pin". Pedido explícito del usuario (test de uso humano, 2026-06-11). Implementado en Reclamos (`FormView`) y Emergencias (Recepción de llamado §44). Cualquier form nuevo con dirección georreferenciable replica este bloque.

**Sesgo geográfico OBLIGATORIO (2026-06-11):** el geocoding está **restringido a la zona del municipio** — buscar "Avenida Maipú" NO debe traer la de Mendoza. Implementado UNA sola vez en `backend/app/api/routes/geo.py::geocodificar_direccion` con `viewbox` + `bounded=1` de Nominatim (bbox = centro del municipio ± ~28 km; cubre el partido + CABA + linderos). Como TODOS los buscadores de dirección (backoffice `/geo/buscar`, alta pública, reclamos del vecino) pasan por ese helper, cualquier form nuevo lo hereda gratis — **no llamar a Nominatim por fuera del helper**. **Desde mig 87 el bbox es configurable** en `configuracion_general` (`geo_bbox_centro_lat`/`geo_bbox_centro_lon`/`geo_bbox_delta_grados`, editables en Config → Sistema §41; cache TTL 5 min en `geo.py::_bbox_municipio`, sesión propia `AsyncSessionLocal` porque corre también desde routers públicos). **Sin las tres claves válidas, cualquier municipio recibe 409** «El municipio no tiene configurada su zona de búsqueda»: no hay respaldo con la zona de otro municipio (César, 2026-10-28). Las claves se validan al guardar (`core/geo_zona.py`, 422) y los mapas arrancan en contorno → zona → país (`GET /geo/encuadre`, `lib/encuadreMapa.ts`). **Ningún municipio fijo (coordenadas, ejemplos, ayudas) en el código.** Deploy de otro municipio → ajustar las claves, no el código.

### Buscador con autocompletar (≥ ~30 opciones)
Para selectores con muchas opciones (`tipo_reclamo` tiene 282, `ciudadanos` tiene miles), un `<select>` es inusable. Usar siempre **input + dropdown de resultados** consultando un endpoint con `?q=<texto>` y filtro `ILIKE`.

- **Patrón:** input → debounce 250-300ms → fetch `/endpoint?q=&limit=20` → dropdown con resultados → click selecciona y guarda en hidden input.
- **HTML:** clase `.buc-search` con input + `<div class="buc-results">` posicionado absolute debajo.
- **Backend:** endpoint debe aceptar `q` (ILIKE) y `limit`. Ej: `GET /api/v1/reclamos/catalogo/tipos?q=bache&limit=20`.
- **Click-outside:** cerrar todos los dropdowns al click fuera del `.buc-search`.
- **XSS:** escapar HTML del nombre con `.replace(/</g,'&lt;')` siempre. Usar `data-id` + event delegation, **nunca** interpolar IDs en `onclick` inline.
- **Implementado en (vanilla):** patrón vigente para cualquier módulo vanilla nuevo. La versión React del autocompletar BUC vive en `web-app/src/modules/agenda/components/CiudadanoSearch.tsx` (compartido: lo importan Agenda, Empresas, Reclamos y Turnos) — misma idea (debounce + dropdown + skipNextRef post-pick, ver §29) pero con JSX en lugar de innerHTML.

### Drill-down jerárquico inline (sin botón)
Para listados de tablas padre cuyo dataset cabe en pantalla (ej: ≤ 50 áreas, ≤ 50 subáreas), **mostrar siempre los hijos asociados debajo de cada fila** con sangría e indicador naranja. Sin botón "Ver hijos".

- **Pre-fetch en paralelo:** `await Promise.all(rows.map(r => fetch(/padre/{id}/hijos)))` antes de renderizar la tabla.
- **CSS:** `.asociados-row` con borde-izq naranja, `.asociados-list` en grid `repeat(auto-fill, minmax(360px, 1fr))` para nombres largos.
- **No agregar badges de conteo en la celda nombre del listado** — el panel ya muestra "(N)" en su título. Sería redundante.
- **Sí agregar badge en preview** (5 últimos), porque ahí no se muestra el panel inline.
- **Implementado en:** `frontend/admin_tablas.html` (área→subáreas, subárea→tipos).

### Modal anidado para alta inline
Cuando un form requiere referenciar una entidad que podría no existir aún (ej: ciudadano en reclamo), **modal anidado completo** con todos los campos requeridos por el `Create` schema. Z-index mayor al modal padre. ESC y click-fuera priorizan cerrar el modal anidado primero. No "form rápido relajado" — respetar siempre el schema completo.

### Pantallas de listado: SIN precarga al entrar — búsqueda diferida (regla de producto, 2026-09-06)

**Entrar a una pantalla de listado/consulta NO dispara requests de datos.** La pantalla muestra los filtros con una leyenda ("Elegí qué querés ver y presioná Buscar") y un botón **Buscar** (o "Ver agenda"/"Ver mis turnos"); el request sale recién con ese clic, y **cambiar un filtro que viaja al backend tampoco dispara nada** hasta el próximo Buscar. Decisión de César tras probar Turnos en prod: el solo acceso pedía todo el historial sin que nadie lo hubiera solicitado (y a veces sin ubicación elegida), con la demora y los "Failed to fetch" a la vista.

- **Qué se gatea:** listados, grillas y catálogos con filtros (en Turnos: Turnos, Agenda, Atendidos, Prestaciones, Mis turnos; Consultas ya esperaba al ciudadano).
- **Qué NO se gatea:** la pantalla que ES el selector (landing de Ubicaciones: las opciones son los datos, una request liviana) y la pantalla operativa cuya selección ya se hizo (Mesa del día con ubicación elegida). Sin selección previa, esas pantallas piden elegir, no cargan.
- **Los filtros client-side siguen en vivo** (texto, selects derivados de lo cargado): no hacen requests.
- **Después de la primera búsqueda**, navegar (día anterior/siguiente en una grilla) sí re-pide: es una acción explícita.
- **Implementación de referencia:** helper compartido `web-app/src/ui/busqueda.tsx` (`useBusquedaDiferida` = borrador/aplicado/version + `AvisoBuscar`; promovido desde Turnos el 2026-09-20); los hooks de listado aceptan `opts: { enabled?, version? }` con default `enabled: true` (`version` en la queryKey para que Buscar con los mismos filtros vuelva a la red; con `enabled: false` react-query tampoco pollea, así que un `refetchInterval` recién corre tras la primera búsqueda). El toolbar es un `<form onSubmit>` (Enter = Buscar) y todo botón que no busca lleva `type="button"`. Refrescar/Exportar/Imprimir quedan deshabilitados hasta la primera búsqueda; contadores/chips que consultan al backend (StatsBar de Reclamos, StatsChips de OT) se muestran recién después. Ejemplos por variante: filtros server (`turnos/pages/Overview.tsx`, `reclamos/views/ListView.tsx`, `ot/views/SupervisorView.tsx`), sin filtros server = botón "Ver mis X" (`ot/views/AgenteView.tsx`, `entradas/pages/Overview.tsx`), grilla = "Ver agenda" (`agenda/views/VistasView.tsx`, flag `agendaBuscada` en el store en memoria), filtros en la URL (`tramites/pages/BandejaTramites.tsx`: la URL es lo aplicado, el borrador es local, Buscar escribe todo de una vez + `buscar=1`).
- **Alcance — ESTÁNDAR DE TODA LA SUITE (decisión de César 2026-09-20):** aplicado en Turnos, Reclamos (listado), OT (mesas Supervisor/Agente/Auditoría), Trámites (bandeja y mi bandeja), Agenda (grillas Día/Semana/Mes, eventos, conflictos), Entradas (eventos), Encuestas (envíos) y los listados completos de Ciudadanos/Empresas. **Intención explícita cuenta como búsqueda:** llegar con filtros en la URL (deep link a la bandeja de Trámites) o vía el botón "Listado" del buscador BUC (`navigate('/x/listado', { state: { buscar: true } })`) arranca ya buscado. **Excluidos a propósito (no gatear):** tableros y dashboards (inicio con mapa, Datos/BI, Encuestas → Resumen), pantallas operativas sin filtros de búsqueda (Emergencias: tablero del COM y Recepción; Mesa del día; Guardia; colero), pantallas que SON el selector (Ubicaciones de Turnos), buscadores search-first con preview liviana §15 (Ciudadanos/Empresas → Buscar, Usuarios) y catálogos/configuración sin filtro (Plantillas de encuesta, catálogo de módulos, Espacios/Disponibilidad/Feriados de Agenda, builder de Trámites). Los catálogos que pueblan los selects de filtro (áreas, tipos, espacios, pills con conteos) sí cargan al entrar: son las opciones del filtro. **Toda pantalla de listado NUEVA nace con este patrón.**

### Listados: ordenamiento por columnas (estándar de la suite, 2026-10-20)

Pedido de César: **toda tabla de listado se ordena haciendo clic en el encabezado** (asc, segundo clic desc, flecha en la columna activa). Una sola implementación: `web-app/src/ui/orden.tsx` (`useOrden`, `ThOrden`, `BotonOrden` para dos criterios en una celda, `ordenarFilas`).

- **Dónde se ordena:** si el endpoint tiene tope (`limit`, paginado) el orden lo hace el **backend** con `orden` + `dir` contra una **lista cerrada** de columnas (el valor interpolado en el `ORDER BY` sale del dict, nunca del query param; desempate por la PK) — helper `backend/app/utils/orden.py::clausula_orden` (422 si la columna no está en la lista). Ordenar solo lo cargado mentiría: el reclamo del día quedaba en la fila 192 de «Ver pendientes». Si el endpoint trae TODO (las mesas de OT, catálogos), `ordenarFilas` en pantalla. **Excepción: si los filtros de la pantalla se aplican sobre lo cargado** (Mis turnos: «Pendientes»/«Hoy»), se ordena en pantalla — con el backend, ordenar traería OTRO subconjunto y el filtro escondería filas reales.
- Si el listado puede llegar al tope, la pantalla **lo dice** («se muestran los primeros N: acotá por…»), como Reclamos y Turnos.
- El orden va en la queryKey: tras la primera búsqueda, cambiarlo vuelve a pedir (§ búsqueda diferida); `placeholderData: keepPreviousData` para que la tabla no desaparezca mientras llega. **Tarjetas sin encabezados** (Entradas): selector «Ordenar por» (`SelectorOrden`, mismo contrato).
- **Aplicado:** F1 (2026-10-20) Reclamos → listado y las 3 mesas de OT · F2 (2026-10-22) Trámites → Bandeja (orden en la URL) y Mi bandeja, Config. de tipos; Turnos → Turnos, Atendidos, Mis turnos, Consultas, Prestaciones; Entradas (selector) · F3 (2026-10-22) Ciudadanos y Empresas → Listado (texto, fechas de alta, orden y paginado de a 100 en el backend: con un padrón real, traer 1000 y filtrar en pantalla escondía filas), Usuarios → Listado, Encuestas → Envíos (backend + aviso de tope) y la tabla por área del Resumen, Agenda → Eventos (backend), Feriados, Novedades, Espacios y Disponibilidad, Maestros (vanilla, `admin_tablas.html`: ordena por la etiqueta visible de la FK/enum, no por el id). Donde había un desplegable «Ordenar» (más reciente / A-Z / más antiguo) lo reemplazan los encabezados + una columna **«Alta»**; sin columna elegida, el más reciente primero. El componente `Table` de `ui/` acepta `orden`/`onOrdenar` y `orden` por columna. **Quedan afuera a propósito** (decisiones de César 2026-10-22): las colas operativas (Mesa del día, Guardia: el orden es la cola; Conflictos y Pendientes de contacto, en tarjetas), las tablas con orden propio (historia clínica, historial de accesos de un usuario, tablas del builder de trámites) y la configuración (Catálogo de módulos, Plantillas de encuesta). **Toda tabla de listado NUEVA nace ordenable.**

### Modales de mutación: cerrar AL CONFIRMAR, no en `onSuccess`
La latencia Railway↔Supabase (~2s, §27) hace que un modal que espera el `onSuccess` para cerrarse se perciba como "apreté Guardar y no hace nada" (queja real del test de uso humano de Emergencias, 2026-06-11). Patrón obligatorio: al confirmar, **cerrar el modal inmediatamente** y disparar la mutación; el resultado (éxito o error) llega por toast. Además, **resetear los campos del modal al abrir** (`useEffect(open)`) — los modales viven montados con `open=false` y un cancelar deja texto residual para el próximo uso (variante de §29). Implementado en los modales de Emergencias (`EventoAccionModals.tsx`, Dispatcher y Detalle); replicar en módulos nuevos. Excepción razonable: si el modal necesita datos de la respuesta para decidir qué mostrar (no para un toast), evaluar caso a caso.

### Operación irreversible en segundo plano: ventana fija, no un aviso (César, 2026-11-03)

Lo que no se deshace y corre en segundo plano (el vaciado) no puede depender del texto de un botón ni de un aviso que se va solo: **ventana sin cierre mientras corre** (`Modal` con `cerrable={false}`), con el aviso de no cerrar, los pasos leídos del estado real de la tarea y el tiempo; advertencia del navegador al cerrar la pestaña (`beforeunload`); menú y barra del shell inactivos, porque un clic ahí cambia de módulo y desmonta la ventana; y **resultado que solo se cierra con un botón**: qué se hizo o «no se borró nada» y el motivo. Referencia: `VentanaVaciado` en `web-app/src/modules/municipios/pages/VaciadoSecciones.tsx`.

### Dirección inexistente: página 404 propia, no un redireccionamiento (César, 2026-11-03)

Los tres sitios muestran una página propia con la dirección pedida y una salida: `404.html` en la raíz del shell (lo copia `tools/cloudflare_pages_build.sh`; Pages lo sirve a cualquier profundidad, así que todo con rutas absolutas) y `NoEncontradaPage` en el bundle React y en las dos apps. **Una ruta vieja que deba seguir funcionando lleva su propio `Navigate`**, no depende del catch-all.

### Un tilde que implica crear algo lo crea AL GUARDAR, sin botón extra (regla de producto, 2026-10-13)

Si marcar una opción de un formulario significa que el sistema tiene que crear otra cosa (la cuenta ZARIS del funcionario, la cuenta de App Vecinos del ciudadano), **la creación ocurre en el mismo guardado del formulario**: los datos extra que haga falta pedir van **debajo del tilde**, en el mismo form, y viajan en el mismo request (`cuenta_zaris` en `POST`/`PUT /buc/ciudadanos`). No se agrega un botón ni un modal aparte «para crear» después de guardar. Decisión de César al sacar el botón «Crear cuenta aplicación ZARIS»: una acción extra que el usuario puede olvidar deja la entidad a medias. Consecuencias que hay que resolver en el mismo diseño: quién puede marcar el tilde (si crear es de un rol, el tilde también), qué pasa si la cosa ya existe (ignorar, nunca duplicar ni reenviar mails), y que el guardado siga funcionando para quien no puede crear. Referencia: `CuentaZarisCampos` + reglas en la skill `modulo-usuarios`.

### Flujos públicos por mail (alta, verificación, activación): toda pantalla final y todo mail dicen a dónde seguir

El vecino llega a estas pantallas desde el mail, en el navegador del celular, sin la pestaña del portal a mano. Por eso **cada pantalla final («alta registrada», «correo verificado», «enlace vencido») y cada mail del circuito lleva el link al próximo paso** (botón al Portal del Ciudadano, o a la página de alta cuando el enlace venció). Un texto que dice «ya podés iniciar sesión en el portal» sin link es un hueco: César repasó el circuito el 2026-10-12 y ninguna de las tres pantallas ni el mail lo tenían. Las URLs salen de `app/core/urls.py` (§5) y el botón se oculta si la URL no está configurada (fail-closed). **Flujo público nuevo ⇒ el smoke sigue el link del mail y comprueba que la página final traiga el link siguiente** (patrón `backend/smoke_alta_portal_links.py`).

### Pantallas-gate (redirección forzada) SIEMPRE con vía de escape + auto-curación

Si una pantalla captura al usuario por una condición de su cuenta (gate tipo "completá X para continuar", "cambiá tu contraseña"), debe cumplir TRES cosas o puede convertirse en un **deadlock sin salida**: (1) **botón de cerrar sesión** visible (vía de escape manual); (2) **re-validar la condición contra el backend al montar** (auto-curación: si el server dice que la condición ya no aplica, refrescar la sesión local y soltar al usuario — la sesión guardada puede estar desactualizada o haber nacido rota por un bug); (3) recordar que `/login` con sesión activa REBOTA (SoloInvitado), así que "que vuelva a loguearse" NO es vía de escape. Caso real 2026-06-12 (PWA Vecinos): el bug de `/activar` (SELECT sin `ficha_completa`, [[feedback_columna_nueva_auditar_todos_los_select]]) guardó sesiones con `false` y el gate de CompletarFicha atrapó al usuario sin logout, sin re-validación y con el form bloqueado — trifecta de deadlock que requirió hotfix doble (backend + auto-curación).

### Identificador técnico se autocompleta desde la etiqueta visible (auto-slug)
Cuando un form pide al usuario cargar **un identificador técnico** (snake_case, código, slug — cosas que el usuario municipal no conoce) **junto a** una etiqueta visible/legible, el identificador **debe autocompletarse desde la etiqueta** y no exigir que el usuario lo tipee a mano.

- **Patrón:** la etiqueta visible va **primero** en el form. Su `onChange` deriva el identificador con un helper `aSnakeCase` (NFD + `replace(/\p{Diacritic}/gu,'')` para tildes, lowercase, `[^a-z0-9]+`→`_`, trim de `_`, prefijo `_` si arranca con dígito). Un `useRef` marca si el usuario editó el identificador a mano: mientras no lo haya tocado, se re-deriva en cada cambio de etiqueta; una vez editado, se respeta lo suyo (pero siempre normalizado).
- **Validación en vivo, no al submit:** indicador ✓/✕ + borde verde/rojo al costado del input, hint **siempre visible** que aclara la restricción en lenguaje llano ("solo minúsculas, números y guión bajo, **sin espacios**"), y botón Guardar deshabilitado mientras el identificador sea inválido. NO dejar que el usuario complete todo el form y recién al guardar le tire un error en rojo al pie (mala UX, cazada en QA 2026-05-27).
- **Listas de opciones (`seleccion`/`seleccion_multiple`):** editar con **filas {Etiqueta visible, Valor interno}** + botón "+ Agregar opción" y quitar, NO un textarea con formato `valor|Etiqueta` (conocimiento técnico que el usuario no tiene). El valor interno se autocompleta desde la etiqueta de cada opción con el mismo `aSnakeCase`. Internamente sigue produciendo el mismo `opciones_jsonb` `[{valor,etiqueta}]`.
- **Implementado en:** `web-app/src/modules/tramites/admin/modals/CampoModal.tsx` (nombre interno del campo + valores de opción). Referencia canónica para cualquier form futuro con identificadores técnicos.
- **Modales de edición con muchos campos: cierre seguro.** El click-outside debe exigir `mousedown` Y `mouseup` sobre el overlay (no un solo `onClick`), sino arrastrar para seleccionar texto en un input y soltar sobre el fondo cierra el modal y se pierde lo cargado. Patrón en `web-app/src/modules/tramites/admin/modals/_modalShell.tsx` (cazado en QA 2026-05-27, BUG-02). El modal anidado de alta (arriba) sí prioriza cerrar con click-fuera porque es un overlay rápido; este matiz aplica a modales de carga larga.

### Listados de maestros — contador visible
- En vista preview (5 últimos): badge naranja al lado del nombre con `N hijos` (cuando aplique).
- En listado completo: usar el panel inline para mostrar el conteo en su título (`SUBÁREAS ASOCIADAS (4)`), **no duplicar** badges en la celda nombre.
- Mostrar nombres FK como texto (no IDs numéricos). Mapeo en `FK_DISPLAY_MAP` del frontend que resuelve `id_area`/`id_subarea`/`id_cargo`/`id_tipo_usuario` → nombre con tooltip del ID.

### Breadcrumb de navegación — obligatorio en todo módulo

Todo HTML de módulo en `frontend/` (excepto `login.html`) **debe** mostrar un breadcrumb arriba del título que ayude al usuario a entender dónde está parado. Patrón único:

```html
<!-- Justo antes del bloque de título del módulo -->
<nav class="zaris-breadcrumb" aria-label="Ruta de navegación">
  <a href="#" data-bc-home>INICIO</a>
  <span class="zaris-breadcrumb__sep">›</span>
  <span class="zaris-breadcrumb__current">Reclamos</span>
</nav>
```

CSS (incluir una vez por archivo, en el `<style>` del módulo):

```css
.zaris-breadcrumb {
  display: flex; align-items: center; gap: 6px;
  font-family: var(--font-display); font-size: 0.78rem;
  margin: 8px 0 16px;
}
.zaris-breadcrumb a {
  color: var(--zaris-orange); text-decoration: none;
  text-transform: uppercase; letter-spacing: 0.04em; font-weight: 600;
}
.zaris-breadcrumb a:hover { text-decoration: underline; }
.zaris-breadcrumb__sep { color: var(--fg-3); }
.zaris-breadcrumb__current {
  color: var(--fg-2); font-weight: 600;
}
```

JS (una vez por archivo, dispara navegación correcta esté o no en iframe):

```js
document.querySelectorAll('[data-bc-home]').forEach(el => {
  el.addEventListener('click', e => {
    e.preventDefault();
    if (window.parent && window.parent.shellNavigate) {
      window.parent.shellNavigate('web-app/dist/index.html#/dashboard');
    } else {
      window.location.href = '../index.html';
    }
  });
});
```

Reglas:
- Solo dos niveles: `INICIO > <Módulo>`. Si el módulo tiene sub-vistas (ej: detalle de reclamo), agregar tercer nivel: `INICIO > Reclamos > REC-2026-000017`.
- **Prohibido** usar `.z-breadcrumb` o `var(--z-*)` (legacy, eliminadas — ver §13).
- **Implementado en:** todos los HTML de módulo (login no lleva, welcome no lleva).

## 24. Workflow de seed desde CSVs en `Tablas Iniciales/`

> **Recetas para escribir scripts de seed en la skill `seed-csv`** (`.claude/skills/seed-csv/`). Invocarla al crear/modificar un `backend/seed_*.py` o poblar catálogos desde CSV. Cubre idempotencia, encoding Windows, resolución de IDs por nombre, inspección previa del CSV, mapping de IDs legacy y la lista de scripts disponibles.

### REGLA CRÍTICA (aplica a TODO backend, no solo seeds): verificar el estado real de prod con `execute_sql` ANTES de codear

**No confiar en §21 ni en la simetría con local.** La doc queda atrás Y local puede tener cambios manuales sin migración formal. Antes de aplicar/re-aplicar una migración, codear un endpoint que referencie una columna/filas, o un INSERT que omita columnas: chequear en prod **existencia + NOT NULL + DEFAULT + CHECK + seeds dependientes**. Lo que local acepta puede explotar en prod (casos reales: `agentes.es_auditor` solo en local → crash; `activo NOT NULL` sin default en prod → 500; `ciudadanos_sexo_check` exige uppercase solo en prod → 500). Comandos: `to_regclass`, `information_schema.columns` (is_nullable, column_default), `pg_constraint` (CHECKs). Detalle en [[feedback_verificar_drift_completo_prod]].

**Aplicar en local Y prod en la misma sesión** (sino se desincronizan). **Backup antes de UPDATE/DELETE masivos en prod**: snapshot en `_backup_<tabla>_YYYY_MM_DD`.

## 26. Adjuntos de Reclamos (Supabase Storage)

> **Movido a la skill `modulo-reclamos`** (`.claude/skills/modulo-reclamos/SKILL.md`), que carga on-demand. Configuración de buckets (`reclamos-adjuntos` privado + `config-assets` público), env vars Supabase, flujo de upload (URL firmada → PUT → confirm), visualización, diseño (bucket privado + service_role) y el patrón para clonar a otras entidades viven ahí. Ancla §26 conservada para las refs cruzadas.

## 27. Módulo Agenda

> **Movido a la skill `modulo-agenda`** (`.claude/skills/modulo-agenda/SKILL.md`), que carga on-demand. Estructura (5 tabs), convenciones (FKs, `ocupaciones` polimórficas, bitmask `dias_semana`), `disponibilidad_efectiva` (+batch, equipo=unión de agentes), verbos HTTP del router, QR de reservas, scope por subárea y el patrón batch de performance viven ahí. Es el sustrato de disponibilidad que usan Turnos/Entradas. **Las OT de reclamos NO se agendan desde 2026-10-21** (César: «la agenda solo es para turnos; los horarios no entran en la ecuación»): se asignan por menor carga y rotación, sin ocupación ni horarios (skill `modulo-ot`). Ancla §27 conservada para las refs cruzadas.

## 28. Recibir prompts armados afuera del proyecto

Cuando el usuario pega un prompt generado fuera de la sesión (ChatGPT, otro Claude, doc compartido), tratarlo como **propuesta**, no como orden de ejecución. Antes de escribir código, validar contra la realidad del proyecto:

### Checklist obligatorio antes de empezar

1. **PKs y nombres de columnas:** los proyectos genéricos asumen `id`, `tabla(id)`. ZARIS usa `id_<tabla>`. Si el prompt dice `REFERENCES ciudadanos(id)`, hay que reescribirlo a `REFERENCES ciudadanos(id_ciudadano)`. Verificar con `information_schema.columns` o consulta a la PK real (ver §24).
2. **Tablas asumidas vs existentes:** correr `to_regclass('public.<tabla>')` para cada tabla que el prompt referencia. Si dice "si no existe creala mínima", chequear si **realmente** no existe — `ordenes_trabajo` ya existía con 18 columnas, no había que crearla mínima.
3. **Tablas deprecadas:** prompts viejos usan `equipo_usuarios` que ya no existe en prod (reemplazada por `equipo_agentes`). Revisar §18 + §21 antes de codear.
4. **Convenciones del proyecto vs prompt:** §10 (campos estándar), §5 (quirks de auditoría), §13 (DS) suelen contradecir lo que un prompt externo asume. Por defecto gana el proyecto, no el prompt.
5. **Librerías del stack:** verificar `package.json`, `requirements.txt` antes de aceptar imports. Si el prompt dice "usar date-fns" y no está, decidir entre instalarlo o reemplazar por Date nativo. Ej: web-app no tiene date-fns ni dayjs.
6. **Módulos asumidos:** "imitar el módulo X" requiere que X exista. **Verificá en la tabla de §4 qué módulos existen y en qué stack** (hoy casi todo el producto es React; el único vanilla es Admin Tablas). No asumir el estado congelado de mayo 2026.
7. **Decisiones previas pendientes:** si en sesiones anteriores se acordó algo (ej: `dias_semana` bitmask en §27), un prompt externo puede pedir lo contrario (TEXT). Detectarlo y preguntar.
8. **Si el prompt va a involucrar agente externo de QA (Claude Chrome u otro):** antes de pasarle el prompt al usuario, **simular las preconditions** que el agente va a verificar. Especialmente: si el cambio toca schemas backend, hacer `curl /openapi.json` y confirmar que el server runtime ya tiene el código nuevo. Si toca prod, verificar que el deploy llegó (hash de bundle, fecha del último commit servido). El agente externo es caro: una verificación previa de 5 segundos evita un ida y vuelta de varios minutos. Caso real: sesión 2026-05-11, el agente Chrome frenó porque uvicorn corría código viejo — el chequeo previo lo hubiera detectado.

### Cómo responder al prompt

**No empezar a codear directo.** Primero devolver:
- Lista de conflictos detectados ("el prompt asume X pero la realidad es Y").
- Decisiones que requieren input del usuario (preguntar con `AskUserQuestion`).
- Alcance reducido si hay piezas que dependen de algo no resuelto (ej: "esto va a sub-fase B").
- Recién con eso resuelto, empezar a generar archivos.

Si el prompt es muy largo y el conflicto está al final, vale la pena leer todo antes de empezar, no descubrir el problema en archivo 15 de 25.

### Casos reales de esta sesión (2026-05-10)

Documentados como ejemplo de qué pasa cuando se omite la validación:
- Fase 1: prompt pedía `disponibilidad_base` + `disponibilidad_excepciones` que duplican `agenda_agente/lugar/servicio` existentes. Hubo que dividir en sub-fase 1.A (lo nuevo) y 1.B (estandarizar legacy).
- Fase 1: prompt usaba `REFERENCES ciudadanos(id)`, `REFERENCES subarea(id)`, `REFERENCES ordenes_trabajo(id)`. Reales: `id_ciudadano`, `id_subarea`, `id_ot`.
- Fase 1: prompt pedía `equipo_usuarios`. No existe en prod. Se usó `equipo_agentes`.
- Fase 1: prompt pedía `dias_semana TEXT`. Decisión previa de la sesión: SMALLINT bitmask. Se mantuvo bitmask.
- Fase 3.A: prompt decía "imitar Reclamos/BUC en web-app". No existen ahí. Se construyó buscador BUC propio en el módulo agenda.
- Fase 3.A: prompt suponía `date-fns` instalado. No está. Se usó Date nativo + helpers locales en `lib/dates.ts`.
- Fase 1: `seed_agenda.py` primera versión usaba `AsyncSession.execute(text(sql_completo_archivo))`. Falló por multi-statement en asyncpg. Se cambió a `raw_connection().driver_connection.execute(sql)` (ver §5).

**Regla operativa:** validar antes de codear ahorra tiempo. Codear primero y corregir después implica reescribir archivos o, peor, dejar inconsistencias.

## 29. Patrones de la web-app React (auth + storage + diagnóstico)

### `localStorage['zaris_session']` tiene **dos shapes** según superficie

La web-app y los módulos vanilla **no comparten** la forma del session storage. Cualquier helper que lea el storage directamente debe soportar ambas o el bug es silencioso (sin token → 401 → redirect a login).

```jsonc
// web-app/ — zustand/persist con name:'zaris_session'
{ "state": { "accessToken": "eyJ...", "user": {...} }, "version": 0 }

// frontend/ vanilla — guardado plano
{ "access_token": "eyJ...", "user": {...} }
```

Pattern para leer token con fallback (ver `web-app/src/lib/api.ts`):

```ts
function getToken(): string | null {
  const raw = localStorage.getItem('zaris_session')
  if (!raw) return null
  const parsed = JSON.parse(raw)
  return parsed?.state?.accessToken ?? parsed?.access_token ?? null
}
```

### Diagnóstico de "redirect inesperado a /login" en la web-app

Cuando un usuario logueado hace click en una ruta protegida y termina en `/login`:

1. **PRIMER sospechoso siempre: `web-app/src/lib/api.ts`**
   - ¿`getToken()` lee la shape correcta? (ver punto anterior)
   - ¿El handler `if (res.status === 401) { ... window.location.href = '/login' }` está disparando porque la request salió sin Authorization?

2. **Recién después:** AppShell guards, router, CSS. El loop "click → 401 → redirect" se ve idéntico a "el router no respeta auth", pero no es lo mismo.

Caso real: commit `afd189f` (2026-05-10). Diagnostiqué CSS/router/AppShell durante 5 turnos cuando el bug eran 2 líneas en `getToken()`.

### Mapeo de rutas hijo en React Router v6

En `web-app/src/app/routes.tsx`, las rutas hijo de un módulo deben ser **XOR** entre `index: true` y `path: string`. Pasar `index: undefined` + `path: undefined` a la vez (cuando se mapea genérico desde un `ModuleRoute`) puede hacer que React Router descarte la ruta silenciosamente y deje solo la primera. Patrón correcto:

```ts
children: mod.routes.map((r) =>
  r.index
    ? { index: true as const, handle: r.handle, element: createElement(r.element) }
    : { path: r.path,         handle: r.handle, element: createElement(r.element) }
)
```

### Smoke tests scriptables del backend

Para verificar la capa API de un módulo nuevo sin esperar a tener UI, escribir un `.ps1` con login + secuencia de requests + asserts. Ejemplo: `smoke_agenda.ps1` cubre 15 casos del Bloque A en <2 segundos. Antes de scriptear, **leer los decoradores `@router.get/post/put/patch/delete` del archivo de rutas reales** — la doc y los hooks del frontend pueden estar desactualizados, el router no.

### Forms compartidos creación/edición — `useEffect` que reinicia el state

Modal con dos modos (creación + edición) que sincroniza el form con un detalle remoto y un `defaultDate`/`defaultX` opcional: si todos los inputs externos van al mismo `useEffect`, cualquier cambio del prop "default" mientras el modal está abierto pisa lo que el usuario tipeó.

**Mal (pisa el form):**
```ts
useEffect(() => {
  if (idEvento && detalle.data) setForm(fromDetalle(detalle.data))
  else if (!idEvento) setForm(emptyPayload(defaultDate))
}, [open, idEvento, detalle.data, defaultDate])
```

**Bien (separar reset de hidratación):**
```ts
// Reset solo al abrir o cambiar de evento. Sin defaultDate en deps.
useEffect(() => {
  if (!open) return
  if (!idEvento) setForm(emptyPayload(defaultDate))
}, [open, idEvento])

// Hidratar desde el detalle, una vez disponible.
useEffect(() => {
  if (!open || !idEvento || !detalle.data) return
  setForm(fromDetalle(detalle.data))
}, [open, idEvento, detalle.data])
```

Caso real: BUG-A-001 (commit `6d1767e`, 2026-05-11). El usuario marcó autoservicio=ON, fecha del Timeline cambió por una invalidate de query, el effect re-corrió y pisó el checkbox. Backend persistía OK; el bug era que el form mandaba `false` en submit.

**Variante: modal siempre montado con default derivado de props.** Un modal que vive montado con `open=false` y deriva su estado inicial de props (`useState(permiteX)`) congela el valor del PRIMER render (cuando todavía no había entidad elegida) y nunca lo re-deriva — y ofrece una acción que el backend rechaza. Fix: `useEffect(() => { if (open) { setEstado(permiteX); /* + reset de campos */ } }, [open, permiteX])`. Caso real: `CerrarModal` de Emergencias ofrecía "Cerrar como DESESTIMADO" sobre un evento EN_SITIO → 422 del FSM (cazado en QA navegador prod 2026-06-10).

### Confirmaciones de acciones destructivas

`window.confirm()` nativo se ve perfecto en navegadores reales pero **agentes QA y headless browsers tienden a auto-aceptarlo sin renderizar nada**, así que no se ve en screenshots ni se puede inspeccionar por DOM. Para apps que se testean con agentes IA (o para mejor UX consistente con el resto del producto), usar un componente `ConfirmModal` explícito — vive en `web-app/src/modules/agenda/components/ConfirmModal.tsx`. Promoverlo a `src/ui/` cuando lo use otro módulo.

### Buscadores con autocompletar — quirk del setQ post-pick

Componentes tipo `CiudadanoSearch` (input + dropdown debounced) tienen un edge case sutil: al hacer pick, lo natural es `setQ(<nombre completo>)` para mostrarlo en el input. Pero eso re-dispara el `useEffect` del debounce (porque `q.length >= 2`), que vuelve a abrir el dropdown con "Buscando…" o "Sin resultados", tapando la línea de confirmación.

Patrón obligatorio para evitarlo:

```ts
const skipNextRef = useRef(false)

useEffect(() => {
  if (skipNextRef.current) { skipNextRef.current = false; return }
  // ... resto del effect debounced
}, [q])

// En el handler del pick:
onClick={() => {
  skipNextRef.current = true
  onSelect(c)
  setOpen(false)
  setResults([])
  setQ(`${c.apellido}, ${c.nombre}`)
}}
```

Implementado en `CiudadanoSearch.tsx`. Replicar en cualquier autocompletar nuevo (OT, evento, agente — pendientes en sub-fase 3.B Agenda).

### Grillas con `useDroppable` + clicks de fondo

Si una fila de grilla es `useDroppable` (de `@dnd-kit/core`) **y** además quiere capturar clicks "en celda vacía" para crear algo, hay dos trampas que cuestan tiempo:

1. **No poner `onClick` directamente en el wrapper droppable.** El handler de pointerdown de dnd-kit y el bubbling del click pueden cruzarse y dejar la fila "muda" en algunos puntos. Patrón seguro: dentro del wrapper droppable, primer hijo absoluto `<div style="position:absolute; inset:0; zIndex:0; cursor:pointer" onClick={...}>` que actúa como background clickeable. Los bloques (draggables) se posicionan encima con `position:absolute; left/width` propios y captan pointer solo en su área.

2. **No envolver el bloque draggable en un `<div pointerEvents:auto>` que llene el wrapper.** Aunque el padre tenga `pointerEvents:none`, si el hijo `auto` no tiene un `position:absolute` con `left/width` propios, se extiende a toda la fila y se come los clicks del fondo. El draggable tiene que ser el `<button>`/`<div>` final con su `left/width`, sin wrappers intermedios full-bleed. Caso real: BUG-3B-01 en TimelineView Agenda (2026-05-11).

## 30. Permisos por módulo

> **Movido a la skill `modulo-permisos`** (`.claude/skills/modulo-permisos/SKILL.md`), que carga on-demand. Modelo híbrido (nivel mínimo por módulo + override por usuario), tablas `modulos`/`usuario_modulos`, catálogo, `modulos_permitidos`/`require_modulo`, endpoints `/admin/permisos` y filtrado del sidebar (`data-modulo`/`data-modulo-fallback`) viven ahí. Ancla §30 conservada para las refs cruzadas.
>
> **TRAMPA DE SEGURIDAD recurrente (transversal — no la olvides):** que el sidebar oculte un módulo NO protege sus endpoints. `require_modulo` casi no se usa — la mayoría de routers aplican su nivel con helpers locales. **Antes de asumir "el router ya valida nivel", leé el handler.** Ver [[feedback_guard_nivel_endpoint_no_solo_ui]].

## 31. Limpieza de estilos legacy — CERRADA (2026-05-12)

DS v1.0 (`--z-*`, `.z-*`, `frontend/styles.css`, `frontend/menu.html`, `frontend/mainconfig.html`, `frontend/agenda.*`, `shell.html`) eliminado del repo. Los módulos vanilla cargan componentes `*-zaris` de `design-system/components/*.css` (§13). `admin_tablas.html` usa tokens DS directos (0 `var(--z-*)`, solo conserva `.z-header*` oculto en iframe + clases internas `.btn-primary`/`.field`/`.modal` a propósito, §15). **Cero deuda de estilos legacy.** Bitácora completa (pasos + tabla de equivalencias `--z-*`→DS, útil solo si reaparece un módulo vanilla) en `HISTORIAL_MIGRACIONES.md`.

## 32. Build de `web-app/dist/` y testing local del shell vanilla + bundle

> **Recetas operativas en la skill `win-quirks`** (`.claude/skills/win-quirks/`). Invocarla al buildear `web-app/dist/` en local, levantar servers locales (http.server/uvicorn/pnpm dev), correr psql, lanzar procesos detached con `Start-Process`, o diagnosticar redirects rotos bajo `/zaris-zge/`. Cubre los 14 quirks que rompen silenciosamente en Windows.

**Reglas que NO podés olvidar (las recetas para cumplirlas están en la skill):**
- **`web-app/dist/` ya NO se commitea** (corte A de IT-01 F4+F5, 2026-10-27): Cloudflare Pages corre `tools/cloudflare_pages_build.sh` en cada push y arma `_site/` (shell + `dist`). Un `dist` local es solo para probar; `.gitignore` lo excluye. El build usa `web-app/.env.production` (API de Railway).
- El bundle standalone en prod debe redirigir al shell vanilla (script en `web-app/index.html` + whitelist en `menu.js`, §14). Nunca `window.location.href='/...'` absoluto desde el bundle: la raíz del sitio sale de `raizDelSitio` (`web-app/src/lib/shellNav.ts`), que sirve en la raíz del dominio y bajo un subpath ([[feedback_redirect_iframe_subpath]]).
- **Pages redirige `x.html` → `x` (308) conservando el query string.** Código que arme una ruta desde `location.pathname` no puede suponer el `.html` (caso: `admin_tablas.html` suelto armaba el `?modulo=` de la whitelist, arreglado el 2026-10-27).
- **Verificar un deploy:** el estado de cada build se lee por la API de Cloudflare (proyecto `zaris-zge`, deployments) o comparando el `<script src>` de `https://zge.zaris.com.ar/web-app/dist/` con el de `https://zaris-zge.pages.dev/web-app/dist/`.

## 33. Módulos Turnos y Entradas

> **Movido a la skill `modulo-turnos-entradas`** (`.claude/skills/modulo-turnos-entradas/SKILL.md`), que carga on-demand. Modelo de prestaciones (mig 71), recurso copiado al turno, ocupación espejo, historia de atención (`turno_atencion`), scoping por nivel, endpoints, frontend (5 tabs), Entradas (eventos con `id_espacio`) y los autoservicios públicos viven ahí. Ancla §33 conservada para las refs cruzadas.

## 34. Módulo OT — frontend dedicado del Supervisor (crear y asignar la OT; sin agenda desde 2026-10-21)

> **Movido a la skill `modulo-ot`** (`.claude/skills/modulo-ot/SKILL.md`), que carga on-demand. Flujo del supervisor (crear OT + agendar), `PlanificadorOT`, slots libres por recurso, auto-asignar, las 3 mesas (Supervisor/Agente/Auditoría), guard de nivel ≤2, bypass `es_auditor` de admin y adjuntos de evidencia de OT (`ot_adjuntos`) viven ahí. Ancla §34 conservada para las refs cruzadas.

## 35. Módulo Trámites / Expedientes

> **Movido a la skill `modulo-tramites`** (`.claude/skills/modulo-tramites/SKILL.md`), que carga on-demand. Filosofía catálogo/instancia, tablas (catálogo + instancias + aprobaciones por etapa), migraciones, seeds, endpoints (operativo + admin builder), servicios, reglas críticas (firma, retención/purga, cron), storage Supabase y todos los quirks viven ahí. Ancla §35 conservada para las refs cruzadas.

## 36. Ayuda: base de conocimiento de preguntas (reemplaza a los manuales)

> **Las ayudas son una base de conocimiento de preguntas, no manuales por módulo (César, 2026-10-22).** Fase 1, el vecino (2026-12-10): lupa en todos los encabezados del portal, `GET /api/v1/publico/ayuda`. Fase 2, el personal (2026-12-10): lupa en la barra superior del shell (`frontend/js/ayuda.js`, que montan el shell, `frontend/login.html` y el AppShell de desarrollo), `GET /api/v1/ayuda` con sesión (solo los módulos que la cuenta puede ver, `Cache-Control: no-store`) y `GET /api/v1/publico/ayuda/ingreso` sin sesión (solo el tema `ingreso`). Fase 3, la app de agentes (2026-12-11): audiencia propia `agentes` (mig 155), lupa en todas las barras de `zaris-agentes`, `GET /api/v1/ayuda/agentes` (solo las preguntas de las pestañas que la app le muestra a la cuenta: `modulos_ayuda_agentes`, mismo criterio que `zaris-agentes/src/lib/permisos.ts`) y `GET /api/v1/publico/ayuda/agentes/ingreso` (sin sesión o con clave temporal). Las preguntas se editan en Maestros (las de ZARIS solo el super; las del municipio, su administrador). **No se crean ni se actualizan `docs/manual_*.html`**: todos, también `docs/manual_app_agentes.html`, son un aviso que manda a la lupa. Reglas:
> - **Un cambio de pantalla del portal, del backoffice o de la app de agentes revisa las preguntas de esa pantalla** (`pantalla` y textos que nombran botones). La verdad del contenido de ZARIS es **prod** (el super puede editarlo): una corrección se escribe como migración de datos que actualiza por `codigo` partiendo del texto de prod, nunca pisando con el de local.
> - **Lo que una respuesta dice que PASA (estado en que queda algo, quién recibe un aviso, si se asigna solo) se verifica en el backend, no en el texto de la pantalla**: la app puede tener frases viejas. Caso 2026-12-11: «el reclamo pasa a auditoría» copiado de la app de agentes, falso desde la mig 112 (corregido con la 155c). Una corrección que pisa texto de ZARIS lleva en el `WHERE` el `md5` del texto original, así no pisa lo editado en Maestros.
> - **Cada audiencia tiene sus listas de temas y pantallas** (CHECK de las migs 153/154/155): las pantallas del personal empiezan con `bo_`, las de la app de agentes con `ag_` y las del vecino con ninguna de las dos. Las listas viven en `services/ayuda.py`, en el CHECK, en las opciones de `admin_tablas.html` y, las del shell, en `PANTALLAS_SHELL` de `frontend/js/ayuda.js` (con la ruta que las marca y su enlace); una pantalla nueva del portal va también en `zaris-vecinos/src/lib/ayuda.ts`, y una de la app de agentes en `zaris-agentes/src/lib/ayuda.ts`. `smoke_ayuda.py` falla si no coinciden (los dos archivos de las apps los lee del repo hermano; si no está al lado, saltea ese chequeo). **Ruta nueva del backoffice ⇒ sumarla a esas listas** (sin eso, la lupa abre sin «Sobre esta pantalla»). **Publicar el backend antes que el frontend**: una pantalla que el backend no conoce da 422.
> - Una respuesta del vecino no lleva números que el portal vuelva teléfono (números cortos de emergencia, 0800, 8 dígitos o más) salvo que deba poder llamarse; lo controla `smoke_ayuda.py`.
> - Diseño y planes: `planes/superpowers/specs/2026-12-10-base-conocimiento-design.md`, `planes/superpowers/plans/2026-12-10-base-conocimiento-vecino.md`, `planes/superpowers/plans/2026-12-10-base-conocimiento-personal.md`, `planes/superpowers/specs/2026-12-11-base-conocimiento-agentes-design.md`, `planes/superpowers/plans/2026-12-11-base-conocimiento-agentes.md`.

## 37. Módulo Guías — retirado (2026-12-10)

El módulo React `/guias` y las skills `modulo-guias` y `generar-manual` se retiraron al pasar la ayuda del personal a la base de conocimiento (§36). El helper `urlDocs` se borró el 2026-12-11, cuando la app de agentes tuvo su lupa y su guía pasó a aviso. Ancla §37 conservada para las refs cruzadas.

## 38. Auth público de ciudadanos (App Vecinos)

> **Movido a la skill `modulo-app-vecinos`** (`.claude/skills/modulo-app-vecinos/SKILL.md`), que carga on-demand. Modelo scope `publico` vs `agente`, tablas (credencial/canal/push), endpoints de auth, activación/recovery/lockout/anti-enumeración, alta pública en UN PASO (ficha completa), alta por agente, autoservicio logueado del vecino, push y quirks viven ahí. La PWA `zaris-vecinos` NO se documenta acá (repo separado). Ancla §38 (y sub-refs §38 mono-municipio) conservada para las refs cruzadas.

## 39. Módulo Usuarios — estado y deuda crítica (QA 2026-05-19)

> **Movido a la skill `modulo-usuarios`** (`.claude/skills/modulo-usuarios/SKILL.md`), que carga on-demand. Stack **React** (`web-app/src/modules/usuarios/`, migrado 2026-07-16; el vanilla `frontend/usuarios.html` fue borrado), maestro de cuentas con permisos por usuario integrados (`PermisosPanel`) + catálogo de módulos, form (subárea/externo), auditoría de login (`usuario_login_log`), regla 1:1 agente↔usuario, invariante de integridad de cuentas (cron sin-vínculo mig 77), clave temporal + cambio forzado (mig 78) y login por email exacto viven ahí. Ancla §39 conservada para las refs cruzadas.

## 40. Reportes vs guías de QA — qué se versiona y qué no

**Distinguir dos artefactos distintos:**

1. **Reportes de QA** (`reporte_pruebas_<bloque>_YYYY-MM-DD.md`, generados por `/qa-report-template`): el **resultado** de una corrida de pruebas. Pueden contener PoCs reproducibles de vulnerabilidades (payloads XSS, endpoint sin auth + cómo explotarlo). **NO se commitean mientras tengan PoCs de hallazgos sin resolver** — el repo es público vía GH Pages (§6 + memoria [[reference_gh_pages_publica_todo_lo_commiteado]]), commitear eso = publicar guía de explotación.
   - **SÍ se pueden versionar** cuando: (a) los hallazgos están **resueltos**, **y** (b) el reporte **no tiene payloads explotables** (verificar con `grep -cE "<script>|javascript:|onerror=|alert\("` → debe dar 0). Caso real 2026-05-22: `planes/archivo/reporte_pruebas_admin_tablas_2026-05-17.md` se versionó tras confirmar 0 payloads + bugs resueltos.
   - Si tiene PoCs activos: mantener untracked, o archivar reescrito sin PoCs en `docs/qa-archive/`.

2. **Guías de QA** (`docs/qa_<modulo>.html`): el **plan de pruebas** para el tester humano — pasos + resultado esperado + columna PASS/FAIL. NO contienen PoCs (describen qué probar, no cómo explotar). **Se versionan normalmente** en `docs/`, servidas como `https://zge.zaris.com.ar/docs/qa_<modulo>.html`. Formato canónico: `docs/qa_reclamos_ot.html` y `docs/qa_tramites.html` (hero naranja + índice + tablas de casos + preguntas guía + glosario, sin emoji §13). **NO se registran en el módulo Guías** (ese es para manuales operativos del producto §37); las guías QA se comparten por link directo al tester. Generarlas con datos reales de prod (usuarios por rol con subárea, IDs/códigos reales).

**Regla operativa:**
- `.gitignore` no excluye los reportes — quedan visibles en `git status` como recordatorio de deuda.
- Antes de versionar cualquier `.md`/`.html` de QA: `grep` de payloads + confirmar hallazgos resueltos.
- Nunca incluir reportes con PoCs activos en commits ni en mensajes de PR.
- **NINGÚN artefacto trackeado lleva credenciales de PROD (email + password, o URL-de-prod + credencial), ni siquiera los que "se sienten internos": guías QA HTML, skills de `.claude/`, smokes `.ps1`, scripts `seed_*.py`.** Todo lo trackeado es público vía GH Pages ([[reference_gh_pages_publica_todo_lo_commiteado]]). Las credenciales de testing viven en `credenciales-testing/` (fuera del repo); las guías/skills las **referencian**, no las incrustan. Antes de commitear uno de esos archivos, grepear `email + password` de prod. Cazado en la auditoría 2026-07-18 (`123456` de 12 cuentas, incl. admins, publicado) — ver [[feedback_credenciales_prod_en_artefactos_internos]]. **Historial purgado el 2026-09-20** (`git filter-repo`: la clave de testing quedó `[redactado]` en las versiones históricas; el árbol de `main` no cambió): **todo SHA anterior a esa fecha cambió** — mapa viejo→nuevo en `docs/commit-map-purga-2026-09-20.txt`; si un `git show <sha>` citado en una doc o memoria vieja da "unknown revision", resolverlo ahí. `123456` sigue siendo la clave dev LOCAL en HEAD (seeds, smokes con default dev) y no debe tocarse; otra purga futura tiene que volver a ser quirúrgica (solo blobs fuera del árbol de `main`). **Toda purga se cierra con el pedido a GitHub Support EN LA MISMA SESIÓN:** GitHub sigue sirviendo los commits viejos (con el dato) por SHA, y el mapa viejo→nuevo publicado en `docs/` hace públicos esos SHA. Support pide el repo, la cantidad de PRs afectados, el «first changed commit» de cada reescritura y si quedaron objetos LFS huérfanos. Los first changed commits se calculan desde el bundle pre-purga. Las dos purgas de 2026 se pidieron recién el 2026-10-22.

## 41. Módulo Config (React) + estándar de verificación en la interfaz

> **Cuerpo del módulo movido a la skill `modulo-config`** (`.claude/skills/modulo-config/SKILL.md`), que carga on-demand. Los 2 tabs (Sistema tipado, Identidad — permisos por usuario y catálogo de módulos se mudaron al módulo Usuarios el 2026-07-16), los bugs de navegación en iframe (`window.location` absoluto, `NavLink` relativo) y el quirk de `configuracion_general.tipo` NOT NULL en prod viven ahí. Ancla §41 conservada para las refs cruzadas. **El "Estándar OBLIGATORIO: verificar navegación/UI en la interfaz" de abajo es transversal y QUEDA acá** (aplica a cualquier módulo React, no solo Config).

### Estándar OBLIGATORIO: verificar navegación/UI en la interfaz, no en el código

**Todo cambio de navegación/routing/UI se verifica abriendo el navegador y reproduciendo el flujo real ANTES de declararlo terminado.** Para el humano la realidad vive en la interfaz; el código es una hipótesis. Endpoint que existe + tipo que matchea + ruta mapeada pueden seguir dando pantalla rota. Procedimiento (memoria [[feedback_verificar_forms_navegando_mandatorio]]):

1. Entorno correcto: prod si ya está deployado, o local con proxy `/zaris-zge/` si toca subpath.
2. **Confirmar que el iframe carga el bundle NUEVO** antes de juzgar — Pages puede servir el nuevo pero el iframe sirve el viejo cacheado (§ memoria iframe cache). Cache-bust: `frame.src='about:blank'` → `frame.src='...?_cb='+Date.now()+'#/ruta'`, verificar el hash del `<script src>` del iframe = último commit. **Después, entrar por el menú lateral antes de probar navegación:** con `?_cb=` el iframe queda en otra URL que la del menú, y un clic del menú carga un documento nuevo en vez de cambiar el `#` (así una prueba de «cambios sin guardar» pasa o falla por motivos falsos; cazado 2026-12-11).
3. Recorrer **TODAS las vías de navegación que el usuario tiene a mano**: cada tab/botón, ida y vuelta, saltando entre secciones. NO entrar a cada vista por URL directa — eso oculta bugs de links relativos. El gesto humano es clickear, no tipear URLs.
4. Recién entonces declarar verificado. Si no lo hice, decirlo explícito.

> Caso 2026-05-22: declaré "Config completado" dos veces con bugs vivos porque verifiqué entrando por URL directa (no clickeando tabs) y porque el iframe servía bundle cacheado. "Entré a la URL y cargó" ≠ "navegué el módulo como un usuario".

## 42. Módulo Encuestas (CSAT) — Reglas de negocio

> **Movido a la skill `modulo-encuestas`** (`.claude/skills/modulo-encuestas/SKILL.md`), que carga on-demand. Tablas, disparo automático (reclamos + turnos), `encuesta_envio` polimórfico, anti-fatiga, delay/expiración, dispatcher (`X-Dispatcher-Token`), form público por token, email vía Resend, sanitización PII y quirks SQL viven ahí. Ancla §42 conservada para las refs cruzadas.

## 43. Módulo Datos (BI — Análisis de datos)

> **Movido a la skill `modulo-bi`** (`.claude/skills/modulo-bi/SKILL.md`), que carga on-demand. Estructura Landing→Operativo, reglas obligatorias de visualización (Recharts 2.15, etiqueta de total + pastilla oscura, drill-down, Exportar CSV), convenciones de backend (área vía subárea, municipio del JWT, agregación 100% en SQL) y datos demo viven ahí. Ancla §43 conservada para las refs cruzadas.

## 44. Módulo Emergencias (COM)

> **Movido a la skill `modulo-emergencias`** (`.claude/skills/modulo-emergencias/SKILL.md`), que carga on-demand. DB/migs, FSM de eventos, denunciante polimórfico, numerador anual, permisos por subárea, frontend React (tablero/recepción/detalle), endpoint público App Vecinos y smoke viven ahí. Plan completo en `planes/PLAN_MODULO_EMERGENCIAS.md`. Ancla §44 (y la sub-referencia §44-permisos) conservada para las refs cruzadas.

## 45. Hilo conductor común — `ESTADO.md` versionado (sincronización Cesar ↔ Roy)

Trabajamos **dos personas con Claude Code separados** (Cesar `CesarZeta` admin + Roy `roymanrafael` write). La memoria privada de Claude Code de cada uno **NO la ve el otro** — por eso el estado de avance y los pendientes **NO pueden vivir solo ahí**. La única superficie compartida es el **repo git**. Por eso existe un archivo **`ESTADO.md` versionado en la raíz de cada repo** (`zaris-zge` y `zaris-vecinos`): es el **hilo conductor común**, lo PRIMERO que se lee al retomar y lo que se ACTUALIZA al cerrar sesión.

- **Qué es:** documento **vivo y corto** — foto del estado actual (En curso / Pendientes / Hecho reciente / mapa de fuentes de verdad). NO es bitácora histórica (eso vive en `HISTORIAL_MIGRACIONES.md`, `planes/PLAN_*.md` y la memoria privada de cada uno).
- **Un `ESTADO.md` por repo:** el de `zaris-zge` cubre backoffice/backend; el de `zaris-vecinos` cubre la PWA. Cada uno linkea al otro. El que trabaja en un repo lee/edita el `ESTADO.md` de ESE repo.
- **Regla de oro (la que evita la desincronización que motivó esto):** **todo pendiente o avance que el otro colaborador necesite saber va al `ESTADO.md` (o al `planes/PLAN_*.md` correspondiente), NO solo a la memoria privada.** Si un pendiente vive únicamente en tu memoria de Claude Code, el otro NO lo ve y va a chocar. La memoria privada es complemento personal, nunca la fuente de verdad compartida.
- **Cuándo se actualiza:**
  - **Al cerrar sesión** (skill `/cierre-sesion`, paso 4): actualizar el/los `ESTADO.md` afectados **ANTES** de volcar a la memoria privada. Si la sesión tocó la PWA, actualizar también `zaris-vecinos/ESTADO.md`.
  - **Al iniciar / pedir estado** (skill `/estado-proyecto`): leer el/los `ESTADO.md` como primer insumo del estado conceptual (antes que la memoria privada, que puede estar atrasada respecto de lo que pusheó el otro).
- **Mantenerlo corto: tamaño objetivo ~12 KB; si al cerrar sesión supera ~15 KB, se poda en ese mismo cierre.** "Hecho reciente" se poda (máx ~10 líneas); lo viejo se borra (ya está en el historial); "Última actualización" es la foto de la ÚLTIMA sesión, no acumulativa; un ítem tachado que ya no aporta contexto se borra, no se deja tachado. (El 2026-09-20 llegó a 63 KB por acumular; la poda del 2026-09-22 lo bajó a 13 KB.) Verificar contra git/prod antes de declarar algo hecho (`feedback_verificar_siempre_antes_de_opinar`).
- **Roadmaps detallados** siguen en `planes/PLAN_APP_VECINOS.md` / `planes/PLAN_MODULO_EMERGENCIAS.md`; el `ESTADO.md` los apunta, no los duplica.

