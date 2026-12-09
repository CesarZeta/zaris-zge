# Tableros de Trámites en Datos — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dos tableros nuevos en Datos, «Trámites — Operativo» y «Trámites — Ejecutivo», con el mismo tratamiento que los de reclamos.

**Architecture:** Un router de solo lectura `bi_tramites.py` arma UNA base por expediente (CTE `t` con gestión, situación, cierre, SLA, canal, días) a la que todas las rutas aplican los mismos filtros, el alcance por gestión y el municipio; cada ruta agrega sobre esa base. El frontend copia la estructura de las páginas de reclamos (barra fija con índice, panel naranja, secciones) y reusa sus componentes de presentación; la barra fija se extrae a un componente nuevo que solo usan las páginas de trámites.

**Tech Stack:** FastAPI + SQLAlchemy async (`text()`), PostgreSQL; React 19 + react-query + Recharts 2.15.

**Spec:** `planes/superpowers/specs/2026-12-06-tablero-tramites-design.md`

## Global Constraints

- Sin migraciones; todo es lectura. Router con `dependencies=[Depends(require_modulo("bi")), Depends(alcance_bi)]`.
- Municipio solo por `Depends(municipio_actual)`; tabla raíz `tramite.id_municipio = :mun`, sin `OR IS NULL`.
- Gestión = `COALESCE(tt.id_subarea, tr.id_subarea_actual)`; área por JOIN `subarea → area`.
- Fechas a hora local `AT TIME ZONE 'America/Argentina/Buenos_Aires'`.
- Período anterior: reusar `_rango_anterior` de `bi_ejecutivo.py` y `_parse_meses` de `bi.py`; no copiar la regla.
- SLA: `sla_dias` del tipo o `tramite_sla_dias_default` (`leer_config`, 30 si falta); dentro = `FLOOR(días) <= sla`.
- Satisfecho = `clasificacion_inicial >= 4`.
- CSV sin nombre, documento, contacto ni `datos_jsonb`.
- Texto visible con acentos (CLAUDE.md §5). Tokens del DS, sin naranja para estados/situaciones.
- Tablas sin scroll horizontal (números `width:1%`, nombres `overflowWrap:'anywhere'`).

## Review Focus

- Supervisor sin tilde «Jerárquico»: ninguna ruta devuelve trámites de otra gestión → `smoke_alcance_datos.py` (barre `/bi/*`) + caso propio en el smoke.
- Mismo número por dos caminos: total y % SLA del Operativo = los del Ejecutivo con los mismos filtros → caso en el smoke.
- Filtro sin período (desde/hasta vacíos y sin año): comparativo y score no dan 500 → caso en el smoke.
- Situación «terminado» con el filtro en una sección de pendientes: la sección queda vacía, no da error → caso en el smoke.
- Tipo sin `sla_dias`: entra con el plazo por defecto, no queda afuera del % → caso en el smoke.

---

### Task 1: Base del router, catálogos y registro

**Files:**
- Create: `backend/app/api/routes/bi_tramites.py`
- Modify: `backend/app/main.py` (import + `include_router` junto a `bi_vecino360_router`)
- Test: `backend/smoke_bi_tramites.py`

**Interfaces:**
- Produces: `router` (prefix `/api/v1/bi/tramites`); dependencia `filtros_tr(...) -> dict` con `anio, meses (list|None), desde, hasta, id_area, id_subarea, id_tipo_tramite, iniciador ('ciudadano'|'empresa'|'area_interna'|None), canal ('portal'|'ventanilla'|None), situacion (str|None)`; `async def base_tr(db, mun, f, *, campo='alta'|'cierre', periodo=True, pares=None, anio=None, desde=None, hasta=None) -> tuple[str, dict]` que devuelve `"WITH t AS (...)"` + params, con las columnas `id, numero, id_tipo, tipo, id_gestion, gestion, id_area, area, iniciador, canal, alta, dia_alta, cierre, dia_cierre, terminado, situacion, resultado, sla, dias_cierre, dentro_sla, dias_abierto, vencido, tomado, id_gestion_actual, gestion_actual`, ya filtrada (filtros + alcance + municipio + período sobre `dia_alta` o `dia_cierre`).
- `GET /catalogo/gestiones` → `[{id_subarea, subarea, id_area, area}]` (gestiones con tipos de trámite activos o con trámites, del alcance).
- `GET /catalogo/tipos?id_subarea=` → `[{id_tipo_tramite, nombre, id_subarea}]`.
- Situaciones (códigos): `en_municipio, espera_vecino, aprobado, rechazado, desistido, sin_resultado, archivado`.

