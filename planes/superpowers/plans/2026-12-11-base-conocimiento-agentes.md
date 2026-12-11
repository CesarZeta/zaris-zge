# Base de conocimiento — fase 3: ayuda de la app de agentes — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** lupa de ayuda en la app de agentes (`zaris-agentes`) con un grupo de preguntas propio (`agentes`), separado del portal y del backoffice.

**Architecture:** audiencia `agentes` en las dos tablas de ayuda (CHECK de la mig 155), dos endpoints nuevos en el backend (`GET /api/v1/ayuda/agentes` con sesión, filtrado por los apartados de la app; `GET /api/v1/publico/ayuda/agentes/ingreso` sin sesión, solo tema `ingreso`), contenido en la mig 155b, y el panel React del portal portado a la app.

**Tech Stack:** FastAPI + SQLAlchemy async + PostgreSQL (repo `ZGE`); React 19 + Vite 6 + react-router 7 (repo `zaris-agentes`, pnpm).

**Spec:** `planes/superpowers/specs/2026-12-11-base-conocimiento-agentes-design.md` (y, de base, `planes/superpowers/specs/2026-12-10-base-conocimiento-design.md`).

## Global Constraints

- Audiencia nueva: `agentes` (cabe en `VARCHAR(10)`). Pantallas con prefijo `ag_`; ninguna pantalla de otra audiencia empieza con `ag_`.
- Temas de `agentes`, en este orden: `ingreso` «Ingresar a la app», `app` «Usar la app», `ot` «Órdenes de trabajo», `relevamientos` «Relevamientos», `entradas` «Control de entradas», `cuenta` «Tu cuenta».
- Pantallas del ingreso de `agentes`: `ag_bienvenida`, `ag_ingreso`, `ag_codigo`, `ag_aviso_vincular`, `ag_cambiar_clave`. Con sesión: `ag_inicio`, `ag_ot`, `ag_ot_detalle`, `ag_relevamientos`, `ag_relevamiento_nuevo`, `ag_relevamiento_detalle`, `ag_entradas`, `ag_escanear`, `ag_avisos`, `ag_cuenta`, `ag_acerca`.
- Enlazables («Ir a…»): `ag_inicio`, `ag_ot`, `ag_relevamientos`, `ag_relevamiento_nuevo`, `ag_entradas`, `ag_escanear`, `ag_avisos`, `ag_cuenta`, `ag_acerca`.
- Módulos de las preguntas de la app: `ot_agente`, `reclamos` (relevamientos), `entradas`.
- Apartados (igual que `zaris-agentes/src/lib/permisos.ts`): `ot_agente` si el municipio lo tiene; `reclamos` y `entradas` si el municipio los tiene **y** el nivel efectivo ≤ 4.
- `GET /api/v1/ayuda/agentes`: `Cache-Control: no-store`. `GET /api/v1/publico/ayuda/agentes/ingreso`: `Cache-Control: public, max-age=60`, rate limit `ayudaag:{ip}` 60/60 s.
- Texto con acentos y voseo; contenido de ZARIS sin números de teléfono; texto plano (nunca `dangerouslySetInnerHTML`).
- Prod: migración antes del código que la lee; verificar el deploy por `/openapi.json` y `/api/health` (`commit`); la app, por el hash del bundle en `https://agentes.zaris.com.ar` (lo sirve Cloudflare).
- Smokes con `DB_BARRERA=true` y `false`. Solo local.

## Review Focus

1. **Sesión vencida con el panel abierto** (401 en `/ayuda/agentes`): `api.ts` cierra la sesión y la app va al ingreso; el panel no queda colgado ni rompe. → Task 5, paso de verificación navegando.
2. **Clave temporal** (`/cambiar-clave` forzado): el panel usa el endpoint del ingreso; nunca muestra el error 403 `CLAVE_TEMPORAL`. → Task 2 (smoke) + Task 5.
3. **Los tres pasos del ingreso comparten la ruta `/login`**: la lupa del paso del código muestra las preguntas de `ag_codigo`, no las de `ag_ingreso`. → Task 5.
4. **Sin conexión**: el panel dice «Sin conexión» con «Reintentar», no un error técnico. → Task 5.
5. **Lector de QR detrás del panel**: no valida entradas «a ciegas» mientras el panel tapa la cámara, y al cerrar sigue leyendo con el mismo contador. → Task 5.

