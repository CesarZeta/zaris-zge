# Tableros de Trámites en Datos — diseño

Fecha: 2026-12-06 · Pedido y decisiones: César · Redacción: Claude

## 1. Para qué

César aprobó el 2026-11-23 un tablero de trámites en Datos; los trámites entran en el futuro KPI de gestión
(memoria `project_kpi_gestion_alcance`). Indicación de César (2026-12-06): **«el mismo tratamiento que los
reclamos»**. Es decir, las dos miradas que ya tienen los reclamos:

- **Operativo** (`/bi/operativo`): el supervisor de una gestión ve qué entró, qué cerró y en cuánto, qué tiene
  pendiente y cuánto se le atrasa.
- **Ejecutivo** (`/bi/ejecutivo`): la conducción ve cuánto se tramita, con qué cumplimiento de plazos y con qué
  satisfacción, por gestión y por tipo, contra el período anterior.

Quien lo use tiene que reconocer de inmediato el tablero de reclamos: mismas barras de filtros, mismos títulos
con el período en letras, mismas tarjetas comparativas, mismos gráficos y matriz, mismo CSV.

## 2. Enfoque elegido (Approaches)

| Enfoque | Qué es | Por qué sí / no |
|---|---|---|
| A. «Trámites» en el selector «Transacción» del Operativo y el Ejecutivo | Las mismas páginas cambian de universo | Prioridad, subreclamos, mapas, localidad y tipo de reclamo no existen en trámites: habría que esconder o vaciar media página por selector, y `bi.py` (1.800 líneas) y `bi_ejecutivo.py` se llenan de ramas. Más riesgo sobre tableros ya revisados en prod. |
| **B. Dos tableros nuevos «Trámites — Operativo» y «Trámites — Ejecutivo»** | Páginas y router propios que copian estructura, diseño y componentes de los de reclamos | **Elegido por César (2026-12-06).** No toca los tableros de reclamos; cada uno muestra solo lo que tiene sentido. Costo: dos tarjetas más en la portada de Datos. |
| C. Una sola página de trámites que mezcle las dos miradas | | Descartado: rompe el «mismo tratamiento». |

## 3. Metas, no-metas, anti-metas

- **Metas:** paridad de estructura con los dos tableros de reclamos; mismo alcance por gestión; mismo período
  por defecto y misma regla de «período anterior»; datos de prod (demo) que muestren algo en cada sección.
- **No-metas:** el KPI de gestión (lo define César aparte); trámites de otros módulos; tocar los tableros de
  reclamos, de Atención o Vecino 360; migraciones (todo es lectura).
- **Anti-metas (sería un fracaso aunque funcione):** que un supervisor sin tilde «Jerárquico» vea trámites de
  otra gestión; que un CSV lleve nombre, documento, contacto o los datos cargados del vecino; que un gráfico
  muestre estados de un circuito mezclados con los de otro sin agrupar; que un número del Ejecutivo no
  coincida con el mismo número del Operativo para los mismos filtros.

## 4. Definiciones (valen para los dos tableros)

**Universo:** `tramite.activo` del municipio de la request (`municipio_actual`), los tres iniciadores
(ciudadano, empresa, área interna). El filtro «Iniciador» permite recortarlo.

**Gestión del trámite:** `COALESCE(tipo_tramite.id_subarea, tramite.id_subarea_actual)` — la misma que aprobó
César para Vecino 360 (2026-12-05). Área (secretaría) = la de esa gestión por JOIN `subarea → area`; nunca un
`id_area` propio. El tipo se llega por `tramite → tipo_tramite_version → tipo_tramite` (no hay
`tramite.id_tipo_tramite`).

**Alcance (CLAUDE.md §3, spec Vecino 360 §8.1b):** el router usa las dependencias `require_modulo("bi")` y
`alcance_bi`. Se suma a `services/alcance_datos.py` una condición para trámites (sobre la gestión de arriba)
y toda consulta del router la aplica. `smoke_alcance_datos.py` recorre las rutas de `/bi` solo: el router
nuevo entra en su barrido.

