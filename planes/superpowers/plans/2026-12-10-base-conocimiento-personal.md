# Base de conocimiento — fase 2 (personal del municipio) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Quien trabaja en el backoffice toca una lupa en la barra superior, en cualquier módulo, y encuentra la respuesta sin salir de lo que está haciendo; los manuales del backoffice y el módulo Guías se retiran.

**Architecture:** Las dos tablas de la fase 1 se reusan con la audiencia `interno`; la migración 154 separa por audiencia las listas cerradas de temas y pantallas. `buscar_ayuda` recibe la lista de módulos a mostrar: para el vecino, los habilitados del municipio; para el personal, los `modulos_permitidos` de la cuenta. Dos endpoints: `GET /api/v1/ayuda` (con sesión) y `GET /api/v1/publico/ayuda/ingreso` (sin sesión, solo el tema «Ingresar a ZARIS»). Un panel vanilla único (`frontend/js/ayuda.js`) lo montan el shell, el login y el AppShell de desarrollo.

**Tech Stack:** PostgreSQL 17, FastAPI + SQLAlchemy async, shell vanilla (`index.html`, `menu.js`), Maestros vanilla, React 19 (solo el AppShell de desarrollo).

**Spec:** `planes/superpowers/specs/2026-12-10-base-conocimiento-design.md` (fase 1 en prod; este plan es la fase 2 que el spec deja «en su propio plan»).

## Decisiones de César para la fase 2 (2026-12-10)

1. **Solo el backoffice.** La app de agentes queda para una fase 3 y conserva `docs/manual_app_agentes.html` mientras tanto.
2. **Lupa también en el ingreso** (`frontend/login.html`), sin sesión, **solo con las preguntas del tema «Ingresar a ZARIS»**; nunca las de los módulos.
3. **Contenido de todos los módulos** en la primera carga (estimado 120 a 160 preguntas). César revisa la lista de preguntas antes de que se escriban las respuestas.
4. **Filtro solo por módulo:** cada persona ve las preguntas de los módulos que puede ver; lo que depende del nivel lo aclara la respuesta («si sos supervisor…»). Sin columna de nivel.

## Global Constraints

- Migraciones **154** (DDL) y **154b** (contenido); si al aplicarlas ya hay una 154, se toma el siguiente número (CLAUDE.md §21). La 154 lleva `DROP CONSTRAINT`: en prod la corre César en el SQL Editor; la 154b va por MCP.
- No se crean tablas: se reusan `ayuda_pregunta_global` y `ayuda_pregunta`. `ayuda_pregunta` sigue fuera de `CATALOGOS_COPIABLES`.
- Las listas cerradas viven en tres lugares (CHECK de la base, `backend/app/services/ayuda.py`, `frontend/admin_tablas.html`) y la de pantallas del backoffice en un cuarto (`frontend/js/ayuda.js`); `smoke_ayuda.py` verifica que coincidan.
- Todo código de pantalla del personal empieza con `bo_`; ningún código de pantalla del vecino empieza así.
- Códigos de las preguntas de ZARIS del personal: `interno.<tema>.<accion>` (`interno.reclamos.crear`).
- Municipio: `GET /api/v1/ayuda` solo con `municipio_actual`; `GET /api/v1/publico/ayuda/ingreso` solo con `municipio_de_origen`. Nunca de un parámetro.
- Rate limit del endpoint público con clave `ayudaint:{ip}`, 60 por minuto.
- `respuesta` es texto plano: el panel la arma con `textContent`, nunca con `innerHTML`.
- `enlace` guarda un código de pantalla; el panel lo traduce a la URL del shell y navega con `shellNavigate`. Solo hay «Ir a…» hacia pantallas enlazables (las que no llevan un id en la ruta).
- El panel vive en el shell, encima del iframe: abrirlo o cerrarlo no recarga el módulo.
- Assets del shell con `?v=` bumpeado al tocarlos (§14). Texto visible con acentos y voseo. La palabra del regex `h[u]sky` no aparece en ningún lado.
- Migración en prod **antes** del push del código que la lee. Push directo a `main` con todo en verde.

### Temas por audiencia (`codigo` → nombre, en este orden)

