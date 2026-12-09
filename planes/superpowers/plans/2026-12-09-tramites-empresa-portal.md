# Trámites de empresa desde el portal — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** que quien representa a una empresa (Representante legal o Apoderado especial) inicie, siga y responda los trámites de esa empresa desde el portal, y que el municipio gestione y valide esas representaciones en el backoffice.

**Architecture:** un control único `resolver_titular` decide, para cada ruta de `/publico/tramites`, si el titular es el vecino o una empresa que representa (`?empresa=<id>` / campo `empresa`) y con qué rol. Los avisos de un trámite de empresa se reparten a sus vinculados con cuenta, sin tocar el mail que hoy va a `empresas.email`. La gestión de vinculaciones y su validación vive en la ficha de la empresa.

**Tech Stack:** FastAPI + SQLAlchemy async + PostgreSQL (Supabase); React 19 + Vite (backoffice `web-app/`); PWA `zaris-vecinos` (repo aparte).

**Spec:** [`planes/superpowers/specs/2026-12-09-tramites-empresa-portal-design.md`](../specs/2026-12-09-tramites-empresa-portal-design.md) (aprobado). Base: [`2026-11-21-tramites-vecino-design.md`](../specs/2026-11-21-tramites-vecino-design.md). Leer las skills `modulo-tramites`, `modulo-app-vecinos` y `modulo-usuarios` antes de empezar.

## Global Constraints

- Migraciones **150** y **150b** (DDL / datos separados, patrón `139`/`139b`); local y prod; la columna que el código lee va a prod ANTES del push del código (CLAUDE.md §21).
- Tabla nueva: clasificada en `municipio_tabla_clase` (`operativo`, grupo `contactos`), RLS, política `barrera_municipio` `TO zaris_app`, grants a `zaris_app` sobre tabla y secuencia, FK simples y compuestas `(id_municipio, col)`.
- Entidad ubicada por nombre: se siembra por nombre en la 150b y el código lee la columna (`tipo_representacion.puede_actuar`). Tipos de trámite: por `codigo`.
- Municipio: `municipio_vecino` en el portal, `municipio_actual` en el backoffice; nunca de un parámetro. Lo ajeno responde **404** como lo inexistente.
- Escrituras del padrón: `dependencies=ESCRITURA_PADRON`. Bajas lógicas (`activo = false`), nunca DELETE.
- Textos al usuario con acentos (CLAUDE.md §5). Mensajes exactos:
  - `MSG_SOLO_LECTURA = "Tu representación no te permite actuar en nombre de esta empresa."` (403)
  - `MSG_REPRESENTACION_PORTAL = "Para iniciar este trámite a nombre de la empresa, tu representación tiene que estar validada en el municipio. Acercate con el estatuto o el poder."` (422)
  - `MSG_PEDIDO_SIN_QUIEN_RESPONDA = "Nadie puede responder este pedido en nombre de la empresa: revisá sus representantes en la ficha de la empresa"` (422)
  - `MSG_YA_VINCULADA = "Ya está vinculada a esta empresa: cambiale el tipo de representación"` (409)
  - Leyenda PWA: «Solo lectura: tu representación no te permite actuar.»
- Mail a `empresas.email`: sale **como hoy** (verificado o no) en `ciclo_vida._avisar_vecino`, `notificaciones.notificar_inicio_a_iniciador` y `notificar_estado_final_a_iniciador`.
- Smokes in-process (`httpx.ASGITransport`, patrón `backend/smoke_tramites_vecino.py`), SOLO LOCAL, se corren con `DB_BARRERA=true` y `false`. Comando: `cd backend; $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python <smoke>.py`.
- Backend primero y verificado en `/openapi.json` de prod; la PWA se publica recién cuando el schema de `POST /publico/tramites` incluye `empresa` (un backend viejo lo ignoraría y crearía el trámite a nombre del vecino).
- Tras el barrido backend: `pyflakes backend/app | grep "undefined name"` vacío. Commit que toca `web-app/` pasa `pnpm typecheck`.
- Palabra prohibida del regex `h[u]sky`: `grep -riE` vacío antes de cada commit.