**Fecha de alta:** `tramite.fecha_alta`. **Fecha de cierre:** la primera entrada a un estado final =
`MIN(tramite_movimiento.fecha_alta)` de los movimientos cuyo `id_estado_destino` es un estado con `es_final`;
si no hay (3 de 772 en prod), `fecha_entrada_estado_actual` cuando el estado actual es final. Un trámite
archivado o desistido sin estado final cierra en `fecha_archivado`. Fechas a hora local (UTC-3), como el resto.

**Situación** (reemplaza al «estado» de reclamos, porque cada tipo tiene su propio circuito):

| Situación | Regla |
|---|---|
| En curso — en el municipio | no terminado y no esperando al vecino |
| En curso — esperando al vecino | no terminado y (estado actual con `espera_iniciador` o pedido al iniciador `abierto`) |
| Terminado — aprobado / rechazado / desistido | `resultado` |
| Terminado — sin resultado | estado final con `resultado = 'pendiente'` |
| Archivado por inactividad | `archivado_motivo = 'inactividad'` |

«Terminado» = estado actual final o `fecha_archivado` no nula. Colores en `theme.ts` (sin naranja, §4).

**SLA:** `tipo_tramite.sla_dias`, o `tramite_sla_dias_default` (`leer_config`) si el tipo no tiene — el mismo
plazo que usa el ciclo de vida. Dentro del SLA = `FLOOR(días entre alta y cierre) <= sla` (criterio de
trámites de `demo_sla.dentro_sla`). Pendiente vencido = abierto con `FLOOR(días desde el alta) > sla`.

**Canal:** `portal` si el movimiento `creacion` tiene `id_ciudadano_actor`; si no, `ventanilla` (mismo criterio
que Vecino 360, con la etiqueta «Ventanilla» en lugar de «atención municipal»).

**Satisfacción:** `encuesta_envio.id_tramite` + `encuesta_respuesta.clasificacion_inicial >= 4`, igual que
reclamos. Solo existe para iniciador ciudadano con resultado aprobado/rechazado; las secciones lo aclaran.

**Período anterior:** la misma regla que hoy vive en cuatro puntas (`_rango_anterior` de `bi_ejecutivo.py`,
`bi_comparativo` de `bi.py`, `periodoEnLetras` de `lib/periodo.ts`, Atención). Se **reusa** la función del
backend, no se copia: no se crea una quinta punta.

**Datos de demostración:** no hace falta tocar el generador. En prod hay 8 abiertos de 780 porque los
trámites cierran en 2,9 días de promedio (p90 6,6); con ~100 altas por mes eso es la cola natural, la misma
proporción (~11 % de lo de las últimas tres semanas) que dejan los reclamos. Lo que el Operativo muestre en
«Pendientes» es real para esos datos.

## 5. Trámites — Operativo (`/bi/tramites/operativo`)

Copia de `OperativoPage`: página única, barra fija con índice de secciones + scroll-spy + cover, panel
«Filtrado de análisis» naranja y contraíble (keys de `localStorage` propias `zaris_bi_tr_*`).

**Filtros:** gestión (selector principal; supervisor → la suya, administrador y jerárquico → «Todas las
gestiones»; agrupado por área), período (año + meses tildables + desde/hasta; por defecto año en curso + mes
anterior), tipo de trámite (de la gestión elegida), iniciador, canal, situación. «Limpiar» vuelve al
default completo.

**Secciones** (cada una con la fila de KPIs comparativos de una línea: totalizador + promedio mensual del
último año + período anterior con variación, como `KpisComparativos`; y «Exportar expedientes filtrados»):

1. **Resumen** (por fecha de alta): KPIs iniciados / terminados / en curso / % dentro del SLA de los
   terminados; histograma mensual/diario con drill-down y toggle **Situación | Tipo**; donas por situación,
   por iniciador y por canal.
2. **Respuesta** (por fecha de cierre): terminados, días promedio de cierre, % dentro del SLA, % aprobados;
   tramos de días 0-3 / 4-7 / +7; tiempo promedio por mes y por tipo; dona por resultado.
