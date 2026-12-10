# Base de conocimiento — fase 1 (vecino) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** El vecino toca una lupa en cualquier pantalla del portal y encuentra la respuesta a su duda sin salir de lo que está haciendo.

**Architecture:** Dos tablas de preguntas (global de ZARIS + propia del municipio), búsqueda de texto en español de PostgreSQL sobre una columna `tsvector` generada, un endpoint público `GET /api/v1/publico/ayuda`, edición en Maestros (`admin_tablas`), y en el portal un proveedor de ayuda con un panel único que abre la lupa de cualquier encabezado.

**Tech Stack:** PostgreSQL 17 (FTS `spanish`), FastAPI + SQLAlchemy async, Maestros vanilla, React 19 + react-router 7 (`zaris-vecinos`).

**Spec:** `planes/superpowers/specs/2026-12-10-base-conocimiento-design.md` (aprobado por César el 2026-12-10).

## Global Constraints

- Migraciones **153** (DDL) y **153b** (contenido inicial); si al aplicarlas ya hay una 153, se toma el siguiente número (CLAUDE.md §21).
- Tablas: `ayuda_pregunta_global` (clase `global`, política `barrera_global`) y `ayuda_pregunta` (clase `catalogo`, grupo `configuracion`, política `barrera_municipio`, `id_municipio NOT NULL` + FK). RLS habilitado en las dos. **No** entra en `CATALOGOS_COPIABLES`.
- Sin extensiones nuevas: el plegado de acentos es una función SQL propia `ayuda_plegar(text)` `IMMUTABLE` con `lower()` + `translate()`.
- `respuesta` es texto plano (párrafos separados por línea en blanco); el portal nunca usa `dangerouslySetInnerHTML`.
- `enlace` guarda un **código de pantalla**, no una URL.
- Municipio del endpoint público: **solo** `municipio_de_origen`. Rate limit con clave `ayuda:{ip}`.
- Audiencia de la fase 1: `vecino`. La columna admite `interno` para la fase 2.
- La pantalla de emergencia rápida (`/emergencias/rapida/:categoria`) **no** lleva lupa [César].
- Texto visible con acentos y voseo (CLAUDE.md §5 «Ortografía»). La palabra del regex `h[u]sky` no aparece en ningún lado.
- Migración en prod **antes** del push del código que la lee (§21). Push directo a `main` con todo en verde.

### Listas cerradas (la misma lista en tres lugares: CHECK de la base, `services/ayuda.py` y `admin_tablas.html`; el smoke verifica que coincidan)

**Temas** (`codigo` → nombre, en este orden): `portal` Usar el portal · `cuenta` Tu cuenta · `reclamos` Reclamos · `tramites` Trámites · `turnos` Turnos · `entradas` Entradas y eventos · `emergencias` Emergencias · `empresas` Empresas · `avisos` Avisos · `privacidad` Tus datos y privacidad.

**Pantallas del portal** (`codigo` → rutas que la marcan; «enlazable» = puede ser destino de «Ir a…»):

| código | rutas | enlazable |
|---|---|---|
| `ingreso` | `/`, `/login` | sí (`/login`) |
| `registro` | `/registro` | sí |
| `activar` | `/activar` | no |
| `recuperar` | `/recuperar`, `/resetear-password` | sí (`/recuperar`) |
| `confirmar` | `/confirmar/*` | no |
| `privacidad` | `/privacidad` | sí |
| `cuenta_dada_de_baja` | `/cuenta-dada-de-baja` | no |
| `inicio` | `/inicio` | sí |
| `reclamos` | `/reclamos` | sí |
| `reclamo_nuevo` | `/reclamos/nuevo` | sí |
| `reclamo_detalle` | `/reclamos/:id` | no |
| `tramites` | `/tramites` | sí |
| `tramite_nuevo` | `/tramites/nuevo` | sí |
| `tramite_detalle` | `/tramites/:id` | no |
| `turnos` | `/turnos` | sí |
| `turno_nuevo` | `/turnos/nuevo` | sí |
| `entradas` | `/entradas` | sí |
| `eventos` | `/entradas/eventos` | sí |
| `emergencias` | `/emergencias` | sí |
| `emergencia_nueva` | `/emergencias/nueva` | sí |
| `historial` | `/historial` | sí |
| `alertas` | `/alertas` | sí |
| `configuracion` | `/configuracion` | sí |
| `datos_personales` | `/configuracion/datos-personales` | sí |
| `baja_cuenta` | `/configuracion/baja` | sí |
| `empresas` | `/empresas` | sí |
| `empresa_nueva` | `/empresas/nueva` | sí |
| `acerca` | `/acerca` | sí |

