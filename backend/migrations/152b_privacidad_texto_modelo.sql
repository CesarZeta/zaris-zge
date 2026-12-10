-- Migración 152b — Texto modelo del aviso de privacidad (Ley 25.326 art. 6) para cada municipio que no
-- tenga ninguna versión. El marcador {municipio} se reemplaza al leer por municipio_nombre; el corchete del
-- domicilio lo completa cada municipio desde Configuración → Identidad (su área legal revisa el texto).
-- El mismo texto vive en app/services/privacidad.py (TEXTO_MODELO / RESUMEN_MODELO): si se cambia uno, el otro.
-- Solo datos, re-aplicable.

INSERT INTO municipio_privacidad_version (resumen, texto, id_municipio)
SELECT
    $r${municipio} usa tus datos para atender tus reclamos, turnos, entradas y trámites, y para avisarte cómo avanzan. Podés verlos y corregirlos desde tu perfil, y dar de baja tu cuenta cuando quieras.$r$,
    $t$Quién guarda tus datos. Los datos que cargás en el Portal del Ciudadano, o que cargás en una oficina municipal, los guarda {municipio}, con domicilio en [completar: domicilio legal de la Municipalidad], que es la responsable de la base de datos.

Para qué se usan. Para identificarte, atender tus reclamos, turnos, entradas, trámites y emergencias, avisarte cómo avanzan y medir la calidad de la atención. No se usan para otros fines ni se ceden a terceros, salvo a quienes el municipio contrate para prestar esos servicios o cuando una ley lo exija.

Qué datos son obligatorios. Nombre, apellido, documento, CUIL, sexo, fecha de nacimiento, nacionalidad, domicilio, teléfono y correo son necesarios para registrarte: sin ellos no podemos atender tus pedidos. Los datos de salud solo se registran cuando te atendés en un servicio de salud municipal.

Tus derechos. Podés ver todos tus datos y tus interacciones con el municipio en tu perfil; corregir tu teléfono y tu domicilio desde ahí, y los demás datos en cualquier oficina municipal; y dar de baja tu cuenta desde tu perfil. Ejercer estos derechos es gratuito (Ley 25.326).

Qué pasa si das de baja tu cuenta. Tu cuenta se cierra y dejamos de escribirte. Los registros de tus reclamos, turnos y trámites se conservan, porque el municipio está obligado a guardarlos. Podés volver cuando quieras.

La Agencia de Acceso a la Información Pública, órgano de control de la Ley 25.326, atiende las denuncias por incumplimiento de las normas de protección de datos personales.$t$,
    m.id_municipio
  FROM municipios m
 WHERE m.estado <> 'baja'
   AND NOT EXISTS (SELECT 1 FROM municipio_privacidad_version v WHERE v.id_municipio = m.id_municipio);
