# Historial de Migraciones en Prod (Supabase) — ZARIS

> **Archivo de referencia histórica.** Extraído de CLAUDE.md §21 el 2026-05-26 para aligerar el documento de reglas. Contiene la bitácora detallada de cada migración aplicada (qué hace, cuándo se aplicó, snapshots de backup). **No es fuente de verdad** — antes de codear algo schema-dependent, verificar el estado real con `execute_sql` (regla §24 de CLAUDE.md). La doc puede quedar atrás.
>
> CLAUDE.md §21 mantiene solo el resumen vigente + el puntero a este archivo.

---

Las siguientes tablas ya existen en Supabase prod y **no deben re-crearse**:

| Tabla | Migración | Notas |
|---|---|---|
| `reclamos` | 20 | Trigger `trg_nro_reclamo` → `REC-YYYY-XXXXXX` |
| `reclamo_historial` | 20 | FK a `reclamos` |
| `tipo_reclamo` | 20 | Columna `audit` agregada en migración 21 |
| `estado_reclamo` | manual | Estados válidos del flujo de reclamos |
| `ordenes_trabajo` | pre-existente | Trigger `trg_nro_ot` → `OT-YYYY-XXXXXX` |
| `estado_ot` | pre-existente | Seeds **aplicados 2026-05-12 via MCP** (la tabla estaba vacía en prod, el endpoint `/reclamos/{id}/cancelar` lo cazó al fallar buscando `'Cancelada'`). 5 estados: En gestión, En espera, Pendiente, Terminada, Cancelada. Idempotente con `ON CONFLICT (nombre) DO NOTHING`. |
| `equipo_agentes` | pre-existente | Reemplaza `equipo_usuarios` en lógica de OTs |
| `configuracion_general` | pre-existente | Seeds: `auditor_misma_subarea_permitido`, `ot_pendiente_dias_vencimiento` |

**Estados de reclamos en prod** fueron migrados en 2026-05-04:
- `Ingresado` → `Sin asignar`
- `En revisión` → `En gestión`
- `Cerrado` → `Resuelto`
- `Rechazado` → `Cancelado`

CHECK constraint activo: `ck_reclamo_estado` con valores `('Sin asignar','En gestión','En espera','En auditoría','Resuelto','Cancelado')`.

### Drift no-migración: `ciudadanos.latitud/longitud` + `empresas.latitud/longitud`

**Verificado prod + local 2026-05-15.** Las 4 columnas existen como `NUMERIC(10,7) NULL` en ambos entornos, **sin migración formal numerada**. Probable cambio manual viejo (mismo origen que `agentes.es_auditor` — caso documentado en §24). Los modelos SQLAlchemy `Ciudadano`/`Empresa` ya las exponían; los schemas Pydantic `*Out` también. Lo que faltaba al 2026-05-15 era declararlas en `CiudadanoBase`/`Update` + `EmpresaBase`/`Update` para aceptarlas en POST/PUT — agregado en commit `8890a74` junto a la normalización OSM (ver §22).

**Implicación:** si una sesión futura pide "agregar lat/lon a ciudadanos/empresas", la respuesta es verificar con `execute_sql` y solo tocar schemas Pydantic + frontend. NO redactar `ADD COLUMN`. Ver memoria [[reference_buc_lat_lon_columnas_existentes]].

### Migración 22 — Geolocalización + Activos + Adjuntos (`backend/migrations/22_geo_activos_adjuntos.sql`)

**Aplicada en prod Supabase y en local (zaris_dev) al 2026-05-09.** Datos seedeados en prod: 24 provincias, 102 partidos, 352 localidades, 5 tipos_activo, 1000 activos. Incluye:

- Crea `provincias`, `partidos`, `localidades`.
- Crea `tipos_activo`, `activos`.
- Crea `reclamo_adjuntos`.
- Agrega a `reclamos`: `id_estado_fk` (FK → `estado_reclamo.id_estado_reclamo`), `direccion`, `latitud`, `longitud`, `id_localidad`, `id_activo`, `canal_origen`, `fuente_geolocalizacion`, `fecha_cierre`, `fecha_primer_asignacion`, `sla_vencimiento`.
- Trigger `trg_sla_reclamo`: calcula `sla_vencimiento = fecha_alta + tipo_reclamo.sla_dias` al INSERT.
- La columna `estado` (VARCHAR) se mantiene transicional para compatibilidad — deprecada cuando frontend y endpoints migren 100% a `id_estado_fk`.

### Migración 23 — Reasignación de subáreas a sus áreas correctas (`backend/migrations/23_reasignar_subareas_a_areas.sql`)

**Aplicada en prod y local al 2026-05-09.** Resuelve inconsistencia entre `tipo_reclamo.id_area` y `subarea.id_area` reasignando subáreas mal ubicadas (10 subáreas operativas que estaban bajo "Gobierno" pasan a "Servicios Públicos"; 2 a Planeamiento; 1 a Tránsito). 35/35 subáreas activas alineadas con la moda de tipos. Snapshot pre-update en `_backup_subarea_2026_05_09`.

### Migración 27 — Drop `tipo_reclamo.id_area` (`backend/migrations/27_drop_tipo_reclamo_id_area.sql`)

**Aplicada en local y prod al 2026-05-10.** Elimina la columna redundante `tipo_reclamo.id_area` (y su índice `idx_tipo_reclamo_area`). Desde mig 24 la fuente única del área de un tipo es `subarea.id_area` vía `tr.id_subarea → s.id_area`; mantener la columna espejo obligaba a doble escritura y abría la puerta a inconsistencias (123/282 filas divergentes antes de mig 23-24). Backend (`reclamos.py`, `ordenes_trabajo.py`) ya consultaba exclusivamente vía JOIN con `subarea`; `admin_tablas.py` quitó `id_area` de los `cols` editables de `tipo_reclamo`. Sin vistas ni triggers dependientes.

> **Quirk derivado** (cazado 2026-05-19): `reclamos.id_area` y `reclamos.id_subarea` **siguen existiendo** en la tabla con NULL para filas viejas. Cualquier filtro `WHERE r.id_area = :x` o `WHERE r.id_subarea = :x` deja invisibles los reclamos legacy. Usar siempre `s.id_area` / `tr.id_subarea` (derivados via JOIN). Aplica también a SELECTs/JOINs (ya cubierto en sesiones previas) y a filtros WHERE (este caso). Ver memoria [[feedback_filtros_legacy_post_mig27]].

### Migraciones 30-37 — Módulo Agenda (sub-fase 1.A + autoservicio)

**Aplicadas en local y prod al 2026-05-12.** Estado final del módulo Agenda en prod:

- **Mig 30** (`30_agenda_municipios_y_tipo_reclamo.sql`): crea `municipios` (seed: 1 fila) + ALTER `tipo_reclamo` agregando `duracion_estimada_min INTEGER DEFAULT 60` y `asignacion_a VARCHAR(10) DEFAULT 'agente'` con CHECK `('agente','equipo')`. La parte 1 (CREATE TABLE) se aplicó en el E2E del 2026-05-12; la parte 2 (ALTER tipo_reclamo) quedó pendiente hasta esta sesión, fixed via `30_part2_alter_tipo_reclamo`.
- **Mig 31** (`31_agenda_catalogos.sql`): `estado_evento` (3 seeds: activo/finalizado/cancelado) + `estado_reserva` (3 seeds: reservada/asistio/cancelada).
- **Mig 32** (`32_agenda_eventos_y_reservas.sql`): `eventos` + `evento_encargados` + `evento_reservas`.
- **Mig 33** (`33_agenda_ocupaciones.sql`): `ocupaciones` con CHECK de consistencia tipo↔FK.
- **Mig 34** (`34_agenda_auditoria_y_conflictos.sql`): `conflictos_log` + `agenda_audit_log`.
- **Mig 35** (`35_agenda_autoservicio_tokens.sql`): `eventos.token_publico` + `evento_reservas.token_reserva` (UUID con índices únicos parciales WHERE NOT NULL) + backfill via `gen_random_uuid()`. Requiere `pgcrypto` (creada en la misma mig).
- **Mig 36** (`36_agenda_activo_defaults.sql`): `ALTER COLUMN activo SET DEFAULT TRUE` en las 7 tablas Agenda con esa columna (el E2E descubrió el drift).
- **Mig 37** (`37_agenda_defaults_y_notnull_completos.sql`): cierra el resto del drift de defaults + NOT NULL. Sincroniza ~13 defaults (`id_municipio=1` en 8 tablas, `resuelto=FALSE`, `capacidad_ciudadanos=1`, `cantidad_encargados=0`, `tipo_qr='ninguno'`, `admite_autoservicio=FALSE`) y ~18 `SET NOT NULL` en timestamps con `DEFAULT NOW()`. Verificado pre-aplicación: 0 NULLs en columnas afectadas, no requiere backfill.

**Snapshot pre-mig 30 (parte 2)** en `_backup_tipo_reclamo_2026_05_12_premig30` (282 filas).

**Smoke post-aplicación** (`/api/v1/agenda/calendario`, `/mes`, `/conflictos`, `/eventos/{id}`): 4/4 → HTTP 200 contra Railway. Endpoints públicos `/agenda/publico/*`: 4/4 OK (404/422 según corresponde sin auth).

**Catálogos seedeados en prod:** municipios=1, estado_evento=3, estado_reserva=3. Sin eventos productivos (1 residual del E2E con `activo=false`).

### Migraciones 40-43 — Agenda sub-fase B1: Espacios + Disponibilidad multi-rango

**Aplicadas en local y prod al 2026-05-13.** Habilitan los tres tipos de recurso (`agente`, `equipo`, `espacio`) y horarios laborales multi-rango con turnos rotativos. Detalle:

- **Mig 40** (`40_agenda_espacios.sql`): crea `espacios_agenda` (estándar §10 completo, con `atendido BOOLEAN DEFAULT TRUE`, `capacidad_personas`, `direccion`, `id_subarea`) + N:M `espacio_agentes` (con UNIQUE `(id_espacio, id_agente)`). Catálogo separado de `lugares_atencion` legacy a propósito (ese legacy no tiene shape §10 y no es 1:1 con espacios de agenda — ver decisión 2026-05-13).
- **Mig 41** (`41_agenda_disponibilidad_recurso.sql`): crea `disponibilidad_recurso` (multi-rango — múltiples filas por recurso permiten turnos rotativos). Columnas clave: `tipo_recurso ∈ {agente,equipo,espacio}`, `id_recurso`, `dias_semana SMALLINT 0-127` (bitmask §27), `hora_inicio/hora_fin TIME`, `vigente_desde/vigente_hasta DATE` (opcionales, para rotaciones programadas), `etiqueta`. CHECK enforce: `hora_fin > hora_inicio` y `vigente_hasta >= vigente_desde`. Estándar §10 completo.
- **Mig 42** (`42_agenda_tipo_recurso_espacio.sql`): amplía CHECK `tipo_recurso` en `ocupaciones` (`ck_ocup_tipo_recurso`) y `evento_encargados` (`ck_evt_enc_tipo_recurso`) agregando `'espacio'`. Sin FK física (id_recurso es polimórfica; validación en backend).
- **Mig 43** (`43_agenda_eventos_id_espacio.sql`): agrega `eventos.id_espacio INTEGER REFERENCES espacios_agenda(id_espacio) ON DELETE SET NULL` (opcional — eventos itinerantes/virtuales no usan espacio).

Migraciones idempotentes (`CREATE TABLE IF NOT EXISTS`, `ADD COLUMN IF NOT EXISTS`, `DROP CONSTRAINT IF EXISTS`). No rompen compat: las tablas nuevas vienen vacías y el filtro `tipo_recurso` en endpoints existentes seguía aceptando `agente|equipo|todos` y ahora también acepta `espacio`.

### Migración 45 — Módulo Turnos (`backend/migrations/45_turnos.sql`)

**Aplicada en local y prod al 2026-05-14.** Crea el catálogo `tipo_servicio_turno` (estándar §10, con `duracion_min`, 3 seeds idempotentes) y la tabla transaccional `turnos` (estándar §10, FKs a `ciudadanos`/`agentes`/`tipo_servicio_turno`, `estado` CHECK `reservado|cumplido|cancelado`, `id_ocupacion` → fila espejo en `ocupaciones`). Idempotente (`CREATE TABLE IF NOT EXISTS`). Ver §33 para el modelo del módulo. **Ojo:** la tabla legacy `turnos` que mig 39 dropeó NO es esta — son tablas distintas que comparten nombre.

### Migración 46 — Turnos autoservicio (`backend/migrations/46_turnos_autoservicio.sql`)

**Aplicada en local y prod al 2026-05-14.** Agrega `turnos.token_turno UUID` (no enumerable, único, default `gen_random_uuid()`, backfill de filas existentes — habilita que el ciudadano consulte/cancele su turno sin JWT) y `turnos.origen VARCHAR(15)` CHECK `backoffice|autoservicio` default `backoffice`. Requiere `pgcrypto` (ya creada en mig 35). Idempotente. Ver §33 sección "Turnos autoservicio".

### Migración 38 — Permisos por módulo (`backend/migrations/38_permisos_por_modulo.sql`)

**Aplicada en local y prod al 2026-05-12.** Crea `modulos` (8 seeds iniciales: reclamos, padrones, ot_*, turnos, usuarios, admin_tablas con `min_nivel_acceso` segmentado) + `usuario_modulos` (overrides). Ambas con estándar §10 completo. CHECK `min_nivel_acceso BETWEEN 1 AND 4`. UNIQUE `(id_usuario, modulo_codigo)` en overrides. Ver §30 para el detalle del modelo y los endpoints. **Mig 44 (2026-05-14)** separó `turnos` en `agenda`/`turnos`/`entradas` → catálogo actual 10 módulos.

### Migración 26 — Cleanup de áreas duplicadas con/sin tilde (`backend/migrations/26_cleanup_areas_duplicadas.sql`)

**Aplicada en local y prod al 2026-05-10.** Consolida 15 pares de áreas duplicadas (una con tildes, otra sin) eligiendo dinámicamente como canónico el de cada par con más referencias entrantes (`subarea + tipo_reclamo + reclamos + lugares_atencion`); en empate, el activo; en empate, el id menor. Re-routea las FKs entrantes y soft-deletea los duplicados. Si **ambos** estaban inactivos en el grupo, no reactiva nada (área histórica sin uso).

Resultado prod: 19 reclamos legacy de "Servicios Públicos" sin tilde (id=9, ya inactiva) reasignados al canónico "Secretaría de Servicios Públicos" (id=22), que ahora suma 19 reclamos + 49 subáreas + 184 tipos. Las 5 áreas activas finales son: Gobierno (1), Planeamiento con tilde (6 — renombrada 2026-05-15), Servicios Públicos con tilde (22), Seguridad con tilde (28), Tránsito con tilde (36). Snapshot pre-update en `_backup_area_2026_05_10` en ambos entornos.

**Operación por nombre normalizado, NO por ID hardcodeado** — los IDs canónicos difieren entre local y prod (local elige los sin-tilde porque eran los activos, prod elige una mezcla); la función `_ascii_fold(text)` se crea on-the-fly y se borra al final. Idempotente.

> Nota: `area.id_area=6` renombrada con tildes a "Secretaría de Planeamiento y Obras Públicas" en local y prod el 2026-05-15. Deuda cerrada.

### Migración 25 — `reclamos.id_empresa` (`backend/migrations/25_reclamos_id_empresa.sql`)

**Aplicada en local y prod al 2026-05-10.** Agrega `id_empresa INTEGER NULL REFERENCES empresas(id_empresa) ON DELETE SET NULL` en `reclamos` (1:1, opcional). El backend valida en POST/subreclamo que el ciudadano represente a la empresa via `ciudadano_empresa.activo=TRUE`; si no, 422. El subreclamo hereda `id_empresa` del padre por defecto (override permitido). El GET detalle hace JOIN con `empresas` y devuelve `empresa_nombre` y `empresa_cuit`. La N:M `ciudadano_empresa` (con `id_tipo_representacion`) sigue siendo la única fuente de verdad de qué empresas representa cada ciudadano — esta columna en `reclamos` solo guarda el "a nombre de quién" del reclamo puntual.

### Migración 24 — Re-seed de subarea + tipo_reclamo desde CSVs (`backend/migrations/24_reseed_subareas_tipos_desde_csv.sql` + `backend/seed_subareas_tipos_csv.py`)

**Aplicada en prod y local al 2026-05-09.** Re-seed completo desde `Tablas Iniciales/subarea.csv` (40) y `tipo_reclamo.csv` (288), más 9 subáreas inferidas como huérfanas. Resultado prod:

| Área canónica | id_area prod | Subáreas | Tipos |
|---|---|---|---|
| Secretaría de Servicios Públicos | 22 | 33 | 184 |
| Gobierno | 1 | 6 | 54 |
| Secretaría de Planeamiento y Obras Públicas | 6 | 5 | 27 |
| Subsecretaría de Tránsito | 36 | 4 | 16 |
| Secretaría de Seguridad | 28 | 1 | 1 |
| **Total** | — | **49** | **282** |

Áreas resueltas por heurística por keyword (ver `seed_subareas_tipos_csv.py`). Áreas huérfanas (sin subáreas activas) soft-deleted automáticamente. Snapshot pre-update en `_backup_pre_reseed_2026_05_09`.

> **Importante**: cualquier nueva sesión que toque estas tablas debe verificar el estado actual con `execute_sql` antes de aplicar cambios — esta sección puede quedar desactualizada (CLAUDE.md §24 lo formaliza).

### Migraciones 52-53 — Auth público de ciudadanos (App Vecinos Etapa 0)

**Aplicadas en local y prod al 2026-05-19.** Detalle en §38.

- **Mig 52** (`52_configuracion_municipio_branding.sql`): agrega 3 claves a `configuracion_general` (`municipio_descripcion`, `municipio_color_primary`, `municipio_color_accent`). Idempotente (`INSERT ON CONFLICT DO NOTHING`). Las 3 quedan vacías esperando carga desde el panel admin.
- **Mig 53** (`53_ciudadano_credencial_y_canales.sql`): agrega `ciudadanos.estado_validacion` (CHECK `auto_registrado|vinculado_pendiente|verificado`, default `auto_registrado`) + 3 tablas nuevas: `ciudadano_credencial` (1:1 con ciudadanos, password + tokens activación/recovery + lockout), `ciudadano_canal_preferido` (1:1, flags multi-canal), `ciudadano_push_subscription` (placeholder Web Push). Las 3 con estándar §10. Idempotente.

> **Nota sobre numeración mig 51**: hay dos archivos `51_*.sql` en `backend/migrations/` (`51_notificaciones.sql` y `51_tramites_tipo_dato_direccion.sql`). Ambos están aplicados en local y prod al 2026-05-19. La numeración duplicada es deuda cosmética; cualquier mig nueva debe usar 55+.

### Migración 54 — Adjuntos de OT (`backend/migrations/54_ot_adjuntos.sql`)

**Aplicada en local y prod al 2026-05-20.** Crea `ot_adjuntos` (estándar §10, FK `id_ot` → `ordenes_trabajo(id_ot) ON DELETE CASCADE`, índice `idx_ot_adjuntos_ot`). Espejo de `reclamo_adjuntos`. Cierra el hallazgo QA Royman #4 (adjuntos en OT diferido en commit `2110263`). Idempotente (`CREATE TABLE IF NOT EXISTS`). Ver §34 sección "Adjuntos de OT".

### Migración 55 — usuarios.id_subarea + es_externo (`backend/migrations/55_usuarios_subarea_externo.sql`)

**Aplicada en local y prod al 2026-05-22.** Agrega `usuarios.id_subarea INTEGER` (FK lógica → `subarea.id_subarea`, sin FK física, índice `idx_usuarios_subarea`) y `usuarios.es_externo BOOLEAN NOT NULL DEFAULT FALSE`. Idempotente (`ADD COLUMN IF NOT EXISTS`).

- **Subárea obligatoria salvo `es_externo`**: lo enforce el backend (`schemas/buc.py` model_validator en Create/Update) y el form, NO un NOT NULL en DB (los externos van con `id_subarea=NULL`). Habilita la regla de cierre directo de reclamo (ver §18).
- **Backfill random** (en la misma sesión, local + prod): se asignó subárea random a los 84 agentes sin subárea y a los usuarios no-externos sin subárea, vía `(abs(hashtext(pk::text)) % total_subareas) + 1` sobre `subarea WHERE activo`. Determinístico/reproducible. 0 filas quedaron sin subárea.
- **`usuarios` NO tiene `id_tipo_usuario`** — el `TABLE_CONFIG` y `SCHEMAS` de admin_tablas lo referenciaban (drift histórico que rompía el UPDATE de usuario); removido en esta sesión. La columna de pertenencia es `id_subarea` + `es_externo`.

### Migración 56 — tipo_tramite.es_sistema (`backend/migrations/56_tipo_tramite_es_sistema.sql`)

**Aplicada en local y prod al 2026-05-22.** Agrega `tipo_tramite.es_sistema BOOLEAN NOT NULL DEFAULT FALSE` para distinguir tipos precargados por seed (`TRUE`) de tipos custom creados por usuario desde el editor admin (`FALSE`). Backfill por **código** (no por id — regla §24) de los 9 tipos del seed original. `seed_tramites.py` ahora inserta `es_sistema=TRUE`. Idempotente. Ver §35 sección "Listado admin de tipos". **Ojo:** `tipo_tramite` (catálogo) NO tiene `id_usuario_alta` — la mig 50 sumó auditoría de usuario solo a las tablas de instancias; por eso se usa `es_sistema` y no `id_usuario_alta IS NULL` para distinguir origen. Ver memoria [[reference_tipo_tramite_sin_usuario_alta]].

### Migración 59 — Trigger de numeración de OT (`backend/migrations/59_ot_nro_trigger.sql`)

**Aplicada en local y prod al 2026-05-25.** Crea `fn_generar_nro_ot()` + trigger `trg_nro_ot` BEFORE INSERT en `ordenes_trabajo` (espejo de `fn_generar_nro_reclamo`) y backfillea las filas con `nro_ot` NULL. **El trigger NO existía en prod** pese a estar documentado en §18 — toda OT creada vía API salía sin número (el backend solo devolvía un fallback `OT-{id}` que no persistía). Idempotente. Ver [[feedback_verificar_trigger_existe_no_confiar_doc]].

### Migración 60 — Toggle anti-fatiga de encuestas (`backend/migrations/60_encuestas_antifatiga_toggle.sql`)

**Aplicada en local y prod al 2026-05-25.** Seed de la clave `encuestas_antifatiga_activo` (boolean, default `'true'`) en `configuracion_general`. Hasta entonces la regla anti-fatiga (no reenviar encuesta al mismo ciudadano/subárea dentro de 30 días) estaba hardcodeada. Ahora `encuestas_service.antifatiga_esta_activo(db)` la lee; `'false'` la desactiva (default seguro TRUE ante clave ausente/error). Editable desde Config → Sistema (§41). Idempotente.

### Migraciones 61-79 — resumen consolidado (bitácora movida desde CLAUDE.md §21 el 2026-06-10)

Las reglas vivas de cada una están en la sección del módulo correspondiente de CLAUDE.md; acá queda el registro histórico.