`/emergencias/rapida/*` no tiene código y no muestra la lupa.

**Módulos que una pregunta puede exigir** (`modulo`, FK a `modulos.modulo_codigo`): `reclamos`, `tramites`, `turnos`, `entradas`, `emergencias`.

## Review Focus

1. **Lo que escribe el vecino tal cual** («no me llegó el mail!!», «¿cómo saco turno?», `turno & | !`): nunca da 500 ni error de sintaxis de `tsquery`. Solo palabras vacías («de la el») devuelve lista vacía, no todo ni un error. → caso en el smoke de la Task 2.
2. **Pregunta del municipio A consultada desde el municipio B**: no aparece, ni con `DB_BARRERA=true` ni con `false`. → Task 2.
3. **Abrir la lupa con un formulario a medio cargar** (nuevo reclamo con texto y ubicación): al cerrar el panel, lo cargado sigue ahí. → paso de recorrido en la Task 5.
4. **Respuesta con teléfonos y varios párrafos**: los párrafos se respetan y los teléfonos se pueden tocar. → Task 5.
5. **Municipio sin un módulo** (por ejemplo, sin Turnos): sus preguntas no aparecen ni por búsqueda ni por tema. → Task 2.

---

## Estructura de archivos

**ZGE (backend y Maestros)**
- Create `backend/migrations/153_ayuda_preguntas.sql` — función de plegado, dos tablas, CHECKs, índices, clasificación, RLS y políticas.
- Create `backend/app/services/ayuda.py` — listas cerradas y la búsqueda.
- Create `backend/app/api/routes/publico_ayuda.py` — endpoint público.
- Modify `backend/app/main.py` — registrar el router.
- Create `backend/smoke_ayuda.py` — smoke in-process (solo local).
- Modify `backend/app/api/routes/admin_tablas.py` — `TABLE_CONFIG` de las dos tablas, `ayuda_pregunta_global` en `_TABLAS_GLOBALES`.
- Modify `frontend/admin_tablas.html` — `SCHEMAS`, ítems del menú (el global solo para el super), metadatos del ítem.
- Modify `docs/contrato_api_publica.md` — el endpoint nuevo.
- Create `backend/migrations/153b_ayuda_contenido_inicial.sql` — preguntas de ZARIS para el vecino.

**zaris-vecinos (portal)**
- Create `src/lib/ayuda.ts` — tipos, consulta, `pantallaDeRuta`, `rutaDePantalla`.
- Create `src/components/Ayuda.tsx` + `Ayuda.module.css` — `AyudaProvider`, `BotonAyuda`, `PanelAyuda`.
- Modify `src/App.tsx` — envolver las rutas con `AyudaProvider`.
- Modify `src/components/AppLayout.tsx`, `src/components/EncabezadoMunicipio.tsx`, `src/pages/{LoginPage,RecuperarPage,ResetearPage,BienvenidaPage}.tsx` — poner `<BotonAyuda />`.
- Modify `src/components/Iconos.tsx` — `IconoLupa` si no existe.

---

### Task 1: Migración 153 — tablas y búsqueda en la base

**Files:**
- Create: `backend/migrations/153_ayuda_preguntas.sql`

**Interfaces:**
- Produces: función `ayuda_plegar(text) RETURNS text IMMUTABLE`; tablas `ayuda_pregunta_global` (PK `id_ayuda_pregunta_global`) y `ayuda_pregunta` (PK `id_ayuda_pregunta`) con las columnas del spec (`audiencia`, `tema`, `pantalla`, `modulo`, `pregunta`, `respuesta`, `palabras_clave`, `enlace`, `enlace_texto`, `orden`, campos estándar §10; `codigo VARCHAR(80) UNIQUE` solo en la global) y la columna generada `busqueda tsvector`.