---

### Task 1: Audiencia `agentes` en la base, el servicio y Maestros

**Files:**
- Create: `backend/migrations/155_ayuda_audiencia_agentes.sql`
- Modify: `backend/app/services/ayuda.py`
- Modify: `frontend/admin_tablas.html` (`PANTALLAS_AYUDA` ~l.892, `TEMAS_AYUDA` ~l.987, opciones de `audiencia` ~l.1415 y ~l.1444)
- Modify: `backend/smoke_ayuda.py`

**Interfaces:**
- Produces (en `app/services/ayuda.py`): `TEMAS_AGENTES: list[tuple[str, str]]`, `PANTALLAS_INGRESO_AGENTES: tuple[str, ...]`, `PANTALLAS_AGENTES: tuple[str, ...]` (= ingreso + con sesión, en el orden de Global Constraints), `AUDIENCIAS = ("vecino", "interno", "agentes")`, `temas_de("agentes") -> TEMAS_AGENTES`.

- [ ] **Step 1: Extender `smoke_ayuda.py` (falla primero)**
  - `valores_check` devuelve también la clave `"agentes"`; los CHECK `_tema`, `_pantalla`, `_enlace` de las dos tablas = servicio para las tres audiencias (`_enlace` de `agentes` = `PANTALLAS_AGENTES`, igual que las otras audiencias usan su lista entera en el CHECK); `_audiencia` = `{'vecino','interno','agentes'}`.
  - `check("listas: todas las de agentes empiezan con ag_", all(p.startswith("ag_") for p in svc.PANTALLAS_AGENTES))` y ninguna del vecino ni del personal empieza con `ag_`.
  - Insertar una global `agentes` con pantalla `bo_inicio` y otra `interno` con `ag_inicio`: las dos rechazadas por CHECK.
  - Maestros: `TEMAS_AYUDA` = vecino + interno sin repetidos + agentes sin repetidos (`app`, `relevamientos` nuevos, con etiqueta `Agentes · …`); `PANTALLAS_AYUDA` = vecino + interno + agentes (etiquetas `Agentes · …`); las dos configs de `audiencia` ofrecen `agentes` («App de agentes»).
  - Listas de las apps, leídas del repo hermano si existe (si no, `print("  SKIP …")` sin sumar a `RES`): códigos `codigo: '(...)'` de `../zaris-vecinos/src/lib/ayuda.ts` sin `sin_lupa` = `PANTALLAS_VECINO`; los de `../zaris-agentes/src/lib/ayuda.ts` = `PANTALLAS_AGENTES`. (El de agentes se crea en Task 5: hasta entonces queda en SKIP.)

- [ ] **Step 2: Correr y ver que falla**

  Run (desde `backend/`): `$env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_ayuda.py`
  Expected: FAIL en las listas de `agentes` y en el CHECK de audiencia.

- [ ] **Step 3: Migración 155**

  Mismo bloque `DO` que la 154 sobre `ayuda_pregunta_global` y `ayuda_pregunta`: `DROP CONSTRAINT IF EXISTS` + `ADD` de `ck_<t>_audiencia` (`IN ('vecino','interno','agentes')`) y de `_tema`, `_pantalla`, `_enlace` con una tercera rama `(audiencia = 'agentes' AND … IN (…))`. Encabezado con spec/plan y la nota «lleva DROP CONSTRAINT: si el MCP la rechaza, la corre César en el SQL Editor». Aplicar en local (`psql` de `C:/Program Files/PostgreSQL/17/bin`, o el patrón `driver_connection` de §5).

- [ ] **Step 4: Listas en `services/ayuda.py` y Maestros**

  Constantes de la sección Interfaces con los valores de Global Constraints; `temas_de` con la rama `agentes`. Opciones nuevas en `admin_tablas.html` con prefijo de etiqueta `Agentes · ` (temas compartidos `ingreso`, `ot`, `entradas`, `cuenta` no se repiten). En el `sub` de las dos tablas de ayuda, nombrar las tres audiencias.

- [ ] **Step 5: Correr y ver que pasa**

  Run: `smoke_ayuda.py` con `DB_BARRERA=true` y con `false`.
  Expected: todo OK (salvo el SKIP de `zaris-agentes/src/lib/ayuda.ts`); la comparación con `zaris-vecinos` en OK.

- [ ] **Step 6: Commit**

