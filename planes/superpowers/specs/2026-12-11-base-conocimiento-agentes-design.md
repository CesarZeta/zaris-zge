# Base de conocimiento — fase 3: ayuda de la app de agentes — diseño

Fecha: 2026-12-11. Continúa `planes/superpowers/specs/2026-12-10-base-conocimiento-design.md` (fases 1 y 2, en producción desde el 2026-12-10). Lo que ese diseño ya resolvió (tablas, búsqueda, edición en Maestros, verdad en prod, permisos de escritura) vale acá igual y no se repite.

## Para qué

Que el agente municipal que trabaja en la calle con la app de agentes (`zaris-agentes`, `agentes.zaris.com.ar`) encuentre la respuesta **sin salir de lo que está haciendo** (una OT a medio cerrar, un relevamiento con fotos cargadas, la puerta de un evento), con la misma lupa que ya tienen el portal del vecino y el backoffice. Reemplaza a `docs/manual_app_agentes.html`, que además está atrasado: no cubre relevamientos ni el control de entradas.

## Decisiones de César (2026-12-11)

1. **Preguntas separadas de las del backoffice (opción A):** un tercer grupo de lectores, `agentes`, con sus propios temas y pantallas. En la app no aparece ninguna pregunta del backoffice y en el backoffice ninguna de la app. Motivo: las 200 preguntas del personal describen pantallas de la computadora; mostrarlas en el teléfono es el anti-objetivo «una respuesta que describe una pantalla que no es así».
2. **Camino de construcción aprobado:** endpoints propios para la app (con sesión y sin sesión), panel React portado del portal del vecino, unas 35 preguntas escritas recorriendo la app, lista de preguntas aprobada por César antes de escribir las respuestas, y el manual de la app pasa a aviso.

## Objetivos, no objetivos, anti-objetivos

**Objetivos**
- Audiencia `agentes` en las dos tablas de ayuda, con listas cerradas de temas y pantallas.
- `GET /api/v1/ayuda/agentes` (con sesión) y `GET /api/v1/publico/ayuda/agentes/ingreso` (sin sesión).
- Lupa y panel en todas las pantallas de la app, también las de ingreso.
- Edición en Maestros como las otras dos audiencias.
- Base inicial de ZARIS para la app (~35 preguntas).
- Manual de la app → aviso; «Mi perfil» del backoffice deja de enlazarlo.

**No objetivos (v1)**
- Ayuda disponible sin conexión (caché en el service worker). La app se usa con señal mala, pero la ayuda sin red es otro trabajo: se decide si hay uso real. Sin conexión, el panel dice «Sin conexión» y deja reintentar.
- Mostrar en la app las preguntas del backoffice (ni siquiera por búsqueda).
- Registrar búsquedas sin resultado (igual que fases 1 y 2).
- Que el backoffice muestre las preguntas de la app.

**Anti-objetivos**
- Una respuesta que describe una pantalla de la app que no es así (por eso se escribe recorriendo la app real).
- Una respuesta sobre un apartado que esa persona no tiene en la app (un Consultor no ve Relevamientos ni Entradas; un municipio sin Entradas tampoco).
- Que abrir la ayuda haga perder lo cargado: el relevamiento con fotos, el cierre de una OT, la lectura de QR en curso.

## Enfoques considerados

| | Enfoque | A favor | En contra |
|---|---|---|---|
| **1 (elegido)** | Audiencia `agentes` + endpoints propios + panel React portado del portal | Cada superficie filtra lo suyo; el filtro por apartado de la app queda en un solo lugar del backend; el portal ya tiene un panel React probado | Un endpoint más por superficie |
| 2 | Reusar `GET /api/v1/ayuda` y `/publico/ayuda/ingreso` con un parámetro de audiencia | Menos rutas | Mezcla validaciones de pantallas y filtros de módulos distintos en un mismo handler; un parámetro del cliente decide qué contenido ve |
| 3 | Reusar el panel vanilla del backoffice (`frontend/js/ayuda.js`) | Ya existe | Está pensado para el shell de computadora (panel lateral, iframe); la app es React y mobile-first |

## Diseño

