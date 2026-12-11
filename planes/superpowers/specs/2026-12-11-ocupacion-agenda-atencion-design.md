# Ocupación de la agenda en el tablero de Atención (2026-12-11)

## Para qué

Datos → Atención → «Ubicaciones y agentes» muestra cuántos turnos se dieron y cuántas horas se atendieron por
ubicación, pero no qué parte de la agenda disponible se usó. Sin eso no se ve qué ubicación está saturada y cuál
tiene horas libres. Es el pendiente de F6 de `planes/PLAN_MODULO_ATENCION.md` («ocupación vs disponibilidad
efectiva»).

## Decisiones de César (2026-12-11)

- **Cuentan los días pasados y los futuros del período**, en **dos medidas separadas** (enfoque A):
  «Ocupación» (lo que ya pasó, hasta ayer) y «Agenda tomada» (de hoy en adelante). Un período que ya terminó
  muestra solo la primera; uno enteramente futuro, solo la segunda.

## Objetivos

- Por ubicación: horas disponibles, horas reservadas, % y horas libres, para lo pasado y para lo que viene.
- Totales de las dos medidas en la cabecera de la sección.
- Mismos filtros que el resto del tablero (período, gestión, ubicación, prestación) y el mismo alcance por gestión.
- CSV de la tabla.

## No objetivos

- No cambia la agenda ni los turnos (solo lectura, sin migración).
- No compara contra el período anterior (las otras tablas de la sección tampoco).
- Guardia y Eventos quedan afuera: no tienen agenda de turnos.

## Anti-objetivos

- Que el tablero y la «Mesa del día» de Turnos digan cosas distintas sobre la disponibilidad: se usa el mismo
  cálculo (`services/agenda.py::disponibilidad_efectiva_batch`: horario de cada agente o espacio menos feriados y
  novedades; un espacio «atendido» toma el horario de sus agentes).
- Que un mes a la mitad muestre una ocupación baja solo porque faltan días (por eso van separadas).

## Enfoques

1. **A — dos medidas separadas** (elegido por César). Ver arriba.
2. B — un solo porcentaje sobre todo el período: descartado, mezcla lo usado con lo que todavía no ocurrió.

## Diseño

**Backend** — `GET /api/v1/bi/atencion/ocupacion` en `routes/bi_atencion.py`, con `_params_comunes` y las
dependencias del router (`require_modulo("bi")`, `alcance_bi`).
- **Recursos de una ubicación:** los agentes y espacios que dan turnos ahí: los de las prestaciones de atención
  activas con esa ubicación, más los que tuvieron turnos en ella en el período. Un recurso que aparece en más de una
  ubicación se cuenta una sola vez, en la que tiene más turnos en el período (en prod hoy no pasa: 6 recursos, cada
  uno en una ubicación). Con filtro de prestación, solo los recursos de esa prestación.
- **Disponible:** suma de las franjas de `disponibilidad_efectiva_batch` de esos recursos en los días del período.
- **Reservado:** duración de los turnos no cancelados del período en esa ubicación (el ausente ocupó su lugar),
  con el mismo armado de condiciones del tablero (`_JOIN_TURNOS` + `_where_turnos`), así respeta gestión, ubicación,
  prestación y alcance.
- **Partición por día:** «ya pasó» = días anteriores a hoy (hora local del municipio, `hoy_local()`); «desde hoy» =
  hoy y los siguientes. Hoy va entero a «desde hoy».
- **Días del período:** los de `desde`/`hasta`, o los meses elegidos del año. Sin período: los últimos 365 días
  hasta ayer y los próximos 30 desde hoy (lo dice la pantalla). Tope de 400 días por medida.
- **Respuesta:** `{ hoy, pasado: {desde, hasta, disponible_h, reservado_h, pct, libres_h} | null,
  futuro: {…} | null, por_ubicacion: [{id_espacio, ubicacion, gestion, pasado, futuro}] }`. `pct` = reservado /
  disponible (null sin disponibilidad); `libres_h` = max(0, disponible − reservado).
- **Más de 100 %:** turnos fuera del horario cargado (si el municipio no exige la disponibilidad al dar turnos). Se
  muestra tal cual, con una nota.

**Frontend** — `sections/UbicacionesAtSection.tsx`:
- Fila de 4 tarjetas al principio: Ocupación (ya pasó) · Horas libres (ya pasó) · Agenda tomada (desde hoy) ·
  Horas libres (desde hoy). Las que no aplican al período dicen «—» con el motivo.
- Tarjeta nueva «Ocupación de la agenda» con `TablaAt`: Ubicación · Ya pasó (% y reservado/disponible) · Libres ·
  Desde hoy (% y reservado/disponible) · Libres. Botón «↓ CSV». Nota con el criterio.
- Hook `useAtOcupacion(filtros)` en `hooks/useBi.ts` y tipos en `lib/types.ts`.

## Decisiones de Claude (revisables)

- Hoy cuenta entero en «desde hoy».
- Sin período: 365 días hacia atrás y 30 hacia adelante.
- El recurso en varias ubicaciones va a la de más turnos.
- Pruebas: smoke con cuadre contra un cálculo escrito aparte (disponibilidad día por día con la función no batch y
  turnos sumados con SQL propio), partición pasado/futuro, filtro de prestación, período sin futuro; la ruta entra
  sola en `smoke_alcance_datos.py` y `smoke_bi_acceso.py`.

## Lo que queda al implementador

Textos exactos, colores (tokens del DS y los de `theme.ts`) y el orden de las filas (mayor ocupación primero).