## Review Focus

1. **Link viejo con `?empresa=`** (aviso guardado, vinculación dada de baja después): el servidor responde 404 y la PWA vuelve a «Míos» y saca la empresa del selector, como hace hoy el Historial — test en Task 9 y Task 10.
2. **Persona con una vinculación vieja inactiva y una nueva activa** con la misma empresa: `resolver_titular` usa solo la activa, y la validación de la vieja no cuenta — test en Task 4.
3. **Contacto autorizado que llama directo a la API** (sin la UI): las tres rutas que escriben responden 403 y no crean nada — test en Task 5.
4. **Tipo que exige identidad validada y representación validada a la vez**: se exigen las dos; la identidad es la de la persona que actúa — test en Task 5.
5. **Vincular de nuevo con el mismo tipo a alguien dado de baja**: reactiva la fila (el único de la tabla incluye el tipo) en vez de chocar con el único, y su validación vieja sigue inactiva — test en Task 2.

---

### Task 1: Migración 150 / 150b

**Files:**
- Create: `backend/migrations/150_tramites_empresa.sql`, `backend/migrations/150b_tramites_empresa_datos.sql`
- Modify: `HISTORIAL_MIGRACIONES.md`, `CLAUDE.md` §21 (lista de migs: «150 + 150b = …»; la próxima pasa a 151)

**Interfaces:**
- Produces: `tipo_representacion.puede_actuar BOOLEAN NOT NULL DEFAULT FALSE`; `tipo_tramite.exige_representacion_validada BOOLEAN NOT NULL DEFAULT FALSE`; tabla `ciudadano_empresa_validacion(id_ciudadano_empresa_validacion SERIAL PK, id_ciudadano_empresa INT NOT NULL, id_agente INT NOT NULL, fecha, documento_presentado VARCHAR(40) NOT NULL, observacion, motivo_revocacion, id_agente_revoca, fecha_revocacion, activo, campos §10)` con único parcial `uq_ciudadano_empresa_validacion_activa (id_ciudadano_empresa) WHERE activo`.

- [ ] **Step 1:** Verificar en local y prod (`execute_sql`) que `ciudadano_empresa` tenga un único `(id_municipio, id)` para la FK compuesta; si falta, la 150 lo crea. Anotar el resultado en el encabezado de la 150.
- [ ] **Step 2:** Escribir la 150 siguiendo `139_tramites_vecino.sql` (columnas, tabla, índices, FK simples y compuestas a `ciudadano_empresa`, `agentes`, `usuarios`; clasificación `operativo`/`contactos`; RLS; política `barrera_municipio`; grants). Sin `DROP`: va por MCP.
- [ ] **Step 3:** Escribir la 150b: `UPDATE tipo_representacion SET puede_actuar = TRUE WHERE tipo IN ('Representante Legal','Apoderado Especial') AND activo`; `UPDATE tipo_tramite SET ofrecer_al_vecino = TRUE WHERE codigo IN ('habilitacion-comercial','cambio-domicilio-comercial','transferencia-habilitacion','cartel-publicitario','inspeccion-bromatologica') AND activo` (todos los municipios: San Andrés y el modelo).
- [ ] **Step 4:** Aplicar en local (asyncpg `driver_connection.execute`) y verificar: `SELECT tipo, puede_actuar FROM tipo_representacion` (2 en true), conteo de tipos con `ofrecer_al_vecino` por municipio, `smoke_barrera.py` en verde.
- [ ] **Step 5:** Commit `feat(tramites): migración 150, representación validada y quién actúa por la empresa`. **Prod se aplica en Task 8.**

### Task 2: Vinculaciones de la empresa (backend)