**Vecino** (sin cambios): `portal` Usar el portal · `cuenta` Tu cuenta · `reclamos` Reclamos · `tramites` Trámites · `turnos` Turnos · `entradas` Entradas y eventos · `emergencias` Emergencias · `empresas` Empresas · `avisos` Avisos · `privacidad` Tus datos y privacidad.

**Personal:** `ingreso` Ingresar a ZARIS · `sistema` Usar ZARIS · `cuenta` Tu cuenta · `emergencias` Emergencias · `reclamos` Reclamos · `ot` Órdenes de trabajo · `turnos` Turnos · `entradas` Entradas y eventos · `tramites` Trámites · `agenda` Agenda · `padron` Vecinos y empresas · `datos` Datos · `encuestas` Encuestas · `maestros` Maestros · `usuarios` Usuarios y permisos · `configuracion` Configuración · `municipios` Municipios.

### Pantallas del personal

Del **ingreso** (`frontend/login.html`, se marcan por el formulario visible): `bo_ingreso` (`#login-form`) · `bo_segundo_factor` (`#codigo-form`) · `bo_vincular_app` (`#vincular-form`) · `bo_codigo_emergencia` (`#emergencia-panel`) · `bo_recuperar_clave` (`#recuperar-pass-form`, `#resetear-pass-form`) · `bo_recuperar_usuario` (`#recuperar-user-form`) · `bo_clave_temporal` (`#cambio-form`). Ninguna es enlazable.

Del **shell** (se marcan por la URL del iframe; rutas React relativas a `web-app/dist/index.html#`; «—» = no enlazable). El orden importa: las rutas fijas antes que las que tienen un parámetro.

