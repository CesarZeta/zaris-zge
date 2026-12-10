-- 153 — Base de conocimiento de ayudas: preguntas de ZARIS (globales) y del municipio.
-- Spec: planes/superpowers/specs/2026-12-10-base-conocimiento-design.md
-- Plan: planes/superpowers/plans/2026-12-10-base-conocimiento-vecino.md (Task 1)
--
-- Dos tablas y no una: en una tabla `mixta` la política barrera_municipio no deja ver las filas
-- sin municipio, y Maestros ya separa las tablas globales (solo el super) de las del municipio.
-- Las listas de temas y pantallas viven además en app/services/ayuda.py y en
-- frontend/admin_tablas.html; smoke_ayuda.py verifica que las tres coincidan.
-- Idempotente. Sin DROP.

-- 1. Plegado de acentos (sin la extensión unaccent, que no es inmutable).
CREATE OR REPLACE FUNCTION ayuda_plegar(texto text) RETURNS text
    LANGUAGE sql IMMUTABLE PARALLEL SAFE
AS $$ SELECT translate(lower(coalesce(texto, '')), 'áéíóúüñàèìòù', 'aeiouunaeiou') $$;
COMMENT ON FUNCTION ayuda_plegar(text) IS
    'Minúsculas y sin acentos, para la búsqueda de la ayuda (mig 153).';

-- 2. Preguntas de ZARIS, iguales para todos los municipios.
CREATE TABLE IF NOT EXISTS ayuda_pregunta_global (
    id_ayuda_pregunta_global SERIAL       PRIMARY KEY,
    codigo                   VARCHAR(80)  NOT NULL,
    audiencia                VARCHAR(10)  NOT NULL DEFAULT 'vecino',
    tema                     VARCHAR(30)  NOT NULL,
    pantalla                 VARCHAR(40),
    modulo                   VARCHAR(50)  REFERENCES modulos (modulo_codigo),
    pregunta                 TEXT         NOT NULL,
    respuesta                TEXT         NOT NULL,
    palabras_clave           TEXT,
    enlace                   VARCHAR(40),
    enlace_texto             VARCHAR(80),
    orden                    INTEGER      NOT NULL DEFAULT 0,
    busqueda                 tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('spanish', ayuda_plegar(pregunta)), 'A') ||
        setweight(to_tsvector('spanish', ayuda_plegar(palabras_clave)), 'B') ||
        setweight(to_tsvector('spanish', ayuda_plegar(respuesta)), 'C')) STORED,
    activo                   BOOLEAN      NOT NULL DEFAULT TRUE,
    id_subarea               INTEGER,
    fecha_alta               TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    fecha_modificacion       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    id_usuario_alta          INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    id_usuario_modificacion  INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    CONSTRAINT uq_ayuda_pregunta_global_codigo UNIQUE (codigo)
);
COMMENT ON TABLE ayuda_pregunta_global IS
    'Preguntas de ayuda de ZARIS, para todos los municipios; las edita el super administrador (mig 153).';

-- 3. Preguntas propias de cada municipio.
CREATE TABLE IF NOT EXISTS ayuda_pregunta (
    id_ayuda_pregunta        SERIAL       PRIMARY KEY,
    audiencia                VARCHAR(10)  NOT NULL DEFAULT 'vecino',
    tema                     VARCHAR(30)  NOT NULL,
    pantalla                 VARCHAR(40),
    modulo                   VARCHAR(50)  REFERENCES modulos (modulo_codigo),
    pregunta                 TEXT         NOT NULL,
    respuesta                TEXT         NOT NULL,
    palabras_clave           TEXT,
    enlace                   VARCHAR(40),
    enlace_texto             VARCHAR(80),
    orden                    INTEGER      NOT NULL DEFAULT 0,
    busqueda                 tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('spanish', ayuda_plegar(pregunta)), 'A') ||
        setweight(to_tsvector('spanish', ayuda_plegar(palabras_clave)), 'B') ||
        setweight(to_tsvector('spanish', ayuda_plegar(respuesta)), 'C')) STORED,
    activo                   BOOLEAN      NOT NULL DEFAULT TRUE,
    id_municipio             INTEGER      NOT NULL REFERENCES municipios (id_municipio),
    id_subarea               INTEGER,
    fecha_alta               TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    fecha_modificacion       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    id_usuario_alta          INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    id_usuario_modificacion  INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL
);
COMMENT ON TABLE ayuda_pregunta IS
    'Preguntas de ayuda propias del municipio; las edita su administrador desde Maestros (mig 153).';
