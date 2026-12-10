# Base de conocimiento de ayudas — diseño

Fecha: 2026-12-10. Aprobado por César el 2026-12-10. Reemplaza a los manuales por módulo (`docs/manual_*.html`), que quedaron en pausa el 2026-10-22 (CLAUDE.md §36).

## Para qué

César decidió el 2026-10-22 que las ayudas dejan de ser manuales por módulo y pasan a **una base de preguntas y respuestas**. Ahora se construye: **primero la del vecino** (portal `zaris-vecinos`), **después la del personal del municipio** (backoffice).

Qué tiene que lograr: que quien se traba en una pantalla encuentre la respuesta **sin salir de lo que está haciendo**, escribiendo lo que busca con sus palabras.

## Decisiones de César

1. **Un endpoint de búsqueda:** el usuario escribe y vuelven todas las preguntas asociadas, con su respuesta.
2. **La lupa de ayuda está en todos lados:** en la barra superior, junto a los datos del usuario, en el portal y en el backoffice.
3. **Quién escribe (opción 3):** una base **global de ZARIS**, igual para todos los municipios, más las **preguntas propias de cada municipio**. La búsqueda devuelve las dos juntas.
4. **Cómo se edita (opción A):** en **Maestros** (`admin_tablas`), como el resto de los catálogos. Las preguntas de ZARIS las edita solo el super administrador; las del municipio, su administrador.

## Propuestas de Claude aprobadas en la conversación

- **La ayuda empieza por la pantalla en la que está el usuario.** Al abrir la lupa, sin escribir nada, se ven arriba las preguntas de esa pantalla («Sobre esta pantalla — Turnos») y debajo todos los temas. Al escribir, busca en todo.
- **También en las pantallas sin sesión** (ingreso, registro, «olvidé mi clave», activación, confirmación de turno o entrada). El endpoint del vecino es público.
- **Se abre en un panel sin salir de la pantalla:** pantalla completa en el teléfono, panel lateral en la computadora. No se pierde lo cargado en un formulario.

## Objetivos, no objetivos y anti-objetivos

**Objetivos**
- Fase 1 (vecino): tablas, endpoint público de búsqueda, edición en Maestros, lupa y panel en el portal, base inicial de ZARIS para el vecino escrita a partir de recorrer el portal real.
- Fase 2 (municipio): endpoint autenticado, lupa y panel en el shell vanilla del backoffice, base inicial para el personal.

**No objetivos (v1)**
- Una pantalla de edición propia con vista previa (opción B): se puede construir después sobre las mismas tablas.
- Búsqueda con inteligencia artificial o servicios externos.
- Registrar qué busca la gente sin encontrar resultado. Sirve para mejorar el contenido, pero el texto libre del vecino puede traer datos personales: se decide aparte.
- Variables dentro de las respuestas (nombre del municipio, teléfonos). Lo local lo carga el municipio como pregunta propia.
- Que el municipio oculte o reescriba una pregunta de ZARIS.
- Capturas de pantalla en las respuestas.

