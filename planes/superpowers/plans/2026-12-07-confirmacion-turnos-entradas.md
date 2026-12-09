# Confirmación de turnos y entradas — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pedir confirmación de cada turno y entrada (48 h antes, segundo pedido 36 h, vencimiento 24 h), desistir lo no confirmado liberando el lugar, y registrar quién canceló cada cosa.

**Architecture:** Columnas nuevas en `turnos` y `evento_reservas` (mig 149). Un servicio único (`services/confirmacion_turnos.py`) cancela y confirma desde todas las vías. El proceso automático existente (`/avisos/mantenimiento/recordatorios`) pasa a pedir, re-pedir, recordar y desistir. «Desistido» = cancelación con causa `sin_confirmar` (libera el lugar por los caminos de siempre).

**Tech Stack:** FastAPI + SQLAlchemy async (texto SQL) + PostgreSQL; React 19 + react-query (backoffice `web-app/`); React (portal `zaris-vecinos/`); GitHub Actions (cron).

**Spec:** `planes/superpowers/specs/2026-12-07-confirmacion-turnos-entradas-design.md` — leerlo antes de cada tarea; este plan argumenta desde ahí.

## Global Constraints

- Plazos (spec §4): `HORAS_PEDIDO = 48`, `HORAS_SEGUNDO_PEDIDO = 36`, `HORAS_VENCIMIENTO = 24`, `HORAS_MARGEN = 12` (desde el pedido, mínimo antes de desistir).
- Causas: `'vecino' | 'municipio' | 'sin_confirmar'`. El backoffice solo elige entre `vecino` y `municipio`.
- Solo piden confirmación las cuentas activadas (`ciudadano_credencial.activado AND activo`). Cuenta sin activar → nunca se pide ni se desiste.
- `motivo_cancelacion`: interno, ≤ 500 caracteres; NUNCA en avisos, correos, respuestas del portal (`/api/v1/publico/*`) ni de las rutas públicas por código.
- Hora local del municipio: `ahora_local()` / `hoy_local()` de `app/utils/fechas.py`; el inicio es `fecha + hora_inicio` (turno) o `eventos.fecha + eventos.hora_inicio` (entrada).
- **Decisión de Claude en este plan (no está en la spec):** el proceso automático solo manda avisos entre las **08:00 y las 22:00** hora local (`VENTANA_AVISOS = (8, 22)`); fuera de esa franja no hace nada (ni pide ni desiste). Evita notificaciones de madrugada; el margen de 12 h cubre el corrimiento.
- Ortografía con acentos en todo texto visible (CLAUDE.md §5). Sin la palabra prohibida del CLAUDE global.
- Migración 149: sin DROP → local por psql, prod por MCP `apply_migration`, **antes** del push del código (las columnas se leen).
- Compatibilidad de request (CLAUDE.md §9): `PATCH /turnos/{id}/cancelar` y `PATCH /agenda/reservas/{id}/cancelar` aceptan body opcional; sin body → `causa='municipio'`.
- Toda mutación conserva el CAS de estado y los locks de la mig 95; los avisos salen DESPUÉS del commit, best-effort.

## Review Focus

1. **Antivirus del correo abre el link:** un GET a la página o a la ruta pública por código NO confirma ni cancela. → test en Task 3.
2. **Carrera desistir vs. confirmar/cumplir:** si el vecino confirma (o el agente llama/cumple) en el mismo segundo que corre el proceso, no se desiste. → test en Task 2 (CAS) y Task 4.
3. **Reserva sin `token_reserva`** (las de backoffice no tienen): el pedido no puede mandar un link vacío. → test en Task 4.
4. **Turno reprogramado después del pedido:** el pedido viejo no puede hacer desistir el turno nuevo. → test en Task 3.
5. **Motivo interno filtrado:** el texto del agente no aparece en `/publico/turnos`, `/publico/entradas`, rutas por código ni en `ciudadano_aviso`. → test en Task 3.

---

### Task 1: Migración 149 (columnas, CHECK, índices) y 149b (backfill)