CREATE UNIQUE INDEX IF NOT EXISTS uq_ayuda_pregunta_mun_id ON ayuda_pregunta (id_municipio, id_ayuda_pregunta);
CREATE INDEX IF NOT EXISTS idx_ayuda_pregunta_mun_audiencia ON ayuda_pregunta (id_municipio, audiencia) WHERE activo;
CREATE INDEX IF NOT EXISTS idx_ayuda_pregunta_busqueda ON ayuda_pregunta USING GIN (busqueda);
CREATE INDEX IF NOT EXISTS idx_ayuda_pregunta_global_busqueda ON ayuda_pregunta_global USING GIN (busqueda);

-- 4. Listas cerradas (las mismas en las dos tablas).
DO $$
DECLARE
    t text;
    temas CONSTANT text := '''portal'',''cuenta'',''reclamos'',''tramites'',''turnos'',''entradas'','
                           '''emergencias'',''empresas'',''avisos'',''privacidad''';
    pantallas CONSTANT text :=
        '''ingreso'',''registro'',''activar'',''recuperar'',''confirmar'',''privacidad'','
        '''cuenta_dada_de_baja'',''inicio'',''reclamos'',''reclamo_nuevo'',''reclamo_detalle'','
        '''tramites'',''tramite_nuevo'',''tramite_detalle'',''turnos'',''turno_nuevo'',''entradas'','
        '''eventos'',''emergencias'',''emergencia_nueva'',''historial'',''alertas'',''configuracion'','
        '''datos_personales'',''baja_cuenta'',''empresas'',''empresa_nueva'',''acerca''';
BEGIN
    FOREACH t IN ARRAY ARRAY['ayuda_pregunta_global', 'ayuda_pregunta'] LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_' || t || '_audiencia') THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (audiencia IN (''vecino'',''interno''))',
                           t, 'ck_' || t || '_audiencia');
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_' || t || '_tema') THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (tema IN (%s))', t, 'ck_' || t || '_tema', temas);
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_' || t || '_pantalla') THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (pantalla IS NULL OR pantalla IN (%s))',
                           t, 'ck_' || t || '_pantalla', pantallas);
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_' || t || '_enlace') THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (enlace IS NULL OR enlace IN (%s))',
                           t, 'ck_' || t || '_enlace', pantallas);
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_' || t || '_enlace_texto') THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I CHECK (enlace IS NULL OR enlace_texto IS NOT NULL)',
                           t, 'ck_' || t || '_enlace_texto');
        END IF;
    END LOOP;
END $$;

-- 5. Clasificación, RLS y segunda barrera (patrón de la 152).
INSERT INTO municipio_tabla_clase (tabla, clase, grupo, nota) VALUES
    ('ayuda_pregunta_global', 'global', NULL,
     'Preguntas de ayuda de ZARIS, para todos los municipios (mig 153).'),
    ('ayuda_pregunta', 'catalogo', 'configuracion',
     'Preguntas de ayuda propias del municipio (mig 153). No se copia al dar de alta un municipio.')
ON CONFLICT (tabla) DO UPDATE SET clase = EXCLUDED.clase, grupo = EXCLUDED.grupo, nota = EXCLUDED.nota;

ALTER TABLE public.ayuda_pregunta_global ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ayuda_pregunta ENABLE ROW LEVEL SECURITY;

DO $$
DECLARE
    barrera CONSTANT text :=
        'id_municipio = (SELECT NULLIF(current_setting(''app.id_municipio'', true), '''')::int)';
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'zaris_app') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON public.ayuda_pregunta_global TO zaris_app;
        GRANT SELECT, INSERT, UPDATE, DELETE ON public.ayuda_pregunta TO zaris_app;
        EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO zaris_app',
                       pg_get_serial_sequence('public.ayuda_pregunta_global', 'id_ayuda_pregunta_global'));
        EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO zaris_app',
                       pg_get_serial_sequence('public.ayuda_pregunta', 'id_ayuda_pregunta'));
        IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'public'
                        AND tablename = 'ayuda_pregunta_global' AND policyname = 'barrera_global') THEN
            CREATE POLICY barrera_global ON public.ayuda_pregunta_global
                FOR ALL TO zaris_app USING (true) WITH CHECK (true);
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'public'
                        AND tablename = 'ayuda_pregunta' AND policyname = 'barrera_municipio') THEN
            EXECUTE format('CREATE POLICY barrera_municipio ON public.ayuda_pregunta '
                           'FOR ALL TO zaris_app USING (%s) WITH CHECK (%s)', barrera, barrera);
        END IF;
    END IF;
END $$;