**Files:**
- Create: `backend/app/services/representacion.py`
- Modify: `backend/app/api/routes/buc.py` (sección CIUDADANO-EMPRESA, ~línea 1310)
- Test: `backend/smoke_representantes_empresa.py`

**Interfaces:**
- Produces (servicio, no commitea): `listar_vinculaciones(db, id_empresa: int) -> list[dict]` (cada una: `id`, `id_ciudadano`, `apellido`, `nombre`, `doc_nro`, `id_tipo_representacion`, `tipo_representacion`, `puede_actuar`, `tiene_cuenta: bool`, `validacion: {fecha, agente_nombre, documento_presentado} | None`); `vincular(db, *, id_empresa, id_ciudadano, id_tipo_representacion, id_municipio) -> int`; `cambiar_tipo(db, *, id_vinculacion, id_tipo_representacion, id_municipio, id_usuario) -> int` (id de la fila nueva); `dar_de_baja(db, *, id_vinculacion, id_municipio, id_usuario) -> None`.
- Endpoints: `GET /buc/empresas/{id}/representantes` (lectura, cualquier nivel que ve el padrón); `POST /buc/ciudadano-empresa` (existente, reescrito sobre `vincular`); `PUT /buc/ciudadano-empresa/{id}/tipo` body `{id_tipo_representacion}`; `PUT /buc/ciudadano-empresa/{id}/baja`. Escrituras con `ESCRITURA_PADRON`.

- [ ] **Step 1: Casos del smoke** (fallan): listar devuelve la vinculación con `puede_actuar` y `tiene_cuenta`; vincular a alguien ya vinculado y activo → 409 `MSG_YA_VINCULADA`; cambiar tipo deja la vieja `activo=false` y crea una activa con el tipo nuevo; dar de baja → `activo=false` y desaparece del listado; **revincular con el mismo tipo a alguien dado de baja reactiva la fila y su validación vieja sigue inactiva** (Review Focus 5); empresa o vinculación de otro municipio → 404; nivel 5 → 403 en las escrituras; `vincular` exige cuenta de vecino (`exigir_cuenta_vecino`).
- [ ] **Step 2:** Correr el smoke y ver los fallos.
- [ ] **Step 3:** Implementar el servicio y los endpoints. `vincular`: si hay fila activa de la persona con la empresa (cualquier tipo) → 409; si hay fila inactiva con el mismo tipo, la reactiva; si no, inserta. `cambiar_tipo` = baja de la fila + `vincular` con el tipo nuevo, en la misma transacción. `dar_de_baja` desactiva también la validación activa de esa fila (`motivo_revocacion = 'Vinculación dada de baja'`).
- [ ] **Step 4:** Smoke en verde con `DB_BARRERA=true` y `false`.
- [ ] **Step 5:** Commit `feat(empresas): gestión de representantes de una empresa`.

### Task 3: Validar y revocar la representación (backend)

**Files:**
- Modify: `backend/app/services/representacion.py`, `backend/app/api/routes/buc.py`
- Test: `backend/smoke_representantes_empresa.py`

**Interfaces:**
- Produces: `representacion_validada(db, id_vinculacion: int) -> dict | None`; `validar_representacion(db, *, id_vinculacion, id_municipio, id_agente, id_usuario, documento_presentado: str, observacion: str | None) -> None`; `revocar_representacion(db, *, id_vinculacion, id_agente, id_usuario, motivo: str) -> None`. Endpoints `POST /buc/ciudadano-empresa/{id}/validar` (nivel ≤ 3 con agente vinculado, mismo guard que `/ciudadanos/{id}/identidad/validar`) y `POST /buc/ciudadano-empresa/{id}/revocar` (nivel ≤ 2, `motivo` obligatorio).

