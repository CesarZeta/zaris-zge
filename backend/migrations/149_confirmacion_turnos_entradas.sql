-- Migración 149 — Confirmación de turnos y entradas, desistimiento y quién canceló
-- (spec planes/superpowers/specs/2026-12-07-confirmacion-turnos-entradas-design.md, §5).
--
-- Qué hace, en `turnos` y en `evento_reservas`:
--   1. confirmacion_pedida_en / confirmacion_reiterada_en: cuándo se le pidió (y reiteró) al vecino
--      que confirme. Vacío = todavía no; garantiza un solo pedido aunque la tarea corra varias veces.
--   2. confirmado_en: cuándo confirmó el vecino (o se dio por confirmado en el backfill).
--   3. cancelado_en, causa_cancelacion ('vecino' | 'municipio' | 'sin_confirmar') y motivo_cancelacion
--      (texto interno, nunca se muestra al vecino).
--   4. CHECK de la causa en ambas tablas y, en turnos, que la causa solo exista en un turno cancelado.
--   5. Índices parciales para la tarea de confirmación (los pendientes de confirmar).
--
-- No lleva DROP: en prod se aplica por MCP (apply_migration); en local, psql.
-- Re-aplicable (IF NOT EXISTS y DO $$ para los CHECK). Va ANTES del código: sin las columnas,
-- cancelar un turno o una reserva falla.
--
-- Sin ck_evento_reservas_causa_solo_cancelado: la cancelación de una reserva se marca por
-- id_estado_reserva (FK al catálogo), no por texto; el CHECK no puede mirar otra tabla.

ALTER TABLE turnos
    ADD COLUMN IF NOT EXISTS confirmacion_pedida_en    TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS confirmacion_reiterada_en TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS confirmado_en             TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS cancelado_en              TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS causa_cancelacion         VARCHAR(20),
    ADD COLUMN IF NOT EXISTS motivo_cancelacion        TEXT;

ALTER TABLE evento_reservas
    ADD COLUMN IF NOT EXISTS confirmacion_pedida_en    TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS confirmacion_reiterada_en TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS confirmado_en             TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS cancelado_en              TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS causa_cancelacion         VARCHAR(20),
    ADD COLUMN IF NOT EXISTS motivo_cancelacion        TEXT;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_turnos_causa_cancelacion') THEN
        ALTER TABLE turnos ADD CONSTRAINT ck_turnos_causa_cancelacion
            CHECK (causa_cancelacion IS NULL OR causa_cancelacion IN ('vecino', 'municipio', 'sin_confirmar'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_turnos_causa_solo_cancelado') THEN
        ALTER TABLE turnos ADD CONSTRAINT ck_turnos_causa_solo_cancelado
            CHECK (causa_cancelacion IS NULL OR estado = 'cancelado');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_evento_reservas_causa_cancelacion') THEN
        ALTER TABLE evento_reservas ADD CONSTRAINT ck_evento_reservas_causa_cancelacion
            CHECK (causa_cancelacion IS NULL OR causa_cancelacion IN ('vecino', 'municipio', 'sin_confirmar'));
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS ix_turnos_confirmacion ON turnos (id_municipio, fecha)
    WHERE activo AND estado = 'reservado' AND confirmado_en IS NULL;
CREATE INDEX IF NOT EXISTS ix_evento_reservas_confirmacion ON evento_reservas (id_evento)
    WHERE activo AND confirmado_en IS NULL;