- [ ] **Step 1: Escribir la migración**
  - `ayuda_plegar`: `translate(lower(coalesce($1,'')), 'áéíóúüñàèìòù', 'aeiouunaeiou')`, `LANGUAGE sql IMMUTABLE`.
  - `busqueda tsvector GENERATED ALWAYS AS (setweight(to_tsvector('spanish', ayuda_plegar(pregunta)),'A') || setweight(to_tsvector('spanish', ayuda_plegar(palabras_clave)),'B') || setweight(to_tsvector('spanish', ayuda_plegar(respuesta)),'C')) STORED` + índice GIN en las dos tablas.
  - CHECKs con nombre: `ck_<tabla>_audiencia` (`vecino`,`interno`), `ck_<tabla>_tema` (lista de temas), `ck_<tabla>_pantalla` y `ck_<tabla>_enlace` (lista de pantallas o NULL), `ck_<tabla>_enlace_texto` (`enlace IS NULL OR enlace_texto IS NOT NULL`).
  - `modulo` con FK a `modulos(modulo_codigo)`.
  - `ayuda_pregunta`: `id_municipio NOT NULL REFERENCES municipios`, único `(id_municipio, id_ayuda_pregunta)` como el patrón de la 152, índice `(id_municipio, audiencia) WHERE activo`.
  - Clasificación en `municipio_tabla_clase` (la global con `grupo` NULL), `ENABLE ROW LEVEL SECURITY`, GRANT a `zaris_app` y las políticas: `barrera_global` (`USING (true) WITH CHECK (true)`) y `barrera_municipio`, con el bloque condicional del patrón de la 152.
  - Todo idempotente (`IF NOT EXISTS`, `CREATE OR REPLACE`).

- [ ] **Step 2: Aplicar en local y verificar**

Run (desde `backend/`): `& "C:/Program Files/PostgreSQL/17/bin/psql" -h 127.0.0.1 -U postgres -d zaris_dev -v ON_ERROR_STOP=1 -f migrations/153_ayuda_preguntas.sql`
Después: `SELECT ayuda_plegar('Inscripción ÑANDÚ')` → `inscripcion nandu`; `SELECT tabla, clase, grupo FROM municipio_tabla_clase WHERE tabla LIKE 'ayuda%'` → 2 filas; `SELECT tablename, policyname FROM pg_policies WHERE tablename LIKE 'ayuda%'` → `barrera_global` y `barrera_municipio`.

- [ ] **Step 3: Correr el smoke de la barrera**

Run: `$env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_barrera.py`
Expected: sin FAIL.

- [ ] **Step 4: Commit** — `feat(ayuda): tablas de preguntas y búsqueda en español (mig 153)`

---

### Task 2: Servicio y endpoint público de búsqueda

**Files:**
- Create: `backend/app/services/ayuda.py`
- Create: `backend/app/api/routes/publico_ayuda.py`
- Modify: `backend/app/main.py` (registrar después de `publico_identidad_router`)
- Test: `backend/smoke_ayuda.py`

**Interfaces:**
- Consumes: tablas de la Task 1; `municipio_de_origen` (`app/core/municipio.py`); `modulos_habilitados(db, id_municipio) -> dict[str, int]` (`services/municipios/modulos.py`); `check_rate_limit`, `get_real_ip`.
- Produces:
  - `TEMAS: list[tuple[str, str]]`, `PANTALLAS_VECINO: tuple[str, ...]`, `MODULOS_AYUDA: tuple[str, ...]` en `services/ayuda.py`.
  - `consulta_tsquery(q: str) -> tuple[str, str] | None`: plega, deja solo `[a-z0-9]+`, máx. 8 palabras; devuelve `(and, or)` (`a & b & c:*`, `a | b | c:*`, prefijo solo en la última) o `None` si no queda ninguna.
  - `async buscar_ayuda(db, id_municipio: int, audiencia: str, q: str | None, pantalla: str | None, limite: int = 30) -> list[dict]`.
  - `GET /api/v1/publico/ayuda?q=&pantalla=` → `{"temas": [{"codigo","nombre"}], "preguntas": [{"id": "g<id>"|"m<id>", "origen": "zaris"|"municipio", "tema", "pantalla", "pregunta", "respuesta", "enlace", "enlace_texto"}]}`.