### Datos (migración 155, DDL)

- Las dos tablas (`ayuda_pregunta_global`, `ayuda_pregunta`) suman la audiencia `agentes`: se reemplazan los CHECK `ck_<tabla>_audiencia`, `_tema`, `_pantalla` y `_enlace` con una rama más `(audiencia = 'agentes' AND … IN (…))`. Mismo patrón que la 154 (bloque `DO` sobre las dos tablas, idempotente). `audiencia` es `VARCHAR(10)`: `agentes` entra.
- Lleva `DROP CONSTRAINT IF EXISTS`: se intenta por MCP (`apply_migration` aceptó uno igual en la sesión del 2026-12-10); si el permiso lo rechaza, la corre César en el SQL Editor.
- Sin tablas nuevas: no cambia `municipio_tabla_clase` ni las políticas de barrera.
- `modulo` de una pregunta de la app usa los códigos de `modulos` que ya usa la app: `ot_agente`, `reclamos` (relevamientos), `entradas`.

**Temas de `agentes`** (lista inicial; el builder la cierra al escribir el contenido):

| Código | Nombre |
|---|---|
| `ingreso` | Ingresar a la app |
| `app` | Usar la app (instalarla, actualizarla, tema oscuro, avisos) |
| `ot` | Órdenes de trabajo |
| `relevamientos` | Relevamientos |
| `entradas` | Control de entradas |
| `cuenta` | Tu cuenta (notificaciones, contraseña) |

**Pantallas de `agentes`** (prefijo `ag_`, sacadas de las rutas reales de `zaris-agentes/src/App.tsx` y de los pasos de `LoginPage`):

- Del ingreso (las únicas sin sesión): `ag_bienvenida` (/), `ag_ingreso` (/login, paso clave), `ag_codigo` (paso del código de 6 dígitos), `ag_aviso_vincular` (paso «Falta un paso»), `ag_cambiar_clave` (/cambiar-clave).
- Con sesión: `ag_inicio`, `ag_ot`, `ag_ot_detalle`, `ag_relevamientos`, `ag_relevamiento_nuevo`, `ag_relevamiento_detalle`, `ag_entradas`, `ag_escanear`, `ag_avisos`, `ag_cuenta`, `ag_acerca`.

`ag_cambiar_clave` cuenta como pantalla de ingreso porque se usa también con clave temporal (ver «Clave temporal» abajo); el cambio voluntario desde Cuenta usa la misma pantalla.

Las listas viven, como en la fase 2, en `app/services/ayuda.py`, en los CHECK, en las opciones de `frontend/admin_tablas.html` y, en la app, en `src/lib/ayuda.ts` (mapa ruta → pantalla). `smoke_ayuda.py` se extiende para que falle si no coinciden.

### Contenido (migración 155b, datos)

- ~35 preguntas de ZARIS en `ayuda_pregunta_global`, `codigo` con prefijo `agentes.` (`agentes.ot.terminar`), `ON CONFLICT (codigo) DO NOTHING`, separada del DDL (patrón 75b).
- **Se escriben recorriendo la app en local** (`pnpm dev` en 5175 contra uvicorn local), con todos los módulos habilitados y con cuentas de nivel Gestión (4), Supervisor (2) y Consultor (5). El manual viejo solo sirve como lista de temas a cubrir.
- **Antes de las respuestas, César aprueba la lista de preguntas** (`planes/ayuda_preguntas_agentes.md`, como en la fase 2).
- Voseo, con acentos, frases cortas, cada respuesta nombra lo que se ve en pantalla. Sin números de teléfono.
- Temas mínimos a cubrir: instalar la app (Android/iPhone), entrar con correo o DNI, clave temporal, código de 6 dígitos, «olvidé mi contraseña» (la app no lo tiene: lo indica), qué es cada pestaña y por qué no aparece una, mesa de OT (tomar, estados, evidencia con fotos, terminar), relevamientos (alta con fotos, pin y GPS, qué pasa después), control de entradas (lector, verde/rojo, iPhone, últimas validadas), avisos y notificaciones push, versión nueva («Actualizar»), tema oscuro, cerrar sesión.