```bash
git add backend/migrations/155_ayuda_audiencia_agentes.sql backend/app/services/ayuda.py frontend/admin_tablas.html backend/smoke_ayuda.py
git commit -m "feat(ayuda): audiencia agentes (mig 155, listas y Maestros)"
```

---

### Task 2: Endpoints de la app de agentes

**Files:**
- Modify: `backend/app/services/ayuda.py`
- Modify: `backend/app/api/routes/ayuda.py`
- Modify: `backend/app/api/routes/publico_ayuda.py`
- Create: `backend/smoke_ayuda_agentes.py`

**Interfaces:**
- Consumes: Task 1 (`TEMAS_AGENTES`, `PANTALLAS_AGENTES`, `PANTALLAS_INGRESO_AGENTES`); `buscar_ayuda(db, id_municipio, audiencia, q, pantalla, modulos, temas=None)` existente; `modulos_habilitados(db, id_municipio)`.
- Produces:
  - `async def modulos_ayuda_agentes(db: AsyncSession, id_municipio: int, nivel: int) -> list[str]` en `services/ayuda.py` (comentario: «mismo criterio que zaris-agentes/src/lib/permisos.ts; si cambia uno, cambia el otro»).
  - `GET /api/v1/ayuda/agentes?q=&pantalla=` → `{temas: [{codigo, nombre}], preguntas: [...]}` (forma de siempre).
  - `GET /api/v1/publico/ayuda/agentes/ingreso?q=&pantalla=` → misma forma, `temas` = solo `ingreso`.

- [ ] **Step 1: Smoke `smoke_ayuda_agentes.py` (falla primero)**

  Mismo esqueleto que `smoke_ayuda_interna.py` (SOLO LOCAL, marca `smoke-ayag`, `MUN = 1`, `OTRO_MUN = 174`, cliente ASGI con `Origin: https://agentes.zaris.com.ar`, limpieza al final y restaurar `municipio_modulo`). Globales `agentes`: una sin módulo («¿Cómo instalo la app hornero?», tema `app`), una `ot_agente` (tema `ot`, pantalla `ag_ot`), una `reclamos` (tema `relevamientos`), una `entradas` (tema `entradas`, pantalla `ag_escanear`), una de `ingreso` (pantalla `ag_codigo`); una `interno` y una `vecino` con la misma palabra; una propia `agentes` en `MUN` y otra en `OTRO_MUN`. Checks:
  - sin sesión → 401; Gestión (4) → 200, ve las cinco de `agentes`, ninguna `interno`/`vecino` (tampoco con `q`); `temas` = `TEMAS_AGENTES`; `Cache-Control` contiene `no-store`.
  - Consultor (5) ve la de `ot_agente` y no ve las de `reclamos` ni `entradas` (tampoco con `q`).
  - `entradas` deshabilitado en `MUN` (+ `invalidar_modulos`) → Gestión no la ve.
  - propia de `MUN` sale; la de `OTRO_MUN` no.
  - `pantalla=bo_inicio` → 422; `q` de 101 → 422; `q="%%%"` → lista vacía; a igual relevancia primero la de `pantalla`.
  - Usuario con `debe_cambiar_password` → `/ayuda/agentes` da 403 (confirma por qué la app usa el endpoint del ingreso en ese caso).
  - Ingreso sin sesión: 200, solo tema `ingreso` y solo `agentes` (la de ingreso `interno` no sale); `pantalla=ag_ot` → 422; `pantalla=ag_codigo&q=codigo` la encuentra sin acentos; `Cache-Control` contiene `max-age=60`.
  - Super con `X-Municipio` ausente → 400 (documenta el caso del panel).

- [ ] **Step 2: Correr y ver que falla**

  Run: `$env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_ayuda_agentes.py`
  Expected: FAIL (404 en las rutas nuevas).

- [ ] **Step 3: Implementar**
  - `modulos_ayuda_agentes`: `ot_agente` si está en `modulos_habilitados`; `reclamos` y `entradas` si están y `nivel <= 4`.
  - `GET /agentes` en `routes/ayuda.py`: igual al `GET ""` con `audiencia="agentes"`, validación contra `PANTALLAS_AGENTES`, módulos de `modulos_ayuda_agentes(db, id_municipio, current_user["nivel_acceso"])` (nivel efectivo, §3), `no-store`, `responses` 200/422 (marcador de OpenAPI).
  - `GET /ayuda/agentes/ingreso` en `routes/publico_ayuda.py`: como `ayuda_ingreso` con `"agentes"`, `PANTALLAS_INGRESO_AGENTES`, `temas=["ingreso"]`, clave `ayudaag:`; declarar **antes** de nada que pueda capturarla (no hay greedy en ese router; verificar igual).

