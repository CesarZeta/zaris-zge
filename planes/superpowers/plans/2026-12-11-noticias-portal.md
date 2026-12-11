# Noticias del municipio en el portal — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** que el municipio cargue noticias desde un módulo «Noticias» del backoffice y el vecino las lea completas en el portal (`vecinos.zaris.com.ar`), sin avisos.

**Architecture:** tabla `noticia` por municipio (mig 156) con estado derivado; router del backoffice `/api/v1/noticias` (módulo `noticias`) y router público `/api/v1/publico/noticias` (municipio por Origin, chequeo del módulo dentro del handler con ese mismo id). El texto se guarda plano con una marca mínima; un mismo parser TS (`marcaNoticia.ts`, copiado idéntico en los dos repos) lo dibuja como elementos React en la vista previa del backoffice y en el portal. Fotos en el bucket público `config-assets`, carpeta `m{id}/noticias/`.

**Tech Stack:** FastAPI + SQLAlchemy async (texto SQL), PostgreSQL, React 19 + react-query (web-app), React (PWA `zaris-vecinos`), Node 24 (`node --test` con TS sin compilar) para el parser.

**Spec:** [`planes/superpowers/specs/2026-12-11-noticias-portal-design.md`](../specs/2026-12-11-noticias-portal-design.md) — leerla antes de cada tarea.

## Global Constraints

- Migraciones: `156_noticias.sql` (tabla + módulo), `156b_ayuda_noticias_pantallas.sql` (CHECK de pantallas), `156c_ayuda_noticias_contenido.sql` (preguntas). Local primero; prod por MCP `apply_migration` en la Task 9, **156 y 156b antes del push del backend**.
- Tabla nueva: campos estándar §10, `id_municipio NOT NULL` sin default, RLS + `barrera_municipio TO zaris_app` (patrón de la 153), clasificada `operativo`/`operativo`.
- Módulo `noticias`: nivel mínimo 1, deshabilitable, habilitado en todos los municipios que no están de baja.
- Límites: título ≤ 120, resumen ≤ 280, cuerpo ≤ 20.000, `imagen_alt` ≤ 200, `enlace` ≤ 500 y `https://`, `enlace_texto` ≤ 60. Foto: JPG/PNG/WebP, ≤ 2 MB (2.097.152 bytes).
- Ruta de foto válida: `^m{id_municipio}/noticias/[0-9a-f-]{36}\.(jpg|png|webp)$`, armada solo con `storage.ruta_de_municipio`.
- Marca: párrafos por línea en blanco; salto simple = salto de línea; `**negrita**`; `[texto](https://…)`. Nunca `dangerouslySetInnerHTML`.
- Sin avisos de ningún tipo al publicar (ni push, ni correo, ni campana).
- Todo texto visible con acentos (§5 Ortografía). `grep -riE "h[u]sky" .` vacío antes de cada commit.
- Smokes: correr con `DB_BARRERA=true` y `false`. Backend: `pyflakes backend/app | grep "undefined name"` vacío antes de pushear.
- La barra inferior del teléfono del portal **no cambia**; «Noticias» va solo en el menú de escritorio.

## Review Focus

1. **Nota programada que llega a su hora:** una nota con `fecha_publicacion` = dentro de 2 min no se ve y después sí, sin tocar nada → Task 4, caso «programada en el pasado cercano se ve».
2. **Edición de una nota ya publicada con «Publicar ahora»:** no debe saltar al primer lugar del portal (conserva su `fecha_publicacion`) → Task 3, caso «editar publicada conserva la fecha».
3. **Pedido de noticias que falla o tarda en el inicio del portal:** el resto del inicio se ve igual y la sección no aparece → Task 7, paso de verificación con el backend apagado.
4. **Texto pegado desde Word o WhatsApp** (`\r\n`, varias líneas en blanco, espacios al final, `**` sin cerrar, enlace `http://`) → Task 2 (casos del parser) y Task 3 (422 por `http://`).
5. **Municipio sin el módulo:** el público da 404, el ítem del menú no aparece, el portal oculta sección y enlace, la ayuda no muestra las preguntas → Tasks 4, 7 y 8.

---

### Task 1: Migración 156 — tabla `noticia` y módulo

**Files:**
- Create: `backend/migrations/156_noticias.sql`

**Interfaces:**
- Produces: tabla `noticia` (columnas de la spec, «Datos»), fila `modulos('noticias', 'Noticias', …, min_nivel_acceso 1)`, filas `municipio_modulo` habilitadas.