| código | rutas que la marcan | enlace |
|---|---|---|
| `bo_inicio` | `/dashboard` | `/dashboard` |
| `bo_perfil` | `/perfil` | `/perfil` |
| `bo_emergencias` | `/emergencias` | `/emergencias` |
| `bo_emergencia_recepcion` | `/emergencias/recepcion` | `/emergencias/recepcion` |
| `bo_emergencia_detalle` | `/emergencias/evento/:id` | — |
| `bo_reclamos` | `/reclamos` | `/reclamos` |
| `bo_reclamo_form` | `/reclamos/nuevo`, `/reclamos/:id/editar` | `/reclamos/nuevo` |
| `bo_reclamo_detalle` | `/reclamos/:id` | — |
| `bo_ot_supervisor` | `/ot`, `/ot/supervisor` | `/ot/supervisor` |
| `bo_ot_agente` | `/ot/agente` | `/ot/agente` |
| `bo_ot_auditoria` | `/ot/auditoria` | `/ot/auditoria` |
| `bo_turnos` | `/turnos` | `/turnos` |
| `bo_turnos_mesa` | `/turnos/mesa` | `/turnos/mesa` |
| `bo_turnos_lista` | `/turnos/lista` | `/turnos/lista` |
| `bo_mis_turnos` | `/turnos/mis-turnos` | `/turnos/mis-turnos` |
| `bo_turnos_agenda` | `/turnos/agenda` | `/turnos/agenda` |
| `bo_turnos_atendidos` | `/turnos/atendidos` | `/turnos/atendidos` |
| `bo_turnos_consultas` | `/turnos/consultas` | `/turnos/consultas` |
| `bo_turnos_prestaciones` | `/turnos/prestaciones` | `/turnos/prestaciones` |
| `bo_entradas` | `/entradas` | `/entradas` |
| `bo_tramites` | `/tramites` | `/tramites` |
| `bo_tramites_mi_bandeja` | `/tramites/mi-bandeja` | `/tramites/mi-bandeja` |
| `bo_tramite_nuevo` | `/tramites/nuevo` | `/tramites/nuevo` |
| `bo_tramites_config` | `/tramites/config`, `/tramites/config/:id` | `/tramites/config` |
| `bo_tramite_detalle` | `/tramites/:numero` | — |
| `bo_agenda` | `/agenda`, `/agenda/timeline`, `/agenda/mensual` | `/agenda` |
| `bo_agenda_eventos` | `/agenda/eventos` | `/agenda/eventos` |
| `bo_agenda_disponibilidad` | `/agenda/disponibilidad` | `/agenda/disponibilidad` |
| `bo_agenda_conflictos` | `/agenda/conflictos` | `/agenda/conflictos` |
| `bo_agenda_config` | `/agenda/config` | `/agenda/config` |
| `bo_contactos` | `/contactos` | `/contactos` |
| `bo_ciudadanos` | `/ciudadanos`, `/ciudadanos/buscar`, `/ciudadanos/listado` | `/ciudadanos` |
| `bo_ciudadano_ficha` | `/ciudadanos/nuevo`, `/ciudadanos/:id`, `/ciudadanos/:id/editar`, `/ciudadanos/:id/interacciones` | — |
| `bo_empresas` | `/empresas`, `/empresas/buscar`, `/empresas/listado` | `/empresas` |
| `bo_empresa_ficha` | `/empresas/nuevo`, `/empresas/:id`, `/empresas/:id/editar`, `/empresas/:id/interacciones` | — |
| `bo_datos` | `/bi` | `/bi` |
| `bo_datos_operativo` | `/bi/operativo`, `/bi/operativo/*` | `/bi/operativo` |
| `bo_datos_ejecutivo` | `/bi/ejecutivo` | `/bi/ejecutivo` |
| `bo_datos_atencion` | `/bi/atencion` | `/bi/atencion` |
| `bo_datos_vecino360` | `/bi/vecino360` | `/bi/vecino360` |
| `bo_datos_tramites` | `/bi/tramites/*` | `/bi/tramites/operativo` |
| `bo_datos_kpi` | `/bi/kpi` | `/bi/kpi` |
| `bo_encuestas` | `/encuestas` | `/encuestas` |
| `bo_encuestas_contacto` | `/encuestas/contacto` | `/encuestas/contacto` |
| `bo_encuestas_envios` | `/encuestas/envios` | `/encuestas/envios` |
| `bo_encuestas_plantillas` | `/encuestas/plantillas` | `/encuestas/plantillas` |
| `bo_maestros` | `frontend/admin_tablas.html` (cualquier `?tabla=`) | `frontend/admin_tablas.html` |
| `bo_usuarios` | `/usuarios`, `/usuarios/maestro` | `/usuarios` |
| `bo_usuarios_modulos` | `/usuarios/permisos`, `/usuarios/modulos` | `/usuarios/modulos` |
| `bo_accesos_super` | `/usuarios/accesos-super` | `/usuarios/accesos-super` |
| `bo_config_sistema` | `/config`, `/config/sistema` | `/config/sistema` |
| `bo_config_identidad` | `/config/identidad` | `/config/identidad` |
| `bo_municipios` | `/municipios` | `/municipios` |
| `bo_municipio_alta` | `/municipios/alta` | `/municipios/alta` |
| `bo_super_administradores` | `/municipios/super-administradores` | `/municipios/super-administradores` |
| `bo_municipio_ficha` | `/municipios/:id` | — |

Antes de escribir la lista en código, el implementador confirma cada ruta contra el `index.tsx` de su módulo (`web-app/src/modules/*/index.tsx`) y la de los ítems del menú en `index.html`; una ruta que no exista se corrige en la tabla de este plan en el mismo commit.

## Review Focus

1. **El super administrador cambia de municipio en «Operando en»:** la ayuda pasa a ser la del municipio elegido (preguntas propias y módulos habilitados de ese municipio), sin recargar. Lo cubre el smoke (Task 2) y el recorrido (Task 4).
2. **Abrir la lupa con un formulario a medio cargar en el iframe** (un reclamo nuevo): al cerrar el panel o seguir «Ir a…» hacia la misma pantalla, lo cargado sigue ahí. Lo cubre el recorrido (Task 4).
3. **Una pantalla que no está en la lista** (un módulo nuevo, una ruta mal escrita): el panel abre sin «Sobre esta pantalla», manda la búsqueda sin `pantalla` y no muestra ningún error. Lo cubre el recorrido (Task 4).
4. **La sesión vence con el panel abierto:** el 401 de `/api/v1/ayuda` lleva al login como cualquier 401 del shell, no deja el panel en «Cargando…». Lo cubre el recorrido (Task 4) con un token vencido a mano.
5. **Una cuenta sin el módulo** (Gestión sin Datos; un override que quita Reclamos): no ve las preguntas de ese módulo, ni al buscar una palabra que solo aparece ahí. Lo cubre el smoke (Task 2).

---

