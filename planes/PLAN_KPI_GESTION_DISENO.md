# KPI de gestión — diseño del tablero

**Fecha:** 2026-12-09 · **Estado:** implementado el 2026-12-09 (plan en `planes/PLAN_KPI_GESTION.md`). Las decisiones de Claude están marcadas como tales.

## 1. Para qué

César quiere medir la gestión con un número por gestión que se pueda **comparar entre gestiones** y seguir en el tiempo. Toda interacción con un vecino de por medio se evalúa con la encuesta del cierre, y esa encuesta es parte del indicador. Emergencias, relevamientos y la Guardia quedan afuera: no cumplen esa función (César, 2026-11-23).

Son dos KPI, porque las transacciones se comportan distinto:

- **Eventuales** (reclamos y trámites): el vecino pide algo y el municipio lo resuelve en un plazo.
- **Programados** (turnos y entradas): el vecino reserva un lugar en una fecha y el municipio tiene que cumplirla. No tienen plazo.

## 2. Fórmulas (César)

| KPI | Componente | Peso | Cómo se mide |
|---|---|---|---|
| Eventuales | Satisfacción | 45 % | respuestas con 4 o 5 sobre el total de respuestas |
| | Tasa de cierre | 35 % | cerrados sobre ingresados del período |
| | Cumplimiento del plazo | 20 % | cerrados dentro del plazo del tipo sobre cerrados con plazo |
| Programados — turnos | Satisfacción | 45 % | igual que arriba |
| | Cumplimiento del municipio | 35 % | 1 − cancelados por el municipio ÷ lo comprometido |
| | Puntualidad | 20 % | turnos llamados dentro de los 5 minutos del horario ÷ turnos llamados |
| Programados — entradas | Satisfacción | 56,25 % | igual que arriba |
| | Cumplimiento del municipio | 43,75 % | igual que en turnos |

En las entradas no hay puntualidad: su 20 % se reparte entre los otros dos en la misma proporción (45:35). Decisión de César del 2026-12-09.

### 2.1 Definiciones (reusan las de los tableros existentes)

**Eventuales.** Las mismas cuentas que los tableros Ejecutivos, para que el KPI y el Ejecutivo nunca den números distintos *(decisión de Claude)*:

- **Reclamos:** universo, cohorte por fecha de alta, `pct_cierre`, `pct_sla` y `pct_sat` de `bi_ejecutivo.py` (`_agregado`, `_encuestas`, `_indicadores`). Solo la transacción «reclamos»: los relevamientos quedan afuera (`cond_clase` con `reclamos` fijo).
- **Trámites:** `base_tr` + `_agregado` de `bi_tramites.py` (cierre = estado final o archivo; plazo = `sla_dias` del tipo o el del municipio).
- **Gestión:** la del tipo (reclamo: `tipo_reclamo.id_subarea`; trámite: `COALESCE(tipo_tramite.id_subarea, id_subarea_actual)`).

**Programados.** Período por la fecha del turno o del evento, **solo lo ya ocurrido** (fecha anterior a hoy): lo futuro todavía no se cumplió ni se incumplió *(decisión de Claude)*.

- **Lo comprometido** (denominador del cumplimiento) = lo reservado del período, menos lo que canceló el vecino (`causa_cancelacion = 'vecino'`), menos lo desistido (`sin_confirmar`) y menos las cancelaciones sin dato de causa (`NULL`, datos viejos; el spec de la confirmación lo dejó así). Un turno pasado que quedó sin desenlace (`reservado`/`llamado`) tampoco entra: no es cumplido ni falla *(decisión de Claude)*.
- **Falla del municipio** (numerador de la falla):
  - turnos: cancelados con causa `municipio`;
  - entradas: reservas canceladas con causa `municipio`, **más** las reservas no canceladas de un evento que el municipio canceló (`estado_evento = 'cancelado'`): cancelar un evento no cancela sus reservas (`agenda_v2.py`), pero para el vecino el municipio no cumplió *(decisión de Claude)*.
