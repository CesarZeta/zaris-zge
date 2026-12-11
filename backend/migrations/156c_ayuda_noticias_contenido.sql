-- 156c — Ayuda: preguntas de ZARIS sobre las noticias del municipio (mig 156).
-- Spec: planes/superpowers/specs/2026-12-11-noticias-portal-design.md («Ayuda»)
-- Plan: planes/superpowers/plans/2026-12-11-noticias-portal.md (Task 8)
--
-- Todas con modulo = 'noticias': un municipio sin el módulo no las ve. Lo que dicen que pasa está
-- verificado en el backend (estados derivados, caché pública de 60 s, sin avisos al publicar, foto de 2 MB
-- que el backoffice achica antes de subir). Necesita la 156 (módulo) y la 156b (pantallas).
-- ON CONFLICT (codigo) DO NOTHING: re-aplicarla no pisa lo editado en Maestros.

INSERT INTO ayuda_pregunta_global
    (codigo, audiencia, tema, pantalla, modulo, pregunta, respuesta, palabras_clave, enlace, enlace_texto, orden, activo)
VALUES
    ($t$vecino.noticias.donde$t$, 'vecino', $t$portal$t$, $t$inicio$t$, 'noticias',
     $t$¿Dónde veo las noticias del municipio?$t$,
     $t$Al pie del inicio aparecen las últimas tres noticias; tocá «Ver todas» para ver el resto. En la computadora también están en el menú de arriba, en «Noticias». Tocá una noticia para leerla completa.$t$,
     $t$novedades noticias municipio informacion$t$, $t$noticias$t$, $t$Ver las noticias$t$, 70, TRUE),

    ($t$vecino.noticias.sin_cuenta$t$, 'vecino', $t$portal$t$, $t$noticias$t$, 'noticias',
     $t$¿Necesito una cuenta para leer las noticias?$t$,
     $t$No. Las noticias del municipio se pueden leer sin ingresar: en la pantalla de ingreso tocá «Noticias del municipio».$t$,
     $t$noticias sin cuenta sin usuario ingresar$t$, NULL, NULL, 71, TRUE),

    ($t$interno.noticias.cargar$t$, 'interno', $t$sistema$t$, $t$bo_noticia_form$t$, 'noticias',
     $t$¿Cómo cargo una noticia para el portal del vecino?$t$,
     $t$Entrá a «Noticias» en el menú lateral y tocá «+ Nueva». Completá el título, el resumen (es lo que se lee en el listado del portal, debajo del título) y el texto. Podés sumar una foto y un enlace a más información. Elegí cómo publicarla y tocá «Guardar». A la derecha ves cómo la va a ver el vecino.$t$,
     $t$noticia nueva cargar publicar portal vecino$t$, $t$bo_noticia_form$t$, $t$Nueva noticia$t$, 80, TRUE),

    ($t$interno.noticias.formato$t$, 'interno', $t$sistema$t$, $t$bo_noticia_form$t$, 'noticias',
     $t$¿Cómo pongo negritas o enlaces en el texto de una noticia?$t$,
     $t$Seleccioná las palabras y tocá «Negrita» o «Enlace». En el texto queda una marca (**así** para la negrita y [texto](https://…) para el enlace) que el vecino no ve: en la vista previa aparece como va a quedar. Para empezar otro párrafo, dejá una línea en blanco. Los enlaces tienen que empezar con https://.$t$,
     $t$negrita enlace link formato parrafo texto$t$, NULL, NULL, 81, TRUE),

    ($t$interno.noticias.foto$t$, 'interno', $t$sistema$t$, $t$bo_noticia_form$t$, 'noticias',
     $t$¿Qué foto puedo poner en una noticia?$t$,
     $t$Una foto JPG, PNG o WebP. Al elegirla, ZARIS la achica antes de subirla, así una foto sacada con el teléfono entra sin problema. Escribí también una descripción breve de la foto: la usan quienes no pueden verla.$t$,
     $t$foto imagen portada subir noticia$t$, NULL, NULL, 82, TRUE),

    ($t$interno.noticias.programar$t$, 'interno', $t$sistema$t$, $t$bo_noticia_form$t$, 'noticias',
     $t$¿Cómo programo una noticia para que salga más adelante?$t$,
     $t$En «Publicación» elegí «Programar para una fecha y hora» y completá cuándo. Hasta esa hora queda como «Programada» y el vecino no la ve; después aparece sola en el portal, sin que tengas que hacer nada. Con «Visible hasta» podés indicar cuándo deja de verse.$t$,
     $t$programar fecha hora publicar despues vencer$t$, NULL, NULL, 83, TRUE),

    ($t$interno.noticias.no_la_ve$t$, 'interno', $t$sistema$t$, $t$bo_noticias$t$, 'noticias',
     $t$¿Por qué el vecino no ve una noticia?$t$,
     $t$El vecino ve solo las noticias «Publicadas». No ve las que están en «Borrador», las «Programadas» antes de su hora, las «Vencidas» (pasó su fecha de «Visible hasta») ni las dadas de baja. Un cambio puede tardar hasta un minuto en verse en el portal. Publicar no le manda ningún aviso: la ve cuando entra al portal.$t$,
     $t$no aparece no se ve portal estado borrador programada vencida$t$, $t$bo_noticias$t$, $t$Ver las noticias$t$, 84, TRUE),

    ($t$interno.noticias.baja$t$, 'interno', $t$sistema$t$, $t$bo_noticia_form$t$, 'noticias',
     $t$¿Cómo saco una noticia del portal?$t$,
     $t$Abrí la noticia y tocá «Dar de baja». Deja de verse en el portal (puede tardar hasta un minuto) y queda en el listado con el estado «Dada de baja»: para encontrarla, buscá con ese estado. Para que vuelva a verse, abrila y tocá «Reactivar».$t$,
     $t$baja sacar borrar quitar reactivar noticia$t$, NULL, NULL, 85, TRUE)
ON CONFLICT (codigo) DO NOTHING;