### Task 1: Migración 154 — listas cerradas por audiencia

**Files:**
- Create: `backend/migrations/154_ayuda_listas_por_audiencia.sql`
- Modify: `backend/app/services/ayuda.py` (solo las listas)
- Modify: `backend/smoke_ayuda.py` (función `valores_check` y los asserts de listas)

**Interfaces:**
- Produces: en `services/ayuda.py`, `TEMAS_VECINO` (la lista que hoy se llama `TEMAS`, renombrada; grep de usos), `TEMAS_INTERNO: list[tuple[str, str]]`, `PANTALLAS_INTERNO: tuple[str, ...]` (todas las `bo_*`, primero las del ingreso) y `PANTALLAS_INGRESO: tuple[str, ...]` (las siete del login), con el contenido y el orden de las tablas de este plan.
- Produces: CHECKs `ck_<tabla>_tema`, `ck_<tabla>_pantalla`, `ck_<tabla>_enlace` en `ayuda_pregunta_global` y `ayuda_pregunta`, con la forma `(audiencia = 'vecino' AND col IN (…)) OR (audiencia = 'interno' AND col IN (…))` (con `col IS NULL OR …` en pantalla y enlace). `ayuda_plegar` con `SET search_path = pg_catalog, public`.

- [ ] **Step 1: En `smoke_ayuda.py`, `valores_check(defn) -> dict[str, list[str]]`** devuelve las listas por audiencia (`{"vecino": [...], "interno": [...]}`); los asserts pasan a comparar `ck_*_tema` con `TEMAS_VECINO`/`TEMAS_INTERNO` y `ck_*_pantalla`/`ck_*_enlace` con `PANTALLAS_VECINO`/`PANTALLAS_INTERNO`, y agregar las constantes a `services/ayuda.py`. Sumar: `INSERT` de una pregunta `interno` con `pantalla = 'turnos'` falla con `CheckViolation`; una `vecino` con `pantalla = 'bo_turnos'` también.
- [ ] **Step 2: Correr `python smoke_ayuda.py` en local** (desde `backend/`, `ENV_FILE=.env.local`). Esperado: fallan los asserts nuevos de listas.
- [ ] **Step 3: Escribir la 154**: `ALTER TABLE … DROP CONSTRAINT IF EXISTS` + `ADD CONSTRAINT` de los seis CHECKs de cada tabla (tema, pantalla, enlace), con el mismo `DO $$ FOREACH` de la 153 y las listas de este plan; `ALTER FUNCTION ayuda_plegar(text) SET search_path = pg_catalog, public`. Antes de escribirla, `SELECT DISTINCT audiencia, tema, pantalla, enlace` en local y en prod (MCP): todo lo cargado tiene que cumplir los CHECKs nuevos.
- [ ] **Step 4: Aplicar en local** (psql) y correr `python smoke_ayuda.py` con `DB_BARRERA=true` y `false`. Esperado: todo verde.
- [ ] **Step 5: Commit** `feat(ayuda): listas de temas y pantallas por audiencia (mig 154)`. En prod la corre César en el SQL Editor; se verifica por MCP (`pg_get_constraintdef`) antes del push de la Task 2.

### Task 2: Servicio y endpoints de la ayuda del personal

**Files:**
- Modify: `backend/app/services/ayuda.py`
- Modify: `backend/app/api/routes/publico_ayuda.py` (ruta `/ayuda/ingreso`)
- Create: `backend/app/api/routes/ayuda.py`
- Modify: `backend/app/main.py` (registrar el router)
- Create: `backend/smoke_ayuda_interna.py`