- **Las ausencias del vecino no cuentan en contra del municipio** (turno `ausente`, reserva no usada): cuentan como cumplido.
- **Puntualidad:** misma regla que el tablero de Atención: primer llamado del mismo día local, dentro de `TOLERANCIA_MIN` (5) del horario. Fuente única: `bi_atencion.py` (`_JOIN_TURNOS`, `_ESPERA_MIN`).
- **Satisfacción:** `encuesta_envio.id_turno` y `encuesta_envio.id_evento_reserva`, `clasificacion_inicial >= 4`.
- **Gestión:**
  - turno: la de su ubicación, como en Atención (`COALESCE(t.id_espacio_ubicacion, tp.id_espacio_ubicacion, t.id_espacio) → espacios_agenda.id_subarea`, y si no, `tp.id_subarea`);
  - entrada: la del evento o su espacio, como en Atención y Vecino 360 (`COALESCE(ev.id_subarea, espacio.id_subarea)`).

### 2.2 Cómo se combinan *(decisiones de Claude)*

- **Por fuente y después por volumen.** Cada fuente (reclamos, trámites, turnos, entradas) calcula su propio KPI con su fórmula. El KPI de la familia es el promedio de las fuentes **ponderado por volumen**:
  - en eventuales, por lo ingresado;
  - en programados, por lo comprometido.
  Así una gestión que solo tiene entradas usa la fórmula de entradas, y una que tiene las dos mezcla según cuánto hace de cada una.
- **Componente sin datos** (por ejemplo, ninguna encuesta respondida en el período): el KPI se calcula con los componentes que hay, repartiendo su peso en proporción, y la pantalla lo marca («sin encuestas»). Es la misma regla que César aprobó para las entradas.
- **Área o municipio (César, 2026-12-09, después de publicar):** el KPI de varias gestiones es el promedio de los KPI de cada gestión ponderado por su volumen, por fuente y por familia. Antes juntaba los casos (como el score de los Ejecutivos) y una sola encuesta podía arrastrar al área. Los componentes que muestran las tarjetas siguen siendo los totales del área.
- **Muestra chica:** la gestión con menos de 20 casos en el período se muestra en gris con la leyenda «pocos casos». No se oculta: nada desaparece.
- Los pesos viven en el código, en un solo lugar (`services/kpi_gestion.py`), y la pantalla los muestra en «Cómo se calcula». No se editan desde Configuración (no se pidió).

## 3. El tablero

Quinta tarjeta de la landing de Datos: **«KPI de gestión»** (`/bi/kpi`), con la misma página de barra fija que los demás (`TableroPagina`).

- **Filtros** («Filtrado de análisis»): período (año, meses, desde/hasta; por defecto el año en curso con el mes anterior tildado, como el Ejecutivo), área y gestión. Sin filtros por tipo, canal ni prioridad: el KPI es de la gestión entera.
- **Alcance:** el de siempre (`alcance_bi`). El administrador y el supervisor jerárquico ven todo el municipio; el supervisor sin tilde ve solo su gestión.

**Secciones:**

1. **Resumen.** Dos tarjetas grandes, Eventuales y Programados.
   - Cada una muestra:
     - el valor (0-100, un decimal);
     - el triangulito de variación contra el período inmediatamente anterior (`_rango_anterior`, quinta consumidora de la regla, sin copiarla);
     - el desglose de sus componentes, cada uno con su valor y su peso;
     - el volumen y cuántas encuestas respondidas tiene.
   - Debajo, una fila chica por fuente (reclamos / trámites, turnos / entradas) con el KPI de cada una.
2. **Evolución.** Las dos líneas de los últimos 12 meses, con los meses que tienen datos. Respetan área y gestión, e ignoran el período (como las series del Ejecutivo). Toggle «KPI | Por fuente» para ver la línea de reclamos, trámites, turnos y entradas *(decisión de Claude: los componentes por mes ya se ven en los Ejecutivos y en Atención)*.
3. **Gestiones.**
   - Barras horizontales del KPI por gestión, con toggle Eventuales | Programados.
   - Tabla ordenable (§23): gestión, KPI de eventuales y de programados con su variación, los componentes y el volumen.
   - «Exportar CSV» de la tabla.
   - El orden es en pantalla, porque el endpoint trae todas las gestiones.
4. **Cómo se calcula.** Las fórmulas y definiciones de §2 en texto llano, para que quien mira el número sepa qué mide.

Reglas de visualización de Datos: etiqueta de total en toda viz, pastilla oscura, sin scroll horizontal en tablas, tokens del DS, agregación en SQL.

## 4. Backend