- [ ] **Step 1: Casos** (fallan): validar → aparece en `listar_vinculaciones.validacion`; validar dos veces → 409; validar una vinculación inactiva → 404; revocar sin motivo → 422; nivel 4 valida → 403; nivel 3 revoca → 403; cambiar el tipo después de validar → la vinculación nueva sale sin validación.
- [ ] **Step 2:** Correr y ver los fallos.
- [ ] **Step 3:** Implementar espejando `services/identidad.py` (SAVEPOINT + `IntegrityError` → 409).
- [ ] **Step 4:** Smoke en verde (las dos barreras).
- [ ] **Step 5:** Commit `feat(empresas): validar y revocar la representación`.

### Task 4: Sección «Representantes» en la ficha de la empresa (backoffice)

**Files:**
- Create: `web-app/src/modules/empresas/components/RepresentantesPanel.tsx` (+ `.module.css`)
- Modify: `web-app/src/modules/empresas/views/FormView.tsx` (modo edición), `web-app/src/modules/empresas/api/empresasApi.ts`, `hooks/useEmpresas.ts`, `types/empresa.ts`; `web-app/src/modules/ciudadanos/components/EmpresaVinculadaPanel.tsx` (estado de cada empresa vinculada: tipo y validación, sin acciones)

**Interfaces:**
- Consumes: endpoints de Tasks 2 y 3.

- [ ] **Step 1:** Panel con la tabla (persona, tipo, «Cuenta del portal» sí/no, validación «Validada el … por …» / «Sin validar») ordenable (`ui/orden.tsx`), y acciones: «Vincular persona» (`CiudadanoSearch` con `exigirCuenta` + select de tipo), «Cambiar tipo», «Dar de baja» (`ConfirmModal`), «Validar representación» (documento presentado: «Estatuto» / «Poder» / texto, observación) y «Revocar» (motivo). Acciones visibles según nivel (`esAdministrador`, `hasPermission`, nunca `nivel === 1`). Modales: cerrar al confirmar y resultado por toast (CLAUDE.md §23).
- [ ] **Step 2:** `pnpm typecheck` en verde.
- [ ] **Step 3:** Verificar navegando en local (`localhost:8080`, shell vanilla) con un admin y un nivel 3: vincular, cambiar tipo, validar, revocar, dar de baja; ficha del ciudadano muestra el estado; modo oscuro.
- [ ] **Step 4:** Commit `feat(empresas): sección Representantes en la ficha de la empresa`.

### Task 5: `resolver_titular` y las rutas del portal

**Files:**
- Create: `backend/app/services/tramites/titular.py`
- Modify: `backend/app/services/tramites/alta.py` (`tipos_ofrecidos`, `motivos_fuera_del_portal`), `backend/app/api/routes/publico_tramites.py` (todas las rutas), `backend/app/services/tramites/creacion.py` (solo si hace falta para no pasar por la validación de `permite_representante`)
- Test: `backend/smoke_tramites_empresa.py` (nuevo); `backend/smoke_tramites_vecino.py` sigue en verde sin cambios

**Interfaces:**
- Produces:
  ```python
  @dataclass(frozen=True)
  class Titular:
      tipo: Literal["ciudadano", "empresa"]
      id: int                      # id_ciudadano o id_empresa
      id_ciudadano: int            # siempre el del token
      actua: bool                  # ciudadano: True; empresa: alguna vinculación activa con puede_actuar
      representacion_validada: bool
  async def resolver_titular(db, *, id_ciudadano: int, id_municipio: int, empresa: int | None) -> Titular  # 404 si no la representa
  def exigir_actuar(t: Titular) -> None                                          # 403 MSG_SOLO_LECTURA
  async def exigir_representacion_para_tipo(db, *, tipo: dict, t: Titular) -> None  # 422 MSG_REPRESENTACION_PORTAL
  ```
  `tipos_ofrecidos(db, id_municipio, id_tipo=None, *, para: Literal["ciudadano","empresa"] = "ciudadano")` (filtra por `para = ANY(iniciadores_permitidos)`; devuelve también `exige_representacion_validada`). `motivos_fuera_del_portal` marca «no admite iniciador ciudadano ni empresa» solo si no admite ninguno de los dos.