- [ ] **Step 1: Escribir la migración** (idempotente, sin DROP), en este orden:
  1. `CREATE TABLE IF NOT EXISTS noticia (...)` con las columnas de la spec y los CHECK nombrados: `ck_noticia_cuerpo_largo` (`char_length(cuerpo) <= 20000`), `ck_noticia_enlace_https` (`enlace IS NULL OR enlace LIKE 'https://%'`), `ck_noticia_publicada_fecha` (`NOT publicada OR fecha_publicacion IS NOT NULL`), `ck_noticia_visible_hasta` (`visible_hasta IS NULL OR fecha_publicacion IS NULL OR visible_hasta > fecha_publicacion`). FK `id_municipio → municipios`, auditoría → `usuarios ON DELETE SET NULL`. `COMMENT ON TABLE`.
  2. Índices: `uq_noticia_mun_id (id_municipio, id_noticia)` único; `idx_noticia_publico (id_municipio, fecha_publicacion DESC) WHERE activo AND publicada`.
  3. `municipio_tabla_clase`: `('noticia','operativo','operativo','Noticias del municipio para el portal del vecino (mig 156).')` con `ON CONFLICT (tabla) DO UPDATE`.
  4. `ENABLE ROW LEVEL SECURITY` + bloque `DO $$` de grants/secuencia/política `barrera_municipio` copiado de la 153 (solo la parte del municipio).
  5. `INSERT INTO modulos (modulo_codigo, nombre, descripcion, min_nivel_acceso, activo) VALUES ('noticias','Noticias','Noticias del municipio para el portal del vecino',1,TRUE) ON CONFLICT DO NOTHING`.
  6. `INSERT INTO municipio_modulo (id_municipio, modulo_codigo, habilitado, min_nivel_acceso) SELECT id_municipio,'noticias',TRUE,1 FROM municipios WHERE estado <> 'baja' ON CONFLICT (id_municipio, modulo_codigo) DO NOTHING`.

- [ ] **Step 2: Aplicar en local**

Run (desde `backend/`): `& "C:/Program Files/PostgreSQL/17/bin/psql.exe" "postgresql://postgres:145236@127.0.0.1:5432/zaris_dev" -v ON_ERROR_STOP=1 -f migrations/156_noticias.sql`
Expected: sin errores. Segunda corrida: sin errores (idempotente).

- [ ] **Step 3: Verificar por otra vía**

Run: `python smoke_barrera.py` (con `$env:ENV_FILE=".env.local"; $env:PYTHONPATH="."`)
Expected: «toda tabla clasificada tiene política para zaris_app» OK. Y por SQL: `SELECT count(*) FROM municipio_modulo WHERE modulo_codigo='noticias'` = cantidad de municipios que no están de baja.

- [ ] **Step 4: Commit** — `feat(noticias): tabla noticia y módulo (mig 156)`.

---

### Task 2: Parser de la marca (TS, compartido)

**Files:**
- Create: `web-app/src/lib/marcaNoticia.ts`
- Create: `tools/test_marca_noticia.mjs`

**Interfaces:**
- Produces (TS, solo sintaxis borrable — sin `enum` ni `namespace`, para que Node lo corra sin compilar):
  ```ts
  export type Segmento =
    | { tipo: 'texto'; texto: string }
    | { tipo: 'negrita'; texto: string }
    | { tipo: 'enlace'; texto: string; url: string }
  export type Linea = Segmento[]
  export type Parrafo = Linea[]
  export function analizarMarca(texto: string): Parrafo[]
  ```

- [ ] **Step 1: Escribir los casos** en `tools/test_marca_noticia.mjs` con `node:test` + `assert/strict`, importando `../web-app/src/lib/marcaNoticia.ts`:
  - `'Hola'` → `[[[{tipo:'texto',texto:'Hola'}]]]`
  - `'Uno\r\n\r\n\r\nDos'` → dos párrafos (`\r\n` se normaliza; varias líneas en blanco = un corte).
  - `'a\nb'` → un párrafo con dos líneas.
  - `'Es **muy** importante'` → texto «Es », negrita «muy», texto « importante».
  - `'Ver [la nota](https://x.gob.ar/a?b=1)'` → texto «Ver », enlace `{texto:'la nota', url:'https://x.gob.ar/a?b=1'}`.
  - `'[mal](http://x.com)'` → un solo segmento de texto literal `'[mal](http://x.com)'`.
  - `'[js](javascript:alert(1))'` → texto literal.
  - `'**sin cerrar'` → texto literal `'**sin cerrar'`.
  - `'<b>hola</b>'` → texto literal `'<b>hola</b>'`.
  - `'   \n\n  '` → `[]`. Espacios al final de cada línea se recortan.
  - Si existe `../../zaris-vecinos/src/lib/marcaNoticia.ts`, su contenido es idéntico byte a byte al de web-app (si no existe, el caso se saltea con aviso).