- **Mig 61** (2026-05-25): fila `modulos.encuestas` — sin ella el ítem del sidebar quedaba oculto para todos ([[feedback_modulo_react_necesita_fila_en_modulos]]).
- **Migs 62-64** (sesión 2026-05-26): 62 = `usuarios.fecha_ultimo_login` + tabla `usuario_login_log` (auditoría de accesos, append-only). 63 = `agentes.cuil`. 64 = índice UNIQUE parcial `agentes.id_usuario WHERE NOT NULL` (regla 1:1 agente↔usuario, §39).
- **Mig 65** (2026-05-26): fila `modulos.bi` (nombre "Datos", nivel 2) para el módulo BI §43.
- **Mig 66** (sesión 2026-05-27): `tramite.id_agente_actual` + CHECK `ck_tramite_destinatario` ampliado a 4 ramas (NULL/subarea/equipo/agente) — destinatario directo a un agente (§35).
- **Mig 67** (sesión 2026-05-27): `equipos.tipo_grupo` (`mesa_tramites`/`trabajo_reclamos`, default `mesa_tramites`) + CHECK `ck_equipo_subarea_reclamos` (subárea obligatoria solo si `trabajo_reclamos`) — mesa de entrada de trámites vs cuadrilla de reclamos (§15).
- **Mig 68** (sesión 2026-05-28): `tipo_tramite_transicion.tipo_accion` (aprobar/rechazar/derivar/avanzar/otro, default `avanzar`) + `.mensaje_iniciador` (TEXT) + `tipo_tramite_documento_requerido.cantidad_max_archivos` (SMALLINT 1-20, default 1) — editor de tipos, issues de Roy (§35).
- **Migs 69-70** (sesión 2026-05-28, Turnos/Disponibilidad §33): 69 = tabla `agente_novedad` (inasistencias/licencias/vacaciones; total o parcial por hora; resta disponibilidad efectiva) + clave `turnos_respeta_disponibilidad` (default `true`). 70 = `turnos.id_espacio` (FK espacios_agenda) + `id_agente` nullable + CHECK `ck_turnos_recurso` → turno polimórfico agente|espacio. **Incidente:** la 69 vía `apply_migration` falló a mitad en prod la 1ª vez (el INSERT a configuracion_general abortó la tx y revirtió el CREATE TABLE) → 500 en `/slots` hasta recrear `agente_novedad` ([[feedback_apply_migration_parcial_aborta_todo]]).
- **Mig 71** (sesión 2026-05-28, replanteo Turnos §33): renombró `tipo_servicio_turno` → `tipo_prestacion` (PK `id_tipo_prestacion`, FK en `turnos` renombrada) + `clase` (atencion/reserva_espacio) + `tipo_recurso` (agente/espacio) + `id_agente`/`id_espacio` (exactamente uno por CHECK `ck_tipo_prestacion_recurso` NOT VALID) + CHECK `ck_tipo_prestacion_reserva_espacio`. Solo DDL; seeds en `seed_turnos_demo.py`. Los CHECK NOT VALID igual se evalúan al UPDATE de filas viejas — el seed les asignó placeholder en el mismo UPDATE ([[feedback_check_not_valid_se_evalua_al_update]]). En prod se aplicó vía SQL directo por MCP (no hay `.env.prod`); prestaciones 4-7, 3 turnos demo recreados.
- **Mig 72** (sesión 2026-05-28, encuesta de turnos §42): `encuesta_envio.id_reclamo` deja de ser NOT NULL + FK `id_turno` + CHECK `ck_encuesta_envio_origen` (exactamente uno, NOT VALID) + índice parcial. El seed de la plantilla CSAT `tipo='turnos'` fue en `DO` block aparte del DDL (atomicidad); en prod DDL por `apply_migration` y seed por `execute_sql` separado.
- **Mig 73** (2026-05-31/06-01, visados de Trámites §35): `tipo_tramite_aprobacion_requerida` (catálogo versionado) + `tramite_aprobacion` (instancia) + valor `'aprobacion'` en el CHECK del ledger `tramite_movimiento`.
- **Mig 74** (sesión 2026-06-01, Fase 1 retención Trámites §35): `tramite.resultado` (`pendiente|aprobado|rechazado`, CHECK `ck_tramite_resultado`, default `'pendiente'`) + valor `'resultado'` en el CHECK del ledger.
- **Mig 75 + 75b** (sesión 2026-06-01, retención Trámites Fases 2-5 §35): `tipo_tramite.retencion_nunca_depurar` + `tramite.fecha_archivado`/`archivado_motivo` (CHECK `inactividad|manual`) + `tramite_documento.binario_purgado`/`fecha_purga_binario` + valores `'archivado_inactividad'`/`'purga_binario'` en el ledger + índices parciales. El seed de las 4 claves de config fue en `75b` SEPARADO del DDL (atomicidad). **DRIFT cazado:** prod tiene `configuracion_general.tipo` NOT NULL (`string|boolean|integer`) que local NO tiene — el `75b` arma el INSERT con o sin esa columna según exista ([[feedback_verificar_drift_completo_prod]]); en prod el seed fue por `execute_sql` con `tipo` explícito.
- **Mig 76** (sesión 2026-06-01, alta pública de vecinos §38): tabla `empresa_credencial` (1:1 con `empresas`, solo verificación de email — `token_verificacion`/`verificado`/`verificado_en`, SIN password) + índice parcial sobre el token. Local por psql, prod por `apply_migration`. El ciudadano reusa `ciudadano_credencial` (mig 53).
- **Migs 77-79** (2026-06-09, integridad de cuentas + alta vecino en 2 pasos): 77 = `usuarios.suspendido_motivo`/`fecha_suspension` (cron de integridad §39). 78 = `usuarios.debe_cambiar_password` (clave temporal + cambio forzado §39 Fase 3). 79 = `ciudadanos.ficha_completa` + `ciudadano_credencial.debe_cambiar_password` (alta del vecino en dos pasos §38/§39 Fase 4).

### Migraciones 133 y 133b — referencias que cruzaban de municipio (`backend/migrations/133_reapuntar_cruces_municipio.sql`, `133b_fk_cruces_municipio.sql`)

Cazado en la prueba de cierre de F4+F5 (2026-10-30), antes de cargar el primer reclamo del Municipio de Prueba. En prod nunca existieron las FK de `tipo_reclamo.id_subarea` y `subarea.id_area` (en local sí: drift viejo, por eso los smokes daban verde), y el clonador del alta reapunta solo columnas con FK. Resultado: el modelo (5) y el Municipio de Prueba (6) tenían sus 62 gestiones colgando de secretarías de San Andrés y sus 282 tipos de reclamo de gestiones de San Andrés (el Arbolado de San Andrés mostraba 21 tipos: 7 propios y 14 ajenos). Sin datos operativos afectados. **Aplicadas en local (sin cambios) y en prod el 2026-10-30, por MCP.** Backups `_backup_cruces_subarea_2026_10_30` y `_backup_cruces_tipo_reclamo_2026_10_30` (con RLS).
- **133 (datos):** reapunta por nombre a la fila del propio municipio; aborta si un cruce no tiene exactamente una equivalente o si queda alguno. Prod: 62 + 62 gestiones y 282 + 282 tipos, 0 cruces después.
- **133b (sin DROP):** FK simples (mismo nombre y acción que en local) y compuestas por municipio para `tipo_reclamo.id_subarea`, `subarea.id_area`, `agentes.id_cargo` y `equipos.id_subarea` (estas dos sin cruces, pero también faltaban). Probada en local en una transacción descartada: con las FK quitadas y dos cruces fabricados, los reapunta, recrea las 8 FK y la base rechaza un cruce nuevo.
- **Código:** el clonador reapunta `id_subarea`/`id_area` aunque no tengan FK (huérfanos en NULL), y el alta corre `contar_cruces` (`services/municipios/cruces.py`) y no se hace si queda alguna referencia a otro municipio (500). Smoke `test_cruces_municipio`.
- **Queda (menor):** otras FK difieren entre local y prod solo en la acción al borrar (en prod sin `ON DELETE`); no afecta al clonador.

### Migración 134 — gestiones guardadas dentro de los JSON de las transiciones de trámites (`backend/migrations/134_reapuntar_cruces_json_transiciones.sql`)

Cazado en la prueba de cierre de F4+F5 (2026-11-02): «Derivar a Espacios Verdes» del trámite POD-PRUE-2026-0001 respondió 500 porque `tipo_tramite_transicion.destino_automatico_jsonb` apuntaba a la gestión de San Andrés y la FK compuesta `fkm_tramite_id_subarea_actual_fkey` lo rechazó (sin fuga: la base frenó el cruce). El clonador copia los JSON tal cual y `contar_cruces` no los mira, así que el modelo (5) y el Municipio de Prueba (6) tenían 6 destinos automáticos y 7 «quién puede» (`quien_puede_jsonb.subareas`) con ids de 7 gestiones de San Andrés (68-74). **Aplicada en local y en prod el 2026-11-02, por MCP.** Backup `_backup_cruces_transicion_2026_11_02` (132 filas de los municipios 5 y 6, con RLS).
- **Solo datos:** reapunta por nombre a la gestión del propio municipio (también el `nombre` del destino); aborta si un cruce no tiene exactamente una equivalente o si al final queda alguna referencia a otro municipio (subárea, equipo o agente). Local: 4 municipios (modelo local y 3 de prueba), 28 destinos y 48 transiciones. Prod: 0 cruces después; San Andrés sin tocar.
- **El código quedó el 2026-11-06** (`352ef67`): el clonador reapunta las referencias dentro de JSON y `contar_cruces` las cuenta (`cruces.REFERENCIAS_JSON`).

### Migración 135 — las plantillas de encuestas no se vacían (`backend/migrations/135_encuestas_fuera_del_vaciado.sql`)

Cazado en la prueba de cierre de F4+F5 (2026-11-03): vaciar Maestros borraba `encuesta_plantilla`, `encuesta_pregunta` y `encuesta_opcion`, que no se pueden crear desde la aplicación (solo las copia el alta), y el municipio se quedaba sin encuestas para siempre. Decisión de César: siempre queda el modelo, y cada municipio lo cambiará si quiere (editor pendiente de diseño). **Aplicada en local y en prod el 2026-11-03, por MCP.**
- **Solo datos:** las tres tablas pasan al grupo `configuracion` de `municipio_tabla_clase`, que el vaciado no toca nunca. Re-aplicable; falla si alguna no está clasificada. Smoke `test_vaciado_conserva_encuestas`.

### Migración 136 — encuestas: todas las ramas en los cuatro circuitos (`backend/migrations/136_encuestas_todas_las_ramas.sql`)

Textos aprobados por César el 2026-11-03 (`planes/PLAN_MULTI_MUNICIPIO_F4_F5.md` → «Encuestas: textos aprobados»). Turnos no tenía preguntas para los neutrales y trámites y entradas no tenían ninguna rama, así que el insatisfecho no podía pedir contacto. **Aplicada en local y en prod el 2026-11-06, por MCP, después de publicar el código** (`016f22f`): con el código viejo, el aviso de un trámite habría dicho «Reserva de evento #None».
- **Solo datos, en el modelo y en San Andrés:** 32 preguntas y 114 opciones nuevas en prod (34 → 66 y 38 → 152). Los mismos valores de respuesta que reclamos en los cuatro circuitos; reclamos no cambia. El sí/no de turnos pasa del orden 3 al 4 porque «tiempo de espera» ocupa el 2. Lo ya respondido no se toca (prod: 2210 respuestas, 16 detalles y 4810 envíos, antes y después). Re-aplicable; falla si una plantilla no queda con sus preguntas (9 en turnos, 8 en trámites y entradas) y sus 19 opciones.
- **Los municipios de prueba de local no se tocan:** `smoke_aislamiento` deja plantillas recortadas a propósito. Los nuevos copian del modelo. Smoke `smoke_encuestas_circuitos.py`.

### Migración 137 — opciones de campos de trámites en el formato del validador (`backend/migrations/137_tramites_opciones_formato.sql`)

Cazado en la prueba de cierre de F4+F5 (2026-11-02). Seis campos `seleccion` por municipio guardaban `{"opciones": ["nativa", …]}`, herencia de `seed_tramites.py`: la pantalla los mostraba, pero `validar_campos_contra_tipo` rechazaba cualquier valor. Cinco son obligatorios, así que habilitación comercial, cartel publicitario, recurso administrativo e inspección bromatológica **no se podían iniciar** en San Andrés ni en un municipio clonado; los trámites existentes los creó el generador demo, que no pasa por ese validador. **Aplicada en local y en prod el 2026-11-06, por MCP.** Backup `_backup_tramite_campo_opciones_2026_11_06` (12 filas de los municipios 1 y 5, con RLS).
- **Solo datos, en todos los municipios:** pasa a `[{"valor", "etiqueta"}]`, el formato del builder. Los valores no cambian, y en prod ningún trámite quedó con un valor fuera de las opciones. La etiqueta es el valor con mayúscula y tildes; un valor sin etiqueta conocida hace fallar la migración. Re-aplicable. La semilla también quedó en el formato nuevo. Smoke `smoke_tramites_opciones.py`.

### Migración 138 — segunda barrera por municipio (`backend/migrations/138_barrera_municipio.sql`)

IT-01 F6.2 ([`planes/PLAN_MULTI_MUNICIPIO_F6_2.md`](planes/PLAN_MULTI_MUNICIPIO_F6_2.md)). **Aplicada en local y en prod el 2026-11-20** (corte de F6.3). En prod: César creó `zaris_app` en el SQL Editor (sin superusuario, sin BYPASSRLS) y la 138 la corrió él ahí mismo, porque el MCP la rechazó por los `DROP POLICY IF EXISTS`; por eso no figura en la lista de migraciones de Supabase. Verificado por MCP: 84 `barrera_municipio`, 19 `barrera_global`, 1 `barrera_parametros_globales`, ninguna tabla clasificada sin política ni sin permiso, ningún `_backup_*` visible para `zaris_app`. Exige que el usuario exista (si no, aborta).
- Permisos de `zaris_app` sobre las tablas clasificadas, secuencias y funciones (nada sobre `_backup_*`), y privilegios por defecto para las tablas nuevas.
- Políticas desde `municipio_tabla_clase`, solo `TO zaris_app`: `barrera_municipio` (catálogo, operativo, mixta y `usuarios`: `id_municipio` = `app.id_municipio`), `barrera_parametros_globales` (lectura de los globales de `configuracion_general`) y `barrera_global`. Sin la variable no se ve nada.
- Enciende RLS en cada tabla clasificada: en local muchas lo tenían apagado (en prod ya estaban todas encendidas).
- Mientras el backend entre como `postgres` no cambia nada. Smoke `smoke_barrera.py`.


### Migración 140 — nombre del tipo «Inscripción profesional» (`backend/migrations/140_tipo_tramite_nombre_mayuscula.sql`)

Solo datos. En San Andrés el tipo `inscripcion-profesional` se llamaba «inscripción Profesional», y desde la fase 1 lo ve el vecino en el portal: pasa a «Inscripción profesional». Toca solo el nombre exacto (re-aplicable). **Local (0 filas: el tipo no existe ahí) y prod (1 fila, verificada) el 2026-11-22, por MCP.**


### Migraciones 139 + 139b — trámites del vecino, fase 1 backend (`backend/migrations/139_tramites_vecino.sql`, `139b_tramites_vecino_datos.sql`)

Spec en [`planes/superpowers/specs/2026-11-21-tramites-vecino-design.md`](planes/superpowers/specs/2026-11-21-tramites-vecino-design.md). **Aplicadas en local y en prod el 2026-11-22.** En prod: la 139 la corrió César en el SQL Editor de Supabase (lleva `DROP NOT NULL` y `DROP CONSTRAINT`, que el MCP rechaza) y la 139b por MCP el mismo día. Verificado en prod: San Andrés con 6 tipos ofrecidos, el modelo con 5, y ningún tipo exige identidad validada.
- **139 (estructura):** `tramite.id_agente_iniciador`, `tramite_movimiento.id_agente` y `tramite_documento.id_agente_subio` admiten NULL; `tramite_movimiento.id_ciudadano_actor` y `tramite_documento.id_ciudadano_subio` (FK simple y compuesta) con CHECK de un solo actor; `tramite_documento.id_tramite_pedido`; `tipo_tramite.ofrecer_al_vecino` y `exige_identidad_validada`; tablas `ciudadano_identidad_validacion` (una activa por persona) y `tramite_pedido_iniciador` (un pedido abierto por trámite), clasificadas en `municipio_tabla_clase`, con RLS y política de la barrera; CHECK de movimientos y de avisos ampliados (`tramite_pedido`).
- **139b (datos):** marca `ofrecer_al_vecino` en los seis tipos por código (`aviso-obra`, `poda-arbol`, `inscripcion-profesional`, `exencion-tasas`, `permiso-espacio-publico`, `recurso-administrativo`), en todos los municipios que los tengan; no prende `exige_identidad_validada` en ninguno.
- Reglas vivas en la skill `modulo-tramites` → «Trámites del vecino» y contrato en `docs/contrato_api_publica.md` §12.

### Migraciones 161 y 162 — menores de IT-01 (`backend/migrations/161_redes_en_el_modelo.sql`, `162_email_unico_sin_municipio.sql`)

**Aplicadas en local y en prod el 2026-12-12, por MCP.** Detalle del repaso en `planes/PLAN_MULTI_MUNICIPIO.md` → «Menores diferidos».
- **161:** las 8 claves `municipio_red_*` vacías en el municipio modelo. La 158b las cargó solo en el base, y `smoke_alta_municipio.py` (`test_modelo`) exige que el modelo tenga todas las claves del base. Verificado en prod: 8 claves en el modelo, 0 faltantes.
- **162:** `uq_usuarios_email_sin_municipio` sobre `lower(email) WHERE id_municipio IS NULL`. La 129 había puesto solo el del username. Antes de crearlo: 0 emails repetidos en local y en prod.

### Migraciones 160 + 160b — ayuda de «Accesos a historias clínicas» (`backend/migrations/160_ayuda_accesos_hc_pantalla.sql`, `160b_ayuda_accesos_hc_contenido.sql`)

**Aplicadas en local y en prod el 2026-12-11, por MCP, antes del código.** Spec `planes/superpowers/specs/2026-12-11-accesos-historia-clinica-design.md`.
- **160:** rehace los CHECK de la ayuda (los de la 156b) con la pantalla del personal `bo_accesos_hc` al final. Antes de aplicarla se comparó la restricción de prod con la local: solo difería en esa pantalla.
- **160b:** dos preguntas de ZARIS para el administrador (`interno.usuarios.accesos_hc` y `…_resultado`) y la respuesta de `interno.turnos.historia_clinica` con dónde se ve el registro, solo si el texto era el original (md5 de prod con CRLF y de local con LF).

### Migración 159 — datos para la demostración: privacidad y violencia (`backend/migrations/159_demo_privacidad_violencia.sql`)

**Aplicada en local y en prod el 2026-12-11, por MCP.** Pedido de César: completar lo que faltaba con datos de demostración.
- Texto de ayuda de la opción `VIOLENCIA_FAMILIAR_GENERO` (catálogo de emergencias del vecino) en todos los municipios vigentes, el modelo incluido, solo donde estaba vacío: 911, línea 144 (violencia de género, gratuita, confidencial, 24 h) y línea 137 (violencia familiar y sexual). Son las líneas nacionales REALES, no ficticias: una persona en peligro puede llamar. El portal las vuelve tocables.
- Domicilio legal FICTICIO («Av. del Libertador 1000, San Andrés, Provincia de Buenos Aires») en una versión nueva del aviso de privacidad del municipio demo (prod: San Andrés, versión 3). El modelo conserva el corchete: lo completa cada municipio. Se reemplaza por el real en Configuración → Identidad.

### Migraciones 158 + 158b — redes sociales del municipio (`backend/migrations/158_ayuda_redes_municipio.sql`, `158b_redes_demo_san_andres.sql`)

**Aplicadas en local y en prod el 2026-12-11, por MCP.** Solo datos: las redes viven en `configuracion_general` (`municipio_red_<red>`), se cargan en Configuración → Identidad y las valida `services/redes.py` (https y dominio de cada red); `identidad-municipio` las publica y el portal las muestra en la tarjeta «Accedé a nuestras redes» del inicio.
- **158:** preguntas de ZARIS `vecino.portal.redes` (inicio) e `interno.configuracion.redes` (Identidad).
- **158b:** redes de DEMOSTRACIÓN (pedido de César: los datos que falten, ficticios) en el municipio de la dirección base en estado demo: San Andrés en prod, el 1 en local. Cuentas `sanandres.demo`, WhatsApp de relleno y el sitio de ZARIS. `ON CONFLICT DO NOTHING`.

### Migración 157 — CUIL y CUIT solo con dígitos (`backend/migrations/157_cuil_cuit_solo_digitos.sql`)

**Aplicada en local y en prod el 2026-12-11, por MCP** (sin cambios de código que dependan de ella). La API ya guardaba CUIL/CUIT sin guiones, pero `seed_ciudadanos_csv.py` y `seed_inicial.py` los habían cargado con guiones (corregidos el mismo día). Los controles de «ya existe ese CUIL» comparan exacto, así que una persona guardada con guiones no se detectaba como repetida.
- Respaldo `_backup_cuil_cuit_2026_12_11` (tabla, id, municipio, valor original; RLS prendida). Prod: 600 ciudadanos y 1 empresa; local: 437 y 1. Antes se verificó que no hubiera choques con los únicos por municipio.
- Triggers de las dos tablas apagados durante el UPDATE (`DISABLE TRIGGER USER`: en local no existen los de `fecha_modif`), así ninguna ficha quedó como modificada ese día; verificado después: todos prendidos.
- `ck_ciudadanos_cuil_digitos` (`cuil ~ '^[0-9]*$'`) y `ck_empresas_cuit_digitos` (solo `doc_pais = 'AR'`). Los 4 CUIL de 8 dígitos (marcadores, CUIL = DNI) no se tocaron.

### Migraciones 156 + 156b + 156c — noticias del municipio en el portal del vecino (`backend/migrations/156_noticias.sql`, `156b_ayuda_noticias_pantallas.sql`, `156c_ayuda_noticias_contenido.sql`)

Spec `planes/superpowers/specs/2026-12-11-noticias-portal-design.md`, plan `planes/superpowers/plans/2026-12-11-noticias-portal.md`. **Aplicadas en local y en prod el 2026-12-11, por MCP** (156 y 156b antes del código; 156c después).
- **156 (DDL, sin DROP):** tabla `noticia` (título, resumen, cuerpo con marca mínima, `imagen_path` en `config-assets` bajo `m{id}/noticias/`, enlace https opcional, `publicada` + `fecha_publicacion` + `visible_hasta`; el estado se deriva, no es columna), clasificada `operativo`/`operativo`, RLS + `barrera_municipio`; módulo `noticias` (nivel 1) habilitado en todos los municipios que no están de baja.
- **156b (lleva `DROP CONSTRAINT IF EXISTS`; el MCP la aceptó):** rehace los CHECK de pantallas y enlaces de la ayuda (mig 155) con `noticias`, `noticia_detalle`, `bo_noticias` y `bo_noticia_form`. Huellas md5 de los CHECK iguales en local y prod.
- **156c (datos):** 8 preguntas de ZARIS (2 del vecino, 6 del personal), todas con `modulo = 'noticias'`.

### Migraciones 152 + 152b — baja de la cuenta del portal y aviso de privacidad (`backend/migrations/152_baja_cuenta_privacidad.sql`, `152b_privacidad_texto_modelo.sql`)

Spec `planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md` (Ley 25.326). **152 (DDL, sin DROP):** `ciudadano_credencial.baja_en`; tabla `ciudadano_cuenta_movimiento` (baja/reapertura, origen `vecino` | `municipio` con usuario obligatorio si es el municipio, `detalle_jsonb` con lo cancelado; append-only; FK simple y compuesta a `ciudadanos`; `operativo`/`contactos`); tabla `municipio_privacidad_version` (resumen + texto, una fila por versión; `catalogo`/`configuracion`, el alta copia la vigente del modelo). RLS, permisos de `zaris_app` y `barrera_municipio` en las dos. **152b (datos):** el texto modelo en cada municipio que no sea de baja y no tenga versión (el mismo que `services/privacidad.py`). Local aplicada el 2026-12-10 por psql, dos veces (re-aplicable; `smoke_barrera.py` 21/21, 31 versiones = 31 municipios). La revisión final sacó el CHECK `origen = 'vecino' OR id_usuario IS NOT NULL` antes de prod: con `id_usuario ON DELETE SET NULL` frenaba el vaciado del grupo «usuarios» (en local se quitó a mano). **Prod el 2026-12-10 por MCP, antes del código:** columna, dos tablas con RLS y `barrera_municipio`, clasificación, FK simple y compuesta, permisos de `zaris_app` y 2 versiones (2 municipios no de baja).

### Migración 151 — una sola vinculación activa por persona y empresa (`backend/migrations/151_ciudadano_empresa_una_activa.sql`)

Pendiente menor de la revisión de trámites de empresa: `representacion.vincular` bloquea con `FOR UPDATE` las filas de la persona con la empresa, pero si no había ninguna, dos altas en paralelo con tipos distintos insertaban las dos. **Índice único parcial `uq_ciudadano_empresa_activa (id_municipio, id_ciudadano, id_empresa) WHERE activo`**; la API traduce la violación a 409 «Ya está vinculada a esta empresa». Antes de aplicar: 0 duplicados activos en local y en prod. Sin DROP: local por psql y **prod por MCP el 2026-12-10, antes del código** (verificado con `pg_indexes`). Prueba: `smoke_representantes_empresa.py` [9] (carrera forzada con dos sesiones; sin el índice falla). Ese día también se corrigió el archivo de la **150b**: el `UPDATE` de `ofrecer_al_vecino` ahora se limita a San Andrés y al modelo (en prod el efecto había sido ése; en local había prendido el tilde en 102 filas de otros municipios, que se volvieron atrás a mano).

### Migraciones 150 + 150b — trámites de empresa desde el portal (`backend/migrations/150_tramites_empresa.sql`, `150b_tramites_empresa_datos.sql`)

Spec `planes/superpowers/specs/2026-12-09-tramites-empresa-portal-design.md`. **150 (DDL, sin DROP):** `tipo_representacion.puede_actuar` (global, FALSE por defecto), `tipo_tramite.exige_representacion_validada`, `tramite_pedido_iniciador.id_ciudadano_responde` (FK simple y compuesta), único `uq_ciudadano_empresa_mun_id (id_municipio, id)` en `ciudadano_empresa` (no existía ni en local ni en prod: hace falta para la FK compuesta) y tabla `ciudadano_empresa_validacion` (append-only, una activa por vinculación con `uq_ciudadano_empresa_validacion_activa`; `operativo`/`contactos`, RLS, permisos de `zaris_app` y `barrera_municipio`, creada solo si falta). **150b (datos):** `puede_actuar` en «Representante Legal» y «Apoderado Especial» por nombre; `ofrecer_al_vecino` en los 5 tipos solo de empresa por código (todos los municipios que los tengan). Local aplicada el 2026-12-09 por psql (`smoke_barrera.py` 21/21); **prod el 2026-12-09 por MCP, antes del código** (la 150 sin las líneas de comentario): verificados columnas, tabla con RLS, política `barrera_municipio`, clasificación, FK simples y compuestas, 2 tipos de representación que actúan y los 5 tipos ofrecidos en San Andrés y en el modelo.