- [ ] **Step 1: Escribir el smoke (falla)** con el esqueleto de `smoke_privacidad.py` (solo local, cliente ASGI con `Origin: https://vecinos.zaris.com.ar` = municipio 1; prepara con `SesionSistema` y borra todo lo que crea, marcado con `palabras_clave` que contenga `smoke-ayuda`). Casos:
  - `listas_coinciden`: los valores de los CHECK (`pg_get_constraintdef` de `ck_ayuda_pregunta_global_tema` y `_pantalla`) == `TEMAS`/`PANTALLAS_VECINO`, y las `options` de `admin_tablas.html` para `tema`/`pantalla` (regex sobre el archivo) también.
  - `sin_q_trae_global_y_municipio`: una global y una del municipio 1 aparecen sin `q`, con `origen` correcto.
  - `aislamiento`: una pregunta del municipio 1092 (el de aislamiento) no aparece desde el municipio 1.
  - `modulo_deshabilitado`: una global con `modulo='turnos'` no aparece si se deshabilita `turnos` en `municipio_modulo` del municipio 1 durante la prueba (restaurar e `invalidar_modulos` al final).
  - `sin_acentos`: `q=inscripcion` encuentra una pregunta «¿Cómo hago la inscripción?».
  - `prefijo`: `q=turn` encuentra «turnos».
  - `sinonimo`: `q=pozo` encuentra una pregunta con `palabras_clave='pozo, bache'`.
  - `o_si_no_hay_y`: `q=correo xyzzy` encuentra la de «correo» (AND vacío → OR).
  - `texto_hostil`: `q="turno & | ! :* ()"` → 200; `q="de la el"` → 200 con `preguntas == []`; `q` de 500 caracteres → 422.
  - `pantalla_invalida`: `pantalla=nada` → 422; `pantalla=turnos` con `q` → a igual relevancia, la de `pantalla='turnos'` primero.
  - `inactiva`: una con `activo=false` no aparece.
  - Al final, `DB_BARRERA` impreso y resumen `N/N OK`.

Run: `$env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_ayuda.py`
Expected: FAIL (404 del endpoint).

- [ ] **Step 2: Implementar `services/ayuda.py`**
  - Sin `q`: `UNION ALL` de las dos tablas filtrando `activo`, `audiencia`, `(modulo IS NULL OR modulo = ANY(:habilitados))` y, en la del municipio, `id_municipio`; orden por la posición del tema en `TEMAS`, `orden`, `pregunta`.
  - Con `q`: la misma unión con `busqueda @@ to_tsquery('spanish', :and)`, `ts_rank(busqueda, …)`; si no vuelve nada, otra vez con `:or`. Orden `rank DESC, (pantalla = :pantalla) DESC, orden`. `LIMIT :limite`.

- [ ] **Step 3: Implementar el router** `publico_ayuda.py`: `q: str | None = Query(None, max_length=100)`, `pantalla: str | None = Query(None)` (422 «Pantalla inexistente» si no está en `PANTALLAS_VECINO`), `check_rate_limit(f"ayuda:{get_real_ip(request)}", max_requests=60, window_seconds=60)`, `Cache-Control: public, max-age=60`, audiencia fija `vecino`. Registrar en `main.py`.

- [ ] **Step 4: Correr el smoke con las dos conexiones**

Run: `python smoke_ayuda.py` con `$env:DB_BARRERA="true"` y con `"false"`.
Expected: todo OK en las dos. Además `pyflakes app | Select-String "undefined name"` vacío.

- [ ] **Step 5: Commit** — `feat(ayuda): endpoint público de búsqueda de ayuda para el vecino`

---

### Task 3: Edición en Maestros

**Files:**
- Modify: `backend/app/api/routes/admin_tablas.py` (`TABLE_CONFIG`, `_TABLAS_GLOBALES`)
- Modify: `frontend/admin_tablas.html` (menú, `SCHEMAS`, metadatos del ítem)
- Modify: `index.html` (cache-bust `?v=` de `admin_tablas.html` si el shell lo lleva)
- Test: `backend/smoke_ayuda.py` (casos nuevos)