**Interfaces:**
- Consumes: CHECKs de la Task 1.
- Produces:
  - Las listas de la Task 1.
  - `temas_de(audiencia: str) -> list[tuple[str, str]]`.
  - `buscar_ayuda(db, id_municipio: int, audiencia: str, q: str | None, pantalla: str | None, modulos: list[str], temas: list[str] | None = None, limite: int = 30) -> list[dict]`: `modulos` reemplaza al cálculo interno (una pregunta con `modulo` sale solo si está en la lista); `temas`, si viene, limita a esos temas. El orden por tema usa `temas_de(audiencia)`.
  - `async modulos_ayuda_vecino(db, id_municipio) -> list[str]` (lo que hoy calcula `buscar_ayuda`: habilitados ∩ `MODULOS_AYUDA`).
  - `GET /api/v1/ayuda?q=&pantalla=` → `{"temas": [{codigo, nombre}], "preguntas": [...]}`, mismo formato que el público. `get_current_user` + `municipio_actual`; `modulos = modulos_permitidos(db, id_usuario, nivel_real, id_municipio_actual)`; `pantalla` fuera de `PANTALLAS_INTERNO` → 422; `q` `max_length=100`; `Cache-Control: private, max-age=60`.
  - `GET /api/v1/publico/ayuda/ingreso?q=&pantalla=` → mismo formato, `audiencia='interno'`, `temas=['ingreso']`, `modulos=[]`, `pantalla` fuera de `PANTALLAS_INGRESO` → 422, rate limit `ayudaint:{ip}`. Declarada antes de cualquier ruta con parámetro del router.

- [ ] **Step 1: Escribir `smoke_ayuda_interna.py`** (mismo esqueleto que `smoke_ayuda.py`: in-process ASGI, datos de prueba como dueño con `SesionSistema`, limpieza al final, municipio de prueba y uno de aislamiento). Casos:
  - sin token → 401; con token de nivel 3 → 200 y solo preguntas `interno` (ninguna `vecino` aunque coincida el texto);
  - una pregunta global con `modulo='bi'` la ve un administrador y no una cuenta de nivel 4 (Datos es desde el nivel 2), ni al buscar una palabra que solo está en ella;
  - un override en `usuario_modulos` que le quita `reclamos` a una cuenta esconde las preguntas de Reclamos;
  - una pregunta propia del municipio A no sale en el B; el super con `X-Municipio: A` ve la de A y con `B` no;
  - un módulo deshabilitado en el municipio esconde sus preguntas al administrador;
  - `pantalla=turnos` → 422; `pantalla=bo_turnos_mesa` pone primero, a igual relevancia, las de esa pantalla; `q` de 101 caracteres → 422; `q='%%%'` → 200 con lista vacía;
  - público `/ayuda/ingreso`: sin token 200, solo tema `ingreso` (una pregunta `interno` de tema `reclamos` no sale, ni buscándola); `pantalla=bo_turnos` → 422;
  - el público del vecino `/publico/ayuda` sigue sin devolver preguntas `interno`;
  - `temas` de la respuesta = `TEMAS_INTERNO` en el autenticado.
- [ ] **Step 2: Correrlo.** Esperado: falla (no existe la ruta).
- [ ] **Step 3: Implementar** servicio, router `ayuda.py` y la ruta pública; actualizar `publico_ayuda.py` para usar `modulos_ayuda_vecino` y `temas_de('vecino')`.
- [ ] **Step 4: Correr `smoke_ayuda_interna.py` y `smoke_ayuda.py`** con `DB_BARRERA=true` y `false`, y `pyflakes backend/app | grep "undefined name"` vacío. Esperado: todo verde.
- [ ] **Step 5: Commit** `feat(ayuda): endpoints de la ayuda del personal`.

### Task 3: Maestros con las listas del personal

**Files:**
- Modify: `frontend/admin_tablas.html` (constantes `PANTALLAS_AYUDA`, opciones de tema y módulo en `SCHEMAS.ayuda_pregunta` y `ayuda_pregunta_global`, hints)
- Modify: `backend/smoke_ayuda.py` (`opciones_html`)

**Interfaces:**
- Consumes: listas de la Task 2.
- Produces: en los dos formularios, `tema` con los temas de las dos audiencias (etiqueta con prefijo «Portal · » o «Personal · »; `cuenta`, que está en las dos, sin prefijo), `pantalla` y `enlace` con las dos listas (etiquetas «Portal · Turnos», «Personal · Turnos: mesa del día»), `modulo` con los 16 códigos de `modulos` (etiqueta = `modulos.nombre`). Hints sin «vecino»: pregunta «Como la haría quien la busca», módulo «Si el municipio no tiene ese módulo, o la persona no puede verlo, la pregunta no se muestra».