- [ ] Step 1: smoke con login admin y supervisor (patrón `smoke_bi_vecino360.py`): `/catalogo/gestiones` 200 no vacío para el admin; para el supervisor solo su gestión; 401 sin sesión; 403 nivel 3.
- [ ] Step 2: correr → falla (404).
- [ ] Step 3: implementar router, `filtros_tr`, `base_tr`, catálogos; registrar en `main.py`.
- [ ] Step 4: smoke pasa.
- [ ] Step 5: commit.

### Task 2: Rutas del Operativo

**Files:** Modify `bi_tramites.py`; Test `smoke_bi_tramites.py`.

**Interfaces (Produces):**
- `GET /comparativo?seccion=resumen|respuesta|pendientes|circuito` → mismo contrato que `/bi/comparativo` (`Comparativo` de `lib/types.ts`).
- `GET /resumen` → `{iniciados, terminados, en_curso, espera_vecino, pct_sla, por_situacion:[{situacion,total}], por_iniciador:[{iniciador,total}], por_canal:[{canal,total}], por_gestion:[{gestion, en_curso, terminados, total}]}`.
- `GET /mensual`, `GET /diario?mes=YYYY-MM` → `ItemTemporal[]` con claves `en_curso, terminados` (+`total`); `GET /mensual-por-tipo`, `/diario-por-tipo` → `{series, items}` top 6 + Otros.
- `GET /respuesta` (período por `dia_cierre`) → `{terminados, prom_dias, pct_sla, pct_aprobados, tramos:{t0_3,t4_7,tmas7}, por_resultado:[{resultado,total}], por_tipo:[{tipo,terminados,prom_dias,pct_sla}], mensual:[{mes,terminados,prom_dias,pct_sla}]}`.
- `GET /pendientes` (abiertos hoy, sin período) → `{abiertos, vencidos, espera_vecino, sin_tomar, prom_dias, tramos:{t0_3,t4_7,tmas7}, por_tipo:[{tipo,total,vencidos}], por_gestion_actual:[{gestion,total}], por_mes_alta:[{mes,total}]}`.
- `GET /circuito` → `{pases, visados:{aprobados,rechazados,pendientes}, pedidos:{enviados,respondidos,cancelados,prom_horas_respuesta}, devoluciones, por_tipo:[{tipo,pases,visados,pedidos,devoluciones}]}` (pases = movimientos `pase`; visados = `tramite_aprobacion`; pedidos = `tramite_pedido_iniciador`; devoluciones = movimientos `transicion` cuya transición tiene `tipo_accion='derivar'`).
- `GET /detalle?universo=todos|terminados|pendientes&limit<=10000` → filas `{numero, tipo, gestion, situacion, resultado, iniciador, canal, fecha_alta, fecha_cierre, dias, dentro_sla}`.

- [ ] Step 1: casos del smoke — cuadre de `iniciados`, `terminados`, `pct_sla`, `abiertos`, `vencidos` contra consultas escritas aparte; suma de `/mensual` = `iniciados`; tipo sin `sla_dias` cuenta con el default; `situacion=aprobado` deja `/pendientes` en 0 sin error; comparativo sin período 200; `/detalle` sin claves personales.
- [ ] Step 2: correr → falla.
- [ ] Step 3: implementar.
- [ ] Step 4: pasa.
- [ ] Step 5: commit.

### Task 3: Rutas del Ejecutivo

**Files:** Modify `bi_tramites.py`; Test `smoke_bi_tramites.py`.

**Interfaces (Produces)** (prefijo `/ejecutivo`, contratos espejo de `bi_ejecutivo.py` cambiando subárea→gestión y estado→resultado):
- `/ejecutivo/score` → `{total, abiertos, total_anterior, var_pct, prom_dias, pct_cierre, pct_sla, pct_sat, tasa_respuesta, encuestas_enviadas, encuestas_respondidas, niveles:[{clasificacion,total}]}`.
- `/ejecutivo/matriz` → `{filas:[{id_subarea, subarea, ...fila, tipos:[{id_tipo, tipo, ...fila}]}], total: fila}`; fila = `{total, var_pct, prom_dias, pct_cierre, pct_sla, pct_sat, pct_rep, ant}` (`EjFilaBase`).
- `/ejecutivo/top-tipos?orden=cantidad|demora` → `[{id_tipo, tipo, subarea, ...fila}]` top 10.
- `/ejecutivo/altas-cierres` → `[{mes, altas, cierres}]`; `/ejecutivo/evolucion-indicadores` → `[{mes, pct_cierre, pct_sla, pct_sat}]` (los dos con la ventana que mande el front).
- `/ejecutivo/cierres-por-resultado` → `[{resultado, total}]`.
- `/ejecutivo/historico?dim=gestion|iniciador|canal` → `{series, items}` (top N + Otros).
- `/ejecutivo/sat-cierre?dim=gestion|tipo` → `[{nombre, pct_sat, pct_cierre, respuestas}]`, sin filas en cero.

