-- 155 — Base de conocimiento, fase 3: audiencia «agentes» (la app de agentes, zaris-agentes).
-- Spec: planes/superpowers/specs/2026-12-11-base-conocimiento-agentes-design.md
-- Plan: planes/superpowers/plans/2026-12-11-base-conocimiento-agentes.md (Task 1)
--
-- Tercera audiencia con su propia lista de temas y pantallas: una pregunta de la app no puede llevar una
-- pantalla del portal ni del backoffice, ni al revés. Las pantallas de la app empiezan con «ag_». Las
-- listas viven además en app/services/ayuda.py, frontend/admin_tablas.html y
-- zaris-agentes/src/lib/ayuda.ts; smoke_ayuda.py verifica que coincidan.
-- Lleva DROP CONSTRAINT: si el MCP la rechaza, la corre César en el SQL Editor. Idempotente.

DO $$
DECLARE
    t text;
    temas_vecino CONSTANT text :=
        '''portal'',''cuenta'',''reclamos'',''tramites'',''turnos'',''entradas'',''emergencias'',''empresas'','
        '''avisos'',''privacidad''';
    temas_interno CONSTANT text :=
        '''ingreso'',''sistema'',''cuenta'',''emergencias'',''reclamos'',''ot'',''turnos'',''entradas'','
        '''tramites'',''agenda'',''padron'',''datos'',''encuestas'',''maestros'',''usuarios'','
        '''configuracion'',''municipios''';
    pant_vecino CONSTANT text :=
        '''ingreso'',''registro'',''activar'',''recuperar'',''confirmar'',''privacidad'','
        '''cuenta_dada_de_baja'',''inicio'',''reclamos'',''reclamo_nuevo'',''reclamo_detalle'',''tramites'','
        '''tramite_nuevo'',''tramite_detalle'',''turnos'',''turno_nuevo'',''entradas'',''eventos'','
        '''emergencias'',''emergencia_nueva'',''historial'',''alertas'',''configuracion'',''datos_personales'','
        '''baja_cuenta'',''empresas'',''empresa_nueva'',''acerca''';
    pant_interno CONSTANT text :=
        '''bo_ingreso'',''bo_segundo_factor'',''bo_vincular_app'',''bo_codigo_emergencia'','
        '''bo_recuperar_clave'',''bo_recuperar_usuario'',''bo_clave_temporal'',''bo_inicio'',''bo_perfil'','
        '''bo_emergencias'',''bo_emergencia_recepcion'',''bo_emergencia_detalle'',''bo_reclamos'','
        '''bo_reclamo_form'',''bo_reclamo_detalle'',''bo_ot_supervisor'',''bo_ot_agente'',''bo_ot_auditoria'','
        '''bo_turnos'',''bo_turnos_mesa'',''bo_turnos_lista'',''bo_mis_turnos'',''bo_turnos_agenda'','
        '''bo_turnos_atendidos'',''bo_turnos_consultas'',''bo_turnos_prestaciones'',''bo_entradas'','
        '''bo_tramites'',''bo_tramites_mi_bandeja'',''bo_tramite_nuevo'',''bo_tramites_config'','
        '''bo_tramite_detalle'',''bo_agenda'',''bo_agenda_eventos'',''bo_agenda_disponibilidad'','
        '''bo_agenda_conflictos'',''bo_agenda_config'',''bo_contactos'',''bo_ciudadanos'','
        '''bo_ciudadano_ficha'',''bo_empresas'',''bo_empresa_ficha'',''bo_datos'',''bo_datos_operativo'','
        '''bo_datos_ejecutivo'',''bo_datos_atencion'',''bo_datos_vecino360'',''bo_datos_tramites'','
        '''bo_datos_kpi'',''bo_encuestas'',''bo_encuestas_contacto'',''bo_encuestas_envios'','
        '''bo_encuestas_plantillas'',''bo_maestros'',''bo_usuarios'',''bo_usuarios_modulos'','
        '''bo_accesos_super'',''bo_config_sistema'',''bo_config_identidad'',''bo_municipios'','
        '''bo_municipio_alta'',''bo_super_administradores'',''bo_municipio_ficha''';
    temas_agentes CONSTANT text :=
        '''ingreso'',''app'',''ot'',''relevamientos'',''entradas'',''cuenta''';
    pant_agentes CONSTANT text :=
        '''ag_bienvenida'',''ag_ingreso'',''ag_codigo'',''ag_aviso_vincular'',''ag_cambiar_clave'','
        '''ag_inicio'',''ag_ot'',''ag_ot_detalle'',''ag_relevamientos'',''ag_relevamiento_nuevo'','
        '''ag_relevamiento_detalle'',''ag_entradas'',''ag_escanear'',''ag_avisos'',''ag_cuenta'',''ag_acerca''';
BEGIN
    FOREACH t IN ARRAY ARRAY['ayuda_pregunta_global', 'ayuda_pregunta'] LOOP
        EXECUTE format('ALTER TABLE %I DROP CONSTRAINT IF EXISTS %I', t, 'ck_' || t || '_audiencia');
        EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (audiencia IN (''vecino'',''interno'',''agentes''))',
                       t, 'ck_' || t || '_audiencia');
        EXECUTE format('ALTER TABLE %I DROP CONSTRAINT IF EXISTS %I', t, 'ck_' || t || '_tema');
        EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK ('
                       '(audiencia = ''vecino'' AND tema IN (%s)) OR (audiencia = ''interno'' AND tema IN (%s)) '
                       'OR (audiencia = ''agentes'' AND tema IN (%s)))',
                       t, 'ck_' || t || '_tema', temas_vecino, temas_interno, temas_agentes);
        EXECUTE format('ALTER TABLE %I DROP CONSTRAINT IF EXISTS %I', t, 'ck_' || t || '_pantalla');
        EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (pantalla IS NULL OR '
                       '(audiencia = ''vecino'' AND pantalla IN (%s)) OR (audiencia = ''interno'' AND pantalla IN (%s)) '
                       'OR (audiencia = ''agentes'' AND pantalla IN (%s)))',
                       t, 'ck_' || t || '_pantalla', pant_vecino, pant_interno, pant_agentes);
        EXECUTE format('ALTER TABLE %I DROP CONSTRAINT IF EXISTS %I', t, 'ck_' || t || '_enlace');
        EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (enlace IS NULL OR '
                       '(audiencia = ''vecino'' AND enlace IN (%s)) OR (audiencia = ''interno'' AND enlace IN (%s)) '
                       'OR (audiencia = ''agentes'' AND enlace IN (%s)))',
                       t, 'ck_' || t || '_enlace', pant_vecino, pant_interno, pant_agentes);
    END LOOP;
END $$;