- [ ] **Step 1: En `smoke_ayuda.py`, `opciones_html`** compara las opciones de Maestros con la unión ordenada de las listas del servicio (vecino primero). Correrlo: falla.
- [ ] **Step 2: Cambiar `admin_tablas.html`.** Bumpear su `?v=` si lo tiene en el shell.
- [ ] **Step 3: Smoke en verde**, y en el navegador (local, `http://localhost:8080`, como super): Maestros → «Preguntas de ZARIS» → nueva pregunta de audiencia «Personal», tema «Personal · Reclamos», pantalla «Personal · Reclamos: listado»; se guarda. Con audiencia «Vecino» y pantalla de «Personal», el guardado falla y no queda nada (anotar el texto del error en «Menores diferidos» si es el genérico).
- [ ] **Step 4: Commit** `feat(ayuda): Maestros ofrece las listas del personal`.

### Task 4: Lupa y panel en el shell

**Files:**
- Create: `frontend/js/ayuda.js`, `frontend/css/ayuda.css`
- Modify: `index.html` (botón de lupa a la izquierda de la campana; ítem «Guías de uso» del menú de usuario → «Ayuda», que abre el panel; carga de `ayuda.js`/`ayuda.css` con `?v=`; bump de `menu.js`)
- Modify: `frontend/js/menu.js` (el ítem «Ayuda»; quitar el handler de `#btn-guias`)
- Modify: `backend/smoke_ayuda.py` (la lista de pantallas de `ayuda.js` coincide con `PANTALLAS_INTERNO`)

**Interfaces:**
- Consumes: `GET /api/v1/ayuda`, `GET /api/v1/publico/ayuda/ingreso` (Task 2).
- Produces: `window.ZarisAyuda.montar(opciones)`, sin dependencias, con `opciones = { boton: HTMLElement, buscar(q: string, pantalla: string|null): Promise<{temas, preguntas}>, pantallaActual(): string|null, irA?(codigo: string): void, temas?: string[] }`; `ZarisAyuda.abrir()`; `ZarisAyuda.pantallaDeUrl(url: string): string|null` (aplica la tabla de pantallas del shell); `ZarisAyuda.urlDePantalla(codigo): string|null` (la columna «enlace», con `web-app/dist/index.html#` antepuesto salvo Maestros). La tabla de pantallas del shell vive en `ayuda.js` como `const PANTALLAS_SHELL = [...]`.

Comportamiento (el del portal, adaptado a escritorio): panel lateral derecho de ~420 px sobre el iframe, con `role="dialog"`, foco al campo al abrir, ESC y ✕ cierran y devuelven el foco a la lupa; sin escribir, «Sobre esta pantalla — <nombre>» arriba (si la pantalla tiene preguntas) y debajo los temas, cada uno desplegable; al escribir (debounce 250 ms) los resultados; «No encontramos nada con esas palabras» + los temas; cada pregunta es un acordeón con la respuesta (párrafos por línea en blanco, `textContent`) y el botón «Ir a…» si tiene enlace y no es la pantalla actual. Sin `q` se pide una vez por apertura y se filtra en pantalla. Respuesta vieja descartada si llegó otra después (contador de generación). Tokens del DS (también en modo oscuro), sin emoji, ícono SVG inline de Lucide `circle-help`.

En el shell: `pantallaActual()` lee `module-frame.contentWindow.location` (mismo origen; si falla, `frame.src`) y la pasa por `pantallaDeUrl`; `buscar` agrega el token y, para el super, `X-Municipio` (como los demás fetch de `menu.js`); un 401 sigue el manejo de 401 del shell; `irA` cierra el panel y llama a `shellNavigate(urlDePantalla(codigo))`.

- [ ] **Step 1: Sumar a `smoke_ayuda.py`** la lectura de `PANTALLAS_SHELL` de `ayuda.js` (regex de los `codigo:`) comparada con `PANTALLAS_INTERNO` menos `PANTALLAS_INGRESO`. Correrlo: falla.
- [ ] **Step 2: Implementar** `ayuda.js`, `ayuda.css` y los cambios del shell.
- [ ] **Step 3: Smoke en verde.**
- [ ] **Step 4: Recorrido navegando** (local, `python -m http.server 8080` + uvicorn, build local de `web-app/dist`; skill `win-quirks`), con una pregunta de prueba por pantalla de cada tipo cargada en local:
  - lupa desde Reclamos, Turnos → Mesa del día, Trámites → detalle, Maestros: «Sobre esta pantalla» correcto en cada una, llegando por el menú y por los botones del módulo (no por URL);
  - reclamo nuevo a medio cargar → abrir la lupa, buscar, cerrar: lo cargado sigue; «Ir a…» hacia otra pantalla navega y marca el ítem del menú;
  - una ruta que no está en la tabla (`#/perfil` quitado de la lista a mano en la consola): abre sin «Sobre esta pantalla» y sin error;
  - token vencido (editar `zaris_session` en la consola) y abrir la lupa: va al login;
  - super: cambiar «Operando en» y reabrir: cambian las preguntas propias;
  - modo oscuro; ventana angosta (900 px).
