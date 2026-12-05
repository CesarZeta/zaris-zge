-- Migración 147b — Datos (módulo bi) pasa a nivel mínimo 2: el supervisor lo ve, recortado a su
-- gestión (César, 2026-12-05; Vecino 360, fase 4a). Solo datos. Re-aplicable.
-- Va a prod DESPUÉS del código que recorta por gestión: sin ese código, un supervisor vería
-- los datos de todo el municipio.
-- Solo toca los municipios que tenían el valor por defecto (1); uno que lo cambió a mano queda igual.

UPDATE modulos SET min_nivel_acceso = 2, fecha_modificacion = NOW()
 WHERE modulo_codigo = 'bi' AND min_nivel_acceso = 1;

UPDATE municipio_modulo SET min_nivel_acceso = 2, fecha_modificacion = NOW()
 WHERE modulo_codigo = 'bi' AND min_nivel_acceso = 1;
