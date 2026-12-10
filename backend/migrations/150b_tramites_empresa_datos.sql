-- Migración 150b — Trámites de empresa desde el portal (datos). Va después de la 150.
--
-- 1. Quién actúa en nombre de la empresa: se siembra POR NOMBRE (CLAUDE.md §21); el código lee
--    solo tipo_representacion.puede_actuar. «Contacto Autorizado» queda en FALSE (solo ve).
-- 2. Los 5 tipos de trámite que son solo de empresa se ofrecen en el portal, POR CÓDIGO, solo en el
--    municipio de la dirección base (San Andrés) y en el modelo: ofrecer un tipo es decisión de cada
--    municipio, y los que se den de alta lo heredan del modelo. Los mixtos ya estaban ofrecidos (139b).
--    (Corregido el 2026-12-10: la primera versión no filtraba por municipio. En prod el efecto fue el
--    mismo; en local prendió el tilde en los demás municipios y se volvió atrás a mano.)
-- Re-aplicable.

UPDATE tipo_representacion
   SET puede_actuar = TRUE, fecha_modificacion = NOW()
 WHERE tipo IN ('Representante Legal', 'Apoderado Especial')
   AND activo IS NOT FALSE
   AND puede_actuar = FALSE;

UPDATE tipo_tramite
   SET ofrecer_al_vecino = TRUE, fecha_modificacion = NOW()
 WHERE codigo IN ('habilitacion-comercial', 'cambio-domicilio-comercial', 'transferencia-habilitacion',
                  'cartel-publicitario', 'inspeccion-bromatologica')
   AND activo = TRUE
   AND ofrecer_al_vecino = FALSE
   AND id_municipio IN (SELECT id_municipio FROM municipios WHERE direccion_base OR estado = 'modelo');
