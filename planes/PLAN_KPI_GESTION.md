# KPI de gestión — plan de implementación

> **Para quien ejecuta:** sub-skill `superpowers:executing-plans` (ejecución en esta sesión). Pasos con casillas (`- [ ]`).

**Objetivo:** tablero «KPI de gestión» en Datos, con el KPI de eventuales (reclamos + trámites) y el de programados (turnos + entradas), su evolución y la comparación entre gestiones.

**Arquitectura:**
- Un servicio puro con las fórmulas (`services/kpi_gestion.py`).
- Un router nuevo (`/api/v1/bi/kpi/*`) que cuenta en SQL reusando los armados de consultas de los tableros existentes (Ejecutivo de reclamos, Trámites, Atención).
- Una página React con `TableroPagina`.
- Antes de todo eso, el arreglo del generador demo que dejó de crear encuestas de turnos.

**Stack:** FastAPI + SQLAlchemy async (texto SQL), React 19 + react-query + Recharts 2.15.

**Spec:** [`planes/PLAN_KPI_GESTION_DISENO.md`](PLAN_KPI_GESTION_DISENO.md)

## Restricciones globales

- **Pesos:**
  - eventuales: satisfacción 45, cierre 35, plazo 20;
  - turnos: satisfacción 45, cumplimiento 35, puntualidad 20;
  - entradas: satisfacción 45, cumplimiento 35, renormalizados a 56,25 y 43,75.
- Satisfecho = `clasificacion_inicial >= 4`. Puntualidad = `TOLERANCIA_MIN` (5) de `bi_atencion.py`. Muestra chica = menos de 20 casos.
- **Programados:** solo fechas anteriores a hoy (hora local). Lo comprometido excluye las cancelaciones `vecino`, `sin_confirmar` y `NULL`, y los turnos pasados sin desenlace.
- **Falla del municipio:**
  - turnos: `cancelado` con causa `municipio`;
  - entradas: `cancelada` con causa `municipio`, o reserva no cancelada de un evento con `estado_evento.codigo = 'cancelado'`.
- **Eventuales:** cohorte por fecha de alta. Reclamos sin relevamientos. Mismas cuentas que los Ejecutivos (nunca una definición copiada: se importan los helpers).
- **Router:** `dependencies=[Depends(require_modulo("bi")), Depends(alcance_bi)]`. Toda consulta suma la condición de alcance de su fuente.
- **Período anterior:** solo con `_rango_anterior` de `bi_ejecutivo.py`.
- **Texto que ve una persona:** con acentos (CLAUDE.md §5). Sin emoji. Tokens del DS, sin hex nuevos.
- **Tablas:** sin scroll horizontal (columnas numéricas `width: 1%`, la de nombres con `overflowWrap: 'anywhere'`), ordenables (`web-app/src/ui/orden.tsx`) y con «Exportar CSV».
- **Smokes:** SOLO LOCAL (`zaris_dev`), se corren con `DB_BARRERA=true` y `false`, y cuadran contra consultas escritas aparte.

## Puntos de revisión (casos que ninguna tarea prueba de forma directa y que pueden morder)

1. **Gestión con una sola familia** (Cultura: solo entradas). La fila de la otra familia dice «—», no 0. La prueba va en la Tarea 4: `kpi is None` para la familia sin volumen.
2. **Período sin nada ocurrido** (mes en curso para programados, que solo cuenta hasta ayer). Las tarjetas dicen «Sin datos en el período» y no se rompen. Prueba en la Tarea 4: un período futuro da 200 con `kpi None`.
3. **Supervisor de una gestión vacía.** Todo en `None`/0, nunca datos de otra gestión. Prueba en la Tarea 4 (alcance), además de `smoke_alcance_datos.py`.
4. **Gestión sin encuestas pero con volumen.** El KPI sale con los otros componentes y `parcial: true`. Prueba pura en la Tarea 2.
5. **Turno pasado que quedó `reservado`/`llamado`.** No suma a lo comprometido ni a la falla. Prueba de cuadre en la Tarea 3.

---

### Task 1: Encuestas de turnos demo atrasadas