### Migraciones 149 + 149b — confirmación de turnos y entradas, y quién canceló (`backend/migrations/149_confirmacion_turnos_entradas.sql`, `149b_confirmacion_backfill.sql`)

Spec `planes/superpowers/specs/2026-12-07-confirmacion-turnos-entradas-design.md` §5. **149:** en `turnos` y `evento_reservas`, seis columnas nuevas (`confirmacion_pedida_en`, `confirmacion_reiterada_en`, `confirmado_en`, `cancelado_en`, `causa_cancelacion VARCHAR(20)`, `motivo_cancelacion TEXT`); CHECK `ck_turnos_causa_cancelacion` y `ck_evento_reservas_causa_cancelacion` (`vecino` | `municipio` | `sin_confirmar`), `ck_turnos_causa_solo_cancelado` (la causa solo en un turno cancelado; en reservas no existe porque el estado es una FK al catálogo) e índices parciales `ix_turnos_confirmacion` e `ix_evento_reservas_confirmacion`. **149b (datos):** solo filas no demo (se excluye lo cargado por `generador.demo`, resuelto por username): cancelados con `cancelado_en = fecha_modificacion` y causa `vecino` si `id_usuario_modificacion` es NULL (autoservicio), sin causa si lo canceló un usuario; reservados con inicio en las próximas 48 h (hora local UTC-3) pasan a `confirmado_en = NOW()`. Backups `_backup_confirmacion_turnos_2026_12_07` y `_backup_confirmacion_evento_reservas_2026_12_07`. Sin DROP: local por psql, prod por MCP **antes** del código. Local aplicada el 2026-12-07 (turnos: 50 `vecino` y 367 sin causa entre 417 cancelados; reservas: 31 `vecino` y 43 sin causa entre 74); **prod el 2026-12-09, por MCP** (149 y 149b, antes del código): 12 columnas, 3 CHECK y 2 índices; respaldos `_backup_confirmacion_turnos_2026_12_07` (37 filas) y `_backup_confirmacion_evento_reservas_2026_12_07` (28), con RLS. Backfill no demo: turnos cancelados 11 `vecino` + 3 sin dato; reservas 6 `vecino` + 2 sin dato; 0 confirmados (no había reservas reales a menos de 48 h).

### Migración 148 — Encuestas desde el nivel 2 (`backend/migrations/148_encuestas_nivel_supervisor.sql`)

Decisión de César del 2026-12-05: el supervisor sin el tilde «Jerárquico» ve en Encuestas solo los pedidos de contacto de los reclamos de su gestión; jerárquicos y administradores, los de todos los circuitos y gestiones. **Solo datos**: el módulo `encuestas` pasa a nivel mínimo 2 en el catálogo y en cada municipio que tenía el 1. Local y prod el 2026-12-05, por MCP, **después** del código que recorta los pedidos. Prueba: `backend/smoke_alcance_datos.py` (7b y 7c).

### Migraciones 147 + 147b — quién ve Datos y Encuestas (`backend/migrations/147_usuarios_es_jerarquico.sql`, `147b_datos_nivel_supervisor.sql`)

Decisión de César del 2026-12-05 (spec Vecino 360 §8.1b, fase 4a). **147:** `usuarios.es_jerarquico BOOLEAN NOT NULL DEFAULT FALSE` (tilde «Jerárquico» de un supervisor; lo marca un administrador en Usuarios). Local y prod el 2026-12-05, por MCP, **antes** del código. **147b (solo datos):** el módulo `bi` pasa a nivel mínimo 2 en el catálogo y en cada municipio que tenía el 1; va **después** del código que recorta por gestión (sin ese código, un supervisor vería todo el municipio). Reglas en `services/alcance_datos.py` y en las skills `modulo-bi`, `modulo-encuestas`, `modulo-permisos` y `modulo-usuarios`. Prueba: `backend/smoke_alcance_datos.py`.

### Migración 146 — «Objeto dudoso / peligroso» en P2 (`backend/migrations/146_objeto_sospechoso_p2.sql`)

**Solo datos; local y prod el 2026-11-24, por MCP (decisión de César).** Prioridad P2 propia del subtipo; el tipo Hallazgo sigue en P3. San Andrés y el modelo. No cambia los eventos existentes.

### Migración 145 + 145b — catálogo de emergencias del vecino (`backend/migrations/145_catalogo_emergencias_vecino.sql`, `145b_…_seed.sql`)

**Aplicadas en local y prod el 2026-11-24, por MCP (sin DROP), antes del código.** `emergencia_grupo_vecino` (10 grupos) y `emergencia_opcion_vecino` (35 opciones: 34 en la lista más la del SOS «Seguridad»), catálogos del grupo `maestros`, con política `barrera_municipio`, copiados en el alta; cada opción apunta a un tipo y, si corresponde, a un subtipo del COM (FK compuesta que exige que el subtipo sea de ese tipo) y, hasta cinco, a un botón SOS (único parcial por municipio). `emergencia_evento.clasificacion_vecino`: el texto de la opción elegida. 145b: además, dos tipos nuevos del COM, P1 y con aviso al 911, en la gestión de «Robo»: `ALERTA_PANICO` y `VIOLENCIA_FAMILIAR_GENERO`. Municipios con datos: San Andrés y el modelo. Plan: `planes/PLAN_CATALOGO_EMERGENCIAS_VECINO.md`.

### Migración 144 — avisos de turnos y entradas (`backend/migrations/144_avisos_turnos_entradas.sql`)

Tipos `turno` y `entrada` en `ck_ciudadano_aviso_tipo`; `turnos.recordado_en` y `evento_reservas.recordado_en` (un solo recordatorio) con índices parciales. Lleva `DROP CONSTRAINT`: en prod la corrió César en el SQL Editor. Local y prod el 2026-11-24, antes del código.

### Migración 143 — número de usuario del vecino (`backend/migrations/143_numero_usuario_vecino.sql`)

Registro previo F3. `ciudadano_credencial.numero_usuario` (INTEGER, 100001 a 999999, único por municipio). Las cuentas ya activadas lo recibieron en la misma migración (4 en prod, 76 en local). No usa `numerador_municipio` porque ampliar su CHECK de entidades exigía un `DROP`: el número sale de `services/cuenta_vecino.py::asignar_numero_usuario` (lock por municipio, máximo + 1). Local y prod el 2026-11-24 (prod por MCP, antes del código).

### Migración 142 — canal «app de agentes» (`backend/migrations/142_canal_app_agentes.sql`)

Definición de César (2026-11-23): el canal es la interfaz de registro y el relevamiento es un tipo de transacción. `ck_reclamos_canal` admite `app_agentes`; los relevamientos ya cargados con `oficio` pasan a ese canal. **Aplicada en local y en prod el 2026-11-23**; en prod la corrió César en el SQL Editor (lleva `DROP CONSTRAINT`), antes de publicar el código que escribe ese canal.

### Migración 141 — relevamientos (`backend/migrations/141_relevamientos.sql`)

App de agentes, F1 ([`planes/PLAN_APP_AGENTES_RECLAMOS_ENTRADAS.md`](planes/PLAN_APP_AGENTES_RECLAMOS_ENTRADAS.md), decisiones de César del 2026-11-22). **Aplicada en local y en prod el 2026-11-22**; en prod la corrió César en el SQL Editor (lleva `DROP CONSTRAINT`), antes de publicar el código que lee la columna.
- `reclamos.es_relevamiento` (FALSE por defecto) + `ck_reclamos_relevamiento_sin_ciudadano` (un relevamiento no lleva ciudadano) + índice parcial `idx_reclamos_relevamiento`.
- `numerador_municipio` admite la entidad `relevamiento` y `fn_generar_nro_reclamo` numera `REL-<municipio>-<año>-<número>` con su propio contador (los reclamos siguen en `REC-`).
- Sin tablas nuevas (`reclamos` ya está clasificada). Smoke `smoke_agentes_app.py`.

### Migraciones 132 y 132b — catálogo de gobiernos locales (`backend/migrations/132_catalogo_gobiernos_locales.sql`, `132b_catalogo_gobiernos_locales_datos.sql`)

Diseño: [`planes/PLAN_CONTORNO_MUNICIPIO_DISENO.md`](planes/PLAN_CONTORNO_MUNICIPIO_DISENO.md) §4.2. **Aplicadas en local y en prod el 2026-10-28.** En prod: backups `_backup_partidos_2026_10_28`, `_backup_localidades_2026_10_28` y `_backup_provincias_2026_10_28` (con RLS) → 132 por MCP → **132b por conexión directa** (pooler de sesión, en una transacción): pesa 327 KB y pasarla por el MCP no era razonable. Por eso no figura en la lista de migraciones de Supabase.
- **132:** `provincias.codigo_georef` y `partidos.codigo_georef`, `categoria`, `nombre_completo`, con índices únicos parciales. Sin DROP.
- **132b (datos, generada por `tools/georef_catalogo.py`** desde `backend/data/georef_gobiernos_locales_2026-10-28.json` y `alias_catalogo_geo.json`): las 24 provincias con código; 77 partidos casados por nombre, 2 por alias (Mar del Plata (General Pueyrredón), Gualeguaychú), 2.003 nuevos; 26 localidades reubicadas en el gobierno local de su nombre; 20 filas viejas (departamentos y «Capital») de baja lógica. Quedan activas sin código las 3 de Santa Cruz y Santiago del Estero, porque Georef no lista gobiernos locales de esas provincias. Reclamos con localidad intactos (prod 3.006, local 3.431, antes y después). Re-aplicable: la segunda corrida no cambia nada.

### Migraciones 130, 130b, 130c y 131 — IT-01 F4+F5 (`backend/migrations/130_municipios_f4_restricciones.sql` … `131_municipios_codigo_partido.sql`)

Plan: [`planes/PLAN_MULTI_MUNICIPIO_F4_F5.md`](planes/PLAN_MULTI_MUNICIPIO_F4_F5.md). **Aplicadas en prod el 2026-10-27 (corte B)**: backup `zaris_prod_2026-10-27_1540_pre_corteB.sql` y crons pausados → 130 por César en el SQL Editor (lleva `DROP`) → 130b y 130c por MCP, de a una y verificadas (el código viejo siguió respondiendo 200) → merge de las tres ramas `it01-f4-f5` → 131 por MCP antes del deploy del código que la usa.
- **130:** CHECK de `super_admin_acceso.accion` con las acciones de F4 (alta, estado, módulos, exportación, vaciado, alta y baja de super).
- **130b:** `paises`, estado del municipio (`estado`, `fue_produccion`, `estado_antes_baja`, `max_usuarios_activos`, `id_provincia`, `id_partido`) con sus triggers, `municipio_modulo`, `area.es_sistema` con su trigger, grupo de vaciado en `municipio_tabla_clase`, `usuario_invitacion` y `municipio_tarea`.
- **130c (datos):** países AR y VE; San Andrés en `demo`, Ospino en `baja`; provincia del catálogo; las 6 áreas fijas; los 16 módulos de San Andrés; grupos de vaciado; claves `id_nacionalidad_defecto` e `id_tipo_representacion_defecto`.
- **131** (pedido de César en el corte B): `municipios.codigo_corto` a VARCHAR(4) (código de 4 letras para los municipios nuevos; San Andrés conserva SAN), números de reclamo, OT y emergencia a VARCHAR(24), y `uq_municipios_partido_vigente` (un municipio vigente por partido).
- **Sin migración, el mismo día:** bucket privado `exportaciones` en Supabase y municipio «Modelo ZARIS» (id 5) con `crear_municipio_modelo.py`. El primer intento falló y el segundo arrastró dos tipos de trámite inactivos de prueba por sus hijas; se arregló el clonador (`c5196fa`, `b325df9`) y en el modelo se dieron de baja las 2 versiones y los 2 estados activos de esos tipos.

### Migraciones 129 y 129b — IT-01, lote de limpieza (`backend/migrations/129_lote_limpieza_preparacion.sql`, `129b_lote_limpieza.sql`)

Plan: [`planes/PLAN_MULTI_MUNICIPIO_F1_F2.md`](planes/PLAN_MULTI_MUNICIPIO_F1_F2.md), «Lote de limpieza». **Aplicadas en local y en prod el 2026-10-26**: en prod, backup → 129 por MCP → deploy del código (`00acd0b`) → 129b por César en el SQL Editor (verificación 0/0/0). Después del DROP, la primera lectura de `nacionalidades` dio un 500 por la caché de sentencias de asyncpg (`InvalidCachedStatementError`); SQLAlchemy invalidó la caché y las siguientes dieron 200 (regla en CLAUDE.md §21).
- **129** (sin `DROP`, por MCP): `uq_usuarios_username_sin_municipio`, único parcial del username de las cuentas sin municipio (super administrador). El único por municipio de la 125c no las compara (NULL distinto de NULL) y hasta acá las cuidaba el global viejo.
- **129b** (lleva `DROP`: en prod la corre César en el SQL Editor; una sola transacción, todo con `IF EXISTS`):
  - borra los 13 únicos globales viejos (DNI, CUIL, CUIT, username, números de reclamo/OT/emergencia, códigos de activos y de los catálogos de Emergencias, fecha de feriado, clave de configuración). Quedan los `uqmun_*` de la 125c: el mismo DNI o la misma clave de configuración pueden estar en dos municipios;
  - borra las tablas `legado` (`reclamos_area`/`reclamos_subarea`/`reclamos_tipo`, catálogo viejo de reclamos con 269 filas; `emergencia_numerador`, 1 fila; `equipo_usuarios`, solo en local) y sus filas de `municipio_tabla_clase`. Están en el backup de prod del 2026-10-26;
  - borra `id_municipio` de las 10 tablas `global` que la tenían sin uso (con su FK a `municipios`).
- Código que va ANTES de la 129b: modelos sin esos únicos ni ese `id_municipio` (6 modelos lo mapeaban: borrar la columna con el código viejo daba 500), el alta de cuentas ZARIS busca el username dentro del municipio, y se borró `seed_reclamos.py`. `smoke_segmentacion_f1.py` suma `lote_limpieza` (aplicado entero, pendiente o a medias).

### Migraciones 128 y 128b — IT-01 F3b, segundo factor (`backend/migrations/128_segundo_factor_accion_registro.sql`, `128b_segundo_factor.sql`)

Plan: [`planes/PLAN_MULTI_MUNICIPIO_F3B.md`](planes/PLAN_MULTI_MUNICIPIO_F3B.md). Diseño: [`planes/PLAN_MULTI_MUNICIPIO_F3B_DISENO.md`](planes/PLAN_MULTI_MUNICIPIO_F3B_DISENO.md). **Aplicadas en local el 2026-10-26** (rama `it01-f3b-segundo-factor`) **y en prod el 2026-10-26** (Tarea 10, con César): la 128 por César en el SQL Editor, la 128b por MCP, después del backup y con `SEGUNDO_FACTOR_CLAVE` ya cargada en Railway. Orden del corte: login del shell (Pages) y app de agentes (Vercel), después el merge del backend. Esa noche quedaron vinculadas la cuenta del super (habilitada por SQL) y `cesar@` (habilitada por el super desde Usuarios).
- **128** (lleva `DROP`: en prod la corre César en el SQL Editor): el CHECK `ck_super_admin_acceso_accion` suma `segundo_factor`, la acción con la que queda en el registro del super cada restablecimiento que hace sobre una cuenta de un municipio. Solo amplía: compatible con el código viejo.
- **128b** (sin `DROP`, por MCP):
  - `usuarios.sesiones_validas_desde` (marca de revocación: un token de nivel 0/1 con `iat` anterior da 401);
  - `usuario_segundo_factor`: secreto cifrado y secreto pendiente, último paso usado, intentos, bloqueo y habilitación, por cuenta. Fuera de `usuarios` a propósito;
  - `usuario_codigo_emergencia`: códigos con bcrypt, de un solo uso;
  - `usuario_segundo_factor_evento`: append-only, con triggers por sentencia como `super_admin_acceso`.
  - Las tres llevan RLS y son clase `mixta` (`NULL` = la cuenta del super).
- Compatible con el código viejo: nadie usa las tablas nuevas hasta el deploy.

### Migraciones 127 y 127b — IT-01 F3, super administrador (`backend/migrations/127_super_admin_restricciones.sql`, `127b_super_admin.sql`)

Plan: [`planes/PLAN_MULTI_MUNICIPIO_F3.md`](planes/PLAN_MULTI_MUNICIPIO_F3.md). **Aplicadas en local el 2026-10-25** (la 127c el 2026-10-26; rama `it01-f3-super-admin`) **y en prod el 2026-10-26** (Tarea 10, con César):
- backup previo `backups/zaris_prod_2026-10-26_1338_pre_f3.sql`, fuera del repo;
- la 127 la corrió César en el SQL Editor; la 127b y la 127c, por MCP `apply_migration`, cada una verificada con `execute_sql` y con un login que seguía andando con el código viejo;
- después, el merge `658542e` y el deploy de Railway, verificado por el path `/api/v1/super/municipios`;
- primera cuenta de nivel 0: id 102, «ZARIS Soporte», con `seed_super_admin.py --imprimir-sql`. El email no va en el repo. César eligió la clave por «Olvidé mi contraseña» y entró: quedaron filas `login`, `seleccion` y `request` del municipio 1.
- **127** (lleva `DROP`: en prod la corre César en el SQL Editor, no va por MCP):
  - CHECK `usuarios_nivel_acceso_check` y `modulos_min_nivel_acceso_check` ampliados a 0-5;
  - `usuarios.id_municipio` pasa a nullable, con `ck_usuarios_municipio_nivel` `(nivel_acceso = 0) = (id_municipio IS NULL)`.
  - Solo relaja restricciones: compatible con el código viejo. **Después de la 127 la 125c no se re-aplica**: le pondría NOT NULL a `usuarios.id_municipio`.
- **127b** (sin `DROP`, por MCP):
  - tabla `super_admin_acceso`, append-only con triggers por sentencia (UPDATE, DELETE, TRUNCATE), RLS y clase `mixta`;
  - fila `municipios` en `modulos` con `min_nivel_acceso` 0;
  - `password_renovacion_dias` pasa del municipio 1 a global.
- **127c** (sin `DROP`, por MCP, después de la 127b; aplicada en local el 2026-10-26, en la pasada de arreglos de la revisión final): trigger `configuracion_general_clave_global` (`BEFORE INSERT OR UPDATE OF clave, id_municipio`) que rechaza una fila de un municipio con la clave de un parámetro global. Hoy también lo frena el `UNIQUE (clave)` viejo, que el lote de limpieza borra antes de F4. Compatible con el `UPDATE` de la 127b (la fila que pasa a global no se controla).
- La primera cuenta de super administrador no la crea ninguna migración: la crea `backend/seed_super_admin.py`, con el email que da César en el corte.

### Migraciones 125-126 — IT-01 multi-municipio (F1 + F2) (`backend/migrations/125_segmentacion_municipio.sql` … `126_sin_default_municipio.sql`)

Plan: [`planes/PLAN_MULTI_MUNICIPIO_F1_F2.md`](planes/PLAN_MULTI_MUNICIPIO_F1_F2.md). **125-126 aplicadas en local** (rama `it01-multi-municipio`; la 126 el 2026-10-24, en la Tarea 19) **y en prod el 2026-10-25** (Tarea 20, con César): por MCP `apply_migration`, de a una y verificando cada una; 125-125d con el código viejo andando (respondió 200 con los tokens viejos), merge `6c92cb6` y deploy de Railway, y la 126 después. Backup previo con `/backup-prod` (`backups/zaris_prod_2026-10-25_1631_pre_it01.sql`, fuera del repo). Resultado en prod: 100 tablas clasificadas; 76 catálogo/operativo con NOT NULL + FK y sin DEFAULT; 13 únicos por municipio; 138 FK compuestas validadas; numeradores desde REC 3160 / OT 3145 / EM 236, y el primer número nuevo fue `REC-SAN-2026-003161` (reclamo de prueba autorizado). Conteos por tabla iguales a los de antes del corte (solo cambian las 3 tablas nuevas). Los tokens sin `mun` dan 401 en el backoffice, la PWA y la app de agentes.
- **125** (solo agrega): municipios con subdominio, país normalizado, zona horaria y `direccion_base`; catálogo geográfico global con país; tipos de documento por país; `id_municipio` (nullable) en las tablas por municipio que no lo tenían; tabla `municipio_tabla_clase` (global / catalogo / operativo / mixta), fuente única de la clasificación.
- **125b** (datos): clasificación de las tablas; el municipio 1 atiende las direcciones sin prefijo y el 2 (prueba sin datos) queda en baja lógica; tipos de documento de Argentina; toda fila catalogo/operativo pasa al municipio 1 (incluidos los usuarios con 377); claves VAPID globales, el resto de la configuración del municipio 1.
- **125c**: `id_municipio` NOT NULL + FK + índice en catálogo/operativo, únicos por municipio (`uqmun_*`), numeración con el código del municipio; DEFAULT 1 y trigger `trg_000_municipio_defecto` **temporales** para el código viejo. Los únicos globales viejos (DNI, CUIL, CUIT, números, `configuracion_general.clave`, `agenda_feriado.fecha`) quedan hasta el lote de limpieza (exige DROP).
- **125d**: FK compuestas `(id_municipio, col)` entre tablas del municipio.
- **126**: sin DEFAULT de municipio y `fn_municipio_por_defecto` inerte (CREATE OR REPLACE, sin DROP): un INSERT que se olvide del municipio falla por NOT NULL. Se aplica después del deploy del código de F2.

### Migración 124 — Decisiones intermedias de los trámites con aprobar/rechazar (`backend/migrations/124_tramites_tipo_accion_decisiones.sql`)

**2026-10-23, decisión de César: colorear los botones del agente según la acción.** Solo datos, local y prod. La 123 etiquetó los cierres; en varios circuitos la decisión ocurre un paso antes («Aprobar» → Aprobada y después «Archivar»), así que el botón verde habría sido «Archivar». Se etiquetan 8 decisiones: Poda (Aprobar/Rechazar), Cambio de domicilio (Aprobar cambio), Cartel (Aprobar técnicamente), Habilitación (Inspección OK), Licencia (las dos aprobaciones) y Transferencia (Nuevo titular OK). No cambia el resultado (solo el cierre lo sella). Quedan `avanzar` los pasos de trámite («Derivar a…», «Titular anterior OK», «Pedir subsanación»: `derivar` cambia el comportamiento con visados bloqueantes). Respaldo en la misma tabla de la 123 (35 filas en prod). **Código del mismo commit:** `/transiciones-permitidas` devuelve `tipo_accion` y `PanelAcciones` pinta la barra lateral y la etiqueta (verde aprobar, rojo rechazar, violeta derivar); `colorAccion` pasó a `tramites/lib/accion.ts`, compartido con el editor. Smoke `smoke_tramites_resultado_final.py` 16/16; verificado con clics en local (detalle de POD-LPL-2026-0023 y editor).

### Migración 123 — Resultado del trámite al cerrarse (`backend/migrations/123_tramites_tipo_accion_transiciones_finales.sql`)

**2026-10-23, decisión de César (Trámites, residuo (a), fase 1).** Solo datos. La regla de la mig 101 sella `tramite.resultado` solo si la transición que llega a un estado final es `aprobar`/`rechazar`, y en prod las 28 transiciones finales de los 15 tipos publicados decían `avanzar`: ningún cierre desde la pantalla avisaba «terminó: APROBADO/RECHAZADO» ni disparaba la encuesta (los 600 expedientes ya cerrados tenían resultado, lo había sellado un supervisor o el generador demo: no hizo falta backfill). Se etiquetan 25 por código de tipo y de estado, en todas las versiones del tipo; en los circuitos que deciden en un estado intermedio y después «Archivan», se etiqueta el Archivar según de dónde sale. Pedido de informe (interno): Archivar = aprobar («cumplido»). Quedan `avanzar` a propósito, para la fase 2 (circuito nuevo en borrador): Aviso de Obra y «Dictar resolución» del Recurso administrativo. Respaldo `_backup_tramite_tipo_accion_2026_10_23` (RLS). **Local:** 23 filas (19 en versiones publicadas); **prod:** 27 (25 publicadas + 2 en borradores del tipo de prueba E2E). Verificado en las dos por SQL aparte; re-aplicarla no toca nada.

**Código del mismo commit:** `seed_tramites.py` define `accion` en esas transiciones (y corrige una base sembrada antes) y `transicionar_tramite` ya no vuelve a avisar al iniciador si el expediente ya estaba en un estado final (Rechazada → Archivado), salvo que esa transición selle el resultado. Smoke nuevo `smoke_tramites_resultado_final.py` 15/15 (in-process, mail en MOCK, push capturado). Al verificar en prod apareció un defecto viejo: `GET /tramites/tipos/{id}` devolvía siempre `tipo_accion='avanzar'` (no copiaba la columna); corregido en el commit siguiente.