**Interfaces:**
- Consumes: tablas de la Task 1; listas de la Task 2 (copiadas en las `options`).
- Produces: `GET/POST/PUT /api/v1/admin/ayuda_pregunta[_global]` vía el CRUD genérico.

- [ ] **Step 1: Casos nuevos en el smoke (fallan)**
  - `maestros_admin_no_escribe_global`: `POST /api/v1/admin/ayuda_pregunta_global` con token de nivel 1 sin super → 403.
  - `maestros_super_escribe_global`: con token del super (`sa: true`, sin `mun`; tomar la cuenta de nivel 0 como en otros smokes) → 200/201 y una fila nueva en `super_admin_acceso` con `detalle LIKE '%ayuda_pregunta_global%'`.
  - `maestros_admin_escribe_suya`: `POST /api/v1/admin/ayuda_pregunta` con nivel 1 → la fila queda con `id_municipio = 1`; con `tema='nada'` → error (CHECK) sin 500 si `admin_tablas` ya traduce las violaciones de CHECK; si da 500, mapearlo a 422 en ese mismo POST/PUT.

- [ ] **Step 2: Backend.** `TABLE_CONFIG` de las dos: `cols` = `audiencia, tema, pantalla, modulo, pregunta, respuesta, palabras_clave, enlace, enlace_texto, orden` (+ `codigo` en la global), `fecha_mod: "fecha_modificacion"`, `has_audit: True`, `has_activo: True`. **Nunca** `busqueda` en `cols`. Sumar `ayuda_pregunta_global` a `_TABLAS_GLOBALES`.

- [ ] **Step 3: Frontend.** Grupo nuevo «Ayuda» en el menú de Maestros con «Preguntas del municipio» (`ayuda_pregunta`) y «Preguntas de ZARIS» (`ayuda_pregunta_global`, oculta salvo `session.user.es_super_admin === true`). `SCHEMAS`: `pregunta` y `respuesta` `textarea` obligatorios, `tema`/`pantalla`/`enlace`/`audiencia`/`modulo` `select` con `options` (etiquetas en castellano: el nombre del tema, la pantalla como se ve en el portal), `audiencia` por defecto `vecino`, `palabras_clave` con `hint: 'Sinónimos separados por coma: pozo, bache'`, `enlace` con `hint: 'Pantalla a la que lleva el botón «Ir a…»'`, `th` cortos para las columnas. `display`: `tema`, `pregunta`, `pantalla`, `orden` (+ `codigo` en la global).

- [ ] **Step 4: Verificar.** Smoke completo en verde (las dos conexiones). Después, **navegando** en `http://localhost:8080` como administrador de San Andrés: entrar a Maestros → Ayuda → crear, editar y dar de baja una pregunta del municipio; comprobar que «Preguntas de ZARIS» no aparece. Como super: aparece y se puede editar.

- [ ] **Step 5: Commit** — `feat(ayuda): preguntas de ayuda editables en Maestros`

---

### Task 4: Contrato de la API pública

**Files:**
- Modify: `docs/contrato_api_publica.md`

- [ ] **Step 1:** Sumar `GET /api/v1/publico/ayuda` con parámetros, forma de la respuesta (la de la Task 2), errores (422, 429), y la tabla de pantallas con su ruta.
- [ ] **Step 2: Commit** — `docs(contrato): endpoint de ayuda del portal`

---

### Task 5: Lupa y panel en el portal

**Files:**
- Create: `zaris-vecinos/src/lib/ayuda.ts`
- Create: `zaris-vecinos/src/components/Ayuda.tsx`, `Ayuda.module.css`
- Modify: `src/App.tsx`, `src/components/AppLayout.tsx`, `src/components/EncabezadoMunicipio.tsx`, `src/pages/{LoginPage,RecuperarPage,ResetearPage,BienvenidaPage}.tsx`, `src/components/Iconos.tsx`