**Archivos:**
- Modificar: `backend/app/services/demo_atencion.py`. Extraer de `_desenlace` (líneas 395-413) el armado de la encuesta a `_encuesta_turno` y sumar `completar_encuestas_turnos`. Llamarla desde `avanzar_pendientes_atencion` después del paso 1, con su conteo en `out["turnos"]["encuestas_atrasadas"]`.
- Crear: `backend/smoke_demo_encuestas_turnos.py`

**Interfaces:**
- Produce:
  - `_encuesta_turno(rnd: random.Random, cat: _Catalogos, id_ciudadano: int, email: str | None, id_subarea: int | None, fin_atencion: datetime, ahora: datetime) -> tuple[dict | None, dict | None]`. Devuelve `(envio, respuesta)`, con la misma lógica de hoy: 85 %, envío a +1 día, expiración a +15 días, 30 % / 25 % de respuesta. `_desenlace` la usa.
  - `async def completar_encuestas_turnos(db: AsyncSession, cat: _Catalogos, uid: int, ahora: datetime, ventana_dias: int = 60) -> int`. Sin commit (lo hace quien llama). Devuelve cuántos envíos creó.

**Pasos:**

- [ ] **Paso 1: escribir el smoke.** Corre en una transacción de `SesionSistema` que se revierte. Con "ahora" simulado (`ahora=`), siembra dos turnos demo:
  - uno `cumplido` con `fecha_modificacion = ahora - 3 días`, sin encuesta;
  - uno `cumplido` con `fecha_modificacion = ahora - 2 horas`.

  Verifica:
  - `completar_encuestas_turnos` crea a lo sumo una encuesta para el primero y ninguna para el segundo (la del segundo todavía no venció las 24 h);
  - la segunda llamada devuelve 0 (idempotente);
  - ningún `encuesta_envio` nuevo queda en `pendiente`;
  - en 200 ids de turno sintéticos, la decisión «recibe encuesta» con `random.Random(id_turno)` da entre 78 y 92 % y es la misma en dos corridas.
- [ ] **Paso 2: correrlo y ver que falla.** `cd backend; $env:ENV_FILE=".env.local"; $env:PYTHONPATH="."; python smoke_demo_encuestas_turnos.py`. Esperado: `ImportError` de `completar_encuestas_turnos`.
- [ ] **Paso 3: implementar.**
  - Selecciona los turnos demo (`id_usuario_alta = uid`) del municipio de `cat` en estado `cumplido`, sin `encuesta_envio` activo, con `t.fecha >= hoy - ventana_dias` y `fecha_modificacion < ahora - 25 h`.
  - Por cada uno, `rnd = random.Random(id_turno)` y `_encuesta_turno(rnd, …, fin_atencion=t.fecha_modificacion)`.
  - Inserta con el mismo SQL que el paso 1 de `avanzar_pendientes_atencion`, más `demo_datos._SQL_INSERT_RESPUESTA`.
  - Gestión: `tipo_prestacion.id_subarea`.
- [ ] **Paso 4: correr el smoke.** Esperado: todo OK, con `DB_BARRERA=true` y `false`.
- [ ] **Paso 5: commit.** `git add backend/app/services/demo_atencion.py backend/smoke_demo_encuestas_turnos.py` + `git commit -m "fix(demo): encuestas de turnos que el cron diario dejaba sin crear"`.

### Task 2: Fórmulas del KPI (servicio puro)

**Archivos:**
- Crear: `backend/app/services/kpi_gestion.py`
- Crear: `backend/smoke_kpi_gestion.py` (parte A, sin base)