- [ ] **Step 4: Correr y ver que pasa**

  Run: `smoke_ayuda_agentes.py`, `smoke_ayuda_interna.py` y `smoke_ayuda.py`, cada uno con `DB_BARRERA=true` y `false`; `pyflakes backend/app | grep "undefined name"` vacío.
  Expected: todo OK.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/ayuda.py backend/app/api/routes/ayuda.py backend/app/api/routes/publico_ayuda.py backend/smoke_ayuda_agentes.py
git commit -m "feat(ayuda): endpoints de la app de agentes"
```

---

### Task 3: Publicar el backend

**Files:** ninguno nuevo (sale lo de Tasks 1-2).

- [ ] **Step 1: Mig 155 en prod**: `apply_migration` por MCP; si rechaza el `DROP`, pedirle a César que la corra en el SQL Editor y esperar.
- [ ] **Step 2: Verificar en prod**: `pg_get_constraintdef` de `ck_ayuda_pregunta_global_audiencia` incluye `agentes`; `SELECT count(*) FROM ayuda_pregunta_global WHERE audiencia='interno'` sigue en 200.
- [ ] **Step 3: Push a `main`** (regla: en verde se pushea).
- [ ] **Step 4: Verificar el deploy**: `/api/health` → `commit` = el pusheado; `/openapi.json` tiene los paths exactos `/api/v1/ayuda/agentes` y `/api/v1/publico/ayuda/agentes/ingreso`; `curl -H "Origin: https://agentes.zaris.com.ar" https://zaris-api-production-bf0b.up.railway.app/api/v1/publico/ayuda/agentes/ingreso` → 200 con `preguntas: []`.

---

### Task 4: Lista de preguntas (aprobación de César)

**Files:**
- Create: `planes/ayuda_preguntas_agentes.md`

- [ ] **Step 1: Recorrer la app en local**: uvicorn local + `pnpm dev` en `zaris-agentes` (5175), todos los módulos de `MUN` habilitados, con cuentas de nivel 4, 2 y 5 (y una con clave temporal). Cada pantalla de Global Constraints, anotando nombres exactos de botones, pestañas y mensajes.
- [ ] **Step 2: Escribir la lista**: ~35 preguntas agrupadas por tema, cada una con `codigo` (`agentes.<tema>.<slug>`), pantalla y módulo; cubrir los temas mínimos del spec («Contenido»). Sin respuestas.
- [ ] **Step 3: Pasársela a César** (ruta completa, abierta) y **esperar la aprobación**. Commit de la lista aprobada:

```bash
git add planes/ayuda_preguntas_agentes.md
git commit -m "docs(ayuda): preguntas de la app de agentes aprobadas"
```

---

### Task 5: Lupa y panel en la app de agentes

**Files (repo `zaris-agentes`):**
- Create: `src/lib/ayuda.ts`, `src/components/Ayuda.tsx`, `src/components/Ayuda.module.css`
- Modify: `src/App.tsx` (montar `AyudaProvider` dentro de `BrowserRouter`), `src/components/AppLayout.tsx` (+ `.module.css`), `src/pages/LoginPage.tsx`, `src/pages/BienvenidaPage.tsx`, `src/pages/EscanearEntradaPage.tsx`, `src/components/Iconos.tsx` (`IconoLupa`, `IconoCerrar` si faltan)

**Interfaces:**
- Consumes: Task 2 (rutas y forma de la respuesta); `apiGet<T>(path, {auth, signal})` y `ApiError` de `src/lib/api.ts`; `useSesion()` (`user.debe_cambiar_password`).
- Produces:
  - `src/lib/ayuda.ts`: tipos `PreguntaAyuda`, `TemaAyuda`, `RespuestaAyuda` (iguales a los del portal); `buscarAyuda(q: string, pantalla: string | null, conSesion: boolean, signal?: AbortSignal): Promise<RespuestaAyuda>` (con sesión → `/api/v1/ayuda/agentes`; sin → `/api/v1/publico/ayuda/agentes/ingreso` con `auth: false`); `pantallaDeRuta(pathname: string): string | null`; `rutaDePantalla(codigo: string | null): string | null`; tabla `PANTALLAS` con `codigo: '…'` literal por fila (el smoke la lee por regex).
  - `src/components/Ayuda.tsx`: `AyudaProvider`, `useAyuda(): { abrir(desde: HTMLElement | null, pantalla?: string): void; abierto: boolean }`, `BotonAyuda({ pantalla?: string })`.