- [ ] **Step 2: Correr y ver que falla**

Run: `node --test tools/test_marca_noticia.mjs`
Expected: FAIL (módulo inexistente).

- [ ] **Step 3: Implementar `analizarMarca`.** Normalizar `\r\n`→`\n`; partir en párrafos por `/\n[ \t]*\n/` (uno o más); recortar y descartar vacíos; cada párrafo en líneas por `\n` con `trimEnd`; cada línea se recorre con `/\*\*(.+?)\*\*|\[([^\]\n]+)\]\((https:\/\/[^\s)]+)\)/g` — lo que queda entre coincidencias es texto; textos contiguos se unen.

- [ ] **Step 4: Correr y ver que pasa** — `node --test tools/test_marca_noticia.mjs` → todos PASS (el de igualdad con vecinos, salteado hasta la Task 7).

- [ ] **Step 5: Commit** — `feat(noticias): parser de la marca del texto`.

---

### Task 3: API del backoffice

**Files:**
- Create: `backend/app/services/noticias.py`
- Create: `backend/app/api/routes/noticias.py`
- Modify: `backend/app/main.py` (import + `app.include_router(noticias_router, dependencies=_modulo("noticias_router"))`)
- Modify: `backend/app/services/municipios/modulos.py` (`MODULOS_POR_ROUTER["noticias_router"] = ("noticias",)`)
- Create: `backend/smoke_noticias.py` (parte backoffice)

**Interfaces:**
- Produces (`services/noticias.py`):
  - `BUCKET = "config-assets"`, `MIME_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}`, `MAX_BYTES = 2_097_152`.
  - `ESTADO_SQL: str` — la expresión `CASE` de la spec («Estado de una nota») sobre el alias `n`, que devuelve `'baja'|'borrador'|'programada'|'vencida'|'publicada'`.
  - `VISIBLE_SQL: str` — `n.activo AND n.publicada AND n.fecha_publicacion <= now() AND (n.visible_hasta IS NULL OR n.visible_hasta > now())`.
  - `def validar_cuerpo(cuerpo: str) -> None` — 422 «Los enlaces del texto tienen que empezar con https://» si encuentra `\[[^\]\n]+\]\(([^)\s]*)\)` cuya URL no empieza con `https://`.
  - `def es_imagen_noticia_de(ruta: str, id_municipio: int) -> bool` — `storage.ruta_valida` + el patrón de Global Constraints.
  - `def url_imagen(ruta: str | None) -> str | None` — `storage.url_publica(ruta, BUCKET)` o `None`.