**Interfaces:**
- Produce, en `kpi_gestion.py`:
  - `PESOS_EVENTUALES = {"satisfaccion": 45, "cierre": 35, "plazo": 20}`
  - `PESOS_TURNOS = {"satisfaccion": 45, "cumplimiento": 35, "puntualidad": 20}`
  - `PESOS_ENTRADAS = {"satisfaccion": 45, "cumplimiento": 35}`
  - `MUESTRA_MINIMA = 20`
  - `FUENTES = {"reclamos": ("eventuales", PESOS_EVENTUALES), "tramites": ("eventuales", PESOS_EVENTUALES), "turnos": ("programados", PESOS_TURNOS), "entradas": ("programados", PESOS_ENTRADAS)}`
  - `kpi_fuente(partes: dict[str, tuple[int, int]], pesos: dict[str, int], volumen: int) -> dict`
    - `partes[componente] = (numerador, denominador)`.
    - Devuelve `{"kpi": float | None, "volumen": int, "parcial": bool, "muestra_chica": bool, "componentes": {nombre: {"valor": float | None, "peso": float, "num": int, "den": int}}}`.
    - `valor = num/den*100` (None si den = 0). `peso` es el efectivo en %, ya repartido entre los componentes con valor. `kpi` = Σ valor·peso/100, a 1 decimal, o None si ningún componente tiene valor. `parcial` = algún componente sin valor con volumen > 0. `muestra_chica = 0 < volumen < MUESTRA_MINIMA`.
  - `combinar(fuentes: dict[str, dict]) -> dict`
    - Recibe `{fuente: kpi_fuente(...)}` de UNA familia.
    - Devuelve `{"kpi": float | None, "volumen": int, "parcial": bool, "muestra_chica": bool, "fuentes": fuentes}`.
    - `kpi` = promedio de los `kpi` no nulos ponderado por `volumen`. `volumen` = suma. `parcial` = alguna fuente parcial o alguna con volumen y kpi None. `muestra_chica` como arriba, sobre el volumen total.

**Pasos:**

- [ ] **Paso 1: smoke parte A.**
  - `kpi_fuente({"satisfaccion": (70, 100), "cierre": (80, 100), "plazo": (50, 100)}, PESOS_EVENTUALES, 100)["kpi"] == 69.5`.
  - Entradas `{"satisfaccion": (8, 10), "cumplimiento": (96, 100)}` → pesos efectivos 56.25 y 43.75, `kpi == 87.0`.
  - Sin respuestas (`"satisfaccion": (0, 0)`) en eventuales con cierre 80 y plazo 50 → pesos 63.64/36.36 (`round(35/55*100, 2)`), `kpi == 69.1`, `parcial is True`.
  - Todo `(0, 0)` → `kpi is None`.
  - `combinar({"reclamos": {kpi 80, volumen 300}, "tramites": {kpi 60, volumen 100}})["kpi"] == 75.0`.
  - Fuente con volumen 0 → no pesa.
  - Volumen total 12 → `muestra_chica is True`.
- [ ] **Paso 2: correrlo y ver que falla** (`ModuleNotFoundError`).
- [ ] **Paso 3: implementar `kpi_gestion.py`.** Docstring con las definiciones de la spec §2.
- [ ] **Paso 4: correr la parte A.** Esperado: OK.
- [ ] **Paso 5: commit.** `feat(kpi): fórmulas del KPI de gestión`.

### Task 3: Conteos por fuente (router, consultas)

**Archivos:**
- Crear: `backend/app/api/routes/bi_kpi.py` (router sin rutas todavía + funciones de conteo).
- Modificar: `backend/smoke_kpi_gestion.py` (parte B: cuadre).

**Interfaces:**
- Consume:
  - `bi_ejecutivo._where_ej`, `_agregado`, `_encuestas`;
  - `bi._JOIN_AREA`;
  - `bi_tramites.base_tr`, `sla_por_defecto`, `_agregado as agregado_tr`;
  - `bi_atencion._JOIN_TURNOS`, `_where_turnos`, `_ESPERA_MIN`, `TOLERANCIA_MIN`, `_JOIN_EVENTOS`, `_where_eventos`.