**Fase 2 (mismo día, sin migración):** borradores creados por la API del editor (`POST /admin/tramites/tipos/{id}/versiones` + PUT/POST/DELETE de estados y transiciones, cuenta de supervisor de pruebas), en local (Recurso v2, id 21) y prod (Aviso de Obra v3 id 23, Recurso v2 id 24). Aviso de Obra: estados `revision`/`aprobado`/`rechazado` nuevos (se dieron de baja `revison` y `aprobacion`), «Aprobar»/«Rechazar» y un «Archivar» por cada uno. Recurso: estados finales `recurso_aceptado`/`recurso_rechazado` (baja de `resolucion_dictada`), «Hacer lugar» y «Rechazar recurso» con adjunto obligatorio, más un «Archivar» desde cada uno. Las versiones publicadas no cambiaron (verificado por SQL); campos, documentos requeridos y `quien_puede` copiados. Los publica César. En el editor: aviso en el modal de transición y badge «sin resultado» en la tabla.

### Migración 122 — Limpieza de dos columnas sin uso (`backend/migrations/122_limpieza_columnas_sin_uso.sql`)

**2026-10-23, OK de César.** Borra `subarea.asignacion_automatica` (tilde de la mig 114, reemplazado por la 121) y `tipo_reclamo.duracion_estimada_min` (sin uso desde que los reclamos no se agendan). Antes de aplicar: ninguna vista/función/constraint depende de ellas (solo sus DEFAULT) y ningún código de los tres repos las lee; respaldos en `_backup_subarea_asignacion_2026_10_23` y `_backup_tipo_reclamo_sla_2026_10_23`. **Local: aplicada** (smoke 27/27 después). **Prod: aplicada el 2026-10-23 por César desde el SQL Editor de Supabase** (`apply_migration` había devuelto `declined`: el permiso del MCP frena todo `DROP`). Verificado después por otra vía: `information_schema.columns` ya no las tiene, las tablas conservan sus filas (82 subáreas, 286 tipos), los respaldos siguen completos y seis GET de prod que leen subáreas y tipos de reclamo responden 200.

**Datos del mismo día (prod, sin migración, OK de César):** se sacó la excepción «Asigna a mano» a las 17 gestiones con agentes de nivel Gestión (backup `_backup_subarea_manual_2026_10_23`): asignan solas 18 gestiones (Alumbrado Público, Arbolado, Censos, Comercio, Consulta sobre habilitación comercial, Control de incidentes, Espacios verdes y plazas, olores y plagas en comercios, ruidos molestos, Mantenimiento general, Mantenimiento sanitario, Obras Particulares, Ocupación irregular del espacio público, Recolección en espacios, Relevamiento Luminaria, Relevamiento Punto Seguro, Retiro de animales muertos, Señalamiento Vial) y 64 quedan a mano (las 25 con tipos de reclamo y sin agentes, y las que no atienden reclamos).

### Migración 121 + 121b — Asignación automática general del municipio (`backend/migrations/121_asignacion_automatica_general.sql`, `121b_…_datos.sql`)

**2026-10-23, decisión de César:** la asignación automática de reclamos (mig 114, que era un tilde por gestión) pasa a ser un interruptor del municipio en Configuración → Sistema (clave `reclamos_asignacion_automatica`, `tipo boolean`) con la excepción por gestión `subarea.asignacion_manual` («Asigna a mano», Maestros → Subáreas). Asigna sola = general prendida y gestión sin la excepción; clave ausente o inválida = apagada (`services/autoasignacion.py::asignacion_general_prendida`). 121 = DDL; 121b = datos, corre una sola vez (si la clave ya existe no toca nada): traduce el estado anterior sin cambiar qué gestión asigna sola (general `true`, `asignacion_manual = NOT asignacion_automatica`). Prod: backup `_backup_subarea_asignacion_2026_10_23`; queda solo Alumbrado Público asignando sola y 81 gestiones a mano. Contexto que se le mostró a César: de las 43 gestiones con tipos de reclamo, 25 no tienen agentes de nivel Gestión. `subarea.asignacion_automatica` quedó sin uso (COMMENT) y se borra en una mig posterior.

### Migración 120 + 120b — SLA de los tipos de reclamo en minutos (`backend/migrations/120_sla_tipo_reclamo_minutos.sql`, `120b_…_datos.sql`)

**2026-10-23, decisión de César:** el SLA se carga como número + unidad (minutos, horas o días corridos) y se guarda en `tipo_reclamo.sla_minutos` (CHECK > 0). `sla_dias` queda derivado por `trg_tipo_reclamo_sla_sync` (CEIL / 1440; un INSERT/UPDATE que solo trae `sla_dias` deriva los minutos, para los seeds viejos) y se sigue devolviendo en las APIs por compatibilidad (PWA y app de agentes lo tienen en sus tipos, no lo muestran). `fn_set_sla_vencimiento` calcula con los minutos. El BI mide «dentro del SLA» exacto (`bi.py::_DENTRO_SLA`, el mismo criterio que el vencimiento y la mesa); antes era `FLOOR(días) <= sla_dias`, que contaba dentro un cierre a los 3 días y 20 h de un SLA de 3 días. En prod el cambio de criterio bajó el % de 65,7 a 55,1 (solo datos demo, 296 cierres entre 3 y 4 días; ningún reclamo real); con OK de César se corrió el rebalanceo (`cerrar_atraso` + `rebalancear_sla`, dry-run primero): 322 reclamos demo adelantados (backups `_backup_rebalanceo_sla_{reclamos,historial,ot}_2026_10_23`), los meses quedaron entre 61 y 74 % y el BI en 66,6 %. Antes de aplicar: backup `_backup_tipo_reclamo_sla_2026_10_23`. **Ojo:** el primer intento de la 120 llevaba un `DROP TRIGGER IF EXISTS` y el permiso del MCP lo rechazó dos veces; se aplicó con `CREATE OR REPLACE TRIGGER` (PG 14+), que es re-aplicable sin `DROP`. `tipo_reclamo.duracion_estimada_min` sigue en la tabla, sin uso, fuera del formulario.

### Migración 119 — FK de la gestión en usuarios y agentes (`backend/migrations/119_fk_subarea_usuarios_agentes.sql`)

**2026-10-22, drift §24.** En local `usuarios_id_subarea_fkey` y `agentes_id_subarea_fkey` (`→ subarea`, `ON DELETE SET NULL`) y el índice `idx_agentes_subarea` existían desde un cambio manual sin migración; en prod no estaba ninguno de los tres (sí `idx_usuarios_subarea`, de la mig 55). Sin la FK, prod aceptaba una gestión inexistente que local rechaza. 0 huérfanos en las dos DBs antes de aplicar. Idempotente (cada FK solo si no existe con ese nombre). Local: no-op. Prod por `apply_migration`; verificado después con `pg_constraint` (las dos `convalidated = true`) y `pg_index`.

**Código del mismo día (sin migración):** las fichas demo de la mig 118 ya no reciben cuenta de App Vecinos por ninguna vía (guard en `services/cuenta_vecino.py::asegurar_cuenta_vecino`, `es_ficha_demo`); `POST /cuenta-vecino` da 422 y `GET /cuentas` expone `vecino.ficha_demo`. Cierra el «Ojo» de la mig 118 de abajo.

### Migración 118 — Ficha demo en la BUC para cada funcionario (`backend/migrations/118_fichas_demo_funcionarios.sql`)

**2026-10-21, decisión de César** (todo funcionario existe primero en la BUC, circuito de la mig 110). 91 de 93 personas con usuario + agente no tenían ficha y ninguna coincidía por email/DNI. Se creó una ficha DEMO por persona: nombre/apellido del agente, email de la cuenta, teléfono del agente o ficticio, **DNI en el rango reservado 99.000.000 + id_agente** (marca de origen; rango vacío en prod; en local ya había 3 registros de prueba viejos ahí, no vinculados), CUIL válido (prefijo 23/24), sexo `OTROS` (no se deduce del nombre), fecha de nacimiento ficticia, nacionalidad Argentina, `es_funcionario`/`ficha_completa`/`verificado`. Se vinculó `usuarios.id_ciudadano` y el agente tomó los datos de su ficha. Sin credencial de App Vecinos ni mails. Drift cazado: en local `ciudadanos.ren_chk`/`email_chk`/`emp_chk` son NOT NULL sin default (en prod tienen default) → el INSERT los pasa explícitos. Prod: backup `_backup_fichas_funcionarios_2026_10_21`, 91 fichas, 0 sin ficha; además se sincronizó el agente 1 (ficha real de la mig 110 que nunca se había copiado al agente). Ojo (resuelto el 2026-10-22, ver mig 119): si alguien guardaba una de estas fichas por la API, el PUT le creaba la cuenta de App Vecinos y mandaba la activación al email de la cuenta (`@municipio.gob.ar`, que no existe).

### Migración 117 — Texto de resolución del reclamo (`backend/migrations/117_reclamos_resolucion.sql`)

**2026-10-21, decisión de César.** `reclamos.resolucion TEXT` (aditiva). La escribe quien resuelve (`POST /reclamos/{id}/resolver`, `PUT /{id}/estado` a Resuelto con `resolucion`, o terminar la OT) y la ve el vecino (API pública + aviso de cierre). Aplicada en local y prod antes del código.

### Migración 116 — Coherencia usuario ↔ agente (`backend/migrations/116_coherencia_usuarios_agentes.sql`)

**2026-10-21, pedido de César** («arreglar la disparidad entre las cuentas de usuario, los agentes y los ciudadanos»). Diagnóstico en prod: 93 usuarios y 93 agentes activos, 1:1 completo, sin huérfanos ni cuentas a medias; pero 75 usuarios con subárea distinta a la de su agente (16 supervisores) y 91 agentes con email distinto o vacío respecto de su cuenta (direcciones de un seed viejo, ningún circuito les mandaba mail). Solo 2 personas tienen ficha en la BUC y ningún agente sin ficha coincide por email o DNI con una ficha existente. Solo datos: `usuarios.id_subarea` ← agente; `agentes.email` ← cuenta (solo sin ficha); baja lógica de 3 tipos «Tipo Reclamo Test QA» sin reclamos. Backup `_backup_coherencia_2026_10_21` (con RLS). Local: 14 + 18 filas. Verificado después: 0 divergencias en las dos DBs. Código del mismo commit: el cierre de reclamos (`_validar_cierre_directo_sin_ot`, `_require_misma_subarea`) lee la gestión del agente; Usuarios muestra la del agente; Maestros → Agentes sincroniza la gestión al usuario; Usuarios copia el email al agente sin ficha.

### Migración 115 — Baja de la gestión «Emergencia Climática» (`backend/migrations/115_baja_emergencia_climatica.sql`)

**2026-10-21, decisión de César.** La subárea venía de la planilla del sistema anterior (área de servicio 7794) y juntaba árboles, postes, luminarias y pluviales caídos por temporal; un reclamo de ramas del día aparecía ahí en vez de en Arbolado. Solo datos, todo resuelto por nombre: los 22 tipos pasan a Arbolado (5: árboles y «Recolección ramas/montículos»), Obras Municipales - Pluviales (4), Alumbrado Público (4: luminaria/semáforo), Mant. general (5: cartel/poste y objeto en tendido), Luminaria - interno (1), Obras Particulares (1: mampostería) y Relevamiento Punto Seguro (2); `reclamos.id_area` acompaña a los tipos que cambian de Secretaría; los agentes de la gestión (Llanos, supervisora; Zapata, consultor) y sus usuarios pasan a Arbolado; la subárea queda `activo = FALSE`.

- **Prod:** backup `_backup_emergencia_climatica_2026_10_21` (con RLS) + `apply_migration`. **Error corregido en la misma sesión:** la primera versión movía «los usuarios con `id_subarea` = Emergencia Climática», y en prod eran OTROS dos usuarios (Núñez id 49, Carpio id 31) con esa subárea cargada por error: sus ids de usuario coinciden con los ids de agente de Llanos/Zapata. Se alinearon los 4 usuarios a la subárea de su agente (backup ampliado con los valores previos) y el archivo quedó con la versión correcta (usuarios de los agentes movidos + alineación al propio agente). En local pasó lo mismo con un usuario (Sofía Medrano), alineado igual.
- **Hallazgo abierto:** en prod 75 de 93 usuarios con agente tienen `usuarios.id_subarea` distinta a la de su agente (16 supervisores); `_validar_cierre_directo_sin_ot` lee la del usuario.

### Migración 114 — Autoasignación de reclamos por gestión (`backend/migrations/114_autoasignacion_reclamos.sql`)

**2026-10-20, decisión de César (cuestionario).** `subarea.asignacion_automatica BOOLEAN NOT NULL DEFAULT FALSE` (el tilde, Maestros → Subáreas); `ordenes_trabajo.id_supervisor_asigna` pasa a admitir NULL (OT sin supervisor que la asignó) y `ordenes_trabajo.asignacion_automatica BOOLEAN NOT NULL DEFAULT FALSE`. Verificado antes en las dos DBs (sin las columnas, `id_supervisor_asigna` NOT NULL) y después con `information_schema`. Compatible con el código previo (defaults). Motor en `services/autoasignacion.py` (skill `modulo-ot`). En prod ninguna gestión la tiene prendida al aplicar.

### Migración 113 — Módulo `agentes_gestion` (`backend/migrations/113_modulo_agentes_gestion.sql`)

**2026-10-20, decisión de César (cuestionario).** Solo datos: fila `agentes_gestion` en `modulos` (min nivel 2, activo explícito, `ON CONFLICT DO NOTHING`). Es el `data-modulo-fallback` del ítem «Maestros» del shell: el supervisor lo ve y entra a Maestros → Agentes acotado a su gestión (cargo, legajo, horario y equipos; `admin_tablas.py::_autorizar_escritura` + `frontend/admin_tablas.html` MODO_SUPERVISOR). Aplicada en local (asyncpg) y prod (`apply_migration`), verificada con SELECT en las dos.

### Migración 112 — Auditoría de reclamos POSTERIOR al cierre (`backend/migrations/112_auditoria_posterior_cierre.sql`)

**2026-10-20, F1 de `planes/PLAN_AUDITORIA_RECLAMOS.md`.** Estado nuevo `Auditado` en `ck_reclamo_estado` y en `estado_reclamo` (final, orden 6; «En auditoría» pasa a orden 5 con descripción «resuelto, pendiente del auditor»; Resuelto 4, Cancelado 7). Columnas nuevas en `reclamos`: `fecha_inicio_auditoria`, `fecha_fin_auditoria`, `resultado_auditoria` (CHECK `aprobado|observado`) e `id_reclamo_origen_auditoria` (FK a `reclamos`, índice parcial `idx_reclamos_origen_auditoria`). `ck_ot_resultado` acepta `observada` (en local el CHECK se llamaba `ordenes_trabajo_resultado_auditoria_check`: la mig dropea los dos nombres y recrea `ck_ot_resultado`). Los reclamos «En auditoría» del modelo viejo (auditoría previa al cierre) pasan a `Resuelto` con `fecha_cierre` = fecha en que habían entrado a auditoría, más una fila de historial que lo explica.

- **Local:** asyncpg (`driver_connection`, multi-statement). **Prod:** `apply_migration` (MCP); verificado por SELECT aparte: los 3 CHECKs, las 4 columnas, el índice, 7 estados activos en el catálogo, 0 reclamos «En auditoría».
- **Única fila de datos tocada en prod:** #36 (`REC-2026-000036`), antes `En auditoría` con `fecha_cierre` NULL (había entrado a auditoría a mano el 2026-05-26 desde «En espera»; su subreclamo #37 ya estaba Resuelto); quedó `Resuelto` con `fecha_cierre = 2026-05-26 12:52:20+00`. Sin snapshot (1 fila, reversible con este dato). En local había 0.
- **Smoke:** `backend/smoke_auditoria_reclamos.py` (in-process, solo local) 71/71.
- **Backfill de demo (mismo día, F3):** `backend/backfill_auditorias_demo.py --aplicar` por el pooler `aws-1-us-east-1` sobre los reclamos del usuario `generador.demo`: 2.517 Resueltos candidatos → 181 con auditoría posterior (177 `Auditado`: 145 aprobadas + 32 observadas; 4 `En auditoría`), 181 OT `es_auditoria` y 32 reclamos de retrabajo (canal `oficio`, sin encuesta). Snapshot previo `_backup_reclamos_auditoria_2026_10_20` (181 filas, RLS on). Verificado por SELECT aparte (MCP): 0 auditados sin OT, fechas coherentes, retrabajos sin encuesta.

### Migración 111 — Límite geográfico del municipio `geo_limite_geojson` (`backend/migrations/111_geo_limite_municipio.sql`)

**Solo datos, 2026-10-19.** Clave nueva en `configuracion_general` con el contorno del municipio demo «San Andrés» = unión de los partidos de Vicente López y San Isidro (OSM, simplificado a 158 vértices, 3477 bytes). La lee `services/geo_limite.py`: el mapa del inicio sombrea lo de afuera y encuadra el municipio; el generador demo descarta puntos fuera del contorno. Oculta en Config → Sistema.

- **Local:** asyncpg. **Prod:** `apply_migration` (MCP); verificado por SELECT aparte: mismo MD5 que local (`9e5134…`), Polygon de 158 vértices, `tipo='string'`, `activo=TRUE`.
- **Reubicación de datos demo (mismo día, `backend/reubicar_datos_demo.py`):** en prod 2.814 reclamos del generador re-sorteados entre los dos partidos (1.488 San Isidro / 1.326 Vicente López) + 7 reclamos manuales y 7 emergencias que caían fuera del contorno (CABA) movidos adentro con dirección sintética. Dump completo previo `backups/zaris_prod_2026-10-19_2046.sql` + snapshots `_backup_reclamos_geo_2026_10_19` (2.821 filas) y `_backup_emergencia_evento_geo_2026_10_19` (7), RLS on. Conexión por el pooler `aws-1-us-east-1` (el host directo solo resuelve IPv6).

### Migración 109 — Prestaciones de atención de Salud registran historia (`backend/migrations/109_prestaciones_salud_registran_atencion.sql`)

**Solo datos, idempotente, 2026-10-10.** `UPDATE tipo_prestacion SET registra_atencion = TRUE` para toda prestación `clase='atencion'` cuya gestión (su `id_subarea`, o la subárea de su ubicación) pertenece al área de la clave `id_area_salud`. Cierra el residuo §4 del plan ATENCION «canal lateral `turnos.observaciones`»: sin la marca, lo anotado al cumplir iba al texto libre del turno, que ve cualquiera con alcance y el vecino en su app (`publico_turnos_vecino.py`). Afectó 1 fila en cada entorno: «Atención médica - Clínica general» (local id 6, prod id 5; en prod tenía 786 turnos cumplidos sin registro clínico).

- **Código del mismo commit:** `turnos.py::_registra_atencion_efectivo` fuerza la marca al crear/editar prestaciones de Salud (helper `historia_clinica.gestion_es_salud`); `PATCH /turnos/{id}/cumplir` responde 422 si la prestación registra atención y llega `observaciones`.
- **Local:** asyncpg (`UPDATE 1`). **Prod:** `apply_migration` (MCP) y verificado por SELECT aparte: las 3 prestaciones de Salud con la marca, las de Gobierno y Planeamiento sin cambios.
- Datos viejos no tocados: 2 turnos demo en prod con «Atención: …» anexado en `observaciones` (anteriores a esta regla).

### Migración 108 — Web Push de usuarios internos: `usuario_push_subscription` (`backend/migrations/108_usuario_push_subscription.sql`)

**Aplicada en local (asyncpg, script multi-statement) el 2026-09-26** para la **App de agentes** (`zaris-agentes`, repo nuevo; primer frente OT en la calle). Espejo de `ciudadano_push_subscription` (mig 53) clavado a `usuarios` (FK ON DELETE CASCADE), `UNIQUE (id_usuario, endpoint)`, índice parcial por usuario activo, §10 completo, RLS habilitado sin políticas (deny-all). Sin seed.

- **Código que la usa:** router `app/api/routes/usuario_push.py` (`/api/v1/auth/push/public-key|subscribe|unsubscribe`, guard `get_current_user`, rate limit `pushusr:`), `services/push.py::enviar_push_usuario` + hook `notificar_ot_asignada(id_ot)` (post-commit, best-effort) enganchado en `POST /ot`, `POST /ot/con-agenda` y `PUT /ot/{id}/reasignar`; modelo stub `app/models/usuario_push.py`. Claves VAPID: las mismas de la App Vecinos (env vars o `configuracion_general.vapid_*`), nada nuevo que configurar. CORS: `localhost:5175`, `agentes.zaris.com.ar` (http/https), `zaris-agentes.vercel.app`.
- **Prod:** aplicada el 2026-09-26 por `apply_migration` (MCP Supabase) y verificada por otra vía (13 columnas, RLS on, 1 UNIQUE, 3 índices) antes del push del backend.

### Migración 107 + 107b — Historia clínica mínima viable: registro de accesos + clave `id_area_salud` (`backend/migrations/107_historia_clinica_acceso.sql` + `107b_historia_clinica_seed.sql`)

**Aplicadas en local (asyncpg, script multi-statement) Y en prod (conexión directa a Supabase, una transacción por archivo; el MCP no estaba en la sesión) el 2026-09-13.** Verificación independiente en prod: tabla + 2 triggers + RLS + 3 CHECKs + 2 índices; clave `id_area_salud = '57'` → "Secretaría de Salud" activa; primeras 3 filas del log (ok / denegado `fuera_salud` / inexistente) generadas por la verificación post-deploy. F5 del proyecto ATENCIÓN (`planes/PLAN_MODULO_ATENCION.md` §2.4 y §3-F5). Decisión de César (2026-09-01): historia clínica = timeline por ciudadano con DOS fuentes (`turno_atencion` mig 86 + `emergencia_atencion` mig 106), restringida a la gestión Salud + nivel 1 (dato sensible, Ley 25.326 / 26.529). **Sin DDL sobre las fuentes** (los índices por ciudadano ya existían: `idx_turno_atencion_ciudadano`, `ix_emergencia_atencion_ciudadano`).

- **107 (DDL):** tabla **`historia_clinica_acceso`** — una fila por consulta de la historia clínica: `id_usuario` (FK `usuarios` ON DELETE RESTRICT), `id_ciudadano` **sin FK** a propósito (registra también los intentos sobre ids inexistentes — barrido secuencial), `fecha_hora`, `origen` (CHECK `historia|export`, `export` reservado para etapa 2), `contexto` (CHECK `turno|guardia|mesa|consulta|otro`), `resultado` (CHECK `ok|denegado|inexistente`), `motivo` (el evaluado por `permiso_historia_clinica`: `admin|admin_sin_config|salud|nivel|sin_agente|sin_subarea|fuera_salud|sin_config`), `n_registros` (NULL si denegado), `ip`, `user_agent`, `id_municipio`. Sin `activo`/`fecha_modificacion` (es un log, misma excepción al §10 que `emergencia_log`). Índices `ix_hc_acceso_ciudadano (id_ciudadano, fecha_hora DESC)` e `ix_hc_acceso_usuario (id_usuario, fecha_hora DESC)`; RLS deny-all; **append-only** con triggers `historia_clinica_acceso_no_update` / `_no_delete` (fn `historia_clinica_acceso_no_mutate`, patrón mig 83). Verificado en local: UPDATE y DELETE lanzan `historia_clinica_acceso es append-only`.
- **107b (seed, separado por §21):** clave `configuracion_general.id_area_salud` (tipo `integer`, `activo` explícito — en prod son NOT NULL sin default) resuelta **por nombre normalizado** del área ACTIVA "Secretaría de Salud" (**56 local / 57 prod**; las homónimas inactivas 1/7/33 de local quedan afuera por `a.activo = TRUE`), `ON CONFLICT (clave) DO UPDATE`; idempotente. Si el SELECT no encuentra el área, no inserta nada y el guard queda fail-closed para niveles 2-4 (`sin_config`); nivel 1 recibe `admin_sin_config`. Editable en Config → Sistema → "Atención".
- **Código que la usa:** `app/services/historia_clinica.py` (`permiso_historia_clinica` única fuente del permiso, `registrar_acceso`, `SQL_HISTORIA` = `UNION ALL` de las dos fuentes), `turnos.py` (`GET /turnos/atenciones/historia` + `/permiso`, registro dentro de la misma transacción con commit antes de responder — sin fila no hay respuesta; rate limit `hc:{id_usuario}` 60/min), React `web-app/src/modules/turnos/components/HistoriaClinica.tsx`. Smoke `backend/smoke_atenciones_historia.py` 61/61 en local (61 OK / 0 FAIL / 1 SKIP sin `--rate`; con `--rate` el caso 429 también pasa).

### Migración 106 + 106b — Guardia: atención derivada desde Emergencias (`backend/migrations/106_guardia_emergencia_atencion.sql` + `106b_guardia_seed.sql`)