- Produces (HTTP, prefijo `/api/v1/noticias`, dependencias de router `require_modulo("noticias")`; municipio con `municipio_actual`):
  - Body de alta/edición `NoticiaIn`: `titulo`, `resumen`, `cuerpo`, `imagen_path?`, `imagen_alt?`, `enlace?`, `enlace_texto?`, `publicacion: Literal["borrador","ahora","programada"]`, `fecha_publicacion?: datetime`, `visible_hasta?: datetime`. Largos de Global Constraints con `Field(max_length=…)`; textos recortados; título/resumen/cuerpo no vacíos.
  - Respuesta `NoticiaOut`: `id_noticia, titulo, resumen, cuerpo, imagen_path, imagen_url, imagen_alt, enlace, enlace_texto, publicada, fecha_publicacion, visible_hasta, estado, activo, fecha_alta, fecha_modificacion`.
  - `GET ""` — query `q` (ILIKE en título y resumen, AND multi-palabra), `estado` (uno de los 5), `desde`/`hasta` (date, sobre `fecha_alta`), `orden` ∈ {`titulo`,`fecha_publicacion`,`visible_hasta`,`fecha_alta`}, `dir`, `limit` (1–100, default 50), `offset` (0–100.000). Sin `estado`, excluye las de baja. Orden por defecto `n.fecha_alta DESC, n.id_noticia DESC` (`clausula_orden`, desempate `n.id_noticia`). Devuelve la lista sin `cuerpo` + `X-Total-Count` + `Access-Control-Expose-Headers`.
  - `GET "/{id_noticia}"` (`int`, `ge=1, le=2_147_483_647`) → `NoticiaOut`; 404 «Noticia inexistente» si no es del municipio.
  - `POST ""` → 201 `NoticiaOut`. `PUT "/{id_noticia}"` → `NoticiaOut`. `PUT "/{id_noticia}/estado"` con `activo: bool` query → `NoticiaOut`.
  - `POST "/imagen-upload-url"` body `{mime_type, tamano_bytes}` → `{upload_url, public_url, path}`; 422 por MIME o tamaño.
  - Reglas de `publicacion`: `borrador` → `publicada=false, fecha_publicacion=NULL`. `ahora` → `publicada=true`; `fecha_publicacion = now()` salvo que la nota ya estuviera publicada con fecha ≤ ahora (la conserva). `programada` → exige `fecha_publicacion` futura (422 «La fecha programada ya pasó.» / «Falta la fecha de publicación.»). `visible_hasta` ≤ fecha de publicación → 422 «“Visible hasta” tiene que ser posterior a la publicación.».
  - `imagen_path` que no cumple `es_imagen_noticia_de` → 422 «Foto inválida.». Si la edición cambia o quita la foto, la anterior se borra con `storage.borrar_objeto(..., bucket=BUCKET)` **después** del commit, con `try/except` que solo registra (`logger.warning`). La baja lógica no borra la foto.
  - `id_usuario_alta` / `id_usuario_modificacion` desde el usuario; `fecha_modificacion = NOW()` en cada UPDATE.

- [ ] **Step 1: Escribir `smoke_noticias.py` (parte A)** con la estructura de `smoke_ayuda_interna.py` (cliente ASGI, `Origin: https://zge.zaris.com.ar`, `MUN = 1`, otro municipio operable leído de la base, `MARCA = "smoke-noticias"`, `limpiar()` que borra las filas con `titulo LIKE 'smoke-noticias%'` vía `SesionSistema`, `settings` de Storage simulados — ver memoria `reference_storage_local_apunta_a_prod`: **monkeypatch** de `storage.crear_signed_upload_url` y `storage.borrar_objeto` para que no toquen Supabase y registren las rutas). Casos:
  - Nivel 4 sin override → 403 en `GET /api/v1/noticias`. Administrador → 200.
  - Módulo deshabilitado en el municipio (UPDATE `municipio_modulo`, `invalidar_modulos`) → 404; se restaura en `finally`.
  - Alta en borrador → `estado == "borrador"`, `fecha_publicacion is None`.
  - Alta «ahora» → `estado == "publicada"`. Editar esa nota con `publicacion="ahora"` → `fecha_publicacion` igual a la original («editar publicada conserva la fecha»).
  - Programada en el pasado → 422; programada a +1 día → `estado == "programada"`.
  - `visible_hasta` anterior a la publicación → 422. `visible_hasta` pasado en una nota publicada hace 2 días (UPDATE directo) → `estado == "vencida"`.
  - Cuerpo con `[x](http://a.com)` → 422; con `[x](https://a.com)` → 201. Enlace `http://…` → 422. Título de 121 caracteres → 422.
  - `imagen_path` de otro municipio (`m{OTRO}/noticias/<uuid>.jpg`) → 422; con `..` → 422; el del propio → 201 y `imagen_url` termina en esa ruta.
  - Cambiar la foto → `borrar_objeto` recibió la ruta vieja; baja lógica → no recibió nada.
  - Nota de MUN pedida por el super con `X-Municipio` del otro → 404. `GET /api/v1/noticias/999999999` → 404.
  - Listado: `estado=programada` trae solo programadas; sin `estado` no trae bajas; `orden=titulo&dir=asc` ordena; `orden=foo` → 422; `X-Total-Count` presente.
  - `imagen-upload-url` con `image/svg+xml` → 422; con 2.097.153 bytes → 422; con `image/jpeg` → `path` empieza con `m1/noticias/` y termina en `.jpg`.

- [ ] **Step 2: Correr y ver que falla** — `python smoke_noticias.py` → FAIL (404 en las rutas).

- [ ] **Step 3: Implementar** `services/noticias.py`, `routes/noticias.py`, registro en `main.py` y `MODULOS_POR_ROUTER`.