**Files:**
- Create: `backend/migrations/149_confirmacion_turnos_entradas.sql`
- Create: `backend/migrations/149b_confirmacion_backfill.sql`
- Modify: `HISTORIAL_MIGRACIONES.md` (entrada 149/149b), `CLAUDE.md` §21 (línea de estado: «149 + 149b = …» y «cualquier mig nueva debe usar 150+»)

**Interfaces:**
- Produces: en `turnos` y `evento_reservas`: `confirmacion_pedida_en`, `confirmacion_reiterada_en`, `confirmado_en`, `cancelado_en` (TIMESTAMPTZ NULL), `causa_cancelacion VARCHAR(20) NULL` con CHECK `ck_<tabla>_causa_cancelacion` `IN ('vecino','municipio','sin_confirmar')`, `motivo_cancelacion TEXT NULL`. CHECK `ck_turnos_causa_solo_cancelado`: `causa_cancelacion IS NULL OR estado = 'cancelado'`. Índices parciales `ix_turnos_confirmacion (id_municipio, fecha) WHERE activo AND estado = 'reservado' AND confirmado_en IS NULL` y `ix_evento_reservas_confirmacion (id_evento) WHERE activo AND confirmado_en IS NULL`.

- [ ] **Step 1: Escribir 149** (encabezado como el de la 144: qué hace, que no lleva DROP, que va ANTES del código; re-aplicable con `IF NOT EXISTS` y `DO $$ … $$` para los CHECK).
- [ ] **Step 2: Escribir 149b** (backup `_backup_confirmacion_<tabla>_2026_12_07` de las filas que toca). Reglas (spec §5, §9.6), solo filas NO demo (`id_usuario_alta` ≠ usuario `generador.demo`):
  - cancelados con `id_usuario_modificacion IS NULL` → `causa_cancelacion = 'vecino'`; con usuario → NULL.
  - todo cancelado → `cancelado_en = fecha_modificacion`.
  - reservados/reservadas con inicio entre ahora y ahora + 48 h → `confirmado_en = NOW()`.
  Las filas demo las completa la Task 7.
- [ ] **Step 3: Aplicar en local** — `psql … -f 149…sql` y `-f 149b…sql`.
- [ ] **Step 4: Verificar por otra vía** — `information_schema.columns` (6 columnas × 2 tablas), `pg_constraint` (los CHECK), `pg_indexes` (los 2 índices), conteo de `causa_cancelacion` por valor. Expected: columnas presentes; un `UPDATE turnos SET causa_cancelacion='x'` falla por CHECK.
- [ ] **Step 5: Commit** `feat(turnos): mig 149 — confirmación y causa de cancelación`

---

### Task 2: Servicio de confirmación y cancelación

**Files:**
- Create: `backend/app/services/confirmacion_turnos.py`
- Create: `backend/smoke_confirmacion_turnos.py` (patrón y cabecera de `backend/smoke_avisos_turnos.py`: SOLO LOCAL, mails/push capturados, `SesionSistema`, vecino 3 activado + uno sin activar, `check()`; correr con `DB_BARRERA=true` y `false`)