- Produce, en `bi_kpi.py`:
  - `async def filtros_kpi(desde: date | None, hasta: date | None, anio: int | None (ge 2000, le 2100), meses: str | None, id_area: int | None (le 2_147_483_647), id_subarea: int | None (le 2_147_483_647)) -> dict`. Dependencia; `meses` con `_parse_meses`.
  - `GRP_GESTION = "gestion"` y `GRP_MES = "mes"`: agrupaciones admitidas.
  - `async def conteos(db: AsyncSession, f: dict, mun: int, por: tuple[str, ...]) -> dict[str, list[dict]]`. Devuelve `{"reclamos": [...], "tramites": [...], "turnos": [...], "entradas": [...]}`. Cada fila trae las claves de `por` (`id_gestion` y/o `mes` 'YYYY-MM') más `volumen` y `partes: {componente: (num, den)}` con los nombres de `kpi_gestion.FUENTES`.
    - **reclamos:** `volumen = total`; `satisfaccion = (satisfechos, respuestas)`; `cierre = (resueltos, total)`; `plazo = (dentro_sla, con_sla)`. Grupo `s.id_subarea AS id_gestion` / `to_char(date_trunc('month', r.fecha_alta), 'YYYY-MM') AS mes`. `_where_ej` con `id_subarea=f["id_subarea"]`, sin prioridad ni localidad. `cond_clase` queda en «reclamos» porque este router no lleva `clase_bi`.
    - **trámites:** igual, sobre `base_tr`, con grupo `id_gestion` / `to_char(date_trunc('month', dia_alta), 'YYYY-MM') AS mes`; `cierre = (terminados, total)`.
    - **turnos:** `FROM turnos t {_JOIN_TURNOS} WHERE {_where_turnos(...)} AND t.fecha < :hoy [AND s.id_subarea = :id_subarea]`.
      - `comprometido = COUNT FILTER (estado IN ('cumplido','ausente') OR (estado = 'cancelado' AND causa_cancelacion = 'municipio'))`;
      - `falla = COUNT FILTER (estado = 'cancelado' AND causa_cancelacion = 'municipio')`;
      - `volumen = comprometido`; `cumplimiento = (comprometido - falla, comprometido)`;
      - `puntualidad = (a_tiempo, llamados)` con la expresión de `_AGG_TURNOS`;
      - `satisfaccion = (satisfechos, respuestas)` con `enc` de `_JOIN_TURNOS`.
    - **entradas:**
      - consulta: `FROM evento_reservas rv JOIN eventos ev ON ev.id_evento = rv.id_evento {_JOIN_EVENTOS} LEFT JOIN estado_reserva er ON er.id_estado_reserva = rv.id_estado_reserva`, más un LATERAL de la última `encuesta_envio` con `id_evento_reserva = rv.id_evento_reserva AND activo` y su respuesta, `WHERE {_where_eventos(...)} AND rv.activo AND ev.fecha < :hoy [AND s.id_subarea = :id_subarea]`;
      - `comprometido = FILTER (er.codigo IN ('asistio','reservada') OR (er.codigo = 'cancelada' AND rv.causa_cancelacion = 'municipio'))`;
      - `falla = FILTER ((er.codigo = 'cancelada' AND rv.causa_cancelacion = 'municipio') OR (er.codigo IN ('asistio','reservada') AND ee.codigo = 'cancelado'))`.
    - `:hoy` = `hoy_local()` (el mismo helper que usa `bi_atencion`).
    - Si `_where_turnos`/`_where_eventos` no aceptan `id_subarea`, se agrega la condición en `bi_kpi.py`, no se tocan sus firmas.

**Pasos:**

- [ ] **Paso 1: smoke parte B.** Para el año en curso y la gestión con más turnos, compara `conteos(..., ("gestion",))` contra consultas escritas aparte en el smoke:
  - turnos: comprometido, falla, llamados a tiempo, respuestas y satisfechos;
  - entradas: comprometido y falla, con un evento de prueba en `cancelado` que tiene una reserva `reservada` y se revierte al final;
  - reclamos: `total`/`resueltos`/`dentro_sla` iguales a `/bi/ejecutivo/matriz` de esa gestión;
  - trámites: iguales a `/bi/tramites/ejecutivo/matriz`.

  Además: un turno pasado en `reservado` sembrado (y revertido) no cambia comprometido ni falla. Las cancelaciones `vecino`, `sin_confirmar` y `NULL` no suman. Ningún turno de hoy o futuro entra.