### Endpoints (backend `zaris-zge`)

**`GET /api/v1/ayuda/agentes`** — en el router de `routes/ayuda.py` (ruta de dos segmentos, sin colisión con el `GET ""` existente).
- `get_current_user` + `municipio_actual` (como la fase 2). Parámetros `q` (máx. 100) y `pantalla` (lista de `agentes`, 422 si no es de la lista).
- Módulos visibles = los **apartados que la app le muestra a esa cuenta**, calculados en el backend con el mismo criterio que `zaris-agentes/src/lib/permisos.ts`: `ot_agente` si el municipio lo tiene habilitado; `reclamos` y `entradas` si el municipio los tiene habilitados **y** el nivel efectivo es ≤ 4. Helper nuevo en `services/ayuda.py` (`modulos_ayuda_agentes`), con un comentario que apunte a `permisos.ts` (si uno cambia, el otro también).
- `audiencia = 'agentes'`, todos los temas. `Cache-Control: no-store` (misma razón que la fase 2).
- Respuesta con la forma de siempre: `{temas: [{codigo, nombre}], preguntas: [...]}`.

**`GET /api/v1/publico/ayuda/agentes/ingreso`** — en `routes/publico_ayuda.py`.
- Sin sesión. `municipio_de_origen` (el subdominio `<sub>.agentes.zaris.com.ar` resuelve el municipio; sin prefijo, el de `direccion_base`).
- Solo `audiencia = 'agentes'` y tema `ingreso`; `pantalla` solo de las del ingreso (422 si no). Rate limit con clave `ayudaag:{ip}`. `Cache-Control: public, max-age=60`.

**Clave temporal:** con `debe_cambiar_password`, toda ruta fuera de `RUTAS_CON_CLAVE_TEMPORAL` da 403 `CLAVE_TEMPORAL`, así que en `/cambiar-clave` forzado el panel usa el endpoint público del ingreso, no el de sesión. Regla de la app: **sin sesión o con clave temporal → endpoint del ingreso; con sesión normal → endpoint con sesión.** No se amplía `RUTAS_CON_CLAVE_TEMPORAL`.

**Super administrador (nivel 0) en la app [Claude]:** queda fuera de alcance. `municipio_actual` le exige `X-Municipio` y la app no lo manda, así que los demás endpoints con sesión de la app tampoco le andan; no se agrega una regla de municipio solo para la ayuda. Si el endpoint con sesión responde 400, el panel muestra «La ayuda no está disponible para esta cuenta» (sin cerrar la sesión).

El contrato se agrega a la tabla de endpoints del `README.md` de `zaris-agentes`.

### La lupa y el panel en la app

- **Lupa en la barra superior de `AppLayout`, en todas las pantallas**, independiente de `showUser` y de `back` (hoy las pantallas con «Volver» no muestran ni campana ni avatar; la lupa sí va). Con sesión, a la izquierda de la campana. Tamaño de toque ≥ 48 px.
- **También en los encabezados de `BienvenidaPage` y `LoginPage`** (los tres pasos), que no usan `AppLayout`.
- **Panel:** se porta `zaris-vecinos/src/components/Ayuda.tsx` + `Ayuda.module.css` + `src/lib/ayuda.ts` a `zaris-agentes`, adaptado a sus tokens (`--app-primary`, tema oscuro) y a su `lib/api.ts`. Mismo comportamiento que el portal: pantalla completa en el teléfono (la app es mobile-first, ancho máx. 480 px), «Sobre esta pantalla» arriba, temas debajo, acordeón, búsqueda mientras se escribe, «Ir a…» que cierra y navega (oculto si lleva a la pantalla actual), «No encontramos nada con esas palabras».
- **El panel se superpone sin desmontar la pantalla de abajo** y ocupa un paso del historial: el botón «atrás» de Android lo cierra sin salir de la pantalla (como en el portal). ESC y ✕ también cierran; el foco vuelve a la lupa.
- **Lector de QR (`ag_escanear`):** abrir la ayuda no apaga ni reinicia la cámara ni pierde el contador; el builder verifica que el lector no siga leyendo «a ciegas» detrás del panel (si lo hace, pausarlo mientras el panel está abierto).
- `enlace` guarda un código de pantalla; la app lo traduce a su ruta con el mapa de `lib/ayuda.ts`. Solo son enlazables las pantallas de lista o de alta (`ag_inicio`, `ag_ot`, `ag_relevamientos`, `ag_relevamiento_nuevo`, `ag_entradas`, `ag_escanear`, `ag_avisos`, `ag_cuenta`, `ag_acerca`); los detalles y los pasos del ingreso no.
- Texto plano siempre (React escapa); nunca `dangerouslySetInnerHTML`.

