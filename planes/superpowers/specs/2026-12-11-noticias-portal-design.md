# Noticias del municipio en el portal del vecino — diseño

Fecha: 2026-12-11 · Repos: `zaris-zge` (backend + backoffice) y `zaris-vecinos` (portal).

## Intención

Que el vecino vea en el portal (`vecinos.zaris.com.ar`) las noticias de **su** municipio y las lea
completas sin salir del portal. Las escribe alguien del municipio desde ZARIS (decisión de César,
2026-12-11). Hoy el portal tiene la pantalla de Noticias armada pero oculta desde el 2026-09-26: era
un mock con fotos de ejemplo y enlaces muertos visible en prod, porque no había backend. Este trabajo
pone el backend, la carga en el backoffice y vuelve a mostrar la sección con datos reales.

## Decisiones de César

- La nota la carga alguien del municipio **desde ZARIS** (no se toma del sitio web del municipio).
- La nota completa vive en ZARIS: título, foto, resumen, texto y un **enlace opcional** a «Más
  información». El vecino la lee dentro del portal.
- **Sin avisos**: publicar no manda push, correo ni aviso en la campana. Se ve al entrar al portal.
- Carga en un **módulo propio «Noticias»** del backoffice, con texto plano y una marca mínima
  (párrafos, negrita, enlaces), botones para aplicarla y vista previa (enfoque 1, abajo).

## Objetivos

1. Un usuario autorizado del municipio crea, edita, programa, publica y da de baja noticias.
2. El vecino ve las noticias publicadas y vigentes de su municipio: listado, nota completa y las
   últimas tres en el inicio.
3. Ninguna noticia de un municipio se ve en otro; ningún borrador ni nota programada se ve antes de
   tiempo; ninguna nota puede meter código en el portal.

## No objetivos (esta etapa)

Avisos de cualquier tipo al publicar · redes sociales del municipio (`RedesCard` sigue oculta: es otro
trabajo) · categorías o etiquetas · varias fotos por nota · comentarios o «me gusta» · estadísticas de
lectura · buscador de noticias en el portal · noticias de ZARIS para todos los municipios ·
compartir en redes desde el portal.

## Anti-objetivos (fallaría aunque «ande»)

- Volver a mostrar datos de ejemplo en prod (el motivo por el que se ocultó la sección).
- Que una falla del endpoint de noticias rompa o demore el inicio del portal: la sección se oculta y
  el resto sigue.
- Que un borrador, una nota programada, vencida o dada de baja sea accesible por su id.
- Que el portal interprete HTML o código de una nota.

## Enfoques considerados

1. **Módulo React propio «Noticias» con texto plano + marca mínima — ELEGIDO.** Formulario con foto,
   botones Negrita/Enlace y vista previa. El texto se guarda plano; el portal lo dibuja como elementos
   React (sin `innerHTML`), así que no hay nada que sanitizar. Mismo criterio que el aviso de
   privacidad (texto plano partido en párrafos), con negrita y enlaces de más.
2. **Cargar desde Maestros (`admin_tablas`).** Lo más barato, pero sin subida de foto, sin vista
   previa y con la publicación programada incómoda; Maestros es para catálogos, no para contenido
   semanal. Descartado.
3. **Módulo propio con editor visual que guarda HTML.** Más cómodo para escribir, pero suma
   librerías en dos repos y obliga a sanitizar HTML en el servidor para siempre (superficie de ataque
   en el portal público). No se justifica para párrafos, negrita y enlaces. Descartado.

## Diseño

### Datos (migración 156, en local y prod por MCP, ANTES del código)

Tabla `noticia` (campos estándar §10 al final, `id_municipio NOT NULL` sin default):

| Columna | Tipo | Nota |
| --- | --- | --- |
| `id_noticia` | SERIAL PK | |
| `titulo` | VARCHAR(120) NOT NULL | |
| `resumen` | VARCHAR(280) NOT NULL | lo que muestra la tarjeta del listado |
| `cuerpo` | TEXT NOT NULL | texto con la marca mínima, ≤ 20.000 caracteres (CHECK) |
| `imagen_path` | TEXT NULL | ruta en el bucket `config-assets` (se guarda la ruta, no la URL) |
| `imagen_alt` | VARCHAR(200) NULL | descripción de la foto, para lectores de pantalla |
| `enlace` | TEXT NULL | solo `https://` (CHECK) |
| `enlace_texto` | VARCHAR(60) NULL | por defecto el portal muestra «Más información» |
| `publicada` | BOOLEAN NOT NULL DEFAULT FALSE | FALSE = borrador |
| `fecha_publicacion` | TIMESTAMPTZ NULL | obligatoria si `publicada` (CHECK); puede ser futura = programada |
| `visible_hasta` | TIMESTAMPTZ NULL | opcional; si existe, > `fecha_publicacion` (CHECK) |

