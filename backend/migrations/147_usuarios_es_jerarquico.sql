-- Migración 147 — Tilde «Jerárquico» en las cuentas (César, 2026-12-05; Vecino 360, fase 4a).
-- Un supervisor (nivel 2) con el tilde ve Datos y Encuestas de todo el municipio; sin el tilde,
-- Datos solo de su gestión y sin Encuestas. Lo marca un administrador en Usuarios.
-- La columna vale solo para el nivel 2: el servidor la apaga si la cuenta cambia de nivel.
-- Va a prod ANTES del código que la lee. Re-aplicable.

ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS es_jerarquico BOOLEAN NOT NULL DEFAULT FALSE;

COMMENT ON COLUMN usuarios.es_jerarquico IS
  'Supervisor jerárquico: ve Datos y Encuestas de todo el municipio (solo nivel 2). Mig 147.';
