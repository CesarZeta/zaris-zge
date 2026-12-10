-- Migración 151 — Una sola vinculación ACTIVA por persona y empresa.
--
-- representacion.vincular ya lo controla con FOR UPDATE sobre las filas existentes, pero si la persona
-- no tenía ninguna fila con la empresa, dos altas en paralelo no tienen qué bloquear y las dos insertan
-- (con tipos distintos el único (id_ciudadano, id_empresa, id_tipo_representacion) no las frena).
-- El índice parcial es la barrera; la API traduce la violación a 409.
-- Verificado antes de aplicar: 0 duplicados activos en local y en prod (2026-12-10).
-- Re-aplicable.

CREATE UNIQUE INDEX IF NOT EXISTS uq_ciudadano_empresa_activa
    ON ciudadano_empresa (id_municipio, id_ciudadano, id_empresa)
 WHERE activo;