- [ ] **Step 4: Correr y ver que pasa** — `python smoke_noticias.py` con `DB_BARRERA=true` y con `false` → todo OK. `python -m pyflakes app | grep "undefined name"` → vacío.

- [ ] **Step 5: Commit** — `feat(noticias): API del backoffice`.

---

### Task 4: API pública

**Files:**
- Create: `backend/app/api/routes/publico_noticias.py`
- Modify: `backend/app/main.py` (`app.include_router(publico_noticias_router)`, sin dependencia de módulo de router)
- Modify: `backend/smoke_noticias.py` (parte B)
- Modify: `docs/contrato_api_publica.md` (sección nueva «Noticias»)

**Interfaces:**
- Consumes: `VISIBLE_SQL`, `url_imagen`, `municipio_de_origen`, `modulo_esta_habilitado`.
- Produces (HTTP, prefijo `/api/v1/publico`, sin token):
  - `GET /noticias?limit=` (1–50, default 20) `&offset=` (0–10.000) → `[{id_noticia, titulo, resumen, fecha_publicacion, imagen_url, imagen_alt}]`, más reciente primero (`fecha_publicacion DESC, id_noticia DESC`), `X-Total-Count` + Expose.
  - `GET /noticias/{id_noticia}` — el path se recibe como `str` y se valida `^[0-9]{1,9}$` (si no, 404) → `{id_noticia, titulo, resumen, cuerpo, fecha_publicacion, imagen_url, imagen_alt, enlace, enlace_texto}`.
  - Las dos: municipio con `Depends(municipio_de_origen)`; **con ese mismo id**, `if not await modulo_esta_habilitado(db, id_municipio, "noticias"): raise 404`. Rate limit `check_rate_limit(f"noticias:{ip}", max_requests=120, window_seconds=60)`. Headers `Cache-Control: public, max-age=60` y `Vary: Origin`. 404 único «Noticia inexistente» para inexistente, de otro municipio, borrador, programada, vencida o dada de baja.

- [ ] **Step 1: Agregar los casos (parte B)** al smoke, con `Origin: https://vecinos.zaris.com.ar` para MUN y `Origin: https://<subdominio del otro>.vecinos.zaris.com.ar` (subdominio leído de `municipios`):
  - El listado trae la publicada y no trae borrador, programada, vencida ni baja; cada una de esas por id → 404.
  - «Programada en el pasado cercano se ve»: nota con `fecha_publicacion = now() + 2 s` (UPDATE directo), `asyncio.sleep(3)`, → 200 y aparece en el listado.
  - La publicada de MUN pedida con el Origin del otro → 404 (por id) y ausente del listado.
  - Módulo deshabilitado en MUN → 404 en las dos rutas.
  - `/publico/noticias/abc`, `/publico/noticias/1e3`, `/publico/noticias/99999999999` → 404 (nunca 500).
  - La respuesta del detalle trae `cuerpo` y `enlace`; el listado no trae `cuerpo`. Header `Vary` contiene `Origin`.

- [ ] **Step 2: Correr y ver que falla** — FAIL en la parte B.

- [ ] **Step 3: Implementar** `publico_noticias.py` y registrarlo. Documentar las dos rutas en `docs/contrato_api_publica.md` (campos y 404).

- [ ] **Step 4: Correr y ver que pasa** — `python smoke_noticias.py` con `DB_BARRERA=true` y `false` → todo OK.

- [ ] **Step 5: Commit** — `feat(noticias): API pública del portal`.

---

### Task 5: El vaciado borra las fotos de las noticias

**Files:**
- Modify: `backend/app/services/municipios/vaciado.py` (`_ARCHIVOS` += `("noticia", "'config-assets'", "imagen_path")`)
- Modify: `backend/smoke_archivos_municipio.py` (caso nuevo)

- [ ] **Step 1: Caso nuevo** en `smoke_archivos_municipio.py`, siguiendo el de `ciudadanos.foto_path`: una noticia del municipio de prueba con `imagen_path = m{id}/noticias/<uuid>.jpg`; tras vaciar «operativo», la ruta figura entre los archivos borrados (bucket `config-assets`) y la fila ya no existe.
- [ ] **Step 2: Correr y ver que falla** — `python smoke_archivos_municipio.py` → FAIL en el caso nuevo.
- [ ] **Step 3: Agregar la tupla** a `_ARCHIVOS`.
- [ ] **Step 4: Correr y ver que pasa** — OK con `DB_BARRERA=true` y `false`.
- [ ] **Step 5: Commit** — `fix(vaciado): borra las fotos de las noticias`.