- **`backend/app/services/kpi_gestion.py`:** fórmulas, pesos y combinación. Funciones puras sobre los conteos (testeables sin base).
- **`backend/app/api/routes/bi_kpi.py`:** `/api/v1/bi/kpi/*`, con `require_modulo("bi")` y `alcance_bi`. Rutas:
  - `GET /resumen`: KPI de cada familia y de cada fuente, con sus componentes y conteos, más el período anterior.
  - `GET /evolucion`: 12 meses, por mes.
  - `GET /gestiones`: una fila por gestión, con el período anterior para la variación.
  - `GET /catalogo/gestiones`: la unión de las gestiones de las cuatro fuentes dentro del alcance.
- **Conteos por fuente y por gestión (y por mes para la evolución):** cuatro consultas agregadas, una por fuente, que reusan los armados de cada router.
  - Reclamos: `_where_ej` + `_JOIN_AREA` + `_JOIN_ENC`.
  - Trámites: `base_tr`.
  - Turnos: los JOIN de `bi_atencion.py`.
  - Entradas: consulta nueva con la gestión de Atención.
  - Si un armado no se puede reusar tal cual, se extrae a una función compartida; nunca se copia la definición.
- **Alcance:** cada consulta suma su condición (`cond_alcance_reclamo`, `alcance_subarea`, `cond_alcance_subarea`). `smoke_alcance_datos.py` recorre las rutas nuevas solo, porque las toma de OpenAPI.
- **Sin migración.**

## 5. Datos de demostración (arreglo previo)

Desde el 2026-10-21 el generador no crea encuestas para los turnos. El cron diario reserva por adelantado y después `avanzar_pendientes_atencion` completa el turno el mismo día. En ese momento la encuesta «todavía no salió» (`_desenlace` espera 24 h) y ninguna corrida posterior la crea.

- **Datos en prod:** 237 envíos en octubre, 37 en noviembre y 5 en diciembre. Hasta septiembre había ~330 por mes.
- **Arreglo (revisado en la revisión final):** las encuestas de turnos demo las decide solo `completar_encuestas_turnos`. La generación deja de crearlas, porque al decidirlas todavía no conoce el id del turno.
  - Toma los turnos cumplidos desde el 21/10 sin encuesta, con la atención terminada hace más de un día.
  - El sorteo usa una semilla con el id del turno (`turno-encuesta:{id}`, como las entradas), así es idempotente y nunca hay un segundo sorteo.
  - Lo anterior al 21/10 ya tuvo su sorteo en la generación y no se toca: el 15 % que quedó sin encuesta sigue sin ella.
  - Nunca nace `pendiente`.
- **Relleno del hueco:** la primera corrida del cron después del deploy rellena el hueco desde el 21/10.
- **Antes de construir el tablero:** verificar las otras tres fuentes. Al 2026-12-09, reclamos, trámites y entradas tienen encuestas todos los meses.

## 6. Pruebas

- **`backend/smoke_kpi_gestion.py`** (in-process, con `DB_BARRERA` true y false):
  - fórmulas puras: pesos, reparto sin componente y combinación por volumen;
  - cuadre de cada componente contra consultas escritas aparte (no con la lógica del código);
  - eventuales iguales al Ejecutivo de reclamos y de trámites para el mismo período y gestión;
  - entradas de un evento cancelado contadas como falla;
  - ausencias y cancelaciones del vecino fuera de la falla;
  - alcance con una gestión vacía (todo en cero o sin dato, nunca datos de otra gestión).
- **Prueba del generador:** el paso nuevo es idempotente y no crea encuestas `pendiente`.
- **Navegando** (regla §41), en local y después en prod: landing → tarjeta → cuatro secciones, filtros, orden de la tabla, CSV, como administrador y como supervisor.

## 7. Fuera de alcance

- Editar los pesos desde Configuración.
- Metas u objetivos por gestión.
- Un KPI único que mezcle eventuales y programados.
- Alertas.
- La vista por agente.
- Emergencias, relevamientos y la Guardia.

## 8. Enfoques considerados

1. **Router nuevo que agrega en SQL reusando los armados de cada tablero (elegido).** Una sola definición por indicador, datos siempre al día y el alcance como en el resto de Datos.
2. **Tabla mensual precalculada por un cron.** Responde más rápido, pero suma una migración, una tarea que puede fallar y números que pueden quedar viejos. El volumen de hoy no lo justifica.
3. **Armar el KPI en la pantalla con los endpoints existentes.** Las matrices del Ejecutivo y de Atención no están por la misma gestión (Atención agrupa por ubicación) y las entradas no tienen endpoint. Además pondría la fórmula en el navegador, contra la regla de agregar en SQL.
