-- Migración 148 — Encuestas (módulo encuestas) pasa a nivel mínimo 2 (César, 2026-12-05; spec Vecino 360 §8.1b).
-- El supervisor sin el tilde «Jerárquico» ve el módulo con UNA sola pestaña: los pedidos de contacto de los
-- reclamos de su gestión. El resto de Encuestas sigue siendo del administrador y del jerárquico: lo exige el
-- servidor (encuestas_admin.exigir_supervisor, lista _RUTAS_SUPERVISOR). Solo datos. Re-aplicable.
-- Va a prod DESPUÉS del código que recorta los pedidos por gestión.
-- Solo toca los municipios que tenían el valor por defecto (1); uno que lo cambió a mano queda igual.

UPDATE modulos SET min_nivel_acceso = 2, fecha_modificacion = NOW()
 WHERE modulo_codigo = 'encuestas' AND min_nivel_acceso = 1;

UPDATE municipio_modulo SET min_nivel_acceso = 2, fecha_modificacion = NOW()
 WHERE modulo_codigo = 'encuestas' AND min_nivel_acceso = 1;