- [ ] **Paso 2: correrlo y ver que falla** (`ImportError: conteos`).
- [ ] **Paso 3: implementar `filtros_kpi` y `conteos`.**
- [ ] **Paso 4: correr las partes A y B** con `DB_BARRERA=true` y `false`. Esperado: OK.
- [ ] **Paso 5: commit.** `feat(kpi): conteos por fuente para el KPI de gestión`.

### Task 4: Endpoints del KPI

**Archivos:**
- Modificar: `backend/app/api/routes/bi_kpi.py`
- Modificar: `backend/app/main.py` (registrar `bi_kpi.router` junto a los otros de BI).
- Modificar: `backend/smoke_kpi_gestion.py` (parte C: rutas, permisos y alcance).

**Interfaces:**
- Consume: `conteos`, `filtros_kpi` (Task 3); `kpi_fuente`, `combinar`, `FUENTES` (Task 2); `_rango_anterior`.
- Produce (contrato que usa el frontend):
  - `GET /api/v1/bi/kpi/resumen` → `{"eventuales": Familia, "programados": Familia, "anterior": {"eventuales": float | None, "programados": float | None} | None}`.
    - `Familia` = salida de `combinar`, con `fuentes[f] = kpi_fuente(...)`.
  - `GET /api/v1/bi/kpi/evolucion` → `[{"mes": "YYYY-MM", "eventuales": float | None, "programados": float | None, "fuentes": {"reclamos": float | None, "tramites": …, "turnos": …, "entradas": …}}]`.
    - Últimos 12 meses (desde el primer día del mes de hace 11 meses hasta hoy).
    - Ignora anio/meses/desde/hasta y respeta área y gestión.
    - Solo los meses con algún dato.
  - `GET /api/v1/bi/kpi/gestiones` → `[{"id_gestion": int | None, "gestion": str, "id_area": int | None, "area": str | None, "eventuales": Familia + {"ant": float | None}, "programados": Familia + {"ant": float | None}}]`.
    - Una fila por gestión con volumen en alguna familia.
    - Orden por defecto: `gestion` ascendente.
    - `id_gestion` None = «Sin gestión».
  - `GET /api/v1/bi/kpi/catalogo/gestiones` → `[{"id_subarea", "subarea", "id_area", "area"}]`.
    - Gestiones activas con al menos una fuente: tipo de reclamo, tipo de trámite, prestación o espacio de turnos, o evento.
    - Recortado al alcance. Mismo shape que `/bi/tramites/catalogo/gestiones`.
  - En `/resumen` se pone `responses={422: …}` como marcador para OpenAPI (§9).

**Pasos:**

- [ ] **Paso 1: smoke parte C.**
  - Admin: las cuatro rutas responden 200.
  - Sin sesión: 401. Nivel 3: 403.
  - `/resumen` con un período futuro (`anio` = año siguiente) → 200, `programados.kpi is None`, `eventuales.kpi is None`.
  - `/gestiones`: la gestión de una sola familia (la de un evento) tiene la otra familia con `kpi None`.
  - La fila de la gestión X cuadra con `kpi_fuente` sobre los conteos de la parte B.
  - `/resumen` filtrado por una gestión es igual a su fila de `/gestiones`.
  - `/evolucion` tiene ≤ 12 meses, ordenados.
  - Supervisor de una gestión vacía (patrón `smoke_bi_tramites.py`: se le cambia la gestión y se repone): todos los `kpi` None y `/gestiones` sin filas de otras gestiones.
- [ ] **Paso 2: correrlo y ver que falla** (404 en las rutas).
- [ ] **Paso 3: implementar las cuatro rutas y registrar el router.**
  - Nombres de gestión y área: una consulta a `subarea`/`area` del municipio por los ids que aparecen.
  - `ant` de cada fila: `conteos` con el período de `_rango_anterior` (mismas claves que usa `bi_tramites._anterior`).
- [ ] **Paso 4: correr el smoke completo, `smoke_alcance_datos.py` y `smoke_bi_acceso.py`** con `DB_BARRERA=true` y `false`, y `pyflakes backend/app | grep "undefined name"` vacío.
- [ ] **Paso 5: commit.** `feat(kpi): endpoints del tablero de KPI de gestión`.

### Task 5: Página, filtros y tarjeta de la landing