**Interfaces:**
- Produces (todas sin commit; el que llama commitea y avisa después):
  - Constantes del Global Constraints + `CAUSAS_BACKOFFICE = ('vecino', 'municipio')`.
  - `class EstadoInvalido(Exception)` con atributo `estado_actual: str`.
  - `def confirmado_al_reservar(inicio: datetime, ahora: datetime) -> Optional[datetime]` → `ahora` si `inicio - ahora < 48 h`, si no `None`.
  - `def campos_al_reprogramar(inicio: datetime, ahora: datetime) -> dict` → `{"confirmado_en": …, "confirmacion_pedida_en": None, "confirmacion_reiterada_en": None, "recordado_en": marca_recordatorio(inicio.date())}`; `confirmado_en = ahora` si faltan < 48 h, si no `None`.
  - `async def cancelar_turno(db, id_turno: int, *, causa: str, motivo: Optional[str], uid: Optional[int], desde_estados: tuple[str, ...] = ("reservado",)) -> bool` → `True` si canceló, `False` si ya estaba cancelado; `EstadoInvalido` si está en otro estado. Setea `estado='cancelado'`, `causa_cancelacion`, `motivo_cancelacion` (recortado a 500, vacío → NULL), `cancelado_en=NOW()`, `id_usuario_modificacion=uid` si hay; libera la ocupación espejo (`ocupaciones.activo = FALSE`). CAS `WHERE estado IN desde_estados`.
  - `async def confirmar_turno(db, id_turno: int, *, uid: Optional[int]) -> bool` → `True` si confirmó, `False` si ya estaba confirmado; `EstadoInvalido` si no está `reservado`/`llamado` o ya pasó el inicio.
  - `async def cancelar_reserva(db, id_evento_reserva: int, *, causa, motivo, uid) -> bool` y `async def confirmar_reserva(db, id_evento_reserva: int, *, uid) -> bool`: ídem sobre `evento_reservas` (estado vía `estado_reserva.codigo`: `reservada` → `cancelada`; respeta el «revivir» de la mig 95 que ya usa `_patch_reserva_estado` en `agenda_v2.py`).
  - `async def desistir_turno(db, id_turno: int) -> bool` y `async def desistir_reserva(db, id: int) -> bool`: cancelan con causa `sin_confirmar` SOLO si siguen `reservado`/`reservada`, sin `confirmado_en` (CAS incluye `confirmado_en IS NULL`). `False` si algo cambió.

- [ ] **Step 1: Tests en el smoke** (cada uno crea su turno/reserva con SQL directo para el vecino 3 y lo limpia):
  - `cancelar_turno(causa='vecino')` → fila con `estado='cancelado'`, `causa_cancelacion='vecino'`, `cancelado_en` no nulo, ocupación `activo=false`; segunda llamada → `False`.
  - `cancelar_turno` sobre un `cumplido` → `EstadoInvalido` con `estado_actual == 'cumplido'`.
  - `confirmar_turno` → `confirmado_en` no nulo; segunda → `False`; sobre cancelado → `EstadoInvalido`.
  - `desistir_turno` sobre uno confirmado → `False` y sigue `reservado` (carrera, Review Focus 2).
  - `desistir_turno` sobre uno sin confirmar → `causa='sin_confirmar'` y otro vecino puede insertar un turno en el mismo slot (índice `uq_turnos_slot_*` no choca).
  - Ídem reservas: cancelar, confirmar, desistir; tras desistir, el mismo vecino puede reservar de nuevo el evento (`uq_evento_reservas_ciudadano_vigente`).
  - `confirmado_al_reservar` a 47 h → `ahora`; a 49 h → `None`. `campos_al_reprogramar` a 72 h → todo `None` salvo `recordado_en`.
- [ ] **Step 2: Correr y ver fallar** — `cd backend; $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_confirmacion_turnos.py` → Expected: falla al importar `app.services.confirmacion_turnos`.
- [ ] **Step 3: Implementar el servicio.**
- [ ] **Step 4: Correr con `DB_BARRERA=true` y `false`** → Expected: todos `OK`, exit 0.
- [ ] **Step 5: Commit** `feat(turnos): servicio de confirmación y cancelación con causa`

---

### Task 3: Endpoints (backoffice, portal y rutas públicas por código)

