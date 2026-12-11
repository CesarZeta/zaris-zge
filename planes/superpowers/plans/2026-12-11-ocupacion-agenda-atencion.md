# Ocupación de la agenda en Atención — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** % de la agenda disponible que se reservó por ubicación, separado en «ya pasó» y «desde hoy».

**Architecture:** endpoint `GET /api/v1/bi/atencion/ocupacion` en `routes/bi_atencion.py` que suma las franjas de `disponibilidad_efectiva_batch` y la duración de los turnos no cancelados; tarjetas y tabla nuevas en `UbicacionesAtSection`.

**Tech Stack:** FastAPI + SQL crudo, React 19 + react-query, `TablaAt`/`KpiRow` del módulo BI.

**Spec:** `planes/superpowers/specs/2026-12-11-ocupacion-agenda-atencion-design.md`

## Global Constraints

- Mismos filtros y dependencias que el resto de `/bi/atencion` (`_params_comunes`, `require_modulo("bi")`, `alcance_bi`); `cond_alcance_subarea` sobre la subárea de la ubicación.
- «Ya pasó» = días < `hoy_local()`; «desde hoy» = días ≥ `hoy_local()`. Sin período: 365 días hasta ayer y 30 desde hoy. Tope 400 días por medida.
- Reservado = turnos `activo` y `estado <> 'cancelado'` con ubicación; los sin ubicación quedan afuera.
- Recurso en varias ubicaciones: la de más turnos en el período (empate: la de menor id); sin turnos, la de su prestación activa (menor id).
- Horas con 1 decimal; `pct` con 1 decimal, null sin disponibilidad; `libres_h` = max(0, disp − res).
- Textos con acentos, tokens del DS, sin scroll horizontal (`TablaAt`).

## Review Focus

- Período que ya terminó → `futuro` null (la pantalla muestra «—» con el motivo). Test en Task 1.
- Período enteramente futuro → `pasado` null. Test en Task 1.
- Hoy cuenta en «desde hoy», no en «ya pasó». Test en Task 1 (mes en curso).
- Filtro de prestación recorta recursos y turnos. Test en Task 1.
- Supervisor con gestión vacía no ve nada: lo cubre `smoke_alcance_datos.py` (la ruta entra sola).

---

### Task 1: Endpoint `/bi/atencion/ocupacion`

**Files:** Modify `backend/app/api/routes/bi_atencion.py` · Test `backend/smoke_bi_ocupacion.py` (nuevo, SOLO local)

**Interfaces — Produces:** `{hoy: str, sin_periodo: bool, pasado: Medida|null, futuro: Medida|null, por_ubicacion: [{id_espacio, ubicacion, gestion, pasado: Medida|null, futuro: Medida|null}]}` con `Medida = {desde, hasta, disponible_h, reservado_h, pct, libres_h}` (en la fila, `desde`/`hasta` se omiten).

- [ ] Smoke con cuadre contra un cálculo propio (recursos por SQL aparte + `disponibilidad_efectiva` no batch día por día + turnos sumados con SQL propio): mes pasado con turnos (solo `pasado`), mes en curso (partición en hoy), mes próximo (solo `futuro`), filtro de prestación, sin período (rangos), totales = suma de filas.
- [ ] Correrlo: falla con 404.
- [ ] Implementar; smoke en verde con `DB_BARRERA` true y false; `smoke_alcance_datos.py` y `smoke_bi_acceso.py` en verde; `pyflakes`.
- [ ] Commit.

### Task 2: Pantalla

**Files:** Modify `web-app/src/modules/bi/sections/UbicacionesAtSection.tsx`, `hooks/useBi.ts`, `lib/api.ts`, `lib/types.ts`

- [ ] Tipos `AtOcupacion`/`AtMedidaOcupacion`, función de API y hook `useAtOcupacion(filtros)` (key con `filtrosKey`).
- [ ] `KpiRow n=4` al principio de la sección y tarjeta «Ocupación de la agenda» con `TablaAt` + «↓ CSV» (helper `exportCsv`), filas ordenadas por mayor ocupación.
- [ ] `pnpm typecheck`; verificación en el navegador local (mes pasado, mes en curso, filtro de prestación, CSV).
- [ ] Commit, push (backend primero) y verificación del deploy.
