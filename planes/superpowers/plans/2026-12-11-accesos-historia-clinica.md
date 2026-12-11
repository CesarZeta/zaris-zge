# Accesos a historias clínicas — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** pestaña de solo lectura en Usuarios con los accesos a historias clínicas del municipio, solo para el administrador.

**Architecture:** endpoint `GET /api/v1/auditoria/accesos-historia-clinica` en `routes/auditoria_super.py` (mismo patrón que `/accesos-super`), vista React `AccesosHistoriaClinicaView` en el módulo Usuarios.

**Tech Stack:** FastAPI + SQLAlchemy async (SQL crudo), React 19 + react-query.

**Spec:** `planes/superpowers/specs/2026-12-11-accesos-historia-clinica-design.md`

## Global Constraints

- Solo nivel efectivo 1 (`require_admin`); niveles 2-5 → 403.
- Siempre `h.id_municipio = :mun` con `municipio_actual`; el LEFT JOIN a `ciudadanos` también filtra por municipio.
- Fechas `desde`/`hasta` = día local con `m.zona_horaria`, inclusive.
- `resultado` ∈ `ok|denegado|inexistente` (422 fuera de lista); `orden` ∈ `fecha|usuario|paciente|resultado` por `clausula_orden` (422 fuera de lista); `limit` 1-200 default 100; `offset` ≤ 1.000.000; `id_usuario`/`id_ciudadano` 1..2_147_483_647.
- `X-Total-Count` + `Access-Control-Expose-Headers`.
- No devuelve contenido clínico. Leer este registro no se registra.
- Textos con acentos; tokens del DS; búsqueda diferida y orden por columnas (CLAUDE.md §23).

## Review Focus

- Un acceso a un id de ciudadano inexistente (resultado `inexistente`) aparece con `paciente = null` → la UI dice «Paciente inexistente (#id)». Test en Tarea 1.
- Un ciudadano de OTRO municipio con el mismo id no aporta nombre. Test en Tarea 1 (acceso de otro municipio invisible).
- La fila del super administrador (`motivo = 'super_admin'`) → la UI lo nombra y remite al otro registro. Test en Tarea 1 (el campo `motivo` viaja).
- Un administrador de otro municipio no ve los accesos de este. Test en Tarea 1.
- `desde > hasta` devuelve vacío sin error (no se valida). Test en Tarea 1.

---

### Task 1: Endpoint de lectura

**Files:**
- Modify: `backend/app/api/routes/auditoria_super.py`
- Test: `backend/smoke_accesos_hc.py` (nuevo, in-process, SOLO local)

**Interfaces:**
- Produces: `GET /api/v1/auditoria/accesos-historia-clinica` → `list[AccesoHistoriaClinicaOut]` con `id_historia_clinica_acceso: int`, `fecha_hora: str` (ISO UTC «Z»), `id_usuario: int`, `usuario: str|None`, `id_ciudadano: int`, `paciente: str|None` («Apellido, Nombre»), `documento: str|None`, `origen`, `contexto`, `resultado`, `motivo: str`, `n_registros: int|None`, `ip: str|None`, `user_agent: str|None`.

- [ ] **Step 1: smoke con los casos** — prepara como dueño de la base (`SesionSistema`) 4 filas en `historia_clinica_acceso` del municipio 1 (ok de un ciudadano existente; denegado; inexistente con id 2_000_000_000; super_admin) y 1 del municipio de prueba C; casos: admin del municipio 1 → 200 con las 4 y `X-Total-Count`, nombre y documento del paciente, `paciente` None en el inexistente; filtro por `resultado`, por `id_usuario`, por `id_ciudadano`, por fecha (hoy local → las 4; `desde > hasta` → 0); orden `paciente`; `resultado=basura` y `orden=basura` → 422; nivel 2 → 403; admin del municipio C → no ve las del 1; sin token → 401. Las filas se insertan con `id_usuario` de cuentas existentes y se identifican por `user_agent = 'smoke-accesos-hc'` (append-only: no se borran; los asserts filtran por ese user_agent con `id_usuario`/`id_ciudadano`).
- [ ] **Step 2: correrlo** — `python smoke_accesos_hc.py` → falla con 404 en la ruta.
- [ ] **Step 3: implementar** el handler `listar_accesos_historia_clinica` con la conexión `get_db_sistema` (como el registro del super: el filtro por municipio va en el SQL), `_ORDEN_HC = {"fecha": "h.fecha_hora", "usuario": "u.nombre", "paciente": "c.apellido", "resultado": "h.resultado"}`, desempate `h.id_historia_clinica_acceso`, por defecto la más nueva primero.
- [ ] **Step 4: smoke en verde** con `DB_BARRERA` en `true` y en `false`; `pyflakes` sin nombres indefinidos.
- [ ] **Step 5: commit.**

### Task 2: Pestaña en Usuarios

**Files:**
- Create: `web-app/src/modules/usuarios/views/AccesosHistoriaClinicaView.tsx`
- Modify: `web-app/src/modules/usuarios/index.tsx` (ruta `accesos-historia-clinica`), `web-app/src/modules/usuarios/UsuariosLayout.tsx` (TABS)

**Interfaces:**
- Consumes: el endpoint de la Tarea 1.

- [ ] **Step 1: vista** calcada de `AccesosSuperView` (búsqueda diferida, `ThOrden`, tope 200 con aviso): filtros desde, hasta, resultado, usuario (`EntitySelect` de Trámites contra `/api/v1/buc/usuarios/buscar`, `id_usuario`/`nombre`) y paciente (`CiudadanoSearch` de Agenda con `permitirNuevo={false}` y botón para quitarlo). Columnas: fecha y hora · usuario · paciente (o «Paciente inexistente (#id)») · documento · dónde (`turno` Detalle de turno, `guardia` Guardia, `mesa` Mesa del día, `consulta` Consultas, `otro` Otro) · resultado (`ok` Vio la historia, `denegado` Acceso denegado, `inexistente` Paciente inexistente) + motivo en palabras debajo · registros · PDF si `origen='export'` · IP con `user_agent` en `title`. Fila `motivo='super_admin'`: «Super administrador — el motivo declarado está en Registro del super administrador».
- [ ] **Step 2: `pnpm typecheck`** en verde.
- [ ] **Step 3: verificación en el navegador** (local, `localhost:5173` con el backend local): entrar a Usuarios por el menú, abrir la pestaña con un clic, Buscar sin filtros, filtrar por resultado y por paciente, ordenar por paciente, y ver que un nivel 2 no tiene la pestaña ni los datos.
- [ ] **Step 4: commit**, push y verificación de `commit` en `/api/health` y `version.json`.