**Aplicadas en local (asyncpg, script multi-statement) y prod (`apply_migration`, las dos) al 2026-09-06.** F4 del proyecto ATENCIÓN (`planes/PLAN_MODULO_ATENCION.md`). Decisión de César del mismo día: la Guardia vive en **Secretaría de Salud, subárea "Emergencias"**; y del 2026-09-01: las derivaciones del COM **no van con turno**.

- **106 (DDL):** (1) `emergencia_log.ck_emergencia_log_tipo_accion` recreado con dos tipos nuevos, `DERIVACION_GUARDIA` y `ATENCION_GUARDIA` (los triggers no-update/no-delete del log no se tocan). (2) Tabla `emergencia_atencion` (§10 + RLS): `id_emergencia_evento` NOT NULL, `id_espacio_ubicacion` NOT NULL (la Guardia), `id_ciudadano` NULL + `paciente_nombre` (el paciente no es necesariamente el denunciante), `motivo_derivacion` NOT NULL, `estado` CHECK `pendiente|atendida|ausente`, `derivado_en`/`id_usuario_deriva`, `id_agente_atiende`/`intervencion`/`recomendaciones`/`atendido_en`, CHECK `atendida ⇒ intervencion + atendido_en`. UNIQUE parcial `uq_emergencia_atencion_pendiente (id_emergencia_evento) WHERE activo AND estado='pendiente'` (una pendiente por evento → 409 al repetir), índices por ubicación+estado y por ciudadano (historia clínica F5).
- **106b (seed, separado por §21):** todo resuelto **por nombre normalizado** (el área de Salud es 56 en local y 57 en prod): subárea `Emergencias` bajo el área activa "Secretaría de Salud" (quedó **115 local / 82 prod**), espacio `Guardia` en esa subárea (`atendido=TRUE`, `prefijo_colero='GUA'`; **12 local / 9 prod**) y clave `configuracion_general.id_espacio_guardia` (tipo `integer`, `activo` explícito) apuntando a ese espacio, con `ON CONFLICT (clave) DO UPDATE`. Idempotente: re-corrido en local sin duplicar.
- **Código que la usa:** `app/services/guardia.py` (clave → espacio, `SELECT_ATENCION`, log sin importar routers), `emergencias.py::derivar_evento_a_guardia` (no toca el FSM), `turnos.py` (`/turnos/guardia/atenciones*`, landing y mesa con `es_guardia`). Smoke 23/23 en local.

### Migración 105 — Ciclo de llamado + colero (`backend/migrations/105_turnos_llamado_colero.sql`)

**Aplicada en local (asyncpg) y prod (`apply_migration`) al 2026-09-06.** F3 del proyecto ATENCIÓN (`planes/PLAN_MODULO_ATENCION.md`). Era la "mig 104" del plan; la 104 la tomó `tipo_tramite.id_subarea` el mismo día, así que el colero corrió a la 105 y la guardia a la 106.

DDL: `turnos.estado` += `llamado` y `ausente` (CHECK recreado) · `turnos.numero_diario` VARCHAR(10) + índice parcial · tabla **`turno_llamado`** (log append-only de llamados, §10 + RLS deny-all) · `espacios_agenda.token_pantalla` UUID UNIQUE (con backfill de los espacios existentes) y `espacios_agenda.prefijo_colero` VARCHAR(4).

**FSM:** `reservado → llamado → cumplido | ausente`; `reservado|llamado → cancelado`; `llamado → llamado` (re-llamado). Cumplir directo desde `reservado` sigue funcionando (mesa sin colero). Decisiones tomadas al implementar: el número se asigna **al primer llamado, no al reservar** (un turno que nunca se llama no consume número); el formato es correlativo de 3 dígitos con **prefijo opcional por ubicación**; **`ausente` NO libera el slot** (la ocupación espejo se mantiene como en `cumplido` — solo cancelar libera); ausente se acepta también desde `reservado`.

Backend: `PATCH /turnos/{id}/llamar` (advisory lock `colero:{id_espacio}:{fecha}` para la secuencia, re-llamar = mismo endpoint, CAS de estado, 422 si el turno no tiene ubicación) y `PATCH /turnos/{id}/ausente`; cumplir/cancelar ampliados a `llamado`; `GET /turnos/publico/pantalla/{token}` **sin auth** (en `turnos_publico.py`, no en el router autenticado) con rate limit de prefijo propio `pantalla:`. La pantalla proyecta **en SQL** solo número + "Nombre I." + puesto: apellido completo, DNI, prestación e id de turno nunca salen del backend.

Frontend: `PanelAtencion` en la Mesa del día (número, Llamar/Re-llamar/Atendido/Ausente, campo Puesto recordado en `localStorage`, "Abrir pantalla"/"Copiar link" solo nivel ≤ 2) y `/pantalla/:token` fullscreen con polling 5 s, tolerante a cortes de red, sumada a la whitelist de `web-app/index.html`. Ampliar `EstadoTurno` disparó 6 errores de typecheck (todos los `Record<EstadoTurno,…>` del módulo): la red funcionando.

**Bug cazado por verificar contra el backend y no contra el typecheck:** el panel filtraba con un param `fecha` que **`GET /turnos` no acepta** — FastAPI lo ignora en silencio y habría listado los turnos de todos los días. Corregido a `fecha_desde`/`fecha_hasta`.

Smokes: 18/19 + 12/12 contra local (el único FAIL fue del dato de prueba, un turno de otra fecha, no del código) + verificación navegando la mesa y la pantalla en `localhost:5173`.

### Migración 104 — Gestión responsable del tipo de trámite (`backend/migrations/104_tipo_tramite_subarea.sql`)

**Aplicada en local (asyncpg) y prod (`apply_migration`) al 2026-09-06.** Ordenamiento pedido por César para el smoke de datos de la demo: *"todo lo relacionado con trámites tiene que estar asociado a algo así como la Secretaría de Gobierno, esa sería el área, después la subárea tendrá que estar relacionada con el trámite"*. Tres decisiones suyas (AskUserQuestion): **(a)** las 7 subáreas del circuito cuelgan TODAS de la Secretaría de Gobierno (el expediente es de Gobierno aunque el tema sea de otra secretaría); **(b)** el área 1 pasa de `Gobierno` a `Secretaría de Gobierno` por consistencia con las otras cinco; **(c)** la relación tipo→subárea se hace explícita en vez de quedar implícita en el circuito.

DDL: `tipo_tramite.id_subarea` (FK `subarea` ON DELETE SET NULL, NULL permitido para tipos en borrador) + índice. **El área NO se guarda: se deriva por JOIN `subarea → area`** (misma regla que `tipo_reclamo`, [[project_tipo_reclamo_area_inconsistencia]]). No toca el FSM ni el scoping de §3 (que lee `agentes.id_subarea`): el destinatario del expediente sigue siendo polimórfico en `tramite`. Backfill de los 15 tipos activos de prod resuelto **por nombre de subárea** (los ids difieren entre entornos) — de paso corrige un desvío real: `aviso-obra` mandaba sus expedientes a Habilitaciones Comerciales en vez de Obras Particulares.

**Trampa §24 cazada aplicando local primero:** la primera versión hardcodeaba `id_area = 1` para reencuadrar las subáreas. En prod el 1 es Gobierno, pero **en local el 1 es "Salud"** → mandó las 7 subáreas del circuito a Salud. Corregido resolviendo el área por nombre (`LIKE '%gobierno%' AND activo`: prod → 1, local → 15 "Secretaria de Gobierno y Legal Tecnica"), y el rename solo matchea el nombre exacto `gobierno` para no tocar el área larga de local.

**Backend:** `id_subarea` en los 3 schemas (`TipoTramiteCreateIn/UpdateIn/AdminOut` + `TipoTramiteAdminListItem`), INSERT del POST, PUT (0 = desasignar, misma semántica que `sla_dias`) y **los DOS SELECT que arman la salida** — detalle `/tipos/{id}/admin` y listado `/tipos` (la trampa recurrente del módulo, [[feedback_columna_nueva_auditar_todos_los_select]]); el listado además ordena área → subárea → tipo. **Frontend:** columna "Gestión" en `ConfigTramites` (subárea + área debajo) y selector agrupado por área en `NuevoTipoModal` y `EditarTipoModal`, que consume `GET /agenda/catalogos/subareas` **por URL directa** para no armar dependencia cruzada entre módulos (mismo criterio que el select de ubicaciones de F2b de Atención).

**`seed_tramites.py` corregido — era el fondo del pedido:** el seed repartía las subáreas entre Gobierno y Servicios Públicos, `id_area_legal` tenía un bug de precedencia (`LIKE '%legal%' OR LIKE '%gobierno%' AND activo` se evalúa `A OR (B AND C)`) y `upsert_subarea` reactivaba una subárea existente **pero nunca le corregía el área** → el ordenamiento dependía del estado previo de la base. Ahora las 7 van al área de gobierno resuelta por nombre (falla ruidoso si no existe), el upsert reencuadra siempre, y un bloque final asigna la gestión de los 15 tipos por mapa código→subárea. Verificado corriendo el seed en local: 9 tipos, 1 sola área, 0 sin gestión.

**En la misma sesión, sin migración:** se configuró el catálogo para que el ciclo de vida de la mig 101 ACTÚE — `espera_iniciador=TRUE` en los 6 estados de espera al vecino (subsanación ×4, pago pendiente, subsanar documentación) y `sla_dias` 2-4 días (`2 + id % 3`) en los 15 tipos activos, local y prod. Los 2 expedientes vivos que caían bajo el timer (`HAB-LPL-2026-0001`, `CAR-LPL-2026-0002`, empresa con mail real, parados 122 y 130 días) tenían el reloj puesto a cero para no dispararles 4 mails y el desistimiento automático. Backups en `_backup_ciclo_vida_2026_09_06` y `_backup_agrupacion_tramites_2026_09_06` (prod).

### Migración 103 — Ubicación de atención (`backend/migrations/103_*.sql`, proyecto Atención F1)

**Aplicada en local y prod al 2026-09-01.** `tipo_prestacion.id_espacio_ubicacion` + `turnos.id_espacio_ubicacion` (copiada al reservar en las 3 vías) + backfill + índice. Detalle del proyecto en `planes/PLAN_MODULO_ATENCION.md`. **Verificado el 2026-09-06:** no hubo que re-correr el backfill tras el deploy — el último turno de prod es del 2026-07-06, anterior a la migración.

### Migración 102 — Foto de perfil del vecino (`backend/migrations/102_ciudadanos_foto_perfil.sql`)

**Aplicada en local (psycopg2) y prod (`apply_migration`) al 2026-08-30.** Esquema propuesto por Roy (2026-07-06) y aprobado por César: `ciudadanos.foto_path` + `foto_actualizada_en` (NULL = sin foto). El binario vive en el bucket privado de adjuntos (`reclamos-adjuntos`, el default de `storage.py`), path fijo `perfiles/{id_ciudadano}.jpg` con `x-upsert` (1 foto por vecino, re-subir pisa, sin huérfanos). Endpoints `POST/DELETE /api/v1/publico/perfil/foto` (multipart, solo JPEG, 1 KB..512 KB, ≥100×100 px — dimensiones leídas del SOF sin Pillow, que no está en requirements) y `foto_url` firmada (TTL 1 h) en `GET /publico/perfil`. Smoke `smoke_publico_perfil_avisos.py` pasos 12b-12h. Contrato §10.

### Migración 101 + 101b — Ciclo de vida del trámite hacia el vecino (`backend/migrations/101_tramites_ciclo_vida_vecino.sql` + `101b_tramites_ciclo_vida_seed.sql`)

**Aplicadas en local (psycopg2) y prod (`apply_migration` + `execute_sql` para el seed) al 2026-08-30.** Decisiones de César del mismo día (4 preguntas cerradas). DDL: `tipo_tramite.sla_dias` (NULL = default global) · `tipo_tramite_estado.espera_iniciador` (flag "espera al vecino") · `tramite.desist_aviso_nivel/desist_aviso_en` (tracking del timer) · `ck_tramite_resultado` + `'desistido'` · `ck_tramite_archivado_motivo` + `'desistimiento'` · ledger + `'aviso_iniciador'` · `ck_ciudadano_aviso_tipo` + `'tramite_estado'`/`'tramite_pendiente'` · `encuesta_envio.id_tramite` (4ª rama, XOR de 4, índice parcial) · índice parcial de trámites vivos. Seed 101b SEPARADO: plantilla CSAT `tipo='tramites'` + 6 claves de `configuracion_general` (`tramite_desistimiento_activo`, `tramite_sla_dias_default`=30, `..._aviso1_dias`=30, `..._aviso2_dias`=60, `tramite_desistimiento_dias`=90, `..._aviso_final_horas`=72; INSERT con `tipo`+`activo` explícitos, `ON CONFLICT (clave)` — UNIQUE verificado en prod). Motor en `services/tramites/ciclo_vida.py`: resultado derivado de la transición final (aprobar/rechazar), aviso PWA + push + encuesta al terminar, timer de desistimiento en el cron diario (avisos 1/2/final + desistido automático como marca paralela), notificación interna al colectivo; `archivar_inactivos` excluye los estados `espera_iniciador`. Builder: SLA en tipo + flag en estado (PATCH in-place `/estados/{id}/espera-iniciador`, editable en versiones publicadas). Smoke `smoke_tramites_ciclo_vida.py` 23/23 (solo local). **Prod arranca con 0 estados marcados `espera_iniciador` y sin `sla_dias` por tipo → el timer no actúa hasta que César configure el catálogo.** Reglas vivas en las skills `modulo-tramites`, `modulo-encuestas` y `modulo-app-vecinos`.

### Migración 100 — `ciudadanos.telefono` VARCHAR(10) → VARCHAR(15) en prod (`backend/migrations/100_ciudadanos_telefono_15.sql`)

**Aplicada en prod (`apply_migration`) al 2026-08-30; en local es no-op (ya estaba en 15).** Drift §24 cazado por el smoke de `PUT /publico/perfil` contra prod: el backoffice (`schemas/buc.py`, `max_length=15`) y local aceptaban hasta 15, prod truncaba en 10 → `StringDataRightTruncation` (500) para cualquier teléfono con espacios/guiones o código de país. Solo ensancha (610 activos, todos ≤ 10 chars). En el mismo commit el `PUT /publico/perfil` normaliza el teléfono con `_validar_telefono_arg` (10 dígitos sin 0 de área, guardado digit-only como la alta pública) y convierte `DataError`/`IntegrityError` del UPDATE en 422.

### Migración 99 — Bandeja de avisos del vecino (`backend/migrations/99_ciudadano_aviso.sql`)

**Aplicada en local (psycopg2) y prod (`apply_migration`) al 2026-08-30.** Tabla nueva `ciudadano_aviso` (FK `ciudadanos` ON DELETE CASCADE, `tipo` con CHECK `reclamo_estado|emergencia_estado|municipio`, `titulo/mensaje/url_destino/recurso_tipo/recurso_id`, `leido/leido_en`, estándar §10 completo con `id_usuario_*` NULL porque el vecino no es `usuarios`) + 2 índices parciales (bandeja por ciudadano/fecha; no leídos) + RLS habilitada sin políticas. Pendiente del traspaso PWA 2026-07-16: la pantalla `/alertas` no tenía backend. Los avisos los persisten los hooks post-commit de `services/push.py` (vía `services/avisos.py`) ANTES del push, así cubren todas las vías de cambio de estado (reclamos.py, ordenes_trabajo.py, emergencias.py) sin tocar los routers. Endpoints `GET/PATCH/POST /api/v1/publico/avisos*` + `avisos.no_leidos` en `/publico/portal/mi-resumen`. En el mismo commit (`9e2cdf3`): `GET/PUT /publico/perfil` y `GET /publico/reclamos/geo/reverse` (sin migración). Smoke `smoke_publico_perfil_avisos.py` 27/27. Contrato: `docs/contrato_api_publica.md` §4/§10/§11.

### Migración 98 + 98b — Encuestas CSAT para Entradas (`backend/migrations/98_encuestas_entradas.sql` + `98b_encuestas_entradas_seed.sql`)

**Aplicadas en local (asyncpg) y prod (`apply_migration` + `execute_sql` para el seed) al 2026-07-18.** Tercera rama del polimorfismo de `encuesta_envio` (patrón mig 72): `id_evento_reserva` FK a `evento_reservas` con `ON DELETE RESTRICT` (verificado en prod que las FKs de `id_reclamo`/`id_turno` son RESTRICT), `ck_encuesta_envio_origen` XOR de 3, tipo `'entradas'` en `ck_encuesta_plantilla_tipo`, índice parcial. Seed 98b SEPARADO (atomicidad §21): plantilla "Encuesta de asistencia a eventos" (likert5 + texto_libre). El disparo vive en `agenda_v2._patch_reserva_estado` al acreditar (`asistio`), cubre PATCH por id y acreditar-QR. Detalle vivo en la skill `modulo-encuestas`.

### Migración 97 — Alerta de pánico prioritaria en Emergencias (`backend/migrations/97_emergencias_es_panico.sql`)

**Aplicada en local (asyncpg) y prod (`apply_migration`) al 2026-07-18.** `emergencia_evento.es_panico BOOL NOT NULL DEFAULT FALSE` + índice parcial de alertas abiertas + backfill por prefijo normalizado sobre `observaciones_recepcion` (la tabla NO tiene columna `descripcion` — quirk cazado al implementar; 0 filas backfilleadas en prod). El flag lo setea server-side la vía pública del vecino al detectar "ALERTA DE PANICO"; notificación in-app+mail a operadores COM con fallback a admins; tablero con orden es_panico-primero + card destacada + banner + sonido. Detalle vivo en la skill `modulo-emergencias`.

### Migración 96 — Política de renovación de credenciales (`backend/migrations/96_password_renovacion.sql`)

**Aplicada en local (asyncpg) y prod (`apply_migration`) al 2026-07-18.** Idea de César del mismo día. `usuarios.password_actualizada_en TIMESTAMPTZ DEFAULT NOW()` (backfill NOW(): el reloj arranca ese día, nadie es forzado de inmediato) + clave `password_renovacion_dias` en `configuracion_general` (default `365`, `0` = desactivada, editable en Config → Sistema §41). El backend (`auth.py` login, commit `857c245`) marca `debe_cambiar_password=TRUE` al loguear con clave vencida — reusa el gate de cambio forzado de mig 78; el timestamp se reinicia en los 3 puntos de cambio de clave (self-service, recovery por token, reset por admin). **Drift cazado al aplicar en prod:** `configuracion_general.activo` es NOT NULL SIN default en prod (local tiene default TRUE) → el INSERT del seed lleva `activo` explícito (caso §24, tercera vez que muerde).

### Migración 95 — Anti-carrera TOCTOU en turnos y reservas de eventos (`backend/migrations/95_anti_carrera_turnos_reservas.sql`)

**Aplicada en local (asyncpg) y prod (`apply_migration`) al 2026-07-18.** Segunda ronda de la auditoría de seguridad 2026-07 (hallazgos [14][15][37][39]). Tres índices UNIQUE **parciales**: `uq_turnos_slot_agente` y `uq_turnos_slot_espacio` sobre `turnos (recurso, fecha, hora_inicio) WHERE activo AND estado <> 'cancelado'` (un solo turno vigente por slot exacto; cancelar libera el slot), y `uq_evento_reservas_ciudadano_vigente` sobre `evento_reservas (id_evento, id_ciudadano) WHERE activo AND id_estado_reserva <> <cancelada>` (máximo UNA reserva no-cancelada por ciudadano+evento — regla global decidida por César 2026-07-18; el id de `cancelada` se resuelve dinámicamente en un DO block, es 3 en ambos entornos). Pre-verificado 0 duplicados en ambas bases (los pares repetidos históricos incluían una cancelada → fuera del predicado; sin limpieza de datos). En el mismo commit (`b9a7dc9`): advisory locks transaccionales (`advisory_lock_tx` por recurso+fecha / ciudadano+día / DNI), `SELECT ... FOR UPDATE` del evento antes del cupo (`lock_evento_row`, 3 vías), `IntegrityError`→rollback+409 en todos los sitios de escritura, CAS de estado en cancelar/cumplir/reprogramar/asistio, guard nuevo `asistio` sobre cancelada→409, y el check de duplicado también en el backoffice de reservas. Smoke de concurrencia in-process 13/13 PASS. Reglas vivas en las skills `modulo-turnos-entradas` y `modulo-agenda`.

### Migración 93 — Geoposicionamiento de espacios de atención (`backend/migrations/93_espacios_lat_lon.sql`)

**Aplicada en local (psql) y prod (`apply_migration`) al 2026-07-02.** Agrega `espacios_agenda.latitud`/`longitud NUMERIC(10,7) NULL` (mismo tipo que reclamos/BUC/emergencias). Motivación: el Dashboard "Resumen de actividad municipal" muestra capas geoposicionadas — espacios con pin propio, y turnos/entradas ubicados vía su espacio. En la misma sesión: endpoint agregado `GET /api/v1/dashboard/resumen` (router `dashboard.py`, conteos de 6 tarjetas + 4 capas geo en una pasada, `::float` en lat/lon porque NUMERIC sale Decimal→string en dicts crudos), `EspacioFormModal` con bloque §23 (`DireccionGeoField`, compone `GeocodingSearch`+`MapaPicker` de Reclamos), y el campo dinámico `direccion` de Trámites pasó a persistir `{texto, lat, lon}` en `datos_jsonb` (retro-compat con string plano; validador en `services/tramites/creacion.py`). Reglas vivas en CLAUDE.md §4 (fila Dashboard) y §23.

### Migración 89 — Tipo `bloqueo` en ocupaciones (`backend/migrations/89_ocupaciones_tipo_bloqueo.sql`)

**Aplicada en local (psql) y prod (`apply_migration`) al 2026-06-12.** Recrea los CHECKs de `ocupaciones`: `ck_ocup_tipo` acepta `bloqueo` (4º tipo) y `ck_ocupacion_consistencia` gana la rama `bloqueo` con las 3 FKs NULL. Permite el cierre manual de un recurso sin entidad asociada (espacio en mantenimiento, agente/equipo afectado a otra tarea) — antes ningún tipo lo permitía Y `existe_recurso` ni siquiera validaba espacios (404 en el POST manual, hallazgo de la revisión integral de Agenda). El backend exige `motivo` (schema `OcupacionCreate`); UI en `OcupacionModal` (tipo bloqueo + select de espacios); bloque gris en grilla; `descripcion_corta_sql` rama `'Bloqueo: <motivo>'`. En el mismo commit (`f69291f`) fue el guard `require_operador` (nivel ≤ 3) en las 14 mutaciones de `agenda_v2.py`. Verificado E2E en prod: bloqueo del Salón de Usos Múltiples excluyó los slots del autoservicio de turnos y al eliminarlo volvieron; consultor nivel 4 real recibe 403 al mutar y 200 al leer. Reglas vivas en CLAUDE.md §27.

### Migración 88 — Foto de perfil del usuario (`backend/migrations/88_usuarios_foto_url.sql`)

**Aplicada en local y prod al 2026-06-12.** Agrega `usuarios.foto_url VARCHAR(500)` (NULL/vacía = avatar con iniciales). La sube el propio usuario desde el dropdown del topbar del shell ("Cambiar foto…", PNG/JPG ≤2MB): `POST /auth/me/foto-upload-url` firma la URL (bucket público `config-assets`, paths `usuarios/{id}/avatar-{uuid}.{ext}`, mismo flujo que el logo del municipio §26) → PUT del binario directo a Storage → `PUT /auth/me/foto` persiste. `foto_url` viaja en `/auth/login` y `/auth/me` (SELECT de `get_current_user`). En la misma sesión se entregó el resto del rediseño del menú de usuario: `cargo_nombre` derivado del agente vinculado (sin migración), modo oscuro del DS (`[data-theme="dark"]`, §13) y link a Guías. Reglas vivas en CLAUDE.md §13/§14.

### Migración 87 — Bbox de geocoding configurable (`backend/migrations/87_geo_bbox_config.sql`)

**Aplicada en local y prod al 2026-06-12.** Tres claves nuevas en `configuracion_general` (`geo_bbox_centro_lat` `-34.5305`, `geo_bbox_centro_lon` `-58.4779`, `geo_bbox_delta_grados` `0.27`, tipo `string` — son decimales) que hacen configurable el sesgo geográfico del buscador de direcciones (§23), antes hardcodeado en constantes `GEO_BBOX_*` de `geo.py`. El backend las lee en `geo.py::_bbox_municipio()` con cache TTL 5 min y sesión propia (`AsyncSessionLocal`, porque `geocodificar_direccion` corre también desde routers públicos sin DB inyectada); las constantes quedan como fallback ante claves ausentes/inválidas. Editables en Config → Sistema (sección "Búsqueda de direcciones"). Idempotente (`ON CONFLICT DO NOTHING`), DO block que detecta la columna `tipo` (drift prod/local, patrón 75b). Verificado en local con test en vivo (config + Nominatim, resultados dentro del bbox).

### Migración 86 — Historia de atención en Turnos (`backend/migrations/86_turno_atencion.sql`)