---

### Task 6: Módulo «Noticias» del backoffice (React)

**Files:**
- Create: `web-app/src/modules/noticias/index.tsx` (manifest: `moduloCodigo: 'noticias'`; rutas `''` listado, `'nueva'` y `':id'` formulario)
- Create: `web-app/src/modules/noticias/lib/types.ts`, `lib/api.ts`, `lib/achicarFoto.ts`
- Create: `web-app/src/modules/noticias/hooks/useNoticias.ts`
- Create: `web-app/src/modules/noticias/views/ListadoView.tsx`, `views/FormView.tsx`
- Create: `web-app/src/modules/noticias/components/TextoNoticia.tsx`, `components/VistaPrevia.tsx`, `components/EditorTexto.tsx`
- Modify: `web-app/src/modules/index.ts` (registrar el manifest)
- Modify: `index.html` (ítem `data-modulo="noticias"` en la sección Administración, ícono Lucide `newspaper` inline, label «Noticias»; bump del `?v=` de `menu.js` si se toca)
- Modify: `CLAUDE.md` §4 (fila «Noticias» en la tabla de módulos)

**Interfaces:**
- Consumes: la API de la Task 3; `analizarMarca` de `web-app/src/lib/marcaNoticia.ts`; `useBusquedaDiferida`/`AvisoBuscar` (`web-app/src/ui/busqueda.tsx`); `useOrden`/`ThOrden` (`web-app/src/ui/orden.tsx`); el flujo de subida del logo (`web-app/src/modules/config`, `IdentidadView`).
- Produces: `function TextoNoticia({ texto }: { texto: string }): JSX.Element` (párrafos `<p>`, líneas con `<br>`, negrita `<strong>`, enlaces `<a target="_blank" rel="noopener noreferrer">`); `async function achicarFoto(archivo: File): Promise<Blob>` (lado mayor ≤ 1600 px, `image/jpeg` calidad 0,85; si el resultado supera 2 MB, error «La foto es demasiado grande.»).

- [ ] **Step 1: Listado** — panel celeste «Buscar noticia» (§15) con Buscar / + Nueva / Listado; búsqueda diferida (§23); filtros estado y fechas de alta; tabla ordenable: Título, Estado (pastilla con color por estado), Publicación, Visible hasta, Alta; aviso de tope si `X-Total-Count` > filas; clic en fila → `/noticias/:id`.
- [ ] **Step 2: Formulario** — campos de `NoticiaIn`; contador en resumen; `EditorTexto` (textarea + botones **Negrita** y **Enlace**: envuelven la selección con `**…**` o `[…](https://)`, cursor dentro de la URL); foto: elegir → `achicarFoto` → `POST /imagen-upload-url` (MIME `image/jpeg`, tamaño del blob) → PUT del blob → guardar `path`; «Quitar foto»; descripción de la foto; publicación con tres opciones (Borrador / Publicar ahora / Programar: fecha y hora locales convertidas a UTC); «Visible hasta» opcional; «Dar de baja» / «Reactivar» en edición con `ConfirmModal`. Al guardar: navegar al listado y avisar por toast (§23, sin esperar con la pantalla bloqueada). Cierre seguro ante cambios sin guardar.
- [ ] **Step 3: Vista previa** al costado (debajo bajo 1100 px): la tarjeta del listado del portal y la nota completa con `TextoNoticia`, «Más información» si hay enlace. Tokens del DS, sin hex.
- [ ] **Step 4: Typecheck** — `cd web-app; pnpm typecheck` → sin errores; `node --test ../tools/test_marca_noticia.mjs` → PASS.
- [ ] **Step 5: Verificación en la interfaz (§41, obligatoria)** — backend local + `python -m http.server 8080` + bundle local: entrar como administrador por el menú lateral (no por URL), crear borrador con foto de teléfono (> 2 MB original), programar, publicar, editar, dar de baja; navegar ida y vuelta entre listado y formulario; modo oscuro. Con un usuario nivel 4 el ítem no aparece.
- [ ] **Step 6: Commit** — `feat(noticias): módulo del backoffice`.

---

### Task 7: Portal del vecino (`zaris-vecinos`)