**Interfaces:**
- Consumes: `GET /api/v1/publico/ayuda` (Task 2); `apiGet(path, { auth: false, signal })` de `lib/api.ts`.
- Produces:
  - `lib/ayuda.ts`: `interface PreguntaAyuda`, `interface RespuestaAyuda`, `buscarAyuda(q: string, pantalla: string | null, signal?: AbortSignal): Promise<RespuestaAyuda>`, `pantallaDeRuta(pathname: string): string | null | 'sin_lupa'`, `rutaDePantalla(codigo: string): string | null` (solo las enlazables de la tabla de arriba).
  - `components/Ayuda.tsx`: `AyudaProvider({ children })`, `useAyuda(): { abrir(): void }`, `BotonAyuda()` (devuelve `null` si `pantallaDeRuta(location.pathname) === 'sin_lupa'`).

- [ ] **Step 1: `lib/ayuda.ts`** con la tabla de pantallas de arriba como un único arreglo `{ codigo, rutas, enlace }` del que salen las dos funciones; las rutas con `:id` o `*` se comparan por segmentos.

- [ ] **Step 2: `Ayuda.tsx`.**
  - `AyudaProvider` monta `PanelAyuda` una sola vez, fuera de las páginas (las páginas no se desmontan al abrirlo).
  - Al abrir: trae sin `q` (una vez por apertura, `AbortController`) y arma «Sobre esta pantalla» (las de `pantalla` actual) + «Todos los temas» (agrupado por `temas`).
  - Al escribir: debounce 300 ms, consulta con `q` y `pantalla`; descarta respuestas viejas (contador de generación, memoria `feedback_respuesta_vieja_pisa_lista_nueva`).
  - Cada pregunta en acordeón; la respuesta en párrafos (`split(/\n\s*\n/)`), con los teléfonos tocables reusando la lógica de `TextoAyuda` (extraer el partido de teléfonos a un helper compartido si hace falta, sin cambiar cómo se ve `TextoAyuda`). Botón «Ir a…» si `rutaDePantalla(enlace)` existe: cierra y navega.
  - Vacío: «No encontramos nada con esas palabras.» y la lista de temas. Error de red: «No pudimos cargar la ayuda. Probá de nuevo.» con botón Reintentar.
  - `role="dialog"`, `aria-modal`, título «Ayuda», foco al campo al abrir, ESC y ✕ cierran, el foco vuelve a la lupa. Teléfono: pantalla completa; escritorio (mismo corte de `AppLayout.module.css`): panel lateral de ~400 px. Solo tokens/variables del portal; claro y oscuro.

- [ ] **Step 3: Poner `<BotonAyuda />`** en la barra de `AppLayout` (a la izquierda de `menuWrap`, visible en teléfono y escritorio), en `EncabezadoMunicipio` y en los `app-header` de Login, Recuperar, Resetear y Bienvenida. `aria-label="Ayuda"`, ícono de lupa.

- [ ] **Step 4: Typecheck**

Run (en `zaris-vecinos`): `pnpm typecheck`
Expected: sin errores.

- [ ] **Step 5: Recorrido en el navegador** (portal local `http://localhost:5174` contra backend local con preguntas de prueba cargadas en Maestros), en ancho de teléfono y de computadora, claro y oscuro:
  - Abrir la lupa en Inicio, Turnos, Nuevo reclamo, Configuración, Login y Registro: «Sobre esta pantalla» muestra las de esa pantalla.
  - En Nuevo reclamo, cargar texto y ubicación, abrir la lupa, buscar, cerrar: lo cargado sigue.
  - Buscar «inscripcion», «turn», «pozo»; tocar «Ir a…» y llegar a la pantalla.
  - Una respuesta con dos párrafos y un teléfono se ve en dos párrafos y el teléfono es un link `tel:`.
  - `/emergencias/rapida/seguridad` no muestra la lupa; `/emergencias` y `/emergencias/nueva` sí.
  - ESC cierra y el foco vuelve a la lupa.

- [ ] **Step 6: Commit** (en `zaris-vecinos`) — `feat(ayuda): lupa de ayuda en todas las pantallas del portal`

---

### Task 6: Contenido inicial de ZARIS para el vecino (mig 153b)

**Files:**
- Create: `backend/migrations/153b_ayuda_contenido_inicial.sql`
- Create (scratch, no se commitea): lista de preguntas para César

- [ ] **Step 1: Lista de preguntas.** Recorrer el portal local pantalla por pantalla (vecino de prueba, todos los módulos habilitados) y escribir solo las preguntas (50 a 80), agrupadas por tema y con su pantalla. Fuentes de temas a cubrir: las pantallas, `docs/manual_ciudadano.html` y `docs/manual_alta_vecino.html` (solo como lista, no como texto). Escribirla en un `.md` en `planes/` y abrírsela a César con la ruta completa.