- Índices: único `(id_municipio, id_noticia)`; parcial para el listado público
  `(id_municipio, fecha_publicacion DESC) WHERE activo AND publicada`.
- `ENABLE ROW LEVEL SECURITY` + política `barrera_municipio TO zaris_app` + grants, con el patrón de
  la 153.
- `municipio_tabla_clase`: **`operativo` / grupo `operativo`** (decisión de Claude: es contenido que el
  municipio genera; el vaciado de un municipio en puesta en marcha o demo lo borra; el alta no lo copia
  del modelo). **El vaciado no borra fotos por la clase:** hay que sumar
  `("noticia", "'config-assets'", "imagen_path")` a `_ARCHIVOS` de `services/municipios/vaciado.py`.
- Fila en `modulos`: código `noticias`, nivel mínimo **1** (administrador). Con los overrides por
  usuario que ya existen se le da a quien maneje la comunicación. `municipio_modulo`: habilitado en
  todos los municipios existentes (cada uno lo puede apagar). Deshabilitable (no va a `MODULOS_FIJOS`).
- Estado de una nota — **derivado, no es columna**: dada de baja (`activo=false`) · borrador
  (`publicada=false`) · programada (`fecha_publicacion > now()`) · vencida (`visible_hasta <= now()`)
  · publicada.

### Marca del texto (una sola definición, implementada en tres lugares)

- Párrafo: bloque separado por una línea en blanco. Salto de línea simple: salto dentro del párrafo.
- Negrita: `**texto**` (sin anidar).
- Enlace: `[texto](https://…)`. Solo `https://`; cualquier otra cosa queda como texto literal.
- Todo lo demás se muestra tal cual, como texto.
- El **backend** valida al guardar (422 si hay un enlace que no es `https://` o el largo se pasa). El
  **backoffice** (vista previa) y el **portal** dibujan con el mismo algoritmo como elementos React,
  nunca con `dangerouslySetInnerHTML`. Los casos de prueba de la marca son los mismos en los dos repos.

### Backend

**Backoffice** — `/api/v1/noticias`, router con `require_modulo("noticias")` +
`modulo_habilitado("noticias")` (registrar en `MODULOS_POR_ROUTER`), municipio por `municipio_actual`:

- `GET /noticias` — listado con `q` (título/resumen), `estado`, `desde`/`hasta`, `orden`/`dir` (lista
  cerrada, `clausula_orden`), `limit`/`offset`, `X-Total-Count`.
- `GET /noticias/{id}` · `POST /noticias` · `PUT /noticias/{id}` ·
  `PUT /noticias/{id}/estado?activo=` (baja lógica §19).
- `POST /noticias/imagen-upload-url` — mismo flujo que el logo (`config_identidad.py`): valida MIME
  (solo JPG, PNG y WebP: el bucket acepta también SVG, el endpoint no) y tamaño (≤ **2 MB**, el
  límite del bucket `config-assets` en prod; decisión de Claude: no se toca el límite del bucket, que
  comparten logos y avatares). El backoffice **achica la foto en el navegador** antes de subirla
  (lado mayor 1600 px, JPEG ~0,85), así una foto de teléfono entra en el tope. Arma la ruta con
  `storage.ruta_de_municipio(id, "noticias/<uuid>.<ext>")` y devuelve URL firmada de subida + URL
  pública. Al guardar la nota, el backend acepta solo un `imagen_path` de la carpeta
  `m{id}/noticias/` de **su** municipio (validación tipo `es_avatar_de`).
- **Fotos en el bucket público (decisión de Claude):** la foto de un borrador o de una nota programada
  es accesible por su URL desde que se sube, pero el nombre es un uuid que no figura en ningún listado
  público hasta que la nota se publica; se acepta, igual que los logos. Al **reemplazar o quitar** la
  foto de una nota, el backend borra la anterior de Storage después del commit (si falla, se registra
  y no frena el guardado). La baja lógica de la nota **no** borra la foto (la nota se puede reactivar);
  el vaciado sí.