**Files:**
- Modify: `backend/app/api/routes/turnos.py` (cancelar `~1675`, nuevo confirmar, reservar/alta, reprogramar `~1389`)
- Modify: `backend/app/api/routes/agenda_v2.py` (`PATCH /reservas/{id}/cancelar ~1247`, nuevo confirmar, crear reserva, cambio de evento `~650`)
- Modify: `backend/app/api/routes/publico_turnos_vecino.py`, `publico_entradas_vecino.py` (cancelar, nuevo confirmar, reservar, listado «mios»)
- Modify: `backend/app/api/routes/turnos_publico.py` (`GET/DELETE /turno/{token}`, nuevo `POST /turno/{token}/confirmar`), `agenda_publico.py` (`GET/DELETE /reserva/{token}`, nuevo `POST /reserva/{token}/confirmar`)
- Modify: `backend/app/schemas/turnos.py` (`TurnoOut`, `TurnoPublicoOut`), `backend/app/schemas/agenda_v2.py` (`ReservaOut`, `ReservaPublicaOut`)
- Modify: `backend/app/services/interacciones/fuentes.py` (etiqueta y color «Desistido» para `causa_cancelacion = 'sin_confirmar'`, turnos y entradas)
- Test: `backend/smoke_confirmacion_turnos.py` (sección endpoints, ASGI in-process como `smoke_avisos_turnos.py`)

**Interfaces:**
- Consumes: Task 2 completo.
- Produces:
  - `class CancelarIn(BaseModel)`: `causa: Literal['vecino','municipio'] = 'municipio'`, `motivo: Optional[str] = Field(None, max_length=500)`; body opcional en los dos `PATCH …/cancelar` del backoffice.
  - `PATCH /api/v1/turnos/{id}/confirmar` y `PATCH /api/v1/agenda/reservas/{id}/confirmar` (mismos guards que cancelar en cada router) → el `TurnoOut` / `ReservaOut` actualizado.
  - `PATCH /api/v1/publico/turnos/{id}/confirmar`, `PATCH /api/v1/publico/entradas/{id}/confirmar` → `{"id_…": int, "confirmado": true, "ya_confirmado": bool}`.
  - `POST /api/v1/turnos/publico/turno/{token}/confirmar`, `POST /api/v1/agenda/publico/reserva/{token}/confirmar` → el `…PublicoOut` actualizado. Token validado con `uuid.UUID` antes de la consulta (404); rate limit `check_rate_limit(f"confpub:{ip}", …)`.
  - Salidas (backoffice y portal) suman: `confirmacion_pedida_en`, `confirmado_en`, `vence_confirmacion` (inicio − 24 h si hay pedido y no confirmó, si no `null`), `causa_cancelacion`. Solo backoffice: `motivo_cancelacion`. Públicas por código: igual que portal, sin motivo.
  - Errores: `EstadoInvalido` → 409 con texto para personas («Este turno ya fue cancelado», «Este turno ya pasó», etc.).
  - Vías de cancelación del vecino (portal y `DELETE` por código) → `causa='vecino'`. Reservar (todas) → `confirmado_en = confirmado_al_reservar(...)`. Reprogramar turno / cambiar día u hora del evento → `campos_al_reprogramar(...)` en lugar de `marca_recordatorio`.
  - Avisos: el backoffice con `causa='vecino'` avisa con momento `cancelado_a_pedido` (Task 4 lo define); con `municipio`, `cancelado` como hoy.

- [ ] **Step 1: Tests (smoke, sección endpoints):**
  - Backoffice cancelar sin body → `causa_cancelacion == 'municipio'`; con `{"causa":"vecino","motivo":"llamó"}` → `vecino` y motivo guardado; `motivo` de 501 caracteres → 422.
  - Portal cancelar → `vecino`; `DELETE /turnos/publico/turno/{token}` → `vecino`.
  - `GET /turnos/publico/turno/{token}` NO cambia `confirmado_en` ni el estado (Review Focus 1); `POST …/confirmar` sí. Ídem reservas.
  - Token `no-es-un-uuid` en GET y POST → 404 (no 500).
  - Confirmar algo cancelado → 409; algo ya confirmado → 200 `ya_confirmado`.
  - Reservar desde el portal con inicio a < 48 h → `confirmado_en` no nulo; a > 48 h → nulo.
  - Turno con `confirmacion_pedida_en` reprogramado a 5 días → `confirmacion_pedida_en`, `confirmado_en` nulos (Review Focus 4).
  - El motivo `"MOTIVO-INTERNO-123"` no aparece en el JSON de `GET /publico/turnos`, `GET /publico/entradas`, `GET …/publico/turno/{token}`, `GET …/publico/reserva/{token}` ni en `ciudadano_aviso.mensaje` (Review Focus 5).
  - Vecino 360: un desistido aparece con etiqueta «Desistido».