3. **Pendientes** (ingresados en el período que siguen abiertos hoy, como en reclamos): abiertos, vencidos, esperando al
   vecino, sin tomar; tramos de demora; por tipo; por gestión destinataria actual; por mes de alta.
4. **Circuito** (reemplaza a Subreclamos): pases a otra gestión, visados (aprobados / rechazados / pendientes),
   pedidos al vecino (enviados, respondidos, tiempo de respuesta) y devoluciones a subsanar (transiciones
   `derivar`); por tipo.

## 6. Trámites — Ejecutivo (`/bi/tramites/ejecutivo`)

Copia de `EjecutivoPage` y sus cinco secciones; filtros **período + área + gestión** (+ iniciador), con los
mismos defaults. Desglose de todas las vistas **por gestión**, y de gestión a **tipo** en la matriz.

1. **Resumen:** score % cierre / % SLA / % satisfacción; matriz gestión → tipo expandible con prom. días,
   % cierre, % SLA, % satisfacción y triangulito contra el período anterior (sin columna % respuesta, como en
   reclamos); donas «Niveles de satisfacción» y «Cierres por resultado» (reemplaza a Cumplido vs Auditado).
2. **Evolución:** altas vs cierres e indicadores mensuales, ventana fija de los últimos 12 meses.
3. **Histórico:** apilados mensuales por gestión, por iniciador y por canal + donas.
4. **Mayores:** top 10 tipos por cantidad y por demora, con % variación; donas por gestión.
5. **Satisfacción:** barras % satisfacción vs % cierre por gestión y por tipo (reemplazan a localidad y a los
   dos mapas).

## 7. Exportaciones

CSV con las reglas del módulo (BOM, `exportCsv`). El detalle de expedientes lleva número, tipo, gestión,
situación, resultado, iniciador (tipo, sin nombre), canal, fechas de alta y cierre, días y dentro/fuera del
SLA. **Nunca** nombre, documento, contacto ni `datos_jsonb` del vecino o la empresa.

## 8. Lo que decidió César

- Mismo tratamiento que los reclamos (2026-12-06).
- Enfoque B: dos tableros propios (2026-12-06).
- Gestión de un trámite = la responsable de su tipo, o la actual (2026-12-05, Vecino 360).

## 9. Llamadas de Claude (corregibles)

- Situación en cinco grupos en vez de estados; «Circuito» en lugar de Subreclamos; sin mapas, sin localidad,
  sin prioridad.
- SLA con el default del municipio para tipos sin plazo; criterio `FLOOR` de trámites.
- Los trámites internos (área interna) entran, con el filtro «Iniciador» para separarlos.
- Canal «Ventanilla» / «Portal».
- Dos tarjetas nuevas en la portada de Datos.
- CSV de detalle sin datos de la persona.
- Generador demo sin cambios (ver §4).

## 10. Lo que queda al que lo construye

- Backend: router `backend/app/api/routes/bi_tramites.py` (`/api/v1/bi/tramites/*`), registrado junto a los
  otros routers de BI; armado de condiciones único (filtros + alcance + municipio) que todas las rutas usan,
  agregación 100 % en SQL, `GROUP BY` posicional donde haya alias; orden de lista cerrado (`clausula_orden`).
- Frontend: `web-app/src/modules/bi/pages/Tramites{Operativo,Ejecutivo}Page.tsx`, secciones
  `sections/*TrSection.tsx`, hooks/tipos en `lib/tramites.ts`; reusar `Seccion`, `KpiRow`, `ChartCard`,
  `HistogramaTemporal`, `DonaCentro`, `TablaAt`/patrón de tablas sin scroll, `periodoEnLetras`.
  Filtro nuevo ⇒ entra en los params, en la queryKey y en el armado del backend.
- Pruebas: `backend/smoke_bi_tramites.py` (cuadre de cada número contra consultas escritas aparte,
  Operativo = Ejecutivo para los mismos filtros, alcance, filtros, 401/403), con y sin `DB_BARRERA`;
  `smoke_alcance_datos.py` y `smoke_bi_acceso.py` en verde; verificación navegando en local y en prod.
- Documentación: skill `modulo-bi` (sección nueva) y `ESTADO.md`.