- [ ] Step 1: casos — `score.total` = `resumen.iniciados` y `score.pct_sla` = `resumen.pct_sla` con los mismos filtros; suma de la matriz = total; `var_pct` con `meses=[m]` compara con el mes anterior; respuestas de encuestas cuadran contra SQL aparte.
- [ ] Step 2-5: falla → implementar → pasa → commit.

### Task 4: Pruebas de alcance y acceso en verde

**Files:** Test `smoke_bi_tramites.py`, `smoke_alcance_datos.py`, `smoke_bi_acceso.py` (sin cambios salvo que fallen).

- [ ] Step 1: caso de alcance propio — supervisor con gestión de trámites ve solo esa gestión en todas las rutas; con una gestión sin trámites, todo en cero.
- [ ] Step 2: correr los tres smokes con `DB_BARRERA=true` y `false`; `pyflakes app/api/routes/bi_tramites.py` sin «undefined name».
- [ ] Step 3: commit.

### Task 5: Frontend — datos, filtros y barra fija

**Files:**
- Create: `web-app/src/modules/bi/lib/tramites.ts` (tipos `FiltrosTr` = `BiFiltros & {id_tipo_tramite?, iniciador?, canal_tr?, situacion?}`, `trApi`, hooks `useTr*` con queryKey que incluye TODOS los filtros, `LABEL_SITUACION`, `COLOR_SITUACION`, `LABEL_INICIADOR`, `LABEL_CANAL_TR`, `trCacheKey(f)` para `HistogramaTemporal`).
- Create: `web-app/src/modules/bi/components/FiltrosTramites.tsx` (`variante: 'operativo'|'ejecutivo'`; mismo look y lógica de período que `FiltrosEjecutivo`; operativo: gestión principal + tipo + iniciador + canal + situación; ejecutivo: área + gestión + iniciador).
- Create: `web-app/src/modules/bi/components/TableroPagina.tsx` (`secciones`, `panel`, `etiqueta`, `children`; barra fija, cover, índice, scroll-spy y sección activa, copiados de `OperativoPage`).

- [ ] Step 1: `pnpm typecheck` en verde.
- [ ] Step 2: commit.

### Task 6: Frontend — Trámites Operativo

**Files:** Create `pages/TramitesOperativoPage.tsx`, `sections/{Resumen,Respuesta,Pendientes,Circuito}TrSection.tsx`.

Cada sección: `Seccion` con período en letras + fila de KPIs (`KpiRow`, totalizador + `KpisComparativos`) + gráficos con etiqueta de total / donas con `DonaCentro` + «Exportar expedientes filtrados». Resumen: histograma `en_curso/terminados` con alterno por tipo.

- [ ] Step 1: `pnpm typecheck`.
- [ ] Step 2: commit.

### Task 7: Frontend — Trámites Ejecutivo

**Files:** Create `pages/TramitesEjecutivoPage.tsx`, `sections/{ResumenEj,EvolucionEj,HistoricoEj,MayoresEj,SatisfaccionEj}TrSection.tsx`. Matriz con `Tri` y CSV; series de 12 meses con `ultimos12MesesRango` + `mesesEjeSerie`.

- [ ] Step 1: `pnpm typecheck`.
- [ ] Step 2: commit.

### Task 8: Rutas, portada, verificación y publicación

**Files:** Modify `web-app/src/modules/bi/index.tsx` (rutas `tramites/operativo`, `tramites/ejecutivo`), `pages/DatosLanding.tsx` (dos tarjetas), `.claude/skills/modulo-bi/SKILL.md`, `ESTADO.md`.

- [ ] Step 1: navegar en `localhost:5173` como administrador y como supervisor: portada → cada tarjeta → cada sección del índice, cambiar filtros, «Limpiar», exportar; sin errores en consola.
- [ ] Step 2: commit, push, verificar `commit` en `/api/health` y `/version.json`, `/openapi.json` con las rutas nuevas.
- [ ] Step 3: recorrer prod con la sesión disponible o dejarlo como pendiente explícito.