- [ ] **Step 2: Correr y ver fallar** — Expected: 404/422 en las rutas nuevas, causa nula.
- [ ] **Step 3: Implementar.** Las rutas fijas nuevas de `turnos.py` van ANTES del greedy `/{id_turno}` (CLAUDE.md §5); `confirmar` es de dos segmentos (`/{id}/confirmar`) y no colisiona. Marker OpenAPI: `responses={409: {"description": "Estado inválido"}}` en los confirmar nuevos.
- [ ] **Step 4: Correr el smoke (barrera on/off) + `smoke_avisos_turnos.py`, `smoke_publico_turnos.py`, `smoke_publico_entradas.py`** → Expected: todos verdes.
- [ ] **Step 5: `pyflakes app | grep "undefined name"`** → Expected: vacío.
- [ ] **Step 6: Commit** `feat(turnos): confirmar y cancelar con causa en backoffice, portal y link`

---

### Task 4: Avisos y proceso automático

**Files:**
- Modify: `backend/app/services/avisos_turnos.py`
- Modify: `backend/app/api/routes/avisos_mantenimiento.py`
- Modify: `.github/workflows/recordatorios.yml`
- Test: `backend/smoke_confirmacion_turnos.py` (sección proceso) y `backend/smoke_avisos_turnos.py` (ajustar títulos y recordatorio)

**Interfaces:**
- Consumes: Task 2 (`desistir_*`), Task 3 (rutas públicas por código).
- Produces:
  - `_TITULOS` (spec §7): `confirmado` → «Turno reservado» / «Entrada reservada»; nuevos `confirmar` → «Confirmá tu turno» / «Confirmá tu entrada»; `confirmar_ultimo` → «Último aviso: confirmá tu turno» / «Último aviso: confirmá tu entrada»; `desistido` → «Tu turno quedó sin efecto» / «Tu entrada quedó sin efecto»; `cancelado_a_pedido` → «Cancelamos tu turno, como pediste» / «Cancelamos tu entrada, como pediste».
  - Cuerpos fijados por la spec §7: `confirmar`/`confirmar_ultimo` = «{qué}, {cuándo}, en {lugar}. Confirmalo antes del {vencimiento}: si no, el turno se libera para otro vecino.» (entrada: «la entrada se libera»); `desistido` = «No lo confirmaste a tiempo y el lugar se liberó. Si todavía lo necesitás, podés reservar de nuevo.». El aviso `confirmado` agrega «48 h antes te vamos a pedir que lo confirmes.» cuando corresponde pedirla. Salud: sin prestación ni lugar en correo y push (regla vigente).
  - Correo de `confirmar*`: CTA «Confirmar o cancelar» → `url_portal_vecino(...) + "/confirmar/turno/{token_turno}"` o `"/confirmar/entrada/{token_reserva}"`. Alertas y push → `/turnos` / `/entradas`.
  - `async def procesar_confirmaciones(db: AsyncSession, id_municipio: int, ahora: Optional[datetime] = None) -> dict` reemplaza a `enviar_recordatorios` (que se borra). Devuelve `{"pedidos", "segundos", "recordatorios", "desistidos", "fallidos"}` (+ `"error"` si `fallidos`). Fuera de `VENTANA_AVISOS` devuelve todo en 0 y `"fuera_de_horario": True`. Pasos en orden: desistir (vencidos con pedido hace ≥ 12 h e inicio > ahora) → pedidos (inicio en (ahora+24 h, ahora+48 h], sin pedido, sin confirmar, cuenta activada) → segundos (inicio en (ahora+24 h, ahora+36 h], con pedido, sin segundo, sin confirmar) → recordatorios (confirmados, inicio mañana, `recordado_en IS NULL`, reservados antes de hoy). Cada paso marca primero (`UPDATE … RETURNING … FOR UPDATE SKIP LOCKED`, tope `TOPE_POR_CORRIDA`), commitea y avisa después. El paso de pedidos de reservas setea `token_reserva = gen_random_uuid()` si es NULL (Review Focus 3).
  - Endpoint `/api/v1/avisos/mantenimiento/recordatorios`: mismo path y auth; llama `procesar_confirmaciones`; totales por las 5 claves; `summary` actualizado. Marker OpenAPI nuevo: `responses={503: {"description": "Dispatcher no configurado"}}`.
  - Workflow: `cron: '*/30 * * * *'`; comentario de cabecera actualizado (qué hace cada pasada).