**Archivos:**
- Crear: `web-app/src/modules/bi/lib/kpi.ts`
- Crear: `web-app/src/modules/bi/hooks/useDefectoGestion.ts`. Se extrae el cuerpo de `useDefectoTramites` de `pages/TramitesOperativoPage.tsx`, que queda como `useDefectoTramites = () => useDefectoGestion(useTrGestiones())`. También se mueve `useColapsado` y se re-exporta desde donde estaba.
- Modificar: `web-app/src/modules/bi/components/FiltrosTramites.tsx` (variante `'kpi'` = la de `'ejecutivo'` sin iniciador).
- Crear: `web-app/src/modules/bi/pages/KpiPage.tsx`
- Modificar: `web-app/src/modules/bi/index.tsx` (ruta `/bi/kpi` con `BiLayout` título «KPI de gestión»).
- Modificar: `web-app/src/modules/bi/pages/DatosLanding.tsx` (quinta tarjeta, ícono `Gauge` de lucide).

**Interfaces:**
- Consume: los cuatro endpoints de la Task 4.
- Produce:
  - en `lib/kpi.ts`:
    - `type FiltrosKpi = Pick<FiltrosTr, 'desde' | 'hasta' | 'anio' | 'meses' | 'id_area' | 'id_subarea'>`;
    - los tipos `Familia`, `KpiFuente`, `KpiResumen`, `KpiEvolucionItem`, `KpiGestionFila`;
    - `kpiKey(f)`, `useKpiResumen(f)`, `useKpiEvolucion(f)`, `useKpiGestiones(f)` (con `placeholderData: keepPreviousData`), `useKpiCatalogoGestiones()`;
    - `LABEL_FUENTE = { reclamos: 'Reclamos', tramites: 'Trámites', turnos: 'Turnos', entradas: 'Entradas' }`;
    - `LABEL_COMPONENTE = { satisfaccion: 'Satisfacción', cierre: 'Tasa de cierre', plazo: 'Cumplimiento del plazo', cumplimiento: 'Cumplimiento del municipio', puntualidad: 'Puntualidad' }`;
  - `useDefectoGestion(gestiones: UseQueryResult<GestionCatalogo[]>) -> { defecto, veTodo, miArea, gestiones }`;
  - `KpiPage` con `SECCIONES`: `resumen`, `evolucion`, `gestiones`, `calculo`.
- La tarjeta de la landing dice: «KPI de gestión» · «Un número por gestión para compararlas: satisfacción, cierre y plazos de reclamos y trámites; cumplimiento, puntualidad y satisfacción de turnos y entradas.»

**Pasos:**

- [ ] **Paso 1: implementar `lib/kpi.ts`, `useDefectoGestion` (y re-cablear las dos páginas de trámites), la variante `'kpi'`, `KpiPage` con secciones vacías, la ruta y la tarjeta.**
- [ ] **Paso 2: `cd web-app; pnpm typecheck`.** Esperado: sin errores.
- [ ] **Paso 3: abrir `localhost:5173/#/bi`** (backend local arriba). Esperado: la tarjeta nueva; al entrar, la barra fija con las cuatro secciones y los filtros. Los tableros de trámites siguen cargando con su gestión por defecto.
- [ ] **Paso 4: commit.** `feat(kpi): página del KPI de gestión en Datos`.

### Task 6: Secciones del tablero

**Archivos:**
- Crear: `web-app/src/modules/bi/sections/KpiSections.tsx` (`ResumenKpiSection`, `EvolucionKpiSection`, `GestionesKpiSection`, `CalculoKpiSection`, todas `({ f }: { f: FiltrosKpi })` salvo `CalculoKpiSection`, que no recibe props).
- Modificar: `web-app/src/modules/bi/pages/KpiPage.tsx` (montarlas).

**Interfaces:**
- Consume: hooks de `lib/kpi.ts`; `Seccion`, `periodoEnLetras`, `ChartCard`, `Tri`, `exportarCsv`, `useOrden`/`ThOrden`/`ordenarFilas` (`web-app/src/ui/orden.tsx`), `SegLabelH`/`TotalLabelH`.

**Qué muestra cada sección** (spec §3):