- Las fechas viajan en UTC; el backoffice muestra y carga en hora de Argentina.

**Público** — `/api/v1/publico/noticias`, sin token obligatorio, con `modulo_habilitado("noticias")`
(404 si el municipio no lo tiene). **El municipio de los datos sale por el mismo camino que el del
chequeo del módulo** (`_municipio_de_la_request` de `services/municipios/modulos.py`: `mun` del token
si viene, si no el Origin), nunca por dos caminos distintos; hoy no hay una dependencia pública con
token opcional que lo haga, así que se crea una (o se expone esa función) y fija el municipio de la
sesión con `fijar_municipio` como las demás entradas (§10, segunda barrera):

- `GET /publico/noticias?limit=&offset=` — solo `activo AND publicada AND fecha_publicacion <= now()
  AND (visible_hasta IS NULL OR visible_hasta > now())`, más reciente primero. Devuelve id, título,
  resumen, fecha, URL pública de la foto y su descripción. `X-Total-Count` expuesto.
- `GET /publico/noticias/{id}` — la nota completa con la misma condición; si no la cumple (o es de
  otro municipio, o el id no es un entero válido) **404**, sin distinguir casos.
- Rate limit con clave prefijada (`noticias:{ip}`), según §5.
- Actualizar `docs/contrato_api_publica.md`.

### Backoffice (React, `web-app/src/modules/noticias/`)

- Ítem «Noticias» en el menú lateral del shell vanilla (`data-modulo="noticias"`), alta con la skill
  `nuevo-modulo-react`.
- **Listado**: panel celeste de búsqueda (§15) + búsqueda diferida (§23) + columnas ordenables:
  título, estado (pastilla), fecha de publicación, visible hasta, alta.
- **Formulario**: título, resumen (con contador), foto (subir/quitar + descripción), texto con botones
  **Negrita** y **Enlace** que insertan la marca sobre la selección, enlace opcional + texto del
  enlace, «Publicar»: borrador / ahora / programada (fecha y hora), «Visible hasta» opcional.
  **Vista previa** al costado (en pantalla angosta, debajo) con la tarjeta y la nota tal como las ve el
  vecino. Cierre seguro del modal o pantalla de carga larga (§23, mousedown+mouseup).
- Toda la UI con tokens del DS y acentos correctos.

### Portal (`zaris-vecinos`)

- `lib/noticias.ts`: se borra el mock; `useNews()` consulta `GET /publico/noticias`. Se suma la nota
  individual.
- Ruta `/noticias` (listado, ya existe la página) y `/noticias/:id` (página nueva de lectura: foto,
  fecha, título, cuerpo dibujado con la marca, botón «Más información» si hay enlace).
- Las dos rutas funcionan **sin iniciar sesión** (decisión de Claude: es información pública del
  municipio). La pantalla de ingreso suma un enlace «Noticias del municipio».
- **Navegación (decisión de César, 2026-12-11): la barra inferior del teléfono NO cambia** (Inicio,
  Historial, SOS al centro, Alertas, Cuenta): en el teléfono se llega a las noticias desde la sección
  del inicio («Ver todas»). En escritorio, «Noticias» sí va en el menú del encabezado (`HeaderNav`).
  Como `TABS` lo comparten las dos barras, la pestaña se marca solo-escritorio (o la barra de escritorio
  suma la suya); el SOS no se mueve.
- Inicio: sección «Noticias» con las últimas tres y «Ver todas». Si no hay noticias o el pedido
  falla, la sección no aparece.
- Todo se oculta si el municipio no tiene el módulo (`useModuloHabilitado('noticias')`).
- Las tarjetas de la foto con proporción fija y `loading="lazy"`; sin foto, la tarjeta va sin imagen
  (no un relleno inventado).

### Ayuda (§36)

- Pantallas nuevas en las listas: `bo_noticias` (backoffice, `PANTALLAS_SHELL` de
  `frontend/js/ayuda.js`) y `noticias` (portal, `zaris-vecinos/src/lib/ayuda.ts`), más los CHECK y
  `services/ayuda.py`; `smoke_ayuda.py` en verde.