**Aplicada en local y prod al 2026-06-11.** Agrega `tipo_prestacion.registra_atencion` (BOOL NOT NULL DEFAULT FALSE — marca a nivel prestación, NO del espacio, que al cumplir cada turno se registra una atención) y crea **`turno_atencion`** (1:1 con el turno por UNIQUE `id_turno`, FKs a `turnos`/`ciudadanos`, `intervencion` NOT NULL + `recomendaciones`, estándar §10, índice parcial por `id_ciudadano`, RLS deny-all — dato de salud sensible Ley 25.326). Registro genérico de atención (sirve para atención médica o regular), append-only de hecho. Post-mig se marcaron por nombre (`ILIKE '%odontolog%'`) las dos prestaciones demo de Odontología en local y prod (UPDATE separado del DDL). Reglas vivas en CLAUDE.md §33 ("Historia de atención").

### Migración 91 — Override de disponibilidad de equipos sin agentes (`backend/migrations/91_equipos_disponibilidad_override.sql`)

**Aplicada en local y prod al 2026-06-15.** Data-only: clave `configuracion_general.equipos_sin_agentes_usan_horario_propio` (boolean, default `'false'`, editable en Config → Sistema §41). Acompaña el cambio de modelo de esa sesión: la disponibilidad de una cuadrilla es la **unión de los horarios de sus agentes** (no su horario propio) — ver §27. Con el override en `true`, un equipo SIN agentes usa su horario propio cargado en `disponibilidad_recurso(tipo_recurso='equipo')`. El INSERT detecta la columna `tipo` (NOT NULL en prod, ausente en local — drift §24/§41) con el patrón DO-block de `75b`. Idempotente (`ON CONFLICT DO NOTHING`). Contexto del bug que motivó el cambio (dos endpoints calculaban la disponibilidad de equipo distinto y divergían) en memoria [[feedback_misma_magnitud_dos_endpoints_diverge]].

### Migración 90 — Recovery interno + DNI de agente (`backend/migrations/90_recovery_interno_y_dni_agente.sql`)

**Aplicada en local y prod al 2026-06-13** (commit `f5fa95f`). Recovery de credenciales para usuarios internos + DNI en agentes. (Bitácora detallada pendiente — registrada acá para mantener la numeración; el detalle vive en el commit.)

### Migración 85 — Numerador anual de Emergencias (`backend/migrations/85_emergencias_numerador_anual.sql`)

**Aplicada en local y prod al 2026-06-10** (cierre del pendiente "reset anual" de la mig 83). Reemplaza la secuencia global `emergencia_evento_numero_seq` por la tabla **`emergencia_numerador (anio PK, ultimo_numero)`** con UPSERT atómico dentro de `fn_generar_numero_emergencia` (patrón `tipo_tramite_numerador` §35): año nuevo ⇒ fila nueva que arranca en 1 — **reset anual implícito, sin cron**. Backfill idempotente (`GREATEST` sobre el máximo ya emitido por año) y `DROP SEQUENCE` de la global. RLS deny-all. Verificado: local continuó la numeración sin saltos (EM-2026-000026+); prod, que no tenía eventos, arrancó en `EM-2026-000001`. En la misma sesión se cerró la **Fase 5** del plan (router `publico_emergencias.py`, sin migración — reusa migs 82-83), el smoke creció a 64 asserts (scoping nivel 3 + Fase 5), se generó `docs/manual_emergencias.html` y se sembraron datos demo permanentes en prod (eventos EM-1..11 en todos los estados + operador COM + vecino demo DNI 30555444).

### Migración 84 — Permiso del módulo Emergencias (`backend/migrations/84_modulo_emergencias_permisos.sql`)

**Aplicada en local y prod al 2026-06-10** (Fase 4 del plan). Fila `emergencias` en el catálogo `modulos` (§30) con `min_nivel_acceso=3` — habilita el ítem del sidebar `data-modulo="emergencias"` (primero del nav, pedido del usuario) y espeja el guard nivel≤3 del backend. Frontend React `web-app/src/modules/emergencias/` (Tablero con polling 30s + Recepción de llamado + Detalle con FSM/historial) registrado en el shell React y en `index.html`. Tokens `--prio-p1/p2/p3` agregados al DS y a `tokens.css`.

### Migración 83 — Eventos de Emergencias + log append-only (`backend/migrations/83_emergencias_eventos.sql`)

**Aplicada en local y prod al 2026-06-10** (Fase 3 del plan `planes/PLAN_MODULO_EMERGENCIAS.md`). Crea `emergencia_contacto_eventual` (denunciante cargado al vuelo, índices por dni/teléfono/nombre), `emergencia_evento` (transaccional principal: FKs a catálogos mig 82 + `subarea`/`ciudadanos`/`usuarios`, CHECK de denunciante anónimo-XOR-BUC-XOR-eventual, CHECK de veracidad, timestamps de KPI recepción/despacho/arribo/cierre) y `emergencia_log` (**append-only**: sin `activo`/`fecha_modificacion`, triggers `emergencia_log_no_update`/`_no_delete` que rechazan toda mutación — verificados con UPDATE/DELETE reales en local). Numeración `EM-YYYY-NNNNNN` vía secuencia + trigger BEFORE INSERT `trg_numero_emergencia` (patrón `trg_nro_reclamo`), verificado con `pg_trigger` en prod. RLS deny-all en las 3 tablas. Endpoints de Fase 3 en `routes/emergencias.py` (contactos eventuales + búsqueda unificada de denunciantes + eventos con FSM y promoción a BUC); smoke `smoke_emergencias.ps1` 43/43 OK en local.

### Migración 82 — Catálogos del módulo Emergencias (`backend/migrations/82_emergencias_catalogos.sql`)

**Aplicada en local y prod al 2026-06-10** (Fase 2 del plan `planes/PLAN_MODULO_EMERGENCIAS.md`). Crea las 6 tablas catálogo del COM: `emergencia_organismo_derivacion`, `emergencia_canal_ingreso`, `emergencia_prioridad`, `emergencia_estado`, `emergencia_tipo` (FK a `subarea` + UNIQUE `(id_subarea, codigo)`), `emergencia_subtipo` (FK a tipo + UNIQUE `(id_tipo, codigo)`). PKs `id_<tabla>`, estándar §10 completo, RLS deny-all en las 6. Solo DDL — el seed va aparte: `backend/seed_catalogos_emergencias.py` lee `Tablas Iniciales/emergencia_*.csv` y genera SQL idempotente (ON CONFLICT, FKs por código/nombre normalizado); modo `--emit-sql` para prod vía MCP. Seedeado en ambos entornos con conteos idénticos: 34 tipos Policía Municipal (taxonomía RESO-2022-166 MinSeg PBA) / 16 tipos Defensa Civil / 147 subtipos / 12 organismos / 7 estados / 2 canales / 3 prioridades. Router de lectura `routes/emergencias.py` (7 GET, guard JWT a nivel router) registrado en `main.py`.

### Migración 81 — Subáreas de Seguridad para módulo Emergencias (`backend/migrations/81_emergencias_subareas_seguridad.sql`)

**Aplicada en local y prod al 2026-06-10** (Fase 1 del plan `planes/PLAN_MODULO_EMERGENCIAS.md`). Data-only: crea las subáreas **"Policía Municipal"** y **"Defensa Civil"** bajo el área "Secretaría de Seguridad" **activa** de cada entorno, resuelta por nombre normalizado (sin tildes) + `activo=TRUE` — nunca por ID, porque los canónicos del cleanup de mig 26 difieren (local: id 8 sin tilde; prod: id 28 con tilde). Idempotente (NOT EXISTS por nombre normalizado). Resultado: local subáreas 90/91 bajo área 8; prod subáreas 76/77 bajo área 28. Las áreas duplicadas inactivas NO se tocaron. La verificación previa confirmó 0 tablas `emergencia_*`/COM preexistentes en ambos entornos (greenfield para Fase 2).

### Migración 80 — RLS en catálogos legacy (`backend/migrations/80_rls_catalogos_legacy.sql`)

**Aplicada en local y prod al 2026-06-09.** Disparada por el mail del advisor de Supabase `rls_disabled_in_public` (08-jun): `actividades`, `nacionalidades` y `tipos_representacion` eran las únicas tablas de `public` sin Row-Level Security — legibles/escribibles por cualquiera con la URL del proyecto + anon key vía PostgREST. Fix: RLS habilitado SIN políticas (patrón deny-all de mig 57 / §26). El backend no se afecta (conecta como `postgres`, dueño de las tablas, que bypassea RLS — verificado post-fix con `GET /publico/alta/nacionalidades` 200 en prod). El DO block tolera el drift local/prod del nombre (`tipo_representacion` singular en local, `tipos_representacion` plural en prod). Verificado: 0 tablas sin RLS en ambos entornos. En la misma sesión se habilitó RLS en `used_photos` del proyecto Supabase `zaris-news-bot` (otro proyecto, sin repo acá).


---

# Módulo Agenda — bitácora de implementación (extraído de CLAUDE.md §27, 2026-05-26)

> Histórico de cómo se construyó Agenda (migraciones, seeds demo, sub-fases entregadas, pendientes ya cerrados). Las **reglas vivas** (convenciones, bitmask, verbos HTTP, performance) quedaron en CLAUDE.md §27.

## Migraciones de Agenda (aplicadas local + prod 2026-05-12/13)

| # | Archivo | Qué hace |
|---|---|---|
| 30 | `30_agenda_municipios_y_tipo_reclamo.sql` | Crea `municipios` + ALTER `tipo_reclamo` (`duracion_estimada_min INT DEFAULT 60`, `asignacion_a VARCHAR(10) DEFAULT 'agente'` CHECK `agente|equipo`) |
| 31 | `31_agenda_catalogos.sql` | `estado_evento` (activo,finalizado,cancelado) + `estado_reserva` (reservada,asistio,cancelada) |
| 32 | `32_agenda_eventos_y_reservas.sql` | `eventos` + `evento_encargados` + `evento_reservas` |
| 33 | `33_agenda_ocupaciones.sql` | `ocupaciones` (tabla única con CHECK de consistencia por tipo `ot|evento|turno`) |
| 34 | `34_agenda_auditoria_y_conflictos.sql` | `conflictos_log` + `agenda_audit_log` |
| 35-37 | (autoservicio + defaults) | tokens públicos, defaults y NOT NULL. Ver tabla de migs arriba. |
| 39 | `39_agenda_legacy_dropear_y_estandarizar.sql` | Drop 9 tablas legacy vacías (`agenda_agente/servicio/lugar/...`, `turnos` legacy, `areas`). Estandariza `agenda_clase`/`agenda_feriado` al §10. Crea `ausencias_agente`. Cleanup FKs a `areas`. Snapshots `_backup_*_2026_05_13`. |
| 40-43 | (espacios + disponibilidad) | `espacios_agenda` + `espacio_agentes` + `disponibilidad_recurso`; CHECK `tipo_recurso` agrega `espacio`; `eventos.id_espacio`. |

Todas estándar §10 completo, PKs `id_<tabla>`, TIMESTAMPTZ, idempotentes.

Seed demo (`seed_agenda.py`): 4 agentes, 1 equipo, 1 evento "Vacunacion antigripal", 2 reservas, 3 ocupaciones.

## Sub-fases entregadas

- **1.B limpieza legacy** ✅ 2026-05-13 (mig 39). Detalle arriba.
- **2 Backend API** ✅ 2026-05-10: 22 endpoints en `agenda_v2.py`, servicios en `services/agenda.py`, schemas en `schemas/agenda_v2.py`. 13/13 E2E OK.
- **3.A Frontend React** ✅ 2026-05-10: módulo `web-app/src/modules/agenda/` (Timeline, Mensual, Eventos, Conflictos + modales).
- **3.B Drag & Drop** ✅ 2026-05-11: `@dnd-kit/core@6.3.1`, PointerSensor + KeyboardSensor, mover/reasignar/crear-desde-OT. `OcupacionUpdate` acepta `tipo_recurso`/`id_recurso`.
- **B1 Espacios + Disponibilidad (backend)** ✅ 2026-05-13: routers `agenda_espacios.py` + `agenda_disponibilidad.py`; `disponibilidad_efectiva()` + `_merge_rangos()`; schemas nuevos (`DisponibilidadRangoEfectivo`, `EventoEnCalendarioOut`, `CalendarioSemanaOut`, etc.); `/agenda/semana` nuevo. Compat retro 100%.
- **B2 Frontend** ✅ 2026-05-14 (commit `dc9bd7a`): 4 tabs (Vistas/Eventos/Conflictos/Config), sub-toggle Día/Semana/Mes, pills de tipo de recurso, CRUD de espacios y disponibilidad. Componentes: `VistasView`, `WeeklyView`, `ConfigView`, `RecursoTogglePills`, `EspaciosConfig`, `DisponibilidadConfig`, etc. Hallazgo fixeado: drift `id_municipio NULL` entre `/recursos/conteos` y grilla.
- **Pendientes post-B2** todos cerrados 2026-05-14 (commit `6738479`): items `data-modulo` duplicados, eventos sin asignar en grilla, badge falta-vincular-agentes, drag en vista Semana, KeyboardSensor, título residual.

---

# §35 Trámites — bitácora completa (archivada desde CLAUDE.md 2026-05-31)

Extraída al optimizar CLAUDE.md. La versión condensada vive en §35 del CLAUDE.md vigente. Esto es el detalle histórico de fases 1/2/3, smokes, verificaciones E2E y repasos de Roy.

## 35. Módulo Trámites / Expedientes

Gestión de expedientes administrativos tipo "ventanilla" (entrada de documentación → circuito interno → resolución). Diseñado para flujos multi-área, firmas digitales y numeración correlativa por tipo.

### Filosofía de diseño

- **Separación catálogo / instancia**: el catálogo (`tipo_tramite`, `tipo_tramite_version`, `_campo`, `_estado`, `_transicion`, `_documento_requerido`) define el FSM y los campos de cada tipo de trámite. Las instancias (`tramite`, `tramite_movimiento`, `tramite_documento`, `tramite_firma`) son los expedientes reales.
- **Versionado del circuito**: cada tipo tiene versiones numeradas (`tipo_tramite_version`). Un trámite instanciado queda vinculado a la versión que estaba publicada al momento de crearse — cambiar el circuito no altera trámites en curso.
- **FK circular diferida**: `tipo_tramite.id_version_publicada → tipo_tramite_version` y `tipo_tramite_version.id_tipo_tramite → tipo_tramite` se resuelven con `DEFERRABLE INITIALLY DEFERRED`.
- **Numeración atómica**: `tipo_tramite_numerador` con `INSERT ... ON CONFLICT DO UPDATE SET ultimo_numero + 1 RETURNING` evita race conditions. Formato: `{prefijo}{sep}{codigo_municipio}{sep}{anio}{sep}{correlativo_padded}` → ej. `POD-LPL-2026-0001`.
- **Ledger append-only**: `tramite_movimiento` registra cada acción (creacion, pase, cambio_estado, firma, etc.) como fila nueva. Nunca se modifica.
- **Iniciador polimórfico**: `iniciador_tipo ∈ {ciudadano, empresa, area_interna}` + CHECK que enforce exactamente una de `{id_ciudadano_iniciador, id_empresa_iniciadora, id_subarea_iniciadora}` según el tipo.
- **Destinatario polimórfico**: `destinatario_actual_tipo ∈ {subarea, equipo, agente}` + CHECK `ck_tramite_destinatario` con 4 ramas (NULL / subarea / equipo / agente), exactamente una de `{id_subarea_actual, id_equipo_actual, id_agente_actual}` poblada según el tipo. **`agente` = destinatario directo a una persona** (mig 66, sesión 2026-05-27): pasar a un agente le asigna el trámite a esa persona (aparece en SU bandeja, nadie más lo toma). Fiel al modelo Mesa Digital de VL (origin/destination con tipo `user|area|subarea|group`). **Si agregás una ruta nueva que cambie el destinatario o lleve a estado final, el UPDATE DEBE setear las 3 FKs (`id_subarea_actual`/`id_equipo_actual`/`id_agente_actual`) coherente con el tipo, o viola el CHECK** — cazado en `transicionar_tramite`, que omitía `id_agente_actual` y habría tirado 500 al transicionar un trámite ya asignado a un agente. Ver [[project_tramites_destinatario_agente_y_mi_bandeja]].

### Tablas

**Catálogo (7 tablas):**

| Tabla | PK | Rol |
|---|---|---|
| `tipo_tramite` | `id_tipo_tramite` | Catálogo maestro con código único, prefijo de numeración, iniciadores permitidos, config de número |
| `tipo_tramite_version` | `id_tipo_tramite_version` | Versión del circuito (v1, v2…). FK circular deferida. `publicada=TRUE` = activa |
| `tipo_tramite_campo` | `id_tipo_tramite_campo` | Campos del formulario de inicio (tipo_dato, orden, opciones_jsonb) |
| `tipo_tramite_estado` | `id_tipo_tramite_estado` | Estados del FSM (codigo, etiqueta, color, es_inicial/es_final) |
| `tipo_tramite_transicion` | `id_tipo_tramite_transicion` | Arco del FSM (origen→destino, quien_puede_jsonb, requiere_comentario/adjunto) |
| `tipo_tramite_documento_requerido` | `id_tipo_tramite_documento_requerido` | Docs que el iniciador/área debe adjuntar (obligatorio, formatos, requiere_firma) |
| `tipo_tramite_numerador` | `(id_tipo_tramite, anio, id_municipio)` | Contador correlativo atómico |

**Instancias (5 tablas):**

| Tabla | PK | Rol |
|---|---|---|
| `tramite` | `id_tramite` | Expediente instanciado. `numero_expediente` único. Polimorfismo iniciador + destinatario |
| `tramite_movimiento` | `id_tramite_movimiento` | Ledger append-only. UNIQUE `(id_tramite, orden_secuencial)` |
| `tramite_documento` | `id_tramite_documento` | Adjunto real (storage_path, sha256, mime_type, size_bytes) |
| `tramite_firma` | `id_tramite_firma` | Firma digital solicitada/aplicada. Polimorfismo: agente / subarea / equipo |
| `tramite_relacion` | `id_tramite_relacion` | Vínculo entre trámites (asociacion_simple, derivacion, sustitución) |

Todas siguen estándar §10: `activo BOOLEAN NOT NULL DEFAULT TRUE`, `id_municipio INT NOT NULL`, `fecha_alta TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `fecha_modificacion TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `id_usuario_alta`, `id_usuario_modificacion`.

### Migraciones

| # | Archivo | Contenido |
|---|---|---|
| 47 | `47_tramites_catalogos.sql` | Agrega `codigo_corto` a `municipios` si falta. Crea las 7 tablas catálogo. FK circular deferida. |
| 48 | `48_tramites_instancias.sql` | Crea las 5 tablas instancia con todos los CHECK constraints. |
| 49 | `49_tramites_indices.sql` | 12 índices (destinatario, estado actual, número, movimientos, firmas pendientes). |

**Aplicadas en local (zaris_dev) y en prod (Supabase) al 2026-05-16.** Las 5 tablas catálogo + 5 instancia + columnas de auditoría (mig 50) están en ambos entornos. Verificable con `to_regclass('public.tramite')` + chequeo de `id_usuario_alta/modificacion` en `information_schema.columns`.

### Seeds

`backend/seed_tramites.py` — idempotente, crea:
- 7 subareas del circuito (Mesa de Entradas, Habilitaciones, Bromatología, Obras Particulares, Legales, RRHH, Espacios Verdes)
- 9 tipos de trámite con versión publicada v1 (campos, estados, transiciones, docs requeridos):
  - `poda-arbol` (POD) — ciudadano/empresa, 5 estados, 5 transiciones
  - `pedido-informe` (INF) — area_interna, 4 estados, 3 transiciones
  - `licencia-ordinaria` (LIC) — ciudadano, 5 estados, 4 transiciones
  - `habilitacion-comercial` (HAB) — empresa, 6 estados, 6 transiciones
  - `cambio-domicilio-comercial` (CDC) — empresa, 4 estados, 3 transiciones
  - `transferencia-habilitacion` (THC) — empresa, 5 estados, 4 transiciones
  - `inspeccion-bromatologica` (BRO) — ciudadano/empresa, 4 estados, 3 transiciones
  - `cartel-publicitario` (CAR) — ciudadano/empresa, 5 estados, 4 transiciones
  - `recurso-administrativo` (REA) — ciudadano/empresa, 5 estados, 4 transiciones
- 20 trámites instanciados en estados variados con movimientos, documentos y 2 relaciones entre trámites

Comando:
```powershell
cd backend
$env:ENV_FILE=".env.local"; python seed_tramites.py
```

### Endpoints (Fase 1 — solo consulta)

`APIRouter(prefix="/api/v1/tramites", tags=["tramites"])`. Router registrado ANTES de `admin_tablas_router` (evita colisión con `/{tabla}` greedy).

| Método | Path | Descripción |
|---|---|---|
| GET | `/tipos` | Listar tipos activos. Filtros: `iniciador`, `q` (ILIKE nombre/codigo). Devuelve `{total, items}`. |
| GET | `/tipos/{id_tipo_tramite}` | Detalle completo: campos, estados, transiciones, docs requeridos. |
| GET | `` (bandeja) | Listar trámites. Filtros: `estado_codigo`, `id_tipo_tramite`, `iniciador_tipo`, `iniciador_id`, `destinatario_tipo` (`subarea`\|`equipo`), `destinatario_id`, `numero`, `q`, `desde`, `hasta`, `solo_activos`, `limit`, `offset`. `X-Total-Count` + `Access-Control-Expose-Headers`. |
| GET | `/{numero_o_id}` | Detalle del trámite (acepta número de expediente `POD-LPL-2026-0001` o id int). Incluye últimos 5 movimientos. |
| GET | `/{numero_o_id}/movimientos` | Historial completo de movimientos con paginación. |
| GET | `/{numero_o_id}/documentos` | Documentos adjuntos del trámite. |

Todos los endpoints requieren JWT (`Depends(get_current_user)`).

### Servicios

`backend/app/services/tramites/numerador.py`:
- `proximo_numero(db, id_tipo_tramite, id_municipio, anio) -> int` — atómico via INSERT ON CONFLICT DO UPDATE RETURNING.
- `formatear_numero(prefijo, separador, incluye_municipio, incluye_anio, codigo_municipio, anio, correlativo, largo_correlativo) -> str`

### JSONB en asyncpg — quirk crítico (Fase 1)

asyncpg no acepta `dict` Python ni el shorthand `::jsonb` en prepared statements vía SQLAlchemy `text()`. Dos patrones verificados:

```python
# Mal — falla en asyncpg:
conn.execute(text("INSERT INTO t (col) VALUES (:v::jsonb)"), {"v": {"key": "val"}})

# Bien — serializar a string + CAST SQL estándar:
conn.execute(
    text("INSERT INTO t (col) VALUES (CAST(:v AS jsonb))"),
    {"v": json.dumps({"key": "val"}) if val is not None else None}
)
```

Aplica a cualquier columna JSONB en `tramites` (campos, transiciones, movimientos). Documentado porque el `::jsonb` funciona en `psql` y en scripts que van por `asyncpg_conn.execute()` directo (§5 multi-statement), pero no en prepared statements de SQLAlchemy + asyncpg.

### Fase 2 — Backend mutaciones (✅ ENTREGADA 2026-05-16)

Implementa el ciclo de vida operacional completo via API. Smoke test §9 pasado: trámite `POD-LPL-2026-0009` creado → tomado → adjunto → transicionado → 6 movimientos en ledger.

**Migración 050 (`50_tramites_auditoria.sql`, aplicada local + prod 2026-05-16):** agrega `id_usuario_alta` e `id_usuario_modificacion` a las 5 tablas de instancias (`tramite`, `tramite_movimiento`, `tramite_documento`, `tramite_firma`, `tramite_relacion`). Idempotente (`ADD COLUMN IF NOT EXISTS`).

**Servicios en `backend/app/services/tramites/`:**

| Módulo | Función principal |
|---|---|
| `auth.py` | `resolver_agente_desde_usuario` → `{id_agente, id_subarea, ids_equipos, id_municipio, nivel_acceso}`. `es_admin(nivel)=nivel<=2`. `agente_puede_tomar/operar` con reglas de toma exclusiva. |
| `autorizacion.py` | `quien_puede_actuar(quien_puede_jsonb, agente_info)` — OR entre `subareas/equipos/iniciador/roles`. `listar_transiciones_permitidas` anota cada transición con `disponible + motivo_no_disponible`. |
| `movimientos.py` | `registrar_movimiento(db, id_tramite, tipo, ...)` — append-only al ledger con `COALESCE(MAX, 0)+1` y `CAST(:v AS jsonb)` para todos los JSONB. |
| `creacion.py` | `validar_campos_contra_tipo` — todos los `tipo_dato` incluyendo seleccion_multiple, FKs, archivo (ignorado en creación). `resolver_iniciador` — polimórfico ciudadano/empresa/area_interna. `determinar_destinatario_inicial` — v1: subarea del agente creador. |
| `documentos.py` | Sube a Supabase Storage (bucket `tramites-documentos`, path `tramites/{anio}/{expediente}/{uuid}.{ext}`). SHA256 sobre los bytes. `crear_firmas_pendientes` desde `firmantes_jsonb`. |
| `firmas.py` | `agente_puede_firmar` — polimórfico agente/subarea/equipo asignado. `marcar_firma` captura `ip_firma`, `user_agent_firma`, `hash_documento_firmado`. `actualizar_estado_firma_documento` — solo rol `'firma'` bloquea; `visado/notificacion` son informativos. `verificar_integridad_documento` — recomputa SHA256 del disco. |