- [ ] **Step 1: Tests (smoke, `ahora` inyectado — nunca dormir):**
  - Turno a 47 h, cuenta activada, `ahora` 10:00 → `pedidos == 1`, `confirmacion_pedida_en` no nulo, 1 correo con CTA que termina en `/confirmar/turno/<token>`, 1 aviso «Confirmá tu turno».
  - Misma corrida repetida → `pedidos == 0` (idempotente).
  - Turno a 47 h de un vecino sin cuenta activada → no se pide; a 23 h tampoco se desiste.
  - Turno con pedido, sin confirmar, a 35 h → `segundos == 1`, título «Último aviso: …»; confirmado → no recibe segundo.
  - Turno con pedido hace 13 h, a 23 h → `desistidos == 1`, `causa='sin_confirmar'`, aviso «Tu turno quedó sin efecto»; con pedido hace 5 h → no se desiste.
  - Confirmado, inicio mañana, reservado antes de hoy → recordatorio; no confirmado → sin recordatorio.
  - Reserva de backoffice sin `token_reserva` a 47 h → pedido con token generado y CTA no vacío.
  - `ahora` 23:30 → `fuera_de_horario` y nada cambia.
  - Link del correo: GET a `https://…/confirmar/turno/<token>` no se puede seguir en local, pero el `POST /turnos/publico/turno/<token>/confirmar` con ese token → 200 (el link apunta a un turno real).
- [ ] **Step 2: Ver fallar** (`procesar_confirmaciones` no existe).
- [ ] **Step 3: Implementar** servicio + endpoint + workflow.
- [ ] **Step 4: Correr smokes (barrera on/off) + `python ../tools/barrido_links_mail.py`** → Expected: verdes.
- [ ] **Step 5: Commit** `feat(avisos): pedido de confirmación, último aviso y desistimiento de turnos y entradas`

---

### Task 5: Backoffice (`web-app`)

**Files:**
- Modify: `web-app/src/modules/turnos/types/turno.ts`, `api/turnosApi.ts`, `hooks/useTurnos.ts`
- Modify: `web-app/src/modules/turnos/pages/Overview.tsx`, `MisTurnos.tsx`, `MesaUbicacion.tsx`, `Consultas.tsx`, `components/TurnoDetalleModal.tsx`
- Modify: `web-app/src/modules/agenda/types/agenda.ts`, `api/agendaApi.ts`, `hooks/useReservas.ts`, `modals/ReservaModal.tsx`
- Create: `web-app/src/modules/turnos/components/CancelarConCausaModal.tsx` (lo usan Turnos y la ReservaModal de Agenda/Entradas)
- Create: `web-app/src/modules/turnos/components/EstadoConfirmacion.tsx`