### Maestros

`frontend/admin_tablas.html`: la opción «Para quién» suma «App de agentes», y los desplegables de tema y pantalla suman los de `agentes`. Mismo permiso que hoy (la global solo el super; la del municipio, su administrador). Los menores diferidos de la fase 2 (desplegable único con las tres audiencias, mensaje genérico ante una combinación cruzada) siguen diferidos.

### Qué se retira

- `docs/manual_app_agentes.html` → aviso que manda a la lupa de la app (como los demás manuales).
- «Mi perfil» del backoffice (`web-app/src/modules/perfil/pages/PerfilPage.tsx`): deja de enlazar el manual; la tarjeta «App de agentes» dice que la ayuda está en la lupa de la app. Si `urlDocs` queda sin uso, se borra.
- CLAUDE.md §36 de `zaris-zge`: la fase 3 pasa a estar hecha y la regla «un cambio de pantalla revisa sus preguntas» alcanza a la app. `zaris-agentes/CLAUDE.md` y `README.md` suman la regla y el endpoint.

## Orden de publicación

1. Migración 155 en local y prod (antes del código que la usa).
2. Backend (endpoints + Maestros) → push → verificar en `/openapi.json` de prod las dos rutas nuevas y `/api/health` con el commit.
3. Lista de preguntas → aprobación de César → respuestas → migración 155b en local y prod.
4. App de agentes → push → verificar el bundle publicado (hash + un texto único del cambio). `agentes.zaris.com.ar` hoy lo sirve Cloudflare (cabecera `Server: cloudflare`, comprobado por el revisor el 2026-12-11), aunque el `CLAUDE.md` y el `README.md` de la app digan Vercel: se corrigen esos dos archivos en este trabajo.
5. Manual → aviso y «Mi perfil» (backoffice).

## Pruebas

- **Smoke backend `smoke_ayuda_agentes.py`**, con `DB_BARRERA=true` y `false`: Gestión (4) ve OT, relevamientos y entradas; Consultor (5) no ve relevamientos ni entradas; un municipio sin `entradas` las esconde; ninguna pregunta `interno` ni `vecino` aparece; una pregunta del municipio A no aparece en el B; `pantalla` de otra audiencia → 422; el público solo devuelve el tema `ingreso` y rechaza pantallas con sesión; `q` larguísimo no da 500; `Cache-Control` de los dos.
- **`smoke_ayuda.py`**: las listas de `agentes` coinciden entre servicio, CHECK, Maestros y `zaris-agentes/src/lib/ayuda.ts`; el contenido de ZARIS para `agentes` no lleva teléfonos. **[Claude]** Los archivos de las apps (`../zaris-agentes/src/lib/ayuda.ts` y, de paso, `../zaris-vecinos/src/lib/ayuda.ts`, que CLAUDE.md §36 dice comparar y hoy el smoke no compara) se leen del repo hermano; si no está al lado, el smoke avisa y saltea ese chequeo, como ya hace con `ayuda.js`.
- **App, navegando en local (§41) en ancho de teléfono:** abrir la lupa desde cada pantalla y ver «Sobre esta pantalla»; buscar; seguir un «Ir a…»; abrirla con un relevamiento a medio cargar (con fotos) y comprobar que todo sigue al cerrarla; «atrás» cierra el panel; lector de QR con el panel abierto; ingreso sin sesión (los tres pasos); `/cambiar-clave` con clave temporal; modo oscuro; Consultor sin preguntas de relevamientos ni entradas.

## Lo que queda al builder