- [ ] **Step 1: `lib/ayuda.ts`**: portado de `zaris-vecinos/src/lib/ayuda.ts`. Rutas: `/` → `ag_bienvenida`, `/login` → `ag_ingreso`, `/cambiar-clave` → `ag_cambiar_clave`, `/inicio`, `/ot`, `/ot/:id`, `/relevamientos`, `/relevamientos/nuevo` (antes que `:id`), `/relevamientos/:id`, `/entradas`, `/entradas/escanear`, `/avisos`, `/cuenta`, `/acerca`; `ag_codigo` y `ag_aviso_vincular` sin ruta (los pasa `LoginPage`). Enlaces solo para las enlazables de Global Constraints. Sin `SIN_LUPA` ni teléfonos.
- [ ] **Step 2: `Ayuda.tsx` + CSS**: portado del portal con estos cambios: `abrir` acepta `pantalla` explícita (si no, `pantallaDeRuta`); `conSesion = !!sesion && !sesion.user.debe_cambiar_password`; error de red (`TypeError`) → «Sin conexión» + botón «Reintentar»; `ApiError` 400 → «La ayuda no está disponible para esta cuenta»; otro error → mensaje genérico con «Reintentar»; respuesta sin `partirTelefonos` (párrafos por línea en blanco); estilos con los tokens de la app (`--app-primary`, tema oscuro), pantalla completa, toques ≥ 48 px. Si la sesión se cierra con el panel abierto (`useSesion()` pasa a `null`), el panel se cierra.
- [ ] **Step 3: Lupa**: `<BotonAyuda />` en la topbar de `AppLayout` siempre (fuera del `showUser`, a la izquierda de la campana; con `back`, a la derecha); en `BienvenidaPage` y en los dos `header.app-header` de `LoginPage` con `pantalla` = `ag_ingreso` | `ag_codigo` | `ag_aviso_vincular` según `paso`.
- [ ] **Step 4: Lector de QR**: en `EscanearEntradaPage`, con `useAyuda().abierto` en `true` no se procesa ninguna lectura (la cámara sigue encendida); al cerrar sigue con el mismo contador.
- [ ] **Step 5: Typecheck y listas**: `pnpm typecheck` (en `zaris-agentes`) sin errores; `smoke_ayuda.py` (ZGE) ya compara `src/lib/ayuda.ts` = `PANTALLAS_AGENTES` en OK (deja de estar en SKIP).
- [ ] **Step 6: Verificar navegando** (§41; `pnpm dev` 5175 contra uvicorn local, ventana de 390 px, con contenido de prueba cargado en local con la marca `smoke-ayag` y borrado al final): abrir la lupa en cada pantalla y ver «Sobre esta pantalla»; buscar; «Ir a…» navega y se oculta en la pantalla actual; «atrás» cierra el panel; relevamiento a medio cargar con una foto → abrir y cerrar la ayuda → sigue todo; lector de QR con el panel abierto (no valida); ingreso sin sesión en los tres pasos (cuenta de nivel 1 para `ag_codigo`); `/cambiar-clave` con clave temporal (sin 403); Consultor sin relevamientos ni entradas; modo oscuro; servidor apagado → «Sin conexión» y «Reintentar»; token borrado en el servidor (`sesiones_validas_desde = now()`) con el panel abierto → la app va al ingreso sin romper.
- [ ] **Step 7: Commit** (en `zaris-agentes`)

```bash
git add src/lib/ayuda.ts src/components/Ayuda.tsx src/components/Ayuda.module.css src/App.tsx src/components/AppLayout.tsx src/components/AppLayout.module.css src/pages/LoginPage.tsx src/pages/BienvenidaPage.tsx src/pages/EscanearEntradaPage.tsx src/components/Iconos.tsx
git commit -m "feat(ayuda): lupa y panel de ayuda"
```

---

### Task 6: Contenido (mig 155b)

