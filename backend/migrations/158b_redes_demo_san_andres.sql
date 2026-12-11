-- 158b — Redes sociales de DEMOSTRACIÓN para San Andrés, 2026-12-11. Se ubica como el municipio de la
-- dirección base en estado demo (en prod, San Andrés, código SAN; en local, el municipio 1, código LPL).
--
-- Pedido de César: los datos que falten se completan con datos de demostración, para reemplazarlos después
-- por los reales desde Configuración → Identidad. Las cuentas son ficticias (sanandres.demo) y el WhatsApp
-- es un número de relleno; el sitio web apunta al de ZARIS para que el enlace abra algo real.
-- ON CONFLICT DO NOTHING: no pisa lo que ya se haya cargado desde la pantalla. activo y tipo explícitos
-- (prod los tiene NOT NULL sin default).

INSERT INTO configuracion_general (clave, valor, tipo, descripcion, activo, id_municipio)
SELECT v.clave, v.valor, 'string', v.clave, TRUE, m.id_municipio
  FROM municipios m
 CROSS JOIN (VALUES
    ('municipio_red_instagram', 'https://www.instagram.com/sanandres.demo'),
    ('municipio_red_facebook',  'https://www.facebook.com/sanandres.demo'),
    ('municipio_red_x',         'https://x.com/sanandres_demo'),
    ('municipio_red_youtube',   'https://www.youtube.com/@sanandres.demo'),
    ('municipio_red_whatsapp',  'https://wa.me/5491100000000'),
    ('municipio_red_web',       'https://www.zaris.com.ar')
 ) AS v(clave, valor)
 WHERE m.direccion_base AND m.estado = 'demo'
ON CONFLICT (id_municipio, clave) DO NOTHING;
