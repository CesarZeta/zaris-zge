-- 156 — Noticias del municipio para el portal del vecino.
-- Spec: planes/superpowers/specs/2026-12-11-noticias-portal-design.md
-- Plan: planes/superpowers/plans/2026-12-11-noticias-portal.md (Task 1)
--
-- El estado de una nota no es columna: se deriva (baja, borrador, programada, vencida, publicada;
-- ESTADO_SQL en app/services/noticias.py). La foto vive en el bucket público config-assets, en
-- m{id_municipio}/noticias/; se guarda la ruta, no la URL.
-- Idempotente. Sin DROP. Va a prod ANTES del código que la lee.

-- 1. Tabla.
CREATE TABLE IF NOT EXISTS noticia (
    id_noticia               SERIAL       PRIMARY KEY,
    titulo                   VARCHAR(120) NOT NULL,
    resumen                  VARCHAR(280) NOT NULL,
    cuerpo                   TEXT         NOT NULL,
    imagen_path              TEXT,
    imagen_alt               VARCHAR(200),
    enlace                   VARCHAR(500),
    enlace_texto             VARCHAR(60),
    publicada                BOOLEAN      NOT NULL DEFAULT FALSE,
    fecha_publicacion        TIMESTAMPTZ,
    visible_hasta            TIMESTAMPTZ,
    activo                   BOOLEAN      NOT NULL DEFAULT TRUE,
    id_municipio             INTEGER      NOT NULL REFERENCES municipios (id_municipio),
    id_subarea               INTEGER,
    fecha_alta               TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    fecha_modificacion       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    id_usuario_alta          INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    id_usuario_modificacion  INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    CONSTRAINT ck_noticia_cuerpo_largo CHECK (char_length(cuerpo) <= 20000),
    CONSTRAINT ck_noticia_enlace_https CHECK (enlace IS NULL OR enlace LIKE 'https://%'),
    CONSTRAINT ck_noticia_publicada_fecha CHECK (NOT publicada OR fecha_publicacion IS NOT NULL),
    CONSTRAINT ck_noticia_visible_hasta CHECK (visible_hasta IS NULL OR fecha_publicacion IS NULL
                                               OR visible_hasta > fecha_publicacion)
);
COMMENT ON TABLE noticia IS
    'Noticias del municipio para el portal del vecino; las carga el municipio desde el módulo Noticias (mig 156).';

-- 2. Índices.
CREATE UNIQUE INDEX IF NOT EXISTS uq_noticia_mun_id ON noticia (id_municipio, id_noticia);
CREATE INDEX IF NOT EXISTS idx_noticia_publico ON noticia (id_municipio, fecha_publicacion DESC)
    WHERE activo AND publicada;

-- 3. Clasificación (IT-01): contenido del municipio, se vacía con lo operativo, no se copia en el alta.
INSERT INTO municipio_tabla_clase (tabla, clase, grupo, nota) VALUES
    ('noticia', 'operativo', 'operativo', 'Noticias del municipio para el portal del vecino (mig 156).')
ON CONFLICT (tabla) DO UPDATE SET clase = EXCLUDED.clase, grupo = EXCLUDED.grupo, nota = EXCLUDED.nota;

-- 4. RLS y segunda barrera (patrón de la 153).
ALTER TABLE public.noticia ENABLE ROW LEVEL SECURITY;

DO $$
DECLARE
    barrera CONSTANT text :=
        'id_municipio = (SELECT NULLIF(current_setting(''app.id_municipio'', true), '''')::int)';
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'zaris_app') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON public.noticia TO zaris_app;
        EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO zaris_app',
                       pg_get_serial_sequence('public.noticia', 'id_noticia'));
        IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'public'
                        AND tablename = 'noticia' AND policyname = 'barrera_municipio') THEN
            EXECUTE format('CREATE POLICY barrera_municipio ON public.noticia '
                           'FOR ALL TO zaris_app USING (%s) WITH CHECK (%s)', barrera, barrera);
        END IF;
    END IF;
END $$;

-- 5. Módulo: lo ve el administrador; a otra cuenta se le da con los permisos por usuario.
INSERT INTO modulos (modulo_codigo, nombre, descripcion, min_nivel_acceso, activo)
VALUES ('noticias', 'Noticias', 'Noticias del municipio para el portal del vecino', 1, TRUE)
ON CONFLICT (modulo_codigo) DO NOTHING;

-- 6. Habilitado en todos los municipios que no están de baja (cada uno lo puede apagar).
INSERT INTO municipio_modulo (id_municipio, modulo_codigo, habilitado, min_nivel_acceso)
SELECT id_municipio, 'noticias', TRUE, 1 FROM municipios WHERE estado <> 'baja'
ON CONFLICT (id_municipio, modulo_codigo) DO NOTHING;