- [ ] **Step 5: Commit** `feat(ayuda): lupa y panel de ayuda en el shell`.

### Task 5: Lupa en el ingreso y en el AppShell de desarrollo

**Files:**
- Modify: `frontend/login.html` (lupa en el encabezado; carga de `ayuda.js`/`ayuda.css`; `pantallaActual()` según el formulario visible, tabla «Pantallas del personal → del ingreso»; `buscar` contra `/api/v1/publico/ayuda/ingreso`; sin `irA`)
- Modify: `web-app/src/shell/` (Topbar del AppShell standalone: lupa que carga `frontend/js/ayuda.js` y su CSS con `import()` dinámico solo en modo standalone, y lo monta contra `GET /api/v1/ayuda` con el token de `useAuthStore`; `pantallaActual` = `pantallaDeUrl('web-app/dist/index.html' + location.hash)`)

**Interfaces:**
- Consumes: `window.ZarisAyuda` (Task 4), endpoints de la Task 2.

- [ ] **Step 1: Implementar el login.** Recorrido: abrir la lupa en el ingreso, en «Olvidé mi contraseña» y en el código de seis dígitos (con una cuenta de nivel 1 en local con `SEGUNDO_FACTOR_OBLIGATORIO=true` in-process o con la pantalla forzada desde la consola): se ven solo preguntas de «Ingresar a ZARIS»; lo tipeado en el formulario sigue al cerrar.
- [ ] **Step 2: Implementar el AppShell.** `pnpm typecheck` en `web-app/` sin errores; en `http://localhost:5173` la lupa abre el panel; en el bundle embebido (iframe del shell) la lupa del AppShell no aparece (el AppShell embebido no tiene topbar).
- [ ] **Step 3: Commit** `feat(ayuda): lupa en el ingreso y en el shell de desarrollo`.

### Task 6: Contenido inicial de ZARIS para el personal (mig 154b)

**Files:**
- Create: `planes/ayuda_preguntas_personal.md` (lista para la revisión de César)
- Create: `backend/migrations/154b_ayuda_contenido_personal.sql`
- Modify: `backend/smoke_ayuda.py` (control del contenido)

**Interfaces:**
- Consumes: listas de la Task 2; pantallas de la Task 4.
- Produces: filas de `ayuda_pregunta_global` con `audiencia='interno'`, `codigo` `interno.<tema>.<accion>`, `INSERT … ON CONFLICT (codigo) DO NOTHING`.

Reglas del contenido: se escribe **recorriendo el backoffice local** pantalla por pantalla, con cuentas de cada nivel (1 a 5) del municipio de prueba local y todos los módulos habilitados; los manuales `docs/manual_*.html` sirven solo como lista de temas a cubrir. Cada respuesta dice qué tocar con los nombres que se ven en pantalla; lo que depende del nivel se aclara en la respuesta («Si sos supervisor…»). Una pregunta de un módulo lleva su `modulo` (el código que filtra el menú; OT según la mesa: `ot_supervisor`, `ot_agente`, `ot_auditoria`); las de `sistema`, `cuenta` e `ingreso` van sin módulo y no nombran módulos. Voseo, acentos, frases cortas, sin jerga técnica (ni «endpoint», ni «nivel 3»: «Atención», «Gestión», «Supervisor»).