- [ ] **Step 2: CHECKPOINT — César revisa la lista.** No se escriben respuestas hasta que la apruebe (spec «Contenido inicial»).

- [ ] **Step 3: Respuestas.** Para cada pregunta aprobada, **recorrer el flujo en local** y escribir la respuesta con los nombres exactos que se ven en pantalla, voseo, frases cortas; `codigo` estable `<tema>.<accion>` (`turnos.cancelar`), `pantalla`, `modulo` cuando la pregunta depende de un módulo, `palabras_clave` con formas coloquiales, `enlace` cuando hay una pantalla a la que ir.

- [ ] **Step 4: Migración 153b** con `INSERT … ON CONFLICT (codigo) DO NOTHING` (no pisa lo editado en prod) y `activo`, `audiencia` explícitos. Aplicar en local; verificar con el smoke (`count(*)` de globales de audiencia `vecino` = la cantidad aprobada) y con búsquedas reales desde la lupa del portal (5 dudas típicas: «no me llegó el correo», «olvidé la clave», «cancelar turno», «ver mi reclamo», «dar de baja la cuenta»).

- [ ] **Step 5: Commit** — `feat(ayuda): preguntas iniciales de ZARIS para el vecino (mig 153b)`

---

### Task 7: Publicación en prod y verificación

- [ ] **Step 1:** Verificar en prod con `execute_sql` que no exista `ayuda_pregunta*` ni otra migración 153; `pg_roles` tiene `zaris_app`.
- [ ] **Step 2:** Aplicar la 153 en prod por MCP (`apply_migration`). Verificar tablas, función, políticas y clasificación con consultas independientes.
- [ ] **Step 3:** Push de ZGE a `main`. Verificar que `/api/health` devuelve el `commit` pusheado y que `/openapi.json` tiene `/api/v1/publico/ayuda`. Si no aplica en ~5 min, pedirle a César que mire Railway (§9).
- [ ] **Step 4:** Aplicar la 153b en prod por MCP. `GET https://zaris-api-production-bf0b.up.railway.app/api/v1/publico/ayuda` con `Origin: https://vecinos.zaris.com.ar` → la cantidad de preguntas esperada; `?q=turno` → resultados.
- [ ] **Step 5:** Push de `zaris-vecinos` a `main`. Verificar `https://vecinos.zaris.com.ar/version.json` = la publicación nueva, y **mirar sin crear nada**: abrir la lupa en Login y en Inicio (si hay sesión de prueba), buscar dos dudas.
- [ ] **Step 6:** Maestros en prod como super (si César lo hace, pedírselo con camino): «Preguntas de ZARIS» lista las cargadas.

---

### Task 8: Retiro de los manuales del vecino y documentación

**Files:**
- Delete: `docs/manual_ciudadano.html`, `docs/manual_alta_vecino.html` (antes, `grep -rn "manual_ciudadano\|manual_alta_vecino"` en ZGE y `zaris-vecinos` y reemplazar cada link por la ayuda del portal o quitarlo)
- Modify: `CLAUDE.md` §36 (nota: la base de conocimiento del vecino está en producción; la del personal es la fase 2), `.claude/skills/modulo-guias/SKILL.md` (los dos manuales retirados), `ESTADO.md` de ZGE y de `zaris-vecinos`.
- Create: `.claude/skills/` — nada; las reglas de la ayuda (dos tablas, listas en tres lugares + smoke, fuente de verdad en prod, «un cambio de pantalla revisa las preguntas de esa pantalla») van como sección nueva de `CLAUDE.md` §36.

- [ ] **Step 1:** Grep de links y reemplazo.
- [ ] **Step 2:** Borrar los dos manuales y actualizar la documentación.
- [ ] **Step 3:** `grep -riE "h[u]sky" .` vacío en los dos repos.
- [ ] **Step 4: Commit y push** — `docs: la ayuda del portal reemplaza a los manuales del vecino`

La fase 2 (personal del municipio) tiene su propio plan cuando esta quede cerrada.