**12 endpoints nuevos (`routes/tramites.py`):**

| Verbo | Path | Descripción |
|---|---|---|
| POST | `/api/v1/tramites` | Crear trámite (201). Numerador atómico, estado inicial FSM, 2 movimientos (creacion + numeracion). |
| GET | `/{ref}/transiciones-permitidas` | Transiciones del estado actual anotadas con `disponible + motivo`. |
| POST | `/{ref}/tomar` | Pessimistic lock (`SELECT FOR UPDATE`). Valida colectivo destinatario. |
| POST | `/{ref}/liberar` | Libera toma. Solo el tomador o admin. |
| POST | `/{ref}/transicionar` | Valida `quien_puede_jsonb`, `requiere_adjunto` (count docs desde `fecha_entrada_estado_actual`), aplica `destino_automatico_jsonb`, libera toma. |
| POST | `/{ref}/pase` | Pase manual a subarea/equipo. Libera toma automáticamente. |
| POST | `/{ref}/comentar` | Comentario libre (201). Cualquier agente autenticado. |
| POST | `/{ref}/documentos` | Upload multipart. Validación extensión + tamaño. `crear_firmas_pendientes` si el doc_requerido lo indica. (201) |
| GET | `/{ref}/documentos/{id}/contenido` | `Response` con el binario descargado del bucket Supabase (inline). |
| POST | `/{ref}/documentos/{id}/firmar` | Verifica integridad SHA256 + registra evidencia de firma auditable. |
| POST | `/{ref}/documentos/{id}/rechazar-firma` | Marca rechazado + recalcula `estado_firma` del documento. |
| POST | `/{ref}/relacionar` | Vincula dos trámites (sorted para UNIQUE). Registra movimiento `relacion` en ambos. (201) |

**Reglas operativas críticas:**
- Toda mutación abre transacción y hace `SELECT ... FOR UPDATE` sobre `tramite` antes de modificar.
- `pase` y transición a estado final auto-liberan la toma (`id_agente_tomado_por = NULL`).
- `requiere_adjunto` se valida contando `tramite_documento.activo=TRUE` con `fecha_alta >= fecha_entrada_estado_actual`.
- El parámetro `iniciador_fks` de `resolver_iniciador` devuelve claves largas (`id_ciudadano_iniciador`, etc.); el INSERT las mapea explícitamente a `:cid`, `:eid`, `:crep`, `:sub_ini`.
- **Storage: Supabase Storage** (bucket privado `tramites-documentos`, migrado 2026-05-27 desde el mock local efímero). El backend recibe el archivo en multipart, calcula el SHA256 sobre los bytes (clave para firmas) y hace PUT al bucket con service_role (`storage.subir_objeto`). La descarga streamea desde el bucket (`storage.descargar_objeto`). `verificar_integridad_documento` recomputa el SHA256 descargando del bucket. `storage_path` es relativo al bucket: `tramites/{anio}/{expediente}/{uuid}.{ext}`. Reusa `app/core/storage.py` como Reclamos (§26) y OT (§34).

**Quirk resuelto — mapeo de parámetros iniciador:** el spread `**iniciador_fks` sobre el dict del INSERT falla porque las claves largas no coinciden con los `:alias` del SQL. Siempre mapear explícitamente: `"cid": iniciador_fks.get("id_ciudadano_iniciador")`, etc. (sesión 2026-05-16).

**Smoke test §9 — resultados (local, 2026-05-16):**
- Login: 200 — `ciudadanovl@municipio.gob.ar` (nivel 1, agente 1, subarea 1)
- Crear trámite: 201 — `POD-LPL-2026-0009` (tipo 3, `id_tipo_tramite` empieza en 3 en local por cómo los creó el seed)
- Transiciones: 200 — 1 transición disponible: "Derivar a Espacios Verdes" (id=1)
- Tomar: 200 — agente 1 tomó el trámite
- Adjuntar: 201 — doc 17, `estado_firma: no_requiere`
- Transicionar: 200 — `en_evaluacion`, destinatario `Espacios Verdes`, toma liberada
- Comentar: 201
- Timeline: 6 movimientos (creacion, numeracion, toma, adjunto, transicion, comentario)

### Fase 3 — Frontend React (✅ ENTREGADA 2026-05-16)

Módulo completo en `web-app/src/modules/tramites/`. Pusheado en commit `8eab953`.

**Páginas y componentes:**

| Archivo | Rol |
|---|---|
| `pages/BandejaTramites.tsx` | Lista de trámites con filtros (estado, tipo, texto) + chips de conteo |
| `pages/DetalleTramite.tsx` | Vista detalle: metadatos, documentos, historial (Timeline), relaciones, panel acciones |
| `pages/CrearTramite.tsx` | Alta de trámite desde la UI: selector de tipo + formulario dinámico generado desde `tipo_tramite_campo` + resolución de iniciador (ciudadano/empresa/area_interna) |
| `components/FormularioDinamico.tsx` + `CampoDinamico.tsx` | Render del formulario derivado del catálogo del tipo (todos los `tipo_dato` soportados) |
| `components/EntitySelect.tsx` | Buscador con autocompletar para FKs (ciudadano/empresa). Recibe `path`, NO URL completa (ver memoria [[feedback_entityselect_path_no_url]]) |
| `components/DatosTramite.tsx` | Panel de datos/campos del trámite en el detalle |
| `components/EstadoBadge.tsx` | Badge de color dinámico con `estado_etiqueta` + `estado_color` del FSM |
| `components/EstadoFirmaBadge.tsx` | Badge del estado de firma de un documento |
| `components/Timeline.tsx` | Historial append-only de movimientos (tipo, actor, fecha, comentario, campos_modificados) |
| `components/ListaDocumentos.tsx` | Lista de adjuntos del trámite con descarga |
| `components/PanelAcciones.tsx` | Botones de acción según transiciones permitidas: transicionar, tomar/liberar, pasar, relacionar, comentar |
| `components/FileUploader.tsx` | Modal drag&drop para adjuntar documentos (multi-archivo, progreso, observación) |
| `components/VisorDocumento.tsx` | Modal full-screen para previsualizar adjuntos: PDFs (react-pdf 10.4 + pdfjs-dist 5.4.296, navegación páginas + zoom + teclado ←/→/Esc), imágenes (PNG/JPG/WEBP/GIF/HEIC con `<img>` + zoom), fallback a descarga para otros mimes. Carga via `descargarDocumentoBlob` (fetch con Bearer header + `cache: 'no-store'`) y `URL.createObjectURL`, revoke al cerrar |
| `components/ModalTransicion.tsx` | Modal para aplicar una transición FSM con comentario y adjuntos requeridos |
| `components/ModalFirma.tsx` | Modal para firmar/rechazar firma de un documento (captura evidencia auditable) |
| `components/ModalPase.tsx` | Modal para pase manual a subárea o equipo con selector + comentario |
| `components/ModalRelacionar.tsx` | Modal para vincular trámites por número de expediente (resuelve número → id via bandeja) |
| `hooks/useTramites.ts` | react-query hooks: `useTramite`, `useBandeja`, `useTransicionesPermitidas` |
| `lib/api.ts` | Funciones tipadas para todos los endpoints de trámites |
| `lib/types.ts` | Tipos TypeScript: `TramiteBandejaItem`, `TramiteDetalle`, `TramiteMovimiento`, `TramiteRelacion`, etc. |

**Rutas:** `/tramites` (bandeja) + `/tramites/mi-bandeja` (Mi bandeja) + `/tramites/nuevo` (alta) + `/tramites/:numero` (detalle). Hash router compatible con GH Pages. La ruta `mi-bandeja` va ANTES de `:numero` (param greedy).

**Módulo en catálogo DB:** `modulos (modulo_codigo='tramites', min_nivel_acceso=3)` — insertado en prod 2026-05-16.

### Mi bandeja + pases a agente (✅ ENTREGADO 2026-05-27)

Vista "Mi bandeja" (tab nuevo en `TramitesLayout`, NO ítem de sidebar — comparte el permiso `tramites`) donde el agente ve sus trámites y hace pases/toma inline. Dos endpoints nuevos en `routes/tramites.py`, ambos registrados **ANTES** de `GET /{numero_o_id}` (param greedy, §5):

- **`GET /api/v1/tramites/mi-bandeja`**: resuelve server-side los colectivos del agente (mi subárea + mis equipos/mesas + asignado a mí como `agente` + tomado por mí). El `GET /tramites` general NO sirve para esto: solo filtra `destinatario_tipo`+`id` único, no "cualquiera de mis colectivos". **El tab viejo "Mis trámites"/"Mi subárea" de `BandejaTramites` mandaba `mis_tramites:true`/`mi_subarea:true` que el backend IGNORA silenciosamente — nunca filtró; se quitaron esos tabs.** Filtros: `estado_codigo`, `tipo_codigo`, `sin_tomar`, `q`.
- **`GET /api/v1/tramites/destinatarios?q=`**: opciones de pase agrupadas (agentes / equipos / subáreas). Quirk asyncpg: `:q IS NULL` → `AmbiguousParameterError`; usar `CAST(:q AS text) IS NULL`.

Frontend: `pages/MiBandeja.tsx` (tomar + pasar por fila) + `ModalPase` ampliado a 3 solapas (Agente / Mesa(equipo) / Subárea) con buscador sobre `/destinatarios`. `usePasarTramite`, `pasarTramite`, `PaseIn.destinatario_tipo` y el type `DestinatarioTipo` ahora aceptan `'agente'`. La mesa = `equipos` existente (no hay concepto nuevo de "grupo de mesa"). Ver [[project_tramites_destinatario_agente_y_mi_bandeja]].

> **Fix colateral mismo commit:** `admin/modals/_modalShell.tsx` (los 6 modales del editor de tipos) no scrolleaba — caja `maxHeight:90vh; overflow:hidden` pero body sin `overflow-y`, dejando inaccesibles los botones de abajo en forms largos. Fix: body `flex:1; minHeight:0; overflowY:auto` (header fijo, body scrollea). Patrón a replicar en cualquier modal con cap de altura.

**Seed prod:** 9 tipos, 21 trámites demo. Seed idempotente en `backend/seed_tramites.py`.

### Visor de documentos (✅ ENTREGADO 2026-05-18)

`VisorDocumento.tsx` reemplaza el `<a target=_blank>` que estaba roto en `ListaDocumentos.tsx` (el endpoint `/documentos/{id}/contenido` solo acepta auth por header `Authorization`, no por `?token=` query param). Botones nuevos: **Ver** (abre visor inline) y **Descargar** (fetch + anchor con `URL.createObjectURL`).

**Dependencias:** `react-pdf@10.4.1` + `pdfjs-dist@5.4.296` (pin obligatorio — `react-pdf` 10.4 declara `pdfjs-dist@5.4.296` exacto; pnpm puede instalar `5.7.x` que falla con `UnknownErrorException: API version "5.4.296" does not match the Worker version "5.7.284"`). Worker importado con `import pdfWorkerSrc from 'pdfjs-dist/build/pdf.worker.min.mjs?url'` y asignado a `pdfjs.GlobalWorkerOptions.workerSrc`.

**Quirks resueltos al implementar:**
- **Bug pre-existente en `DetalleTramite.tsx`:** la página pasaba `documentos={[]}` hardcoded a `ListaDocumentos`, NUNCA llamaba a `obtenerDocumentos`. Además `obtenerDocumentos` esperaba `TramiteDocumento[]` plano pero el endpoint devuelve `{numero_expediente, documentos:[], total}`. Fix: tipar el wrapper + agregar `documentos` al hook `useTramite` + pasar `docsData` real.
- **Shape de respuesta `/documentos`:** el endpoint NO devuelve `hash_sha256`, `nombre_archivo_original`, `agente_subio_nombre` ni `asignado_a.{tipo,id,nombre}` rico — solo `asignado_nombre` plano. `types.ts` los marcó opcionales y `ListaDocumentos`/`ModalFirma` ya soportan ambos shapes con `?? '—'`.
- **HTTP cache cazó el binario viejo durante la verificación:** `fetch()` default usa el cache del browser; con `Last-Modified` de FastAPI puede devolver 304 + body cacheado. Fix: `cache: 'no-store'` en `descargarDocumentoBlob`. Si en el futuro agregás otro helper que sirva binarios autenticados, replicar.
- **Path de `services/tramites/documentos.py` (fix 2026-05-19):** `UPLOADS_BASE` se resuelve desde `Path(__file__).resolve().parents[3] / "uploads"`, independiente del cwd. `storage_path` es relativo a `UPLOADS_BASE` (sin prefijo `uploads/` ni `backend/`). Si aparece carpeta `backend/backend/` en `git status`, es artefacto de uploads previos al fix — borrar con `rm -rf backend/backend`.

### Notificaciones a la bandeja (✅ ENTREGADO 2026-05-18)

Sistema in-app + email cuando un trámite entra a la bandeja del destinatario (creación, pase, transición que cambia destinatario).

**Migración 51 (`51_notificaciones.sql`):** crea `notificacion` (estándar §10 + columnas in-app: `id_usuario`, `tipo`, `titulo`, `mensaje`, `url_destino`, `recurso_tipo`/`recurso_id` polimórfica, `leida`/`leida_en`, `enviada_mail`/`enviada_mail_en`). Índices: `(id_usuario, leida, fecha_alta DESC)` parcial sobre `activo=TRUE` y `(recurso_tipo, recurso_id)`. **Aplicada en local y prod al 2026-05-18.**

**Backend nuevo:**
- `app/core/config.py` aporta las vars de email (hoy `RESEND_API_KEY`/`RESEND_FROM` — ver §42; originalmente `SMTP_*`, ya migrado a Resend) + `APP_BASE_URL`. Sin key configurada, el sender corre en modo MOCK (log a stdout, no rompe el flow).
- `app/services/email.py::enviar_mail(to, subject, body_html, body_text)` — usa `smtplib` de stdlib (síncrono, OK en threadpool de BackgroundTasks de FastAPI). Sin nueva dep.
- `app/services/notificaciones.py::notificar_tramite_a_bandeja(db, id_tramite, evento, background_tasks)` — resuelve destinatarios (todos los agentes activos con email del subarea/equipo destinatario actual del trámite), inserta una fila por usuario en `notificacion` y dispara mail async via `background_tasks.add_task`. Fail-safe: cualquier error se logea pero no levanta. **CRITICAL: hace `await db.commit()` adentro** porque el caller ya commiteó antes y la sesión queda lista para nueva transacción; sin commit las filas se descartaban silenciosamente.
- Hooks en `routes/tramites.py`: `crear_tramite` (siempre), `pase_tramite` (siempre), `transicionar_tramite` (solo cuando el destinatario cambia y no es estado final). Los tres signatures suman `background_tasks: BackgroundTasks`.
- Router nuevo `routes/notificaciones.py` (prefix `/api/v1/notificaciones`): `GET ""`, `GET /count`, `PATCH /{id}/leer`, `PATCH /leer-todas`. Solo del usuario logueado. `X-Total-Count` expuesto via `Access-Control-Expose-Headers`.

**Frontend nuevo:**
- `web-app/src/lib/notificacionesBackend.ts` — cliente tipado + hooks react-query (`useNotificaciones`, `useNotificacionesCount` con `refetchInterval: 30_000`, `useMarcarLeida`, `useMarcarTodasLeidas`). **Separado de `stores/notifications`** que sigue usándose para toasts efímeros.
- `web-app/src/shell/TopBar/NotificacionesDropdown.tsx` — componente nuevo de campana + dropdown. Reemplaza el botón Bell estático del TopBar. Maneja iframe/standalone: en iframe usa `window.parent.shellNavigate('web-app/dist/index.html#/tramites/...')`; standalone usa `useNavigate(hash)`. Cierra con click-outside + Escape. Click en notif: marca leída + navega + cierra.
- `web-app/src/shell/TopBar/TopBar.tsx` simplificado: importa el nuevo dropdown, ya no necesita el contador del store local.

**Verificación visual (2026-05-18):**
1. Login como `ciudadanovl@municipio.gob.ar` (admin, nivel 1).
2. Para que el admin pueda crear trámites necesité crearle un agente: `INSERT INTO agentes (nombre,apellido,id_usuario,id_subarea,id_municipio,activo) VALUES ('Cesar','Zeta',1,1,1,TRUE)` — quedó como agente 9. CONSERVAR esta fila para sesiones futuras.
3. POST /tramites con `id_tipo_tramite=4` (pedido-informe), iniciador `area_interna`/subarea=1, destinatario subarea=1 → `INF-LPL-2026-0009` creado.
4. Backend insertó 2 notificaciones (Cesar Zeta + Roberto Filad, ambos agentes activos de subarea 1).
5. Email logueado en MOCK con HTML + body text + link a `https://zge.zaris.com.ar/#/tramites/INF-LPL-2026-0009`.
6. Topbar polling → badge "1" rojo en la campana.
7. Click campana → dropdown con la notif. Click notif → URL cambió a `#/tramites/INF-LPL-2026-0009` + DB confirma `leida=true, leida_en=NOW()`.

**Quirks cazados durante implementación:**
- **`tramite` no tiene `id_tipo_tramite` directo, va via `tipo_tramite_version`.** Mi JOIN inicial `tt ON tt.id_tipo_tramite = t.id_tipo_tramite` rompía con `UndefinedColumnError`. Fix: `JOIN tipo_tramite_version ttv ON ttv.id_tipo_tramite_version = t.id_tipo_tramite_version JOIN tipo_tramite tt ON tt.id_tipo_tramite = ttv.id_tipo_tramite`.
- **`db.flush()` no persiste si el endpoint no commitea después.** El caller ya hizo su commit, dejando la sesión SQLAlchemy lista para nueva transacción. Sin un commit nuevo dentro del service, las filas insertadas se descartan al cerrar la sesión. Fix: `db.commit()` adentro del service (no flush).
- **`subarea.id_municipio` está NULL en muchas filas del seed local** (mig 22 lo dejó sin backfill). Cualquier endpoint que filtre `WHERE id_municipio = :mun` no las matchea. Para que el smoke pase: `UPDATE subarea SET id_municipio=1 WHERE id_subarea=1`. NO replicar en prod sin diagnóstico — puede haber filas históricas con NULL intencional.

**Envío de email — migrado de SMTP Zoho a Resend (API HTTP) el 2026-05-24.** El setup SMTP Zoho original quedó OBSOLETO (Railway bloquea egress SMTP). Toda la config de email vive ahora en **§42 "Email vía Resend"**: vars `RESEND_API_KEY`/`RESEND_FROM`, remitente `notificaciones@zaris.com.ar` (dominio raíz verificado), modo MOCK cuando falta la key. NO usar `SMTP_*` ni `smtp.zoho.com` — esas vars se borraron del config.

> **Quirk vigente (no específico de email):** reinicio de uvicorn obligatorio al cambiar `.env.local`. Las settings se cargan UNA VEZ al startup. `Start-Process python` sin matar el proceso anterior puede dejarlo corriendo con vars viejas (verificar `Get-Process python ... StartTime` antes del smoke). Memoria [[feedback_uvicorn_restart_tras_registrar_routers]].

**Campana en shell vanilla (✅ ENTREGADA 2026-05-18 — bug cazado en smoke prod):**

Durante el smoke end-to-end en prod del 2026-05-18 se confirmó que la campana React (`NotificacionesDropdown.tsx`) vive en `TopBar.tsx` que **se auto-oculta en iframe** (regla §14). Como en prod los usuarios viven embebidos en el shell vanilla, **la campana React es invisible**. Solo aparece en `localhost:5173` standalone (dev). El backend insertaba notifs OK y mandaba mails reales, pero el usuario nunca veía el badge.

Fix: campana funcional implementada en el shell vanilla, consumiendo los mismos endpoints `/api/v1/notificaciones`:

- `index.html`: bell + dropdown HTML (IDs: `topbar-bell`, `topbar-bell-badge`, `notif-menu-dropdown`, `notif-menu-list`, `notif-menu-mark-all`).
- `frontend/css/menu.css`: estilos `.notif-menu__*` (badge naranja, dropdown card, item con dot para no-leídas, hover).
- `frontend/js/menu.js`: bloque "Campana de notificaciones" con `_refrescarNotifBadge` (polling 30s), `_cargarNotifLista` (al abrir), `_onClickNotif` (marca leída + navega via `shellNavigate('web-app/dist/index.html#/tramites/...')`). Cierra con click-outside + Escape. Refresh extra en `visibilitychange` (volver de background).
- Cache-bust `?v=2026-05-18a` en menu.css/menu.js.

**Las DOS campanas conviven sin colisión** porque viven en DOMs distintos (shell vanilla vs shell React standalone). El bundle React mantiene su `NotificacionesDropdown` para devs que trabajan en `localhost:5173`.

> **Quirk crítico CSS (cazado 2026-05-20, commits `267152e` + `a1485f8`):** tanto `.topbar__bell-badge` como `.notif-menu__dropdown` tienen `display:flex/block` en `menu.css`, que **pisa el atributo HTML `hidden`** por especificidad. Sin una regla `.<clase>[hidden]{display:none}`, el elemento se ve aunque tenga `hidden` — el badge mostraba "0" siempre, y el dropdown arrancaba ABIERTO y no se cerraba (el JS hacía `el.hidden=true` pero el CSS lo ignoraba). **Cualquier componente nuevo del shell vanilla que use `display:` explícito + toggle por atributo `hidden` DEBE incluir la regla `[hidden]{display:none}`.** Ver memoria [[reference_css_display_pisa_hidden]]. El cierre del dropdown al clickear afuera usa un overlay full-screen en el body + elevación del `.topbar` por encima (no del `.notif-menu`, que queda confinado en el stacking context del topbar `z-index:100`).

**Notificaciones extendidas a más eventos (✅ ENTREGADO 2026-05-19):**

Tres notifs nuevas que se suman a `tramite_bandeja_{creacion,pase,transicion}` (que ya existían). Todas reusan el helper `_emitir_a_usuarios()` que centraliza INSERT con RETURNING + commit + encolado del background task. Fail-safe (try/except global, log + return 0).

| Trigger | Función | Destinatarios | Tipo notif |
|---|---|---|---|
| `POST /{ref}/comentar` | `notificar_comentario_a_tomador` | Usuario del `tramite.id_agente_tomado_por`, excluyendo al que comentó (`id_usuario_que_comento`) | `tramite_comentario` |
| `POST /{ref}/transicionar` cuando `es_final=TRUE` | `notificar_estado_final_a_iniciador` | Usuarios de la `id_subarea_iniciadora` (solo si `iniciador_tipo='area_interna'`; ciudadano/empresa no se notifican porque no tienen cuenta) | `tramite_estado_final` |
| `POST /{ref}/documentos` con `requiere_firma=TRUE` y firmantes definidos | `notificar_firma_pendiente` (loop por cada `id_tramite_firma`) | Polimórfico: usuarios del agente/subarea/equipo asignado a la firma | `tramite_firma_pendiente` |

**Helpers nuevos en `services/notificaciones.py`:**
- `_datos_tramite(db, id_tramite)` — SELECT base compartido por los 4 notificadores. Trae `numero_expediente`, `asunto`, `tipo_nombre`, destinatario actual, iniciador, `id_agente_tomado_por`.
- `_usuarios_por_subarea`, `_usuarios_por_equipo`, `_usuarios_por_agente` — resuelven destinatarios con email activo.
- `_emitir_a_usuarios(...)` — inserta filas con RETURNING, commitea, encola sends. Acepta `excluir_usuario` para casos como comentario (no notificar al autor).

**Quirk de comentario:** se exige `BackgroundTasks` en la signature del endpoint `/comentar` (antes no lo tenía). El notificador corre después del commit del movimiento, idéntico patrón a creación/pase/transición.

**Smoke E2E verificado (2026-05-19):** 3 trámites pedido-informe (`INF-LPL-2026-0017/0018/0019`):
- Comentario al tomador: 1 notif a admin, excluyendo correctamente al user "administrativo" que comentó.
- Estado final: trámite avanzado por `Solicitado → Respondiendo → Respondido → Archivado` (final). 2 notifs `tramite_estado_final` a la subarea iniciadora.
- Firma pendiente: doc requerido con `firmantes_jsonb=[{tipo:subarea,id:1}]` → 2 notifs `tramite_firma_pendiente` a los users de la subarea 1.
- Todas con `enviada_mail=TRUE` (email real via Zoho). Cleanup completo.

**Pendientes futuros (no críticos):**
- (vacío al 2026-05-19)

**Marcar `enviada_mail=TRUE` tras send exitoso (✅ ENTREGADO 2026-05-19):**