- Rutas: `GET /tipos`, `GET /tipos/{id}`, `GET ""`, `GET /{id}`, `GET /{id}/documentos/{doc}/contenido` aceptan `empresa: int | None = Query(None, ge=1, le=2_147_483_647)`; `POST ""` y `POST /{id}/documentos` y `POST /{id}/pedidos/{p}/responder` aceptan `empresa: int | None = Form(None)`.

- [ ] **Step 1: Casos** (fallan):
  - empresa ajena (no vinculado) en **cada una de las 8 rutas** → 404;
  - persona con vinculación vieja inactiva (tipo que actúa) y nueva activa (Contacto autorizado) → `actua=False` (Review Focus 2);
  - Contacto autorizado: lista y detalle 200; `POST ""`, `POST /{id}/documentos`, responder → 403 `MSG_SOLO_LECTURA` y no se crea nada (Review Focus 3);
  - Representante legal inicia un tipo solo de empresa → 201 con `iniciador_tipo='empresa'`, `id_empresa_iniciadora`, `id_ciudadano_representante` = el del token, `id_agente_iniciador` NULL, movimientos con `id_ciudadano_actor`;
  - tipo con `exige_representacion_validada` sin validar → `GET /tipos?empresa=` lo lista con `puede_iniciar=false`; `POST` → 422 `MSG_REPRESENTACION_PORTAL` sin crear nada; validado → 201;
  - tipo que exige identidad y representación: falta la identidad de la persona → 422 `MSG_IDENTIDAD_PORTAL` (Review Focus 4);
  - `GET ""?empresa=` devuelve también un trámite de la empresa cargado en ventanilla sin representante; sin `empresa`, no lo mezcla;
  - documentos: subido por otro representante desde el portal → visible; subido por un agente → no aparece y su `contenido` → 404;
  - vinculación dada de baja → 404 en todas.
- [ ] **Step 2:** Correr y ver los fallos.
- [ ] **Step 3:** Implementar `titular.py` y pasar todas las rutas por él. Las consultas de «mis trámites» filtran por `t.id_ciudadano_iniciador = :c` (ciudadano) o `t.id_empresa_iniciadora = :e` (empresa); los documentos visibles de una empresa son los de `id_ciudadano_subio` IN (vinculados de la empresa, activos o no). En el historial, la fila de un actor ciudadano muestra su nombre cuando el titular es empresa.
- [ ] **Step 4:** `smoke_tramites_empresa.py` y `smoke_tramites_vecino.py` en verde (las dos barreras).
- [ ] **Step 5:** Commit `feat(tramites): el portal resuelve si el titular es el vecino o una empresa que representa`.

### Task 6: Pedidos, avisos y encuesta para empresa

**Files:**
- Create: `backend/app/services/tramites/destinatarios.py`
- Modify: `backend/app/services/tramites/ciclo_vida.py` (`_avisar_vecino`), `services/tramites/pedidos.py` (`crear_pedido`, `_avisar`), `services/notificaciones.py` (`notificar_inicio_a_iniciador`, `notificar_estado_final_a_iniciador`), `services/encuestas_service.py` (`crear_envio_para_tramite`), `services/tramites/ciclo_vida.py::url_pwa_tramite`
- Test: `backend/smoke_tramites_empresa.py`

**Interfaces:**
- Produces: `async def vinculados_con_cuenta(db, id_empresa: int) -> list[int]` (ids de ciudadano de vinculaciones activas, cualquier tipo, con cuenta activada); `async def alguien_puede_responder(db, *, id_empresa: int, exige_validacion: bool) -> bool`; `url_pwa_tramite(id_tramite: int, id_empresa: int | None = None) -> str` (`/tramites/{id}` o `/tramites/{id}?empresa={id_empresa}`).