**Interfaces:**
- Consumes: Task 3 (campos y rutas).
- Produces:
  - `cancelarTurno(id_turno: number, body: { causa: 'vecino' | 'municipio'; motivo?: string })`, `confirmarTurno(id_turno: number)`, `cancelarReserva(id: number, body)`, `confirmarReserva(id: number)` + hooks `useConfirmarTurno`, `useConfirmarReserva` (invalidan las mismas queries que cancelar).
  - `CancelarConCausaModal({ open, titulo, mensaje, onConfirm(causa, motivo), onCancel })`: selector obligatorio «A pedido del vecino» / «Por decisión del municipio» (sin preselección; Confirmar deshabilitado hasta elegir), motivo opcional con contador 500 y la leyenda «Solo lo ve el personal del municipio». Se resetea al abrir y se cierra al confirmar (CLAUDE.md §23).
  - `EstadoConfirmacion({ confirmado_en, confirmacion_pedida_en, vence_confirmacion, estado })` → «Confirmado» · «Pendiente (vence dd/mm hh:mm)» · «No requiere» (reservado sin pedido y a < 24 h) · nada si no está vigente.
  - Estado mostrado: `cancelado` + `causa_cancelacion === 'sin_confirmar'` → pill «Desistido» (color neutro gris, no el rojo de cancelado). Filtro de estado del listado: opción «Desistido» (se resuelve en pantalla sobre lo cargado si el endpoint no filtra por causa; si filtra por causa, sumar `causa` al endpoint de listado con lista cerrada).
  - Acción «Confirmó» en las filas reservadas sin `confirmado_en` (Overview, MisTurnos, MesaUbicacion) y en `ReservaModal`.

- [ ] **Step 1: `pnpm typecheck`** con los tipos nuevos → Expected: errores donde falta el body de cancelar (guía de lo que hay que tocar).
- [ ] **Step 2: Implementar componentes y cablear pantallas.**
- [ ] **Step 3: `pnpm typecheck` y `pnpm build`** → Expected: verdes.
- [ ] **Step 4: Verificar navegando en local** (CLAUDE.md §41, shell vanilla `localhost:8080` + backend local): cancelar un turno eligiendo cada causa y ver la causa en la base; «Confirmó» cambia la marca; un desistido creado por SQL se ve «Desistido» en Turnos y en Vecino 360; cancelar una reserva desde Entradas pide la causa. Navegar por los tabs, no por URL directa.
- [ ] **Step 5: Commit** `feat(turnos-web): cancelar con causa, confirmar y marca de confirmación`

---

### Task 6: Portal del vecino (`zaris-vecinos`)

**Files:**
- Modify: `zaris-vecinos/src/lib/turnos.ts`, `lib/entradas.ts` (tipos, `confirmarTurno`, `confirmarEntrada`, etiquetas «Desistido»)
- Modify: `zaris-vecinos/src/pages/MisTurnosPage.tsx`, `MisEntradasPage.tsx`
- Create: `zaris-vecinos/src/pages/ConfirmarPage.tsx` (+ ruta pública en `src/App.tsx`: `/confirmar/turno/:token` y `/confirmar/entrada/:token`, fuera de `RutaProtegida` y de `SoloInvitado`)
- Create: `zaris-vecinos/src/lib/confirmacion.ts` (GET y POST a las rutas públicas por código, sin token de sesión)

**Interfaces:**
- Consumes: Task 3 (rutas del portal y públicas; campos `confirmado_en`, `vence_confirmacion`, `causa_cancelacion`).
- Produces:
  - Mis turnos / Mis entradas: en lo vigente con `vence_confirmacion` → recuadro «Confirmalo antes del {día} a las {hora}» con «Confirmo» y «No voy a ir» (este último abre la misma confirmación inline que hoy cancelar). Confirmado → «Confirmado». `cancelado` + `sin_confirmar` → estado «Desistido».
  - `ConfirmarPage`: muestra qué/cuándo/dónde (el boceto de la spec §8.2) y dos botones; NUNCA actúa al cargar (Review Focus 1). Estados: confirmado («Listo, te esperamos»), cancelado por el vecino, ya confirmado, ya cancelado/desistido, ya pasó, código inválido → mensaje propio + link a «Mis turnos»/«Mis entradas» (o al inicio de sesión si no hay sesión).