**Anti-objetivos**
- **Una respuesta que describe una pantalla que ya no es así.** Es peor que no tener ayuda: el vecino sigue el paso, no lo encuentra y deja de confiar. Por eso la base inicial se escribe recorriendo el portal real (CLAUDE.md, regla rectora #0), no de memoria ni a partir de los manuales viejos.
- **Responder sobre un módulo que el municipio no tiene:** si San Andrés no habilitó Turnos, las preguntas de turnos no aparecen.
- **Que la ayuda tape o borre lo que el usuario estaba cargando.**
- **Que una pregunta del municipio aparezca en otro municipio.**

## Enfoques considerados (dónde se cargan y editan las preguntas)

| | Enfoque | A favor | En contra |
|---|---|---|---|
| **A (elegido)** | Tablas en la base, edición en Maestros | Lo más rápido hasta que el vecino tenga la ayuda; reusa la máquina de catálogos globales y por municipio | Formulario básico: cuadro de texto sin vista previa ni prueba de búsqueda |
| B | Pantalla «Ayuda» propia en el backoffice | Editor cómodo con vista previa y prueba de búsqueda | Un módulo React entero antes de la primera ayuda |
| C | Base de ZARIS en archivos del repo, sincronizada en cada publicación | La ayuda cambia en el mismo commit que la pantalla | Corregir una respuesta exige publicar código; paso de sincronización extra |

César eligió A porque lo que más vale es el contenido y la lupa, no el editor. Si los municipios cargan mucho contenido propio, B se construye encima sin cambiar nada.

## Diseño

### Datos: dos tablas, no una

Llamé «una sola tabla» a la opción A en la conversación. Al revisar la segunda barrera (mig 138) cambié a dos tablas: en una tabla `mixta`, la política `barrera_municipio` solo deja ver las filas con `id_municipio = app.id_municipio`, así que las filas globales (`id_municipio NULL`) quedarían invisibles para `zaris_app`. Además, `admin_tablas` ya separa las tablas globales (solo el super, `_TABLAS_GLOBALES`) de las del municipio. Con dos tablas se reusa todo sin políticas a medida. **[Claude]**

- **`ayuda_pregunta_global`**: clase `global` en `municipio_tabla_clase`, política `barrera_global`. Sin `id_municipio`. La edita el super administrador desde Maestros (va en `_TABLAS_GLOBALES` de `admin_tablas.py`).
- **`ayuda_pregunta`**: clase `catalogo`, grupo `configuracion` (el vaciado no la borra: es contenido que no se recrea solo), política `barrera_municipio`, `id_municipio NOT NULL` + FK. La edita el administrador del municipio desde Maestros.

Columnas, iguales en las dos (más los campos estándar de §10):

| Columna | Tipo | Para qué |
|---|---|---|
| `audiencia` | `VARCHAR` con CHECK `vecino` \| `interno` | A quién va. La fase 1 carga solo `vecino`. |
| `tema` | `VARCHAR` con CHECK (lista cerrada) | Agrupa en el panel: Cuenta, Reclamos, Trámites, Turnos, Entradas, Emergencias, Empresas, Avisos, Privacidad… La lista final la cierra el builder al escribir el contenido. |
| `pantalla` | `VARCHAR` NULL, lista cerrada en el código | Pantalla en la que la pregunta aparece primero. NULL = solo por búsqueda y por tema. |
| `modulo` | `VARCHAR` NULL (código de `modulos`) | Si el municipio no tiene ese módulo habilitado, la pregunta no sale (`modulo_esta_habilitado`). |
| `pregunta` | `TEXT NOT NULL` | Como la escribiría el vecino: «¿Cómo cancelo un turno?». |
| `respuesta` | `TEXT NOT NULL` | Texto plano; párrafos separados por una línea en blanco. Sin HTML ni Markdown. |
| `palabras_clave` | `TEXT` NULL | Sinónimos y formas coloquiales separados por coma («pozo, bache, hundimiento»). |
| `enlace` | `VARCHAR` NULL | **Código de pantalla** (de la misma lista que `pantalla`) para un botón «Ir a…»; el portal lo traduce a su ruta. Al guardar un código y no una URL, no puede llevar a un sitio externo. **[Claude, al planificar]** |
| `enlace_texto` | `VARCHAR` NULL | Texto del botón («Ir a Mis turnos»). |
| `orden` | `INTEGER DEFAULT 0` | Orden dentro del tema. |
| `codigo` | `VARCHAR` UNIQUE, solo en la global | Clave estable de la pregunta de ZARIS («turnos.cancelar»), para que una migración la ubique y la corrija sin depender del id. **[Claude]** |

**Fuente de verdad de la base de ZARIS [Claude]:** después de la carga inicial, **la verdad es lo que hay en prod**, porque el super la puede editar en Maestros. Toda corrección posterior que haga Claude (por ejemplo, porque cambió una pantalla) **lee primero la fila de prod** y se escribe como migración de datos que actualiza por `codigo` partiendo de ese texto, así no pisa lo que editó César. Local se pone al día aplicando las mismas migraciones; si local y prod divergen, gana prod.

**Alta de un municipio [Claude]:** `ayuda_pregunta` **no** entra en `CATALOGOS_COPIABLES` (`services/municipios/alta.py`). Lo común a todos ya está en la global; lo propio de un municipio no tiene sentido copiarlo a otro, y una plantilla con «[completar]» que nadie completa le llegaría al vecino tal cual.

Las listas de `tema` y `pantalla` viven **una sola vez en el backend**. Maestros las muestra como desplegable (`type: 'select'` con sus opciones) y el endpoint las valida (422 si no son de la lista).

### Pantallas del portal (fase 1)

Códigos sacados de las rutas reales de `zaris-vecinos/src/App.tsx`: `ingreso` (/login, /), `registro`, `activar`, `recuperar` (y /resetear-password), `confirmar` (turno y entrada), `privacidad`, `inicio`, `reclamos`, `reclamo_nuevo`, `reclamo_detalle`, `tramites`, `tramite_nuevo`, `tramite_detalle`, `turnos`, `turno_nuevo`, `entradas`, `eventos`, `emergencias`, `emergencia_nueva`, `historial`, `alertas`, `configuracion`, `datos_personales`, `baja_cuenta`, `empresas`, `empresa_nueva`, `cuenta_dada_de_baja`, `acerca`. El portal traduce la ruta actual a un código con un mapa en `src/lib/ayuda.ts`. **[Claude]**

### Búsqueda

- La búsqueda de texto **en español de PostgreSQL** (`to_tsvector('spanish', …)`, viene de fábrica), sobre pregunta, palabras clave y respuesta con pesos A/B/C, ordenada por `ts_rank`.
- **Sin acentos:** se pliegan con `translate()`, que es inmutable y no necesita extensiones. `unaccent` y `pg_trgm` están disponibles en prod pero no instaladas, y `unaccent` no es inmutable (no sirve en una columna generada). Lo más simple: una columna generada `busqueda tsvector` con el texto plegado e índice GIN, y la misma función de plegado sobre lo que escribe el usuario. **[Claude]**
- Búsqueda por prefijo en la última palabra (`turn:*`), para que vaya encontrando mientras se escribe.
- Si la búsqueda de texto no devuelve nada, una segunda vuelta con `ILIKE` sobre el texto plegado, para palabras cortas o mal cortadas por el stemmer. El builder decide si hace falta después de probarlo con el contenido real.

### Endpoints

**Fase 1 — público, del vecino:** `GET /api/v1/publico/ayuda`
- Municipio: `municipio_de_origen` (o `municipio_por_slug`, como los demás públicos). Nunca de un parámetro.
- Parámetros: `q` (opcional, máx. ~100 caracteres), `pantalla` (opcional, de la lista).
- Sin `q`: devuelve **todo** lo de la audiencia `vecino`, global más del municipio, agrupado por tema, con `pantalla` en cada fila para que el portal arme «Sobre esta pantalla». Es poco contenido (cientos de filas como mucho), así que el panel puede traerlo una vez y filtrar en pantalla mientras no se escriba. **[Claude]**
- Con `q`: las que coinciden, por relevancia; las de la pantalla actual primero a igual relevancia.
- Filtra `activo`, `audiencia = 'vecino'` y los módulos que el municipio no tiene.
- Cada fila indica si es de ZARIS o del municipio (para el editor y la prueba, no se le muestra al vecino).
- Rate limit con clave prefijada (`ayuda:{ip}`, §5). Cache `max-age` corto.
- Va al contrato `docs/contrato_api_publica.md`.

**Fase 2 — del personal:** `GET /api/v1/ayuda` con `get_current_user`, `audiencia = 'interno'`, mismo filtrado por módulos y, además, sin las preguntas de módulos que esa cuenta no puede ver (`modulos_permitidos`).

### El panel en el portal (fase 1)

```
Teléfono                                Computadora
┌────────────────────────────────┐     ┌──────────────────────┬──────────────┐
│ ‹ [logo] San Andrés    🔍 (CZ) │     │ … pantalla actual …  │ Ayuda      ✕ │
└────────────────────────────────┘     │                      │ [buscar   ]  │
 toca la lupa → pantalla completa:     │                      │ Sobre esta   │
┌────────────────────────────────┐     │                      │ pantalla     │
│ Ayuda                        ✕ │     │                      │ › …          │
│ [ ¿Qué necesitás saber?      ] │     │                      │ Temas        │
│ Sobre esta pantalla — Turnos   │     └──────────────────────┴──────────────┘
│  › ¿Cómo confirmo mi turno?    │
│  › ¿Puedo cancelar un turno?   │
│ Todos los temas                │
│  Cuenta · Reclamos · Trámites  │
└────────────────────────────────┘
```

- La lupa va en la barra superior (`AppLayout`), a la izquierda del avatar, **siempre visible**, también en el teléfono donde hoy el menú del usuario se oculta en algunas pantallas.
- **Excepción [César, 2026-12-10]:** la pantalla de la emergencia rápida (`/emergencias/rapida/:categoria`, la que sigue a un SOS o a la alerta de pánico) **no lleva lupa**: tiene que quedar limpia, con el estado de la alerta y los teléfonos. «Mis emergencias» y el formulario de una emergencia nueva sí la llevan.
- Las pantallas sin sesión que no usan `AppLayout` (ingreso, registro, recuperar, activar, confirmar) llevan la misma lupa en su encabezado.
- Cada pregunta se despliega en el lugar (acordeón) y muestra la respuesta y el botón «Ir a…» si tiene enlace. Los teléfonos de la respuesta se pueden tocar para llamar, igual que `TextoAyuda`.
- El panel se superpone sin desmontar la pantalla de abajo: lo cargado en un formulario queda intacto. ESC y ✕ cierran. Seguir un «Ir a…» cierra el panel y navega.
- Sin resultados: «No encontramos nada con esas palabras» y la lista de temas.
- Accesible: foco al campo de búsqueda al abrir, `role="dialog"`, se cierra con ESC y el foco vuelve a la lupa.

### El panel en el backoffice (fase 2)

Lupa en la barra superior del shell vanilla (`index.html`, `menu.js`, `menu.css`), a la izquierda del contexto de usuario. El panel vive en el shell, no en el iframe, y toma la pantalla del módulo abierto en el iframe (el mismo criterio que `_marcarItemDe` de `menu.js`). Se replica en el `AppShell` de desarrollo (§4). Detalle en su propio plan cuando arranque la fase 2.

### Contenido inicial

- **Fase 1:** la base global de ZARIS para el vecino (estimado 50 a 80 preguntas), escrita **recorriendo el portal** pantalla por pantalla, y cargada con una migración de datos separada del DDL (patrón `75b`). Los manuales viejos (`manual_ciudadano.html`, `manual_alta_vecino.html`) se usan solo como lista de temas a cubrir, no como fuente del texto.
- **Dónde se recorre [Claude]:** los flujos que crean algo (reclamo, turno, cancelar, baja de cuenta) se recorren **en local**, con el vecino de prueba y todos los módulos habilitados. En prod solo se mira, sin crear nada, para confirmar que la versión publicada del portal es la misma que la local (`version.json`). Así no quedan registros, correos ni encuestas reales.
- **Ortografía y tono:** voseo, con acentos, sin jerga técnica, frases cortas. Cada respuesta dice qué tocar con los nombres que se ven en pantalla.
- **Antes de cargarla:** César lee la lista de preguntas (sin las respuestas), porque las preguntas son lo que el vecino va a buscar.

### Permisos y seguridad

- La tabla global se escribe solo con el super administrador (`_autorizar_escritura_global`, que además deja el registro en `super_admin_acceso`).
- La tabla del municipio se escribe con el administrador del municipio desde Maestros (igual que los demás catálogos de `admin_tablas`).
- Texto plano en todo el recorrido: el portal lo muestra como texto (React escapa), nunca con `dangerouslySetInnerHTML`.
- `enlace` solo acepta códigos o rutas de la lista cerrada: no puede llevar a un sitio externo.

### Qué se retira

- Al terminar la fase 1: `manual_ciudadano.html` y `manual_alta_vecino.html` (y el link «¿Cómo me doy de alta?» que apunte al segundo, si sigue existiendo) se reemplazan por la ayuda del portal.
- Al terminar la fase 2: los demás `docs/manual_*.html`, el módulo Guías y las skills `generar-manual` y `modulo-guias` se retiran o se reescriben; CLAUDE.md §36/§37 pasan a describir la base de conocimiento, con la regla nueva «un cambio de pantalla revisa las preguntas de esa pantalla».

## Migración

- Número: la siguiente libre al aplicarla (153+ hoy, CLAUDE.md §21).
- Las dos tablas con RLS habilitado, clasificadas en `municipio_tabla_clase` (con su `grupo`) y con su política de barrera en la misma migración (`smoke_barrera.py` lo verifica).
- Datos (base inicial) en una migración aparte.
- Local y prod en la misma sesión; prod antes del push del código que las lee.

## Pruebas

- Smoke del endpoint público: sin `q` trae global + del municipio; una pregunta del municipio A no aparece en el B; un módulo deshabilitado esconde sus preguntas; `pantalla` inválida da 422; búsqueda sin acentos («inscripcion») encuentra con acentos; prefijo («turn») encuentra «turnos»; `q` larguísimo no da 500. Con `DB_BARRERA=true` y `false`.
- Maestros: el administrador de un municipio no puede escribir la tabla global (403); el super sí, y queda registrado.
- Portal: recorrido navegando (§41) en teléfono y computadora: abrir la lupa desde cada pantalla, ver «Sobre esta pantalla», buscar, seguir un «Ir a…», abrirla con un formulario a medio cargar y comprobar que lo cargado sigue ahí; también en las pantallas sin sesión y en modo oscuro.

## Lo que queda al builder

- La lista final de temas.
- El texto exacto de cada pregunta y respuesta (con la revisión de César de la lista de preguntas antes de cargarla).
- Si hace falta la segunda vuelta con `ILIKE`.
- Estilos del panel siguiendo el diseño del portal.
- El plan detallado de la fase 2, cuando se cierre la fase 1.

## Ejecución de la fase 1 (2026-12-10)

En producción el 2026-12-10 (migs 153/153b, backend `e9b0c71`, portal `f1a6cef`). Decisiones tomadas al ejecutar:

- Relevancia con `ts_rank_cd`: `ts_rank` le daba 0 a la pregunta que mejor coincidía cuando el prefijo de la última palabra tocaba más de una palabra de la fila («no me llegó el correo»).
- `enlace` guarda un código de pantalla, no una ruta.
- «Ir a…» se oculta cuando lleva a la pantalla actual.
- El panel ocupa un paso del historial: «atrás» lo cierra sin salir de la pantalla de abajo.
- Solo se vuelven teléfono los números cortos de emergencia, los 0800/0810 y los de 8 dígitos o más (`zaris-vecinos/src/lib/telefonos.ts`); el contenido de ZARIS no lleva otros (lo controla `smoke_ayuda.py`).
- Los dos manuales del vecino quedaron como un aviso que manda a la lupa, en vez de borrarse.
- La restauración de exportaciones (`tools/restaurar_exportacion.py`) ya no manda valores a columnas generadas.

### Menores diferidos (revisión final)

- Panel sin trampa de foco ni región `aria-live`.
- Un salto de línea simple no separa párrafos en la respuesta.
- Una pantalla nueva del portal publicada antes que el backend da 422 en la ayuda de esa pantalla (publicar el backend primero).
- Maestros: `codigo` editable después de creado; «Ir a…» ofrece pantallas no enlazables (activar, confirmar, detalles); enlace sin texto da el error genérico.
- `ayuda_plegar` sin `SET search_path` (aviso del asesor de Supabase).
- Smoke: aislamiento probado en un solo sentido, municipio de prueba fijo (174), sin asserts de `Cache-Control`/`Vary` ni de PUT/DELETE de la global.
- Tres respuestas sin módulo nombran módulos que un municipio puede no tener (`privacidad.ubicacion`, `privacidad.baja`, `avisos.historial`).


## Ejecución de la fase 2 (2026-12-10)

Construida en local el 2026-12-10 (plan `planes/superpowers/plans/2026-12-10-base-conocimiento-personal.md`; migs 154 y 154b). Decisiones de César: solo el backoffice (la app de agentes, fase 3, conserva su manual); lupa también en el ingreso, solo con el tema «Ingresar a ZARIS»; contenido de todos los módulos; filtro solo por módulo, sin nivel. Decisiones tomadas al ejecutar:

- Listas de temas y pantallas por audiencia (CHECK de la 154); las pantallas del personal empiezan con `bo_`.
- `GET /api/v1/ayuda` responde con `Cache-Control: no-store`: con caché, el navegador servía la respuesta anterior al cambiar de municipio y no se enteraba de una sesión vencida.
- La lupa es un panel vanilla (`frontend/js/ayuda.js`) que montan el shell, el ingreso y el AppShell de desarrollo (este último lo carga con `import()` solo en modo independiente; `vite.config` habilita leer fuera de `web-app` en `pnpm dev`).
- 200 preguntas: las 199 aprobadas más «¿Cómo tomo un reclamo para trabajarlo yo?». Tres pantallas de la Agenda cambiaron respecto de la lista al recorrer la pantalla real.
- Los diez manuales del backoffice quedaron como un aviso que manda a la lupa; el módulo Guías y las skills `modulo-guias` y `generar-manual` se retiraron. La guía de la app de agentes se enlaza desde «Mi perfil». La ruta vieja `/guias` muestra la página de dirección inexistente.

### Menores diferidos (fase 2)

- Maestros rechaza audiencia y pantalla cruzadas con el mensaje genérico «Uno de los valores no es válido», y ofrece en un solo desplegable los temas y pantallas de las dos audiencias.
- El panel no tiene trampa de foco (igual que el del portal).
- Las respuestas de Entradas y algunas de Datos describen la pantalla en términos generales: conviene repasarlas cuando haya uso real.
