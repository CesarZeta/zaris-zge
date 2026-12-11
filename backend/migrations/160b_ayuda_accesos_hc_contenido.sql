-- 160b — Ayuda: preguntas de ZARIS sobre «Accesos a historias clínicas» (Usuarios, solo el administrador).
-- Spec: planes/superpowers/specs/2026-12-11-accesos-historia-clinica-design.md
-- Plan: planes/superpowers/plans/2026-12-11-accesos-historia-clinica.md
--
-- Lo que dicen que pasa está verificado en el backend: GET /api/v1/auditoria/accesos-historia-clinica es solo
-- del nivel 1 (require_admin), no devuelve contenido clínico, y historia_clinica_acceso registra también los
-- 403 (denegado) y los 404 de un vecino inexistente (services/historia_clinica.py). Necesita la 160 (pantalla).
-- ON CONFLICT (codigo) DO NOTHING: re-aplicarla no pisa lo editado en Maestros.

INSERT INTO ayuda_pregunta_global
    (codigo, audiencia, tema, pantalla, modulo, pregunta, respuesta, palabras_clave, enlace, enlace_texto, orden, activo)
VALUES
    ($t$interno.usuarios.accesos_hc$t$, 'interno', $t$usuarios$t$, $t$bo_accesos_hc$t$, 'usuarios',
     $t$¿Cómo sé quién abrió la historia clínica de un vecino?$t$,
     $t$Entrá a «Usuarios» y abrí la pestaña «Accesos a historias clínicas». Elegí las fechas, la persona o el paciente y tocá «Buscar». Cada fila dice quién la pidió, cuándo, desde qué pantalla y si la vio o el sistema se lo negó. No se muestra lo que dice la historia. Esta pestaña la ve solo el administrador.$t$,
     $t$historia clínica acceso auditoría quién abrió registro salud$t$, $t$bo_accesos_hc$t$,
     $t$Ver los accesos$t$, 10, TRUE),

    ($t$interno.usuarios.accesos_hc_resultado$t$, 'interno', $t$usuarios$t$, $t$bo_accesos_hc$t$, 'usuarios',
     $t$¿Qué quiere decir «Acceso denegado» o «Paciente inexistente»?$t$,
     $t$«Acceso denegado»: la persona intentó abrir una historia clínica y el sistema no la dejó; debajo dice por qué (por ejemplo, porque no es de la gestión Salud). «Paciente inexistente»: se pidió un vecino que no está en el padrón. Los dos quedan registrados igual que los accesos permitidos. Si una fila dice «Super administrador», el motivo que escribió para abrirla está en la pestaña «Registro del super administrador».$t$,
     $t$denegado inexistente resultado motivo super administrador historia clínica$t$, NULL, NULL, 11, TRUE)
ON CONFLICT (codigo) DO NOTHING;

-- La pregunta de quién ve la historia clínica suma dónde lo controla el administrador. Solo si el texto es el
-- original de ZARIS (prod con saltos CRLF, local con LF): no pisa lo editado en Maestros.
UPDATE ayuda_pregunta_global
   SET respuesta = $t$Solo el personal de la gestión de Salud y los administradores. Es confidencial: cada vez que alguien la abre queda registrado quién, cuándo y por qué, también si se le negó el acceso. El administrador lo ve en Usuarios → «Accesos a historias clínicas».

Ábrila solo si la necesitás para atender al vecino.$t$,
       fecha_modificacion = NOW()
 WHERE codigo = 'interno.turnos.historia_clinica'
   AND md5(respuesta) IN ('b5c05455fb49231d0c39973cbb6abe9a', '04985827f89078c817dd10088de8ba6f');