- [ ] **Step 1: Casos** (fallan, con avisos/push/mails capturados como en `smoke_tramites_vecino.py`):
  - pedido a un trámite de empresa sin nadie que pueda responder (solo Contacto autorizado, o tipo con validación y nadie validado) → 422 `MSG_PEDIDO_SIN_QUIEN_RESPONDA`;
  - con un Representante legal con cuenta → 201; aviso `tramite_pedido` + push a **cada** vinculado con cuenta (incluido el Contacto autorizado) con url `/tramites/{id}?empresa={e}`; mail a cada uno **y** a `empresas.email`;
  - el representante responde → el pedido queda `respondido` y el movimiento `respuesta_iniciador` con su `id_ciudadano_actor`;
  - cambio de estado y fin de un trámite de empresa de ventanilla sin vinculados → solo el mail a `empresas.email`, como hoy;
  - encuesta: trámite de empresa aprobado con `id_ciudadano_representante` → envío a ese ciudadano; sin representante → no sale.
- [ ] **Step 2:** Correr y ver los fallos.
- [ ] **Step 3:** Implementar. `_avisar_vecino`: si el iniciador es empresa, bandeja + push a `vinculados_con_cuenta` y, con `con_email`, mail a cada uno además del de `empresas.email`. `crear_pedido`: rama empresa con `alguien_puede_responder`. `_avisar` de pedidos deja de cortar en `iniciador_tipo != 'ciudadano'`. Las dos funciones de `notificaciones.py` conservan su rama de empresa y suman los vinculados.
- [ ] **Step 4:** Smokes en verde (`smoke_tramites_empresa.py`, `smoke_tramites_vecino.py`, `smoke_tramites_ciclo_vida.py`, `smoke_tramites_aviso_inicio.py`), las dos barreras.
- [ ] **Step 5:** Commit `feat(tramites): pedidos, avisos y encuesta para los trámites de empresa`.

### Task 7: Empresas y resumen del portal, configurador y backoffice de trámites

**Files:**
- Modify: `backend/app/api/routes/publico_empresas.py` (`EmpresaVecinoOut` suma `puede_actuar: bool`, `representacion_validada: bool`), `backend/app/api/routes/publico_portal.py` (`mi-resumen`), `backend/app/api/routes/tramites_admin.py` (alta/edición de tipo aceptan `exige_representacion_validada`), `web-app/src/modules/tramites/admin/modals/NuevoTipoModal.tsx` y `EditarTipoModal.tsx`, pantallas de detalle de trámite (`DetalleTramite`: «Iniciado por» empresa + representante; botón «Pedir al iniciador»), `docs/contrato_api_publica.md`
- Test: `backend/smoke_tramites_empresa.py`

- [ ] **Step 1: Casos** (fallan): `GET /publico/empresas` trae `puede_actuar` y `representacion_validada`; `mi-resumen.tramites` suma los vigentes y pedidos abiertos de las empresas donde el vecino **actúa** (no las de Contacto autorizado); el alta de tipo guarda `exige_representacion_validada`.
- [ ] **Step 2:** Correr y ver los fallos.
- [ ] **Step 3:** Implementar backend; casilla «Exige representación validada en el municipio» visible solo si `iniciadores_permitidos` incluye `empresa`; «Iniciado por» y el texto del botón; contrato actualizado (todos los `empresa` nuevos, los 403/422 y los campos nuevos).
- [ ] **Step 4:** Smoke en verde (las dos barreras), `pnpm typecheck`, `pyflakes` sin nombres indefinidos; verificar navegando el configurador y el detalle de un trámite de empresa en local.
- [ ] **Step 5:** Commit `feat(tramites): configurador, detalle y portal con los datos de la empresa`.

### Task 8: Publicar el backend y el backoffice