- Sin tema nuevo (decisión de Claude): las preguntas del vecino van en el tema `portal` y las del
  personal en `sistema`, todas con `modulo = 'noticias'`. Se suma `noticias` a `MODULOS_AYUDA` de
  `services/ayuda.py`, así un municipio sin el módulo no ve esas preguntas (sin eso se verían igual).
- Unas pocas preguntas nuevas de ZARIS en una migración de datos: para el personal (cómo se carga,
  cómo se programa, por qué no la ve el vecino, cómo se da de baja) y para el vecino (dónde están las
  noticias). Lo que digan que pasa, verificado en el backend.

### Verificación

- Smoke backend: guard de nivel y de módulo, aislamiento entre municipios (una nota de A pedida desde
  B → 404 en público y backoffice), borrador/programada/vencida/baja → 404 público, validación de la
  marca y del `imagen_path` ajeno, `uuid`/basura en el id → 404 no 500, corrido con
  `DB_BARRERA=true` y `false`.
- Recorrido en el navegador: alta con foto y programación en el backoffice, y la nota en el portal
  (con y sin sesión, teléfono y escritorio).

## Lo que queda al constructor

Orden de las tareas y fases; nombres de componentes; detalle del algoritmo de la marca dentro de lo
definido; cómo se ve exactamente la vista previa; textos de las preguntas de ayuda; política de caché
del endpoint público (si se cachea, con `Vary: Origin`; nunca una respuesta de un municipio servida a
otro).

## Ejecución (2026-12-11)

Hecho en una sesión, en prod el mismo día. Decisiones de Claude durante la construcción (para revisar):

- El formulario largo **no se cierra antes de la respuesta** al guardar: espera con «Guardando…» y vuelve al listado al confirmar; cerrarlo antes perdería lo escrito ante un 422.
- **Cambios sin guardar:** además de `useBlocker` (salidas internas), una convención nueva del shell, `window.zarisConfirmarSalida`, porque el menú lateral cambia el `#` del iframe desde afuera y el router no lo puede frenar (CLAUDE.md §14).
- El formulario se llena con **la lectura hecha al abrir la nota**, no con la copia de la caché (si otra persona la editó, se guardaría encima lo viejo).
- La **foto de la nota completa se ve entera** (sin recortar, alto máximo 80 % de la pantalla); solo las tarjetas del listado tienen proporción fija.
- Un enlace del texto **sin dirección completa** (lo que deja el botón «Enlace» si no se completa) da 422.
- **8 preguntas** de ayuda en vez de 7 (se sumó «¿Cómo pongo negritas o enlaces?»); dos dicen que un cambio puede tardar hasta un minuto en verse (la API pública cachea 60 s).
- Botón «Listado» en el panel de búsqueda (estándar §15).
- La **subida real de la foto** no se probó en local (el Storage local es el de prod): queda para el primer uso en prod.

Pendientes menores de la revisión final: **los 10 resueltos el 2026-12-11 (noche)**, por decisión de César
de dejar las decisiones de arriba como están:

- Fotos subidas y no guardadas: el formulario anota las que sube y, al guardar o al salir (también al
  cerrar la pestaña, con `keepalive`), pide `POST /noticias/imagenes/descartar`, que borra solo las de la
  carpeta del municipio que ninguna nota usa. Sigue sin cubrirse el navegador que se cierra de golpe.
- Fechas en la hora de Argentina, no la del navegador (`lib/formato.ts`, probado con otras zonas).
- Programada abierta antes de su hora y guardada después: si la fecha no cambió (±1 min), se guarda y
  queda publicada; otra fecha pasada sigue dando 422.
- El listado recuerda la última búsqueda y el orden al volver de una nota (`useBusquedaDiferida` acepta
  una búsqueda ya aplicada).
- «Ver más noticias» pide por offset (un reintento no saltea), descarta las repetidas y muestra el botón
  según lo que dice la respuesta. Una nota publicada entre dos pedidos aparece recién al volver a entrar.
- `#/noticias/abc` muestra «No se encontró la noticia».
- La tarjeta de la vista previa tiene el alto fijo de la del portal (168 px). No se vio con una foto: la
  subida en local va al Storage de prod.
- La columna Estado se ordena, en el orden del ciclo (borrador, programada, publicada, vencida, baja).
- La lista de faltantes vive en una región `aria-live`.
- Las direcciones con paréntesis balanceados (Wikipedia) son enlaces completos, en los tres lugares
  (backend, backoffice y portal); un paréntesis sin cerrar deja todo como texto.