- **Resumen:**
  - Dos tarjetas lado a lado (grid `minmax(360px,1fr)`), «Eventuales» y «Programados». Cada una con:
    - el KPI en `font-display` 3rem, o «Sin datos en el período»;
    - `Tri` contra `anterior` y el texto «vs {periodoEnLetras(f).anterior}»;
    - «Parcial: sin encuestas en alguna fuente» si `parcial`; «Pocos casos» si `muestra_chica`.
  - Debajo de cada tarjeta, una tabla chica: fuente | volumen | un valor por componente con su peso efectivo entre paréntesis | KPI. «—» donde no aplica (puntualidad en entradas).
- **Evolución:**
  - `LineChart` de 12 meses con las dos líneas y el eje Y de 0 a 100, con etiquetas de valor en la pastilla oscura (regla del módulo).
  - Toggle «KPI | Por fuente»: «Por fuente» muestra las cuatro líneas de `fuentes`.
  - Nota «últimos 12 meses».
- **Gestiones:**
  - Toggle «Eventuales | Programados».
  - Barras horizontales del KPI por gestión (orden descendente, etiqueta del valor), alto 70 + 30·filas. Las filas con `muestra_chica` van en gris (`var(--fg-3)`).
  - Tabla ordenable en pantalla con estas columnas: Gestión (texto), Área, KPI eventuales + `Tri` vs `ant`, volumen eventuales, KPI programados + `Tri`, volumen programados.
  - «Exportar CSV» (`kpi_gestion_<hoyISO>.csv`) con las mismas columnas más el valor de cada componente por familia.
- **Cómo se calcula:** el texto de la spec §2 en lenguaje llano: la tabla de pesos, qué cuenta como falla del municipio, que las ausencias y cancelaciones del vecino no cuentan, el reparto sin encuestas y la muestra chica.

**Pasos:**

- [ ] **Paso 1: implementar las cuatro secciones y montarlas.**
- [ ] **Paso 2: `pnpm typecheck`.** Esperado: sin errores.
- [ ] **Paso 3: recorrer en `localhost:5173` como administrador** (regla §41, clickeando, sin entrar por URL):
  - cambiar el área y la gestión, los meses y «Limpiar filtros»;
  - toggles de Evolución y Gestiones; ordenar cada columna; exportar el CSV y abrirlo;
  - leer los números de una gestión contra `/bi/kpi/gestiones`.

  Como supervisor sin tilde: ve solo su gestión. Leer el DOM para confirmar que ninguna tabla tiene scroll horizontal a 1280 px.
- [ ] **Paso 4: commit.** `feat(kpi): secciones del tablero de KPI de gestión`.

### Task 7: Documentación, publicación y verificación en prod

**Archivos:**
- Modificar:
  - `.claude/skills/modulo-bi/SKILL.md` (sección «Tablero KPI DE GESTIÓN» con las definiciones, las reglas de combinación y el smoke; quinta tarjeta en «Estructura»);
  - `ESTADO.md` (Hecho reciente + preguntas para César);
  - `planes/PLAN_KPI_GESTION_DISENO.md` (estado: implementado).

**Pasos:**

- [ ] **Paso 1: actualizar la documentación.** Revisar la palabra prohibida (`grep -riE "h[u]sky"` vacío). Commit `docs(kpi): …`.
- [ ] **Paso 2: push a `main`.**
- [ ] **Paso 3: verificar el backend en prod.** `/api/health` → `commit` igual al pusheado, y `/openapi.json` con `/api/v1/bi/kpi/resumen`.
- [ ] **Paso 4: verificar el frontend en prod.** `https://zge.zaris.com.ar/version.json` nuevo.
- [ ] **Paso 5: disparar el cron de datos demo** (`gh workflow run demo-datos.yml`). Antes, mirar que no haya una corrida `schedule` en curso.
- [ ] **Paso 6: confirmar por SQL** (MCP) que las encuestas de turnos de noviembre pasan de 37 a ~400.
- [ ] **Paso 7: recorrer el tablero en prod** (cache-bust del iframe, §41) y leer los números contra `/bi/kpi/gestiones`.