- [ ] **Step 1:** Aplicar 150 y 150b en prod por MCP (`apply_migration`; 150b por `execute_sql` si es solo datos). Verificar con `execute_sql`: columnas, tabla, política, clasificación, los 2 tipos de representación y los 5 tipos ofrecidos de San Andrés y del modelo.
- [ ] **Step 2:** Push a `main` (en verde, CLAUDE.md §7 / memoria de push directo). Confirmar `commit` de `/api/health` y en `/openapi.json` de prod: `components.schemas` del body de `POST /api/v1/publico/tramites` con `empresa`, y las rutas `/api/v1/buc/empresas/{id}/representantes` y `/api/v1/buc/ciudadano-empresa/{id}/validar`.
- [ ] **Step 3:** Hacer un GET de cada tabla tocada en prod (CLAUDE.md §21, caché de sentencias preparadas). Confirmar `version.json` de Cloudflare Pages con el commit.
- [ ] **Step 4:** Verificar navegando en prod la sección Representantes con una empresa de San Andrés (pedir a César el login con segundo factor si hace falta).

### Task 9: PWA — titular empresa en trámites (`zaris-vecinos`)

**Files:**
- Create: `src/components/SelectorEmpresa.tsx` (extraído del selector inline de `src/pages/HistorialPage.tsx`, mismo comportamiento: 404 → vuelve a «Míos» y la saca del selector)
- Modify: `src/lib/tramites.ts` (parámetro `empresa?: number` en todas las funciones), `src/lib/empresas.ts` (`EmpresaMia` con `puede_actuar`, `representacion_validada`), `src/pages/HistorialPage.tsx` (usa el componente), `src/pages/MisTramitesPage.tsx`, `src/pages/NuevoTramitePage.tsx`, `src/pages/TramiteDetallePage.tsx`, `ESTADO.md` del repo

- [ ] **Step 1:** `MisTramitesPage`: selector arriba si el vecino tiene empresas; con empresa elegida, lista de la empresa.
- [ ] **Step 2:** `NuevoTramitePage`: primer paso «¿A nombre de quién?» con «A mi nombre» + las empresas con `puede_actuar`; los tipos se piden con `empresa`; un tipo solo de empresa no aparece a nombre propio; con una sola empresa que actúa y tipo solo de empresa, se elige sola.
- [ ] **Step 3:** `TramiteDetallePage`: lee `?empresa=` de la URL (los avisos la traen); sin `puede_actuar`, oculta «Responder» y «Subir» y muestra la leyenda de solo lectura; 404 con `empresa` → vuelve a la lista de «Míos» (Review Focus 1).
- [ ] **Step 4:** `pnpm build` en verde; verificar navegando en local (390 px y escritorio ≥ 900 px) contra el backend local: Representante legal inicia, responde un pedido; Contacto autorizado ve en solo lectura; link con empresa ajena.
- [ ] **Step 5:** Commit en `zaris-vecinos` `feat(tramites): trámites a nombre de una empresa`.

### Task 10: Publicar la PWA y cerrar

- [ ] **Step 1:** Confirmar de nuevo en `/openapi.json` de prod que `POST /publico/tramites` acepta `empresa`; push de `zaris-vecinos`; confirmar el bundle nuevo en `https://vecinos.zaris.com.ar`.
- [ ] **Step 2:** Verificar navegando en prod con el vecino de prueba vinculado como Representante legal a una empresa de prueba de San Andrés (vincularlo desde la sección Representantes): iniciar un tipo solo de empresa, ver el aviso con el link, abrirlo; cambiar a Contacto autorizado y ver la leyenda; dar de baja y abrir el link viejo (vuelve a «Míos»).
- [ ] **Step 3:** Actualizar la skill `modulo-tramites` (titular empresa, `resolver_titular`, avisos a vinculados) y `modulo-app-vecinos`; `ESTADO.md` de los dos repos; el spec pasa a «hecho».
- [ ] **Step 4:** Commit `docs(tramites): trámites de empresa desde el portal, en prod`.