**Files (repo `zaris-vecinos`):**
- Create: `src/lib/marcaNoticia.ts` (copia **idéntica** de la de web-app)
- Create: `src/components/TextoNoticia.tsx` (mismo contrato que en web-app)
- Modify: `src/lib/noticias.ts` (borrar `NOTICIAS_MOCK` y picsum)
- Create: `src/pages/NoticiaPage.tsx`
- Modify: `src/pages/NoticiasPage.tsx`, `src/App.tsx`, `src/components/navegacion.ts`, `src/components/BottomNav.tsx`, `src/components/HeaderNav.tsx`, `src/pages/HomePage.tsx`, `src/pages/LoginPage.tsx`, `src/pages/portal.module.css`, `ESTADO.md`

**Interfaces:**
- Consumes: la API pública de la Task 4.
- Produces (`src/lib/noticias.ts`): `interface Noticia { id_noticia: number; titulo: string; resumen: string; fecha_publicacion: string; imagen_url: string | null; imagen_alt: string | null }`, `interface NoticiaCompleta extends Noticia { cuerpo: string; enlace: string | null; enlace_texto: string | null }`, `getNoticias(limit: number, offset: number, signal?: AbortSignal): Promise<{ noticias: Noticia[]; total: number }>`, `getNoticia(id: string, signal?: AbortSignal): Promise<NoticiaCompleta>` — ambas con `apiGet(..., { auth: false })` (el total sale de `X-Total-Count`; si `apiGet` no expone headers, usar `fetch` con `getApiUrl()`); `useNews(limit: number): { noticias: Noticia[]; total: number; loading: boolean; error: Error | null }`.
- `Tab` en `navegacion.ts` suma `soloEscritorio?: boolean` y `modulo?: string`; nueva entrada `{ label: 'Noticias', to: '/noticias', match: ['/noticias'], soloEscritorio: true, modulo: 'noticias' }` después de «Historial». `BottomNav` filtra `soloEscritorio` **antes** de partir en 2 + SOS + 2; `HeaderNav` filtra por `modulo` con `useModuloHabilitado`.

- [ ] **Step 1: Copiar el parser** y correr `node --test ../ZGE/tools/test_marca_noticia.mjs` → PASS, incluido el caso de igualdad de las dos copias.
- [ ] **Step 2: Datos y páginas** — `noticias.ts` real; `NoticiasPage` (listado con «Ver más» de a 20; con sesión dentro del portal, sin sesión con `EncabezadoMunicipio`, como `PrivacidadPage`); `NoticiaPage` (foto, fecha larga en es-AR, título, `TextoNoticia`, botón «Más información» o el `enlace_texto`, volver al listado; 404 → «Esta noticia ya no está disponible.»). Rutas `/noticias` y `/noticias/:id` **sin** `RutaProtegida`, en lugar del `Navigate` actual. Sin el módulo, las dos rutas llevan al inicio.
- [ ] **Step 3: Inicio** — sección «Noticias» con las últimas 3 (`useNews(3)`) y «Ver todas»; se oculta si no hay, si falla o si el módulo está apagado; no bloquea ni demora el resto (pedido independiente de `getMiResumen`). Quitar el comentario de 2026-09-26 de `HomePage`, `App.tsx` y `navegacion.ts`.
- [ ] **Step 4: Menú y pantalla de ingreso** — pestaña de escritorio; enlace «Noticias del municipio» en `LoginPage` (solo si el módulo está habilitado). Barra inferior del teléfono: idéntica a hoy.
- [ ] **Step 5: Typecheck** — `pnpm typecheck` → sin errores.
- [ ] **Step 6: Verificación en la interfaz** (backend local con notas de prueba, Vite 5174): teléfono (390 px) y escritorio; con sesión y sin sesión; nota con y sin foto, con negrita y enlace; «Ver más»; la barra inferior sigue con SOS al centro; **con el backend apagado** el inicio se ve completo sin la sección de noticias; con el módulo apagado no hay sección, ni pestaña, ni enlace en el ingreso.
- [ ] **Step 7: Commit** (en `zaris-vecinos`) — `feat(noticias): noticias del municipio en el portal`; actualizar `ESTADO.md` de ese repo (quitar «Noticias … SIN backend»).

---

### Task 8: Ayuda — pantallas nuevas y preguntas

**Files:**
- Create: `backend/migrations/156b_ayuda_noticias_pantallas.sql`, `backend/migrations/156c_ayuda_noticias_contenido.sql`
- Modify: `backend/app/services/ayuda.py`, `frontend/js/ayuda.js`, `frontend/admin_tablas.html`, `zaris-vecinos/src/lib/ayuda.ts`

