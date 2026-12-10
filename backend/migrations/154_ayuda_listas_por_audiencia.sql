-- 154 — Base de conocimiento, fase 2: listas cerradas de temas y pantallas POR AUDIENCIA.
-- Spec: planes/superpowers/specs/2026-12-10-base-conocimiento-design.md
-- Plan: planes/superpowers/plans/2026-12-10-base-conocimiento-personal.md (Task 1)
--
-- La 153 tenía una sola lista (la del vecino). Ahora cada audiencia tiene la suya: una pregunta del
-- personal no puede llevar una pantalla del portal ni al revés. Las pantallas del personal empiezan
-- con «bo_». Las listas viven además en app/services/ayuda.py, frontend/admin_tablas.html y
-- frontend/js/ayuda.js; smoke_ayuda.py verifica que coincidan.
-- Lleva DROP CONSTRAINT: en prod la corre César en el SQL Editor. Idempotente.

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
BEGIN
    FOREACH t IN ARRAY ARRAY['ayuda_pregunta_global', 'ayuda_pregunta'] LOOP
        EXECUTE format('ALTER TABLE %I DROP CONSTRAINT IF EXISTS %I', t, 'ck_' || t || '_tema');
        EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK ('
                       '(audiencia = ''vecino'' AND tema IN (%s)) OR (audiencia = ''interno'' AND tema IN (%s)))',
                       t, 'ck_' || t || '_tema', temas_vecino, temas_interno);
        EXECUTE format('ALTER TABLE %I DROP CONSTRAINT IF EXISTS %I', t, 'ck_' || t || '_pantalla');
        EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (pantalla IS NULL OR '
                       '(audiencia = ''vecino'' AND pantalla IN (%s)) OR (audiencia = ''interno'' AND pantalla IN (%s)))',
                       t, 'ck_' || t || '_pantalla', pant_vecino, pant_interno);
        EXECUTE format('ALTER TABLE %I DROP CONSTRAINT IF EXISTS %I', t, 'ck_' || t || '_enlace');
        EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (enlace IS NULL OR '
                       '(audiencia = ''vecino'' AND enlace IN (%s)) OR (audiencia = ''interno'' AND enlace IN (%s)))',
                       t, 'ck_' || t || '_enlace', pant_vecino, pant_interno);
    END LOOP;
END $$;

-- Aviso del asesor de Supabase (función sin search_path fijo).
ALTER FUNCTION ayuda_plegar(text) SET search_path = pg_catalog, public;