- [ ] **Step 1: Recorrer y escribir `planes/ayuda_preguntas_personal.md`**: por tema, código + pregunta + pantalla + módulo, **sin respuestas**. Cubre como mínimo todo lo que cubren los manuales que se retiran (Task 8).
- [ ] **Step 2: CHECKPOINT — César revisa la lista.** No seguir hasta su OK; aplicar sus cambios a la lista.
- [ ] **Step 3: Sumar a `smoke_ayuda.py`**: toda pregunta global `interno` tiene `codigo` que empieza con `interno.`, tema y pantalla de las listas del personal, `enlace` solo hacia pantallas enlazables (`urlDePantalla` no nula), y las de tema `ingreso` tienen `modulo` NULL y pantalla del ingreso o NULL.
- [ ] **Step 4: Escribir las respuestas y la 154b**; aplicar en local; correr los dos smokes con `DB_BARRERA=true` y `false`. Esperado: verde.
- [ ] **Step 5: Recorrido de muestra**: diez preguntas tomadas de distintos módulos, seguidas paso a paso en la pantalla real; cada paso existe con ese nombre.
- [ ] **Step 6: Commit** `feat(ayuda): preguntas iniciales de ZARIS para el personal (mig 154b)`.

### Task 7: Publicación en prod y verificación

- [ ] **Step 1:** César corre la 154 en el SQL Editor; verificar por MCP los seis CHECKs y el `search_path` de `ayuda_plegar`. Aplicar la 154b por MCP; contar las filas `interno`.
- [ ] **Step 2:** push a `main`; `/api/health` → `commit` igual al pusheado; `/openapi.json` con `/api/v1/ayuda` y `/api/v1/publico/ayuda/ingreso`; `https://zge.zaris.com.ar/version.json` nuevo.
- [ ] **Step 3:** `curl https://zaris-api-production-bf0b.up.railway.app/api/v1/publico/ayuda/ingreso -H "Origin: https://zge.zaris.com.ar"` → 200 solo con tema `ingreso`; `/api/v1/ayuda` sin token → 401; `/api/v1/publico/ayuda` sigue sin preguntas `interno`.
- [ ] **Step 4:** en `https://zge.zaris.com.ar/frontend/login.html`, la lupa abre con las preguntas del ingreso. El recorrido con sesión en prod queda anotado para César en `ESTADO.md` (Claude no tiene credenciales de prod).

### Task 8: Retiro de los manuales del backoffice y del módulo Guías

**Files:**
- Modify: `docs/manual_{admin_tramites,agenda,alta_ciudadanos,emergencias,encuestas,entradas,ot,reclamos,tramites,turnos}.html` → aviso corto «La ayuda de ZARIS está ahora en la lupa de la barra superior», como los del vecino. **`docs/manual_app_agentes.html` no se toca** (decisión 1).
- Delete: `web-app/src/modules/guias/` y su registro en `web-app/src/modules/index.ts` y `web-app/src/shell/Sidebar/Sidebar.tsx`; el ítem «Guías» de `index.html` (y la ruta en la whitelist de `menu.js`, si está).
- Modify: `web-app/src/modules/perfil/` — la tarjeta «App de agentes» suma el enlace «Cómo se usa la app» a `docs/manual_app_agentes.html` (con `urlDocs`, movido desde Guías a `web-app/src/lib/`), que pierde su única entrada al borrar Guías.
- Delete: `.claude/skills/modulo-guias/`, `.claude/skills/generar-manual/`.
- Modify: `CLAUDE.md` §36 y §37 (la base de conocimiento cubre vecino y personal; regla «un cambio de pantalla del portal **o del backoffice** revisa las preguntas de esa pantalla»; las listas viven en cuatro lugares; `manual_app_agentes.html` vigente hasta la fase 3), `backend/app/services/tramites/documentos.py:31` (comentario que cita `manual_tramites.html`), `ESTADO.md`, spec (sección «Ejecución de la fase 2» con decisiones y menores diferidos).

- [ ] **Step 1:** `grep -rn "guias\|manual_" index.html frontend web-app/src backend/app .claude CLAUDE.md` → solo quedan las referencias a `manual_app_agentes.html` y los avisos.
- [ ] **Step 2:** `pnpm typecheck` sin errores; navegar el shell: el menú no tiene «Guías», el menú del usuario tiene «Ayuda», «Mi perfil» enlaza el manual de la app de agentes y abre.
- [ ] **Step 3: Commit y push** `docs: la ayuda del backoffice reemplaza a los manuales y al módulo Guías`; verificar la publicación de Pages (`version.json`).