- [ ] **Step 1: `pnpm typecheck`** con los tipos nuevos → Expected: errores en los consumidores.
- [ ] **Step 2: Implementar.**
- [ ] **Step 3: `pnpm typecheck` y `pnpm build`** → Expected: verdes.
- [ ] **Step 4: Verificar navegando en local** (`localhost:5174` contra el backend local, vecino 3): turno con pedido → confirmar desde Mis turnos; otro → «No voy a ir»; abrir `/confirmar/turno/<token>` sin sesión (ventana nueva) → los dos botones funcionan y la recarga no actúa; token inventado → mensaje de código inválido; 390 px y 1280 px.
- [ ] **Step 5: Commit en `zaris-vecinos`** `feat(turnos): confirmar o cancelar desde la app y desde el correo`

---

### Task 7: Datos de demostración

**Files:**
- Modify: `backend/app/services/demo_atencion.py` (`_desenlace ~362`, generación de reservas `~800`, `avanzar_pendientes_atencion ~885`)
- Create: `backend/tools_demo_confirmacion_backfill.py` o una función `completar_confirmacion_demo(db, id_municipio, aplicar: bool) -> dict` en `demo_atencion.py` expuesta como `modo` del `POST /api/v1/demo/poblar` existente (elegir lo que siga el patrón de `cerrar_atraso`, con dry-run)
- Test: `backend/smoke_demo_atencion*.py` existente si lo hay; si no, sección en `smoke_confirmacion_turnos.py`

**Interfaces:**
- Consumes: Task 1 (columnas).
- Produces: proporciones (decisión de Claude, creíbles y estables por semilla): de los turnos cancelados, 55 % `vecino`, 25 % `municipio`, 20 % `sin_confirmar`; de los vigentes/cumplidos con alta > 48 h antes, `confirmacion_pedida_en = inicio − 48 h` y `confirmado_en` entre el pedido y el vencimiento en el 85 %; los `sin_confirmar` tienen `cancelado_en = inicio − 24 h`. Mismo criterio en reservas. Sin correos ni avisos (escritura directa).

- [ ] **Step 1: Test** — generar 7 días en local con semilla fija → hay filas de cada causa; ningún `sin_confirmar` tiene `confirmado_en`; `ciudadano_aviso` no crece.
- [ ] **Step 2: Ver fallar.** **Step 3: Implementar** generador + pasada única (dry-run por defecto, solo filas del usuario del generador). **Step 4: Correr test y la pasada en local con dry-run y después aplicada; verificar conteos por SQL.**
- [ ] **Step 5: Commit** `feat(demo): confirmaciones, desistimientos y causas en los datos de atención`

---

### Task 8: Publicación y verificación en prod

**Files:**
- Modify: `ESTADO.md` (zge y vecinos), skill `.claude/skills/modulo-turnos-entradas/SKILL.md` (reglas: servicio único, causas, motivo interno, proceso), `planes/PLAN_AVISOS_TURNOS_ENTRADAS.md` (nota: recordatorio solo a confirmados)

- [ ] **Step 1: Mig 149 en prod por MCP** (`apply_migration`) y verificación independiente (`information_schema`, `pg_constraint`, `pg_indexes`). Expected: igual que local.
- [ ] **Step 2: 149b en prod** (con su backup) y conteo por causa.
- [ ] **Step 3: Push `zaris-zge`** → `/api/health` trae el commit; `/openapi.json` trae `/api/v1/turnos/{id_turno}/confirmar` y `/api/v1/turnos/publico/turno/{token_turno}/confirmar`.
- [ ] **Step 4: Push `zaris-vecinos`** → el bundle de `vecinos.zaris.com.ar` incluye la ruta `/confirmar/`.
- [ ] **Step 5: Pasada demo en prod** (dry-run, después aplicada) por el endpoint de demo; verificar por SQL que hay causas y confirmaciones en la historia.
- [ ] **Step 6: Disparar el workflow a mano** (`gh workflow run recordatorios.yml`) → resumen por municipio sin errores; verificar después que corre cada 30 min.
- [ ] **Step 7: Recorrido en prod** que se pueda hacer sin clave de prod: página `/confirmar/turno/<token-inventado>` → mensaje de código inválido. El recorrido con cuentas reales se lo pide a César (lista de arranque).
- [ ] **Step 8: Commit de docs** `docs: confirmación de turnos y entradas en prod`
