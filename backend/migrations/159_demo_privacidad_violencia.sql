-- 159 — Datos que faltaban para la demostración (pedido de César, 2026-12-11). Solo datos.
--
-- 1. Teléfonos de «Violencia familiar o de género» (catálogo de emergencias del vecino, mig 145): las líneas
--    nacionales reales 144 y 137, más el 911. Se carga en todos los municipios vigentes, el modelo
--    incluido (así lo copian los municipios nuevos), y solo donde el texto está vacío: no pisa lo que un
--    municipio haya escrito en Maestros. NO se usaron números ficticios a propósito: una persona en
--    peligro puede llamar. El portal vuelve tocables 911, 144 y 137 (zaris-vecinos, lib/telefonos.ts).
--
-- 2. Domicilio legal FICTICIO en el aviso de privacidad del municipio de demostración (el de la dirección
--    base en estado demo: San Andrés en prod), para reemplazar por el real desde Configuración →
--    Identidad. Como guardar desde la pantalla: una versión NUEVA (nunca se edita una vieja), copiada de
--    la vigente y solo si todavía tiene el corchete del texto modelo. El modelo queda con el corchete: el
--    domicilio lo completa cada municipio.

UPDATE emergencia_opcion_vecino o
   SET texto_ayuda = 'Si estás en peligro ahora, llamá al 911. Línea 144: violencia de género, gratuita, '
                     'confidencial y las 24 horas. Línea 137: violencia familiar y sexual.',
       fecha_modificacion = NOW()
  FROM municipios m
 WHERE m.id_municipio = o.id_municipio AND m.estado <> 'baja'
   AND o.codigo = 'VIOLENCIA_FAMILIAR_GENERO'
   AND COALESCE(btrim(o.texto_ayuda), '') = '';

INSERT INTO municipio_privacidad_version (resumen, texto, id_municipio, id_usuario_alta)
SELECT v.resumen,
       replace(v.texto, '[completar: domicilio legal de la Municipalidad]',
               'Av. del Libertador 1000, San Andrés, Provincia de Buenos Aires'),
       v.id_municipio, NULL
  FROM municipios m
  JOIN LATERAL (
        SELECT resumen, texto, id_municipio
          FROM municipio_privacidad_version
         WHERE id_municipio = m.id_municipio AND activo
         ORDER BY id_municipio_privacidad_version DESC LIMIT 1) v ON TRUE
 WHERE m.direccion_base AND m.estado = 'demo'
   AND v.texto LIKE '%[completar: domicilio legal de la Municipalidad]%';