**Interfaces:**
- Pantallas nuevas, **al final** de cada lista: vecino `noticias` (rutas `/noticias`, enlace `/noticias`) y `noticia_detalle` (`/noticias/:id`, enlace `null`); personal `bo_noticias` (rutas `['/noticias']`, enlace `/noticias`, nombre «Noticias: listado») y `bo_noticia_form` (rutas `['/noticias/nueva', '/noticias/:id']`, enlace `/noticias/nueva`, nombre «Noticias: nueva o editar»).
- `MODULOS_AYUDA` += `"noticias"`.

- [ ] **Step 1: 156b** — rehacer los CHECK `ck_<t>_pantalla` y `ck_<t>_enlace` de `ayuda_pregunta_global` y `ayuda_pregunta` con el bloque de la 155, sumando las 4 pantallas. Aplicar en local.
- [ ] **Step 2: Listas** en los cuatro archivos, en el mismo orden; opciones de Maestros con etiquetas «Vecino · Noticias», «Vecino · Noticias: una nota», «Personal · Noticias: listado», «Personal · Noticias: nueva o editar».
- [ ] **Step 3: Correr** `python smoke_ayuda.py` → OK (las listas coinciden, `ayuda.js` reconoce `/noticias` y `/noticias/12`).
- [ ] **Step 4: 156c** — preguntas globales con `ON CONFLICT (codigo) DO NOTHING`, todas con `modulo = 'noticias'`: vecino (tema `portal`): `vecino.noticias.donde` (pantalla `inicio`), `vecino.noticias.sin_cuenta` (pantalla `noticias`); personal (tema `sistema`): `interno.noticias.cargar`, `interno.noticias.foto`, `interno.noticias.programar`, `interno.noticias.no_la_ve`, `interno.noticias.baja` (pantalla `bo_noticia_form`, salvo `no_la_ve` en `bo_noticias`). Cada respuesta dice solo lo que el backend hace (estados, 2 MB, programación, sin avisos) y nombra los botones como están en pantalla. Aplicar en local.
- [ ] **Step 5: Correr** `python smoke_ayuda.py` y `python smoke_ayuda_interna.py` → OK; agregar a `smoke_ayuda.py` el caso «con el módulo noticias apagado, `/publico/ayuda` no trae `vecino.noticias.*`».
- [ ] **Step 6: Commit** (los dos repos) — `feat(ayuda): pantallas y preguntas de las noticias (156b, 156c)`.

---

### Task 9: Publicación y verificación en prod

- [ ] **Step 1:** Verificar drift en prod (§24): `noticia` no existe, `municipio_modulo`/`modulos` con las columnas usadas, CHECK de ayuda iguales a local. Aplicar **156** y **156b** por MCP `apply_migration`; confirmar con `execute_sql` (tabla, política `barrera_municipio`, filas de `municipio_modulo`).
- [ ] **Step 2:** Push de `zaris-zge` a `main`. Verificar `GET /api/health` → `commit` = el pusheado, y `/openapi.json` con `/api/v1/noticias` y `/api/v1/publico/noticias/{id_noticia}`. `https://zge.zaris.com.ar/version.json` nuevo.
- [ ] **Step 3:** `curl -H "Origin: https://vecinos.zaris.com.ar" https://zaris-api-production-bf0b.up.railway.app/api/v1/publico/noticias` → `[]` con `X-Total-Count: 0`; `…/noticias/abc` → 404.
- [ ] **Step 4:** Push de `zaris-vecinos`; verificar el build de Cloudflare Pages.
- [ ] **Step 5:** Aplicar **156c** por MCP; confirmar la cantidad de filas `codigo LIKE '%.noticias.%'` = 7.
- [ ] **Step 6:** Recorrido en prod en el navegador: crear una nota de prueba en San Andrés con foto, verla en `https://vecinos.zaris.com.ar/noticias` sin sesión y en el inicio con sesión, darla de baja y confirmar 404. Si la cuenta de administrador de prod no está disponible, decirlo y dejarlo en la lista de arranque.
- [ ] **Step 7:** `ESTADO.md` de `zaris-zge` (hecho reciente, quitar «noticias» de lo que le falta al portal) y `HISTORIAL_MIGRACIONES.md` (156, 156b, 156c); §21 de `CLAUDE.md` («cualquier mig nueva debe usar 157+»). Commit y push.