Patrón usado: el INSERT en `notificacion` ahora hace `RETURNING id_notificacion`. Por cada usuario destinatario, en lugar de encolar `enviar_mail` directo como background task, se encola un wrapper `_enviar_mail_y_marcar(id_notif, to, subj, html, text)` que:
1. Llama a `enviar_mail(...)`. Si devuelve `False`, sale (deja la fila con `enviada_mail=FALSE` para reintento manual o auditoría).
2. Si `True`, abre una sesión SQL nueva via `AsyncSessionLocal()` (la sesión del request ya está cerrada cuando esto corre en background), hace `UPDATE notificacion SET enviada_mail=TRUE, enviada_mail_en=NOW() WHERE id_notificacion=:nid AND activo=TRUE AND enviada_mail=FALSE`, commitea, cierra.

**Por qué abrir sesión nueva:** los `BackgroundTasks` de FastAPI corren *después* de cerrar la respuesta HTTP, fuera del contexto del request. Reusar `db` del request da `InterfaceError: cannot operate on a closed database`.

**Por qué el `for` de sends va después del `await db.commit()`:** si el background task levanta antes de que el commit persista la fila, el `UPDATE` no encuentra nada que actualizar. Commitear primero, encolar después.

**Smoke verificado (2026-05-19):** crear trámite → 2 destinatarios → 2 mails reales enviados via Zoho → 2 filas con `enviada_mail=TRUE` + timestamp.

### Editor admin de tipos custom (✅ ENTREGADO 2026-05-18, commit `a9aa63a`)

CRUD completo del catálogo de tipos vía UI React. Antes solo se podía vía `seed_tramites.py`. Ahora cualquier Admin/Supervisor puede crear/editar tipos desde `/tramites/config`.

**Decisiones de diseño acordadas (sesión 2026-05-18):**
- **Versionado:** v1 editable in-place si NO tiene trámites instanciados. Con trámites, fuerza crear v2 borrador (UI copia estructura automáticamente).
- **Borrado:** soft-delete siempre (`activo=FALSE`). Coherente con §5.
- **Permisos:** nivel ≤ 2 (Admin + Supervisor) para todas las mutaciones del catálogo.

**Backend nuevo:**
- `routes/tramites_admin.py` — 19 endpoints CRUD bajo `/api/v1/admin/tramites`. Registrado **ANTES** de `admin_tablas_router` para evitar colisión con `/api/v1/admin/{tabla}` greedy (§5 quirk).
- `services/tramites/versionado.py` — helpers `asegurar_editable`, `crear_borrador_desde_publicada` (copia campos+estados+transiciones+docs con re-mapeo de IDs), `publicar_version` (valida 1 inicial + ≥1 final).
- `schemas/tramites.py` — 11 schemas In/Out nuevos (TipoTramiteCreateIn, CampoIn, EstadoIn, TransicionIn2, DocumentoRequeridoIn, etc.).

**Endpoints (19 total bajo `/api/v1/admin/tramites`):**

| Recurso | Endpoints |
|---|---|
| `tipos` | POST · PUT `/{id}` · DELETE `/{id}` · GET `/{id}/admin` |
| `versiones` | GET `/{id}` (detalle completo, no solo publicada) · POST `/tipos/{id}/versiones` (crear borrador) · POST `/versiones/{id}/publicar` · POST `/versiones/{id}/archivar` |
| `campos` | POST `/versiones/{id}/campos` · PUT `/campos/{id}` · DELETE `/campos/{id}` |
| `estados` | POST `/versiones/{id}/estados` · PUT `/estados/{id}` · DELETE `/estados/{id}` |
| `transiciones` | POST `/versiones/{id}/transiciones` · PUT `/transiciones/{id}` · DELETE `/transiciones/{id}` |
| `documentos-requeridos` | POST `/versiones/{id}/documentos-requeridos` · PUT `/documentos-requeridos/{id}` · DELETE `/documentos-requeridos/{id}` |

**Frontend nuevo (`web-app/src/modules/tramites/admin/`):**
- `pages/ConfigTramites.tsx` — lista de tipos con badge de versión publicada y botón "Nuevo tipo".
- `pages/ConfigTramiteDetalle.tsx` — editor con selector de versiones + 5 tabs (General/Campos/Estados/Transiciones/Docs requeridos) + botones Publicar/Archivar/Nuevo borrador + mensaje de editable.
- `modals/` — 6 modales: NuevoTipoModal, EditarTipoModal, CampoModal, EstadoModal, TransicionModal, DocReqModal + `_modalShell.tsx` (helper compartido).
- `api.ts` + `hooks.ts` — 19 hooks react-query con invalidación automática.

**UI integrada como tab "Tipos de trámite"** en `TramitesLayout` (visible solo `nivel <= 2` vía `useAuthStore.hasPermission(2)`). La pestaña se llamó "Configuración" hasta 2026-05-22, pero ese nombre sugería config del sistema; renombrada a "Tipos de trámite" (pestaña + breadcrumb + título). Las rutas internas siguen siendo `/tramites/config` por compat (solo cambió el label visible).

**Acceso:** `/tramites/config` (lista) + `/tramites/config/:idTipo` (editor).

**Mejoras de UX del editor de campos (hallazgos QA 2026-05-27, commits `4fa218e`+`1245c66`):** el `CampoModal` autocompleta el nombre interno desde la etiqueta visible (auto-slug, ver §23), valida en vivo con indicador ✓/✕, edita las opciones de `seleccion`/`seleccion_multiple` con filas {Etiqueta, Valor} en vez del textarea `valor|Etiqueta`, y `_modalShell` ya no cierra al arrastrar texto fuera del modal (click-outside exige mousedown+mouseup sobre el overlay). La lista de campos tiene botones ↑↓ (`useReordenarCampo` — ver issues 2026-05-28 abajo: reasigna `orden` 1..N por posición, NO swap). BUG-01 "Failed to fetch" del reporte era blip transitorio de Railway (§9), no código.

**Vista previa del formulario en vivo (BUG-06, 2026-05-27, commit `f220cd5`):** la tab Campos tiene un toggle **Editar / Vista previa**. En "Vista previa", `admin/components/PreviewFormulario.tsx` renderiza el formulario de inicio reusando el **mismo** `FormularioDinamico` de la pantalla de alta real (`CrearTramite`) — interactivo (botón "Probar validación") pero no guarda. Se actualiza solo al editar campos (react-query invalida la versión). **Quirk cazado:** `CampoDinamico` ahora normaliza `opciones_jsonb` tolerando el shape legacy `{opciones:[...]}` de los tipos seedeados viejos (antes `.map` reventaba); esto **también protege el alta real**. Ver [[feedback_normalizar_jsonb_de_seeds_viejos]]. El manual `docs/manual_admin_tramites.html` quedó actualizado a esta UI (commit `1460a76`).

**Issues del editor de tipos — repaso de Roy (2026-05-28, mig 68, commit `46afd6c`):** 6 hallazgos del editor de "Tipos de trámite", todos resueltos y verificados en navegador (local + prod):
- **BUG-01 (publicar versión publicada):** el botón "Publicar" suelto solo aparece en `borrador`; en `publicado` se muestra un banner verde "Esta versión ya está publicada" que guía a "Nuevo borrador". `handlePublicar` además aborta si el estado cacheado ya no es borrador (evita el 409 del backend por stale). En `ConfigTramiteDetalle.tsx`.
- **BUG-02 (orden en Docs requeridos):** la tabla de docs ahora tiene columna **Orden** con ↑↓ (`useReordenarDocReq`) + columna **Máx. archivos**.
- **BUG-03 (reorden de Campos fallaba):** raíz = órdenes **duplicados** en los seeds (varios campos con `orden=1`), el swap viejo no movía nada. `useReordenarCampo` ahora recibe el array de IDs en el orden deseado y **reasigna `orden` 1..N por posición** (no swap). El sort de la tabla desempata por id. Backfill de órdenes (campos + docs) corrido en local y prod.
- **BUG-04 (acción de transición ambigua):** columna nueva `tipo_tramite_transicion.tipo_accion` (`aprobar`/`rechazar`/`derivar`/`avanzar`/`otro`). El `TransicionModal` la edita con **pills de color** y el listado pinta el badge de la transición según ella (verde aprobar, rojo rechazar, violeta derivar). La etiqueta sigue siendo texto libre, pero ahora hay una intención semántica explícita.
- **BUG-05 (mensaje al vecino según resultado):** columna nueva `tipo_tramite_transicion.mensaje_iniciador` (TEXT). El modal lo edita (textarea, visible si "Notifica al iniciador"). `notificar_estado_final_a_iniciador` (notificaciones.py) acepta `mensaje_custom` y se extendió para **enviar email al iniciador ciudadano/empresa** (antes solo notificaba in-app al área interna). El handler de transición solo notifica si `trans.notifica_iniciador`. Alcance acotado (mensaje por transición, NO sistema de plantillas).
- **BUG-06 (límite de archivos por doc):** columna nueva `tipo_tramite_documento_requerido.cantidad_max_archivos` (SMALLINT 1-20, default 1) + campo en `DocReqModal`.
- **Quirk cazado (importante):** `detalle_version` en `tramites_admin.py` arma la respuesta con SELECTs de **lista explícita de columnas** (uno por campos/estados/transiciones/docs). Agregar las columnas a la migración + schemas + INSERT/UPDATE + `_copiar_estructura` NO basta: hay que sumarlas también a esos SELECT o el endpoint las devuelve sin ellas (silencioso, el frontend las ve `undefined`). Se cazó leyendo el JSON crudo del endpoint, no el código. Ver [[feedback_columna_nueva_auditar_todos_los_select]].

**Issues del ALTA de trámite — repaso de Roy (2026-05-29, commits `8f834de`+`75f9e3b`, solo frontend):** el alta (`CrearTramite.tsx`) estaba rota por **dos mismatches de contrato frontend↔backend**, ambos verificados en vivo contra prod (Aviso de Obra):
- **Campos del builder no aparecían en el paso 4 (BUG-02/03) + botón "Crear trámite" mudo (BUG-01, capa 1):** `GET /tramites/tipos/{id}` (`TipoTramiteDetalleOut`) devuelve `campos`/`estados`/`transiciones`/`documentos_requeridos` **a NIVEL RAÍZ**, y `version` es SOLO metadata (`{id_tipo_tramite_version, version_num, estado, publicada_en}`). El frontend los leía en `tipo.version.campos` → `undefined` → paso 4 mostraba "no requiere datos adicionales" + `validarDatos(undefined,…)` tiraba TypeError **antes** del try/catch (el botón parecía muerto, sin toast). Fix: `TipoTramiteDetalle` (types.ts) refleja la shape real; `CrearTramite` lee `tipo.campos`. **El `PreviewFormulario` del editor SÍ mostraba los campos** porque consume el endpoint admin con shape plana — por eso confundía (en el builder se veían, en el alta no).
- **POST siempre daba 422 (BUG-01, capa 2, descubierto al verificar):** el frontend mandaba el body con shape **plana** (`iniciador_tipo`, `id_ciudadano_iniciador`, `datos_jsonb`, `id_tipo_tramite_version`) pero `TramiteCreateIn` espera `iniciador` **anidado** (`{tipo, id_ciudadano, id_empresa, id_subarea, id_ciudadano_representante}`) + `datos` (NO `datos_jsonb`) + `id_municipio`, y deriva la versión publicada del tipo (NO se manda `id_tipo_tramite_version`). Sin este fix, aunque los campos se renderizaran, el alta nunca completaba. Fix: `CrearTramiteBody` + `handleCrear` arman la shape anidada. Verificado E2E en prod desde la UI: alta de `AVO-LPL-2026-0001` OK → redirige al detalle (luego limpiado, numerador reseteado).
- **BUG-04 (flechas de orden no funcionan):** era **comportamiento correcto** — versión publicada con trámites instanciados es inmutable (`editable=false`), las flechas quedaban `disabled`. El bug real: se veían idénticas a las activas (el estilo inline `btnOrden` no tenía estado disabled). Fix: helper `btnOrdenStyle(disabled)` (opacidad 0.35 + `cursor:not-allowed`) + tooltip "Versión no editable" en los 4 botones (campos + docs). Lección: estilo inline no soporta `:disabled` — derivar el estilo condicionalmente.

### Listado admin de tipos + leyenda Sistema/Custom + Publicado/Borrador (2026-05-22)

**Bug de fondo corregido:** la pantalla "Tipos de trámite" reusaba el endpoint **público** `GET /api/v1/tramites/tipos`, que SOLO devuelve tipos con versión publicada (`id_version_publicada IS NOT NULL`). Consecuencia: un tipo custom en **borrador no aparecía en ningún lado** — ni en "Nuevo trámite" (correcto) ni en la lista de administración (bug: el admin no podía volver a editarlo/publicarlo si recargaba).

Fix:
- **Endpoint nuevo `GET /api/v1/admin/tramites/tipos`** (en `tramites_admin.py`, ahora 20 endpoints): lista TODOS los tipos activos (publicados + borradores + sin estados) con `es_sistema` y `estado_version` derivado (`publicado` / `borrador` / `sin_estados` / `archivado`). Es el que consume la pantalla admin (`useTiposCatalogo`), NO el público.
- **`ConfigTramites.tsx`** muestra dos badges por fila: **Origen** (`Sistema` neutral / `Custom` success) y **Estado** (`Publicado` / `Borrador` / `Borrador (sin estados)` / `Archivado`). El borrador ahora SÍ aparece en la lista.
- **`ConfigTramiteDetalle.tsx`** tiene un **banner de publicación** cuando la versión es borrador: "Listo para publicar" (botón "Publicar y habilitar" activo) o "Todavía no se puede publicar" listando qué falta (estado inicial/final). Conecta crear el tipo con disponerlo para usar.
- `es_sistema` distingue seed (`TRUE`) de custom (`FALSE`) — ver mig 56 §21 y memoria [[reference_tipo_tramite_sin_usuario_alta]].

> **Regla del flujo:** un tipo custom recién creado nace en borrador y NO está disponible en "Nuevo trámite". El alta lista solo publicados. Hay que ir al editor → agregar estados inicial+final → "Publicar y habilitar". Recién ahí aparece en el selector de alta.

**Tipos custom seedeados en prod (2026-05-22):** `exencion-tasas` (EXT) y `permiso-espacio-publico` (PEP) publicados + `solicitud-arbolado` (ARB) dejado como borrador de ejemplo (no aparece en alta hasta publicarlo).

**Manual de uso:** `docs/manual_admin_tramites.html` (autocontenido, 12 capturas reales — regenerado 2026-05-22 con la UI nueva) o vía módulo Guías (`/guias` → card "TRÁMITES (CREACIÓN)"). El manual operativo es `docs/manual_tramites.html` (card "TRÁMITES (USO OPERATIVO)").

**Smoke E2E validado:** crear tipo → 3 estados → 2 transiciones → campo → doc requerido → publicar → instanciar trámite → editar v1 publicada con trámites = 409 → crear v2 borrador (copia estructura). Cleanup completo (test data borrada, agente del admin restaurado).

### Aprobaciones por etapa (visados) — backend ✅ + builder frontend ✅; detalle frontend PENDIENTE (2026-05-31, mig 73, SIN commitear/pushear al cierre)

Marca paralela a los estados FSM: un área **aprueba/rechaza** una etapa; las marcas **bloqueantes impiden avanzar** hasta estar aprobadas. Modelo nuevo, separado de `tramite_firma` (firma digital con evidencia hash/IP) — conviven. Patrón catálogo+instancia.

**DB (mig 73 `73_tramites_aprobaciones_por_etapa.sql`, aplicada local + prod, verificado por MCP):**
- `tipo_tramite_aprobacion_requerida` (catálogo **versionado**): `id_tipo_tramite_version`, `id_tipo_tramite_estado` (la etapa), aprobador **polimórfico** (`aprobador_tipo` ∈ subarea|equipo|agente + CHECK `ck_ttar_aprobador_exactamente_uno`), `etiqueta`, `bloqueante BOOL` default TRUE, `id_tipo_tramite_documento_requerido` NULL (opcional), `orden`, + estándar §10.
- `tramite_aprobacion` (instancia): `id_tramite`, FK al requisito, `id_tipo_tramite_estado` (desnorm para guard rápido), `estado` pendiente|aprobada|rechazada, `resuelto_por_agente`/`resuelto_en`/`comentario`, `id_tramite_documento` NULL, + estándar §10. UNIQUE `(id_tramite, id_tipo_tramite_aprobacion_requerida)` = idempotencia.
- `'aprobacion'` agregado al CHECK `tramite_movimiento_tipo_check` (timeline).

**Backend — COMPLETO y verificado E2E API** (en disco; `versionado.py` + `admin/api.ts` ya en commit `26f83d9`, el resto sin commitear): `services/tramites/aprobaciones.py` (instanciar al entrar a etapa idempotente, `aprobaciones_bloqueantes_pendientes`, `agente_puede_resolver` polimórfico, `aprobaciones_de_tramite`). En `routes/tramites.py`: instanciación en crear/transicionar; **guard 422** tras el bloque `requiere_adjunto` (espeja su patrón); endpoint `POST /tramites/{ref}/aprobaciones/{id_aprob}/resolver`; el **rechazo NO dispara transición** (deja el trámite trabado con motivo visible). 3 CRUD `/aprobaciones-requeridas` + `_aprob_fks` + bloque en `detalle_version` en `tramites_admin.py`. Copia en `versionado._copiar_estructura`. Schemas `AprobacionOut`/`ResolverAprobacionIn`/`AprobacionRequeridaIn` + campo `aprobaciones` en `TramiteDetalleOut`. Verificado: block 422 → resolve 200 → unblock 200→final, timeline `aprobacion`.

**Builder frontend — HECHO** (compila): tab "Aprobaciones" en `ConfigTramiteDetalle.tsx` (`SeccionLista` + `AprobReqModal.tsx`, reusa `listarDestinatariosPase`) + `admin/api.ts` (`TipoTramiteAprobReq`, `AprobReqBody`, 3 fns, campo en `DetalleVersion`) + `admin/hooks.ts` (3 hooks).

**Detalle frontend — PENDIENTE** (Fase 4, no escrito; el árbol compila igual porque nada lo referencia aún): falta `tramites/types.ts` (`TramiteAprobacion` + campo en `TramiteDetalle` — OJO el archivo real es `tramites/types.ts`, NO `lib/types.ts`), `lib/api.ts resolverAprobacion`, `hooks/useTramites.ts useResolverAprobacion`, `components/PanelAprobaciones.tsx` (panel verde/rojo/gris + Resolver + aviso de bloqueo) montado en `pages/DetalleTramite.tsx`. Paso-a-paso en [[project_tramites_aprobaciones_por_etapa]] / [[project_estado_sesion_y_pendientes]].


---

# §31 Limpieza de estilos legacy — CERRADA (archivada desde CLAUDE.md 2026-05-31)

Bloque cerrado 2026-05-12. La versión condensada vive en §31 del CLAUDE.md vigente. Esto es el detalle histórico (pasos, equivalencias --z-* → DS, útil solo si reaparece un módulo vanilla).

## 31. Limpieza de estilos legacy — CERRADA (2026-05-12)

**Bloque completado.** El DS v1.0 (`--z-*`, `.z-*`, `frontend/styles.css`) fue eliminado del repo. Los módulos vanilla cargan ahora componentes oficiales `*-zaris` definidos en `design-system/components/*.css`.

### Avance del bloque

| Paso | Estado | Notas |
|---|---|---|
| 1. Unificar `LoginPage.tsx` con look del vanilla | ✅ | Card sobre `surface-100`, SVG ZARIS inline (currentColor), labels uppercase, botón `fg-1`. |
| 2. Borrar `frontend/agenda.html` + `agenda.css` + `agenda.js` | ✅ | Reemplazados por módulo React. |
| 3. Borrar `frontend/shell.html` | ✅ | Huérfano. |
| 4. Promover componentes a `design-system/components/*.css` + migrar `usuarios`, `ciudadano`, `empresa` (HTML+JS) | ✅ | 10 archivos CSS nuevos (button, card, form, modal, alert, toast, badge, spinner, menu-card, misc) + agregador `components.css`. Naming `*-zaris` siguiendo lo que el DS ya tenía (`btn-zaris`, `card-zaris`, `input-zaris`). |
| 5. Borrar `frontend/styles.css` | ✅ | Cero referencias antes de borrar. |
| 6. Borrar `frontend/menu.html` + `frontend/mainconfig.html` | ✅ | Dead code legacy del shell viejo. Hrefs y `window.location.href` reemplazados por `_zarisGoInicio()` en `config.js` (helper que usa `shellNavigate('frontend/welcome.html')` en iframe o `../index.html` standalone). |

### Estado actual del codebase

| Archivo | `var(--z-*)` | `.z-*` | DS nuevo |
|---|---|---|---|
| `frontend/usuarios.html` + `usuarios.js` | 0 | 0 | ✅ |
| `frontend/js/config.js` + `validaciones.js` | 0 | 0 | ✅ |
| `frontend/admin_tablas.html` | 0 (desde `0586114`) | 5 (solo `z-header*` oculto en iframe) | ✅ tokens DS directos. Clases internas (`.btn-primary`, `.field`, `.modal`) se conservan a propósito — ver §15. |
| `frontend/login.html`, `welcome.html` | 0 | 0 | ✅ |

> **Nota 2026-05-12:** los HTMLs `ciudadano.html`, `empresa.html`, `reclamos.html` (y sus JS) fueron eliminados al migrar a React (commits `609fc97`, `a3ef464`, `7b6ce9d`-`d664cb0`). Las equivalencias de tokens/clases listadas más abajo siguen siendo útiles si en algún momento se reintroduce un módulo vanilla nuevo.
>
> **Nota 2026-05-13:** los HTMLs `ot_supervisor.html`, `ot_agente.html`, `ot_auditoria.html` también fueron eliminados — el módulo OT vive 100% en React (`web-app/src/modules/ot/`) desde antes; la entrada en esta tabla quedó como residuo histórico. Los códigos de permiso `ot_supervisor`/`ot_agente`/`ot_auditoria` siguen activos a nivel sidebar vanilla, pero el destino del link es el bundle React, no un HTML.

### Equivalencias usadas en la migración (referencia)

| Legacy | DS nuevo |
|---|---|
| `--z-bg-card` | `--surface-100` |
| `--z-bg-card-alt` | `--surface-200` |
| `--z-text` | `--fg-1` |
| `--z-text2` | `--fg-2` |
| `--z-text3` | `--fg-3` |
| `--z-border` | `--border-primary` |
| `--z-border-focus` | `--border-medium` |
| `--z-accent` | `--zaris-orange` |
| `--z-text-error` | `--color-error` |
| `--z-text-success` | `--color-success` |
| `--z-radius` | `--radius-lg` |
| `--z-radius-sm` | `--radius-md` |
| `--z-radius-lg` | `--radius-xl` |
| `--z-font` | `--font-display` |
| `--z-font-mono` | `--font-mono` |
| `.z-btn .z-btn--primary` | `.btn-zaris .btn-zaris--primary` |
| `.z-card .z-card__body` | `.card-zaris .card-zaris__body` |
| `.z-input` / `.z-select` / `.z-textarea` | `.input-zaris` / `.select-zaris` / `.textarea-zaris` |
| `.z-form-group` / `.z-form-row` | `.form-zaris-group` / `.form-zaris-row` |
| `.z-label` / `.z-label--required` | `.label-zaris` / `.label-zaris--required` |
| `.z-checkbox` / `.z-checkbox__label` | `.checkbox-zaris` / `.checkbox-zaris__label` |
| `.z-input-error` / `.z-input-hint` | `.input-error-zaris` / `.input-hint-zaris` |
| `.z-modal-overlay` / `.z-modal` | `.modal-zaris-overlay` / `.modal-zaris` |
| `.z-toast-container` / `.z-toast` | `.toast-zaris-container` / `.toast-zaris` |
| `.z-badge` | `.badge-zaris` |
| `.z-spinner` | `.spinner-zaris` |
| `.z-section-title` | `.section-title-zaris` |
| `.z-search-box` | `.search-box-zaris` |
| `.z-search-panel` | `.search-panel-zaris` |
| `.z-form-state` (local) | `.form-state` (local del HTML, sin prefijo) |
| `.z-preview-row*` (local) | `.preview-row*` (local del HTML) |
| `.z-listado-wrap` / `.z-tbl-btn` (local) | `.listado-wrap` / `.tbl-btn` (local) |
| `.z-badge-activo` / `.z-badge-inactivo` (local) | `.badge-activo` / `.badge-inactivo` (local) |

> **Patrón importado:** las clases compartidas viven en `design-system/components/`. Las clases específicas del HTML (search-result, form-state, preview-row, filter-bar, listado-wrap, tbl-btn, badge-activo/inactivo, print-header, validate-group, check-validate, cuil-group, empresa-panel) viven inline en el `<style>` de cada HTML, sin prefijo `z-`. Es la convención: si una clase se usa en >1 archivo, va al DS; si es de una vista puntual, queda local.

### Deuda futura — cerrada

`admin_tablas.html` fue migrado a tokens DS directos en commit `0586114` (2026-05-13): 0 `var(--z-*)` remanentes. Las clases internas (`.btn-primary`, `.field`, `.modal`) se conservan a propósito (renombrarlas a `*-zaris` colisionaría con el DS sin ganancia funcional). No queda deuda de estilos legacy en el repo.