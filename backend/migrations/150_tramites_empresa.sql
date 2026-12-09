-- Migración 150 — Trámites de empresa desde el portal (DDL). Spec:
-- planes/superpowers/specs/2026-12-09-tramites-empresa-portal-design.md. Los datos van en la 150b.
--
-- Qué hace:
--   1. tipo_representacion.puede_actuar (tabla global): qué tipos de representación inician y
--      responden en nombre de la empresa. Fail-closed: FALSE por defecto (la 150b prende dos por nombre).
--   2. tipo_tramite.exige_representacion_validada: casilla del configurador (FALSE en todos).
--   3. ciudadano_empresa: único (id_municipio, id) para poder referenciarla con FK compuesta
--      (verificado el 2026-12-09: no existía ni en local ni en prod).
--   4. Tabla nueva ciudadano_empresa_validacion (append-only, espejo de ciudadano_identidad_validacion),
--      atada a la fila de vinculación; una activa por vinculación.
--   5. tramite_pedido_iniciador.id_ciudadano_responde: quién respondió (un trámite de empresa tiene
--      varios representantes).
--   6. Clasificación, RLS, permisos de zaris_app y política barrera_municipio de la tabla nueva.
--
-- Sin DROP: se aplica por MCP en prod. Re-aplicable.

-- 1 y 2. Columnas nuevas.
ALTER TABLE tipo_representacion ADD COLUMN IF NOT EXISTS puede_actuar BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE tipo_tramite ADD COLUMN IF NOT EXISTS exige_representacion_validada BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE tramite_pedido_iniciador ADD COLUMN IF NOT EXISTS id_ciudadano_responde INTEGER;

-- 3. Único por municipio para la FK compuesta.
CREATE UNIQUE INDEX IF NOT EXISTS uq_ciudadano_empresa_mun_id ON ciudadano_empresa (id_municipio, id);

-- 4. Validación presencial de la representación.
CREATE TABLE IF NOT EXISTS ciudadano_empresa_validacion (
    id_ciudadano_empresa_validacion SERIAL       PRIMARY KEY,
    id_ciudadano_empresa    INTEGER      NOT NULL,
    id_agente               INTEGER      NOT NULL,
    fecha                   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    documento_presentado    VARCHAR(40)  NOT NULL,
    observacion             TEXT,
    motivo_revocacion       TEXT,
    id_agente_revoca        INTEGER,
    fecha_revocacion        TIMESTAMPTZ,
    activo                  BOOLEAN      NOT NULL DEFAULT TRUE,
    id_municipio            INTEGER      NOT NULL REFERENCES municipios (id_municipio),
    id_subarea              INTEGER,
    fecha_alta              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    fecha_modificacion      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    id_usuario_alta         INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    id_usuario_modificacion INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL
);
COMMENT ON TABLE ciudadano_empresa_validacion IS
    'Validación presencial de una representación persona-empresa (estatuto o poder a la vista). Una activa por vinculación (mig 150).';
CREATE UNIQUE INDEX IF NOT EXISTS uq_ciudadano_empresa_validacion_mun_id
    ON ciudadano_empresa_validacion (id_municipio, id_ciudadano_empresa_validacion);
CREATE UNIQUE INDEX IF NOT EXISTS uq_ciudadano_empresa_validacion_activa
    ON ciudadano_empresa_validacion (id_ciudadano_empresa) WHERE activo;

-- FK simples y compuestas (§10).
DO $$
DECLARE
    f RECORD;
BEGIN
    FOR f IN SELECT * FROM (VALUES
        ('ciudadano_empresa_validacion', 'ciudadano_empresa_validacion_id_ciudadano_empresa_fkey',
         'id_ciudadano_empresa', 'ciudadano_empresa', 'id'),
        ('ciudadano_empresa_validacion', 'ciudadano_empresa_validacion_id_agente_fkey',
         'id_agente',            'agentes',           'id_agente'),
        ('ciudadano_empresa_validacion', 'ciudadano_empresa_validacion_id_agente_revoca_fkey',
         'id_agente_revoca',     'agentes',           'id_agente'),
        ('tramite_pedido_iniciador',     'tramite_pedido_iniciador_id_ciudadano_responde_fkey',
         'id_ciudadano_responde', 'ciudadanos',       'id_ciudadano')
    ) AS v(tabla, nombre, col, destino, col_destino)
    LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = f.nombre) THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I FOREIGN KEY (%I) REFERENCES %I (%I)',
                           f.tabla, f.nombre, f.col, f.destino, f.col_destino);
        END IF;
    END LOOP;

    FOR f IN SELECT * FROM (VALUES
        ('ciudadano_empresa_validacion', 'fkm_ciudadano_empresa_validacion_id_ciudadano_empresa_fkey',
         'id_ciudadano_empresa', 'ciudadano_empresa', 'id'),
        ('ciudadano_empresa_validacion', 'fkm_ciudadano_empresa_validacion_id_agente_fkey',
         'id_agente',            'agentes',           'id_agente'),
        ('ciudadano_empresa_validacion', 'fkm_ciudadano_empresa_validacion_id_agente_revoca_fkey',
         'id_agente_revoca',     'agentes',           'id_agente'),
        ('tramite_pedido_iniciador',     'fkm_tramite_pedido_iniciador_id_ciudadano_responde_fkey',
         'id_ciudadano_responde', 'ciudadanos',       'id_ciudadano')
    ) AS v(tabla, nombre, col, destino, col_destino)
    LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = f.nombre) THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I FOREIGN KEY (id_municipio, %I) '
                           'REFERENCES %I (id_municipio, %I)',
                           f.tabla, f.nombre, f.col, f.destino, f.col_destino);
        END IF;
    END LOOP;
END $$;

-- 6. Clasificación, RLS y segunda barrera (patrón de la 138/139, sin DROP: la política se crea si falta).
INSERT INTO municipio_tabla_clase (tabla, clase, grupo, nota) VALUES
    ('ciudadano_empresa_validacion', 'operativo', 'contactos',
     'Validación presencial de la representación persona-empresa (trámites de empresa, mig 150).')
ON CONFLICT (tabla) DO UPDATE SET clase = EXCLUDED.clase, grupo = EXCLUDED.grupo, nota = EXCLUDED.nota;

ALTER TABLE public.ciudadano_empresa_validacion ENABLE ROW LEVEL SECURITY;

DO $$
DECLARE
    barrera CONSTANT text :=
        'id_municipio = (SELECT NULLIF(current_setting(''app.id_municipio'', true), '''')::int)';
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'zaris_app') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON public.ciudadano_empresa_validacion TO zaris_app;
        EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO zaris_app',
                       pg_get_serial_sequence('public.ciudadano_empresa_validacion',
                                              'id_ciudadano_empresa_validacion'));
        IF NOT EXISTS (SELECT 1 FROM pg_policies
                        WHERE schemaname = 'public' AND tablename = 'ciudadano_empresa_validacion'
                          AND policyname = 'barrera_municipio') THEN
            EXECUTE format('CREATE POLICY barrera_municipio ON public.ciudadano_empresa_validacion '
                           'FOR ALL TO zaris_app USING (%s) WITH CHECK (%s)', barrera, barrera);
        END IF;
    END IF;
END $$;