**Files:**
- Create: `backend/migrations/155b_ayuda_contenido_agentes.sql`
- Modify: `backend/smoke_ayuda.py`

- [ ] **Step 1: Checks de contenido en `smoke_ayuda.py` (falla primero)**: globales `agentes` con `codigo LIKE 'agentes.%'` ≥ 30; `tema` en `TEMAS_AGENTES`, `pantalla` en `PANTALLAS_AGENTES` o NULL, `enlace` solo de las enlazables, `modulo` en (`ot_agente`, `reclamos`, `entradas`, NULL), las de tema `ingreso` con pantalla del ingreso o NULL y sin módulo; ninguna respuesta de `agentes` con números que se vuelvan teléfono (reusar el control de las otras audiencias).
- [ ] **Step 2: Correr y ver que falla** (`smoke_ayuda.py`): FAIL «contenido de agentes cargado».
- [ ] **Step 3: Escribir las respuestas** de la lista aprobada en Task 4 **mirando la app** (las pantallas ya tienen lupa), en la 155b: formato de la 154b (`$t$…$t$`, `ON CONFLICT (codigo) DO NOTHING`, encabezado que dice que en prod la verdad es prod). Aplicar en local.
- [ ] **Step 4: Correr y ver que pasa**: `smoke_ayuda.py` y `smoke_ayuda_agentes.py`, barrera `true` y `false`. Abrir la lupa en 5175 en tres pantallas y leer que cada respuesta coincide con lo que se ve.
- [ ] **Step 5: Commit**

```bash
git add backend/migrations/155b_ayuda_contenido_agentes.sql backend/smoke_ayuda.py
git commit -m "feat(ayuda): preguntas de ZARIS para la app de agentes (mig 155b)"
```

- [ ] **Step 6: 155b en prod** por MCP (si el tamaño lo impide, conexión directa como la 154b, o César en el SQL Editor); verificar `count(*)` de `audiencia='agentes'` = el de local; push de `main`.

---

### Task 7: Publicar la app y retirar el manual

**Files:**
- `zaris-agentes`: `README.md` (endpoints de ayuda; hosting Cloudflare Pages), `CLAUDE.md` (sección Deploy: Cloudflare Pages en vez de Vercel, verificado; regla «un cambio de pantalla revisa sus preguntas de ayuda» + listas en `src/lib/ayuda.ts`), `ESTADO.md`.
- `ZGE`: `docs/manual_app_agentes.html` (→ aviso, como los otros manuales del backoffice), `web-app/src/modules/perfil/pages/PerfilPage.tsx` (sin enlace al manual; texto «La ayuda está en la lupa de la app»), `web-app/src/lib/urlDocs.ts` (borrar si queda sin uso), `CLAUDE.md` §36 (fase 3 hecha; listas de `agentes` y `src/lib/ayuda.ts` de la app), `ESTADO.md`, spec (sección «Ejecución de la fase 3» con las decisiones tomadas al ejecutar y los menores diferidos).

- [ ] **Step 1: Docs de `zaris-agentes`** y commit.
- [ ] **Step 2: Push de `zaris-agentes`** y verificar: el `<script src>` de `https://agentes.zaris.com.ar/` cambió y el bundle contiene un texto único del cambio (`Sobre esta pantalla`).
- [ ] **Step 3: Recorrido en prod sin crear nada**: bienvenida e ingreso con la lupa (endpoint público, contenido real). Lo que exige cuenta queda para César (ESTADO.md, «Preguntas abiertas»).
- [ ] **Step 4: Retiro en `ZGE`**: manual → aviso, «Mi perfil», `urlDocs`, CLAUDE.md §36, spec; `pnpm typecheck` en `web-app`; navegar «Mi perfil» en local; `grep -rn "manual_app_agentes" web-app/src frontend` vacío (salvo el propio aviso).
- [ ] **Step 5: Commit y push de `ZGE`**; verificar `https://zge.zaris.com.ar/version.json` y `https://zge.zaris.com.ar/docs/manual_app_agentes.html` con el aviso.

```bash
git add docs/manual_app_agentes.html web-app/src/modules/perfil/pages/PerfilPage.tsx web-app/src/lib/urlDocs.ts CLAUDE.md ESTADO.md planes/superpowers/specs/2026-12-11-base-conocimiento-agentes-design.md
git commit -m "docs(ayuda): la app de agentes tiene su lupa; el manual pasa a aviso"
```
