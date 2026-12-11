-- 158 — Ayuda: preguntas de ZARIS sobre las redes sociales del municipio (2026-12-11).
--
-- Las redes se cargan en Configuración → Identidad (backend/app/services/redes.py) y el portal las muestra
-- en la tarjeta «Accedé a nuestras redes», al pie del inicio, solo las cargadas. Lo que dicen las
-- respuestas está verificado en el backend (https y dominio de cada red; sin ninguna, la tarjeta no
-- aparece). Solo datos: las pantallas `inicio` y `bo_config_identidad` ya están en los CHECK.
-- ON CONFLICT (codigo) DO NOTHING: re-aplicarla no pisa lo editado en Maestros.

INSERT INTO ayuda_pregunta_global
    (codigo, audiencia, tema, pantalla, modulo, pregunta, respuesta, palabras_clave, enlace, enlace_texto, orden, activo)
VALUES
    ($t$vecino.portal.redes$t$, 'vecino', $t$portal$t$, $t$inicio$t$, NULL,
     $t$¿Dónde están las redes sociales del municipio?$t$,
     $t$Al pie del inicio, en la tarjeta «Accedé a nuestras redes». Tocá un ícono para abrir esa red. Si el municipio todavía no cargó sus redes, la tarjeta no aparece.$t$,
     $t$redes sociales instagram facebook youtube whatsapp sitio web seguir municipio$t$, NULL, NULL, 72, TRUE),

    ($t$interno.configuracion.redes$t$, 'interno', $t$configuracion$t$, $t$bo_config_identidad$t$, 'admin_tablas',
     $t$¿Cómo cargo las redes sociales del municipio?$t$,
     $t$En Configuración → Identidad, en «Redes sociales del municipio», pegá la dirección de cada red (tiene que empezar con https:// y ser de esa red; el sitio web puede ser cualquiera) y tocá «Guardar cambios». En el portal del vecino aparecen solo las que tienen dirección, en la tarjeta «Accedé a nuestras redes» del inicio. Para sacar una, borrá su dirección y guardá.$t$,
     $t$redes sociales instagram facebook x twitter youtube tiktok linkedin whatsapp sitio web portal$t$,
     $t$bo_config_identidad$t$, $t$Ir a Identidad$t$, 7, TRUE)
ON CONFLICT (codigo) DO NOTHING;