- La lista final de temas y el texto de cada pregunta y respuesta (con la aprobación de César de la lista antes de escribir las respuestas).
- Estilos del panel dentro de los tokens de la app.
- Si el lector de QR necesita pausarse con el panel abierto.
- El plan detallado de implementación.

## Ejecución de la fase 3 (2026-12-11)

Plan `planes/superpowers/plans/2026-12-11-base-conocimiento-agentes.md`. Migraciones 155 y 155b en local y prod (por MCP). Lista de 42 preguntas aprobada por César el 2026-12-11 (`planes/ayuda_preguntas_agentes.md`). Decisiones tomadas al ejecutar:

- 42 preguntas y no ~35: cubren los temas mínimos sin forzar.
- La lupa usa sus propios estilos (`Ayuda.module.css`) y una clase global `.app-header__ayuda` para los encabezados sin sesión; los íconos ya existían.
- El lector de QR sigue con la cámara prendida mientras la ayuda está abierta, pero no procesa lecturas.
- La app se publica en Cloudflare Pages (verificado: mismo bundle en `agentes.zaris.com.ar` y `zaris-agentes.pages.dev`; Vercel responde 503). Se corrigieron su `CLAUDE.md` y su `README.md`.
- `smoke_ayuda.py` compara además las pantallas de `zaris-vecinos/src/lib/ayuda.ts` (CLAUDE.md §36 decía que lo hacía y no lo hacía).
- `docs/manual_app_agentes.html` pasó a aviso; «Mi perfil» remite a la lupa de la app y `urlDocs` se borró.

### Verificado navegando (local, 390 px)

Bienvenida e ingreso sin sesión, búsqueda sin acentos, «atrás» cierra el panel y devuelve el foco a la lupa, «Ir a…», relevamiento con texto y foto intactos al abrir y cerrar la ayuda, «Sobre esta pantalla» en Escanear entrada, sesión vencida con el panel abierto (vuelve al ingreso), clave temporal (ayuda del ingreso, sin 403), Consultor sin preguntas de relevamientos ni entradas, sin servidor («Sin conexión» y «Reintentar»), respuestas de la OT y de «Mi cuenta» contra la pantalla real.

**No verificado navegando:** el paso del código de 6 dígitos (en local el segundo factor está apagado) y la pausa del lector con la ayuda abierta (el navegador integrado no tiene cámara). Los dos se revisaron en el código; quedan para la prueba en un teléfono.

### Menores diferidos

- ~~El nombre del municipio en la barra de Inicio se cortaba antes con la lupa~~ — corregido el 2026-12-11: hasta dos líneas, sin partir palabras.
- ~~El panel seguía abierto si la pantalla de abajo navegaba sola~~ — corregido el 2026-12-11 en la app y en el portal: se cierra.
- ~~Maestros: etiquetas de los temas compartidos, aviso del ingreso y «agentes» sin traducir~~ — corregido el 2026-12-11 (`smoke_ayuda.py` lo verifica).
- ~~`smoke_ayuda_agentes.py` no probaba un municipio sin `ot_agente` ni sin `reclamos`~~ — sumado el 2026-12-11 (31 casos).
- ~~La hoja de «Terminada» prometía el texto al vecino también en los relevamientos~~ — corregido el 2026-12-11: en un relevamiento dice que queda en el historial.

### Revisión final (2026-12-11)

Revisión independiente de los dos repositorios: sin críticos. Corregido en el momento: la respuesta «¿Cómo termino una orden?» decía que el reclamo podía pasar a auditoría (desde la mig 112 la orden siempre lo deja «Resuelto»; la frase venía de textos viejos de la propia app, que también se corrigieron) y la de «¿Qué pasa después de cargarlo?» ignoraba la asignación automática: migración 155c, que solo reemplaza el texto si sigue siendo el original. Cerrar el panel dos veces seguidas sacaba de la pantalla de abajo (y de un relevamiento a medio cargar): ahora el segundo cierre no hace nada. El portal del vecino tenía el mismo error (`zaris-vecinos/src/components/Ayuda.tsx`, `cerrar`): corregido el mismo día.
