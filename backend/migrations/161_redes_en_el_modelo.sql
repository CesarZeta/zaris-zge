-- 161 — Claves de redes sociales VACÍAS en el municipio modelo, 2026-12-12.
--
-- La 158b cargó redes de demostración solo en el municipio base (San Andrés). El modelo, del que copia cada
-- alta, quedó sin esas claves y smoke_alta_municipio.py (test_modelo: «todas las claves de configuración»)
-- falla: el modelo tiene que tener todas las claves del base. Vacías: un municipio nuevo arranca sin redes y
-- las carga desde Configuración → Identidad (services/redes.py, CLAVES_REDES; el portal no muestra las vacías).
-- ON CONFLICT DO NOTHING: no pisa lo que ya tenga. activo y tipo explícitos (prod los tiene NOT NULL sin default).

INSERT INTO configuracion_general (clave, valor, tipo, descripcion, activo, id_municipio)
SELECT v.clave, '', 'string', v.clave, TRUE, m.id_municipio
  FROM municipios m
 CROSS JOIN (VALUES
    ('municipio_red_instagram'), ('municipio_red_facebook'), ('municipio_red_x'), ('municipio_red_youtube'),
    ('municipio_red_tiktok'), ('municipio_red_linkedin'), ('municipio_red_whatsapp'), ('municipio_red_web')
 ) AS v(clave)
 WHERE m.estado = 'modelo'
ON CONFLICT (id_municipio, clave) DO NOTHING;
