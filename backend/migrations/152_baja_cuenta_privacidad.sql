-- Migración 152 — Baja de la cuenta del portal del vecino y versiones del aviso de privacidad (Ley 25.326).
--
-- Spec: planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md
--   1. ciudadano_credencial.baja_en: cuándo se dio de baja la cuenta (NULL = no está de baja). La baja es
--      lógica: la credencial queda activo = FALSE y nada se borra.
--   2. ciudadano_cuenta_movimiento: una fila por baja y por reapertura, append-only (nadie la edita ni la
--      borra). origen = 'vecino' (desde el portal) o 'municipio' (un administrador o un agente, con id_usuario).
--      La reapertura se registra recién cuando la persona elige la clave (/publico/auth/activar).
--   3. municipio_privacidad_version: el aviso de privacidad de cada municipio, una fila por versión; la
--      vigente es la de mayor id activa. Nunca se edita una versión: guardar crea una nueva.
--   4. Clasificación, RLS, permisos de zaris_app y política barrera_municipio de las dos tablas nuevas.
--
-- Sin DROP: se aplica por MCP en prod. Re-aplicable.

-- 1. Columna nueva.
ALTER TABLE ciudadano_credencial ADD COLUMN IF NOT EXISTS baja_en TIMESTAMPTZ;
COMMENT ON COLUMN ciudadano_credencial.baja_en IS
    'Fecha de la baja de la cuenta del portal (credencial activo = FALSE). NULL si no está de baja (mig 152).';

-- 2. Movimientos de la cuenta (baja / reapertura).
CREATE TABLE IF NOT EXISTS ciudadano_cuenta_movimiento (
    id_ciudadano_cuenta_movimiento SERIAL      PRIMARY KEY,
    id_ciudadano            INTEGER      NOT NULL,
    tipo                    VARCHAR(12)  NOT NULL,
    origen                  VARCHAR(12)  NOT NULL,
    id_usuario              INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    motivo                  TEXT,
    detalle_jsonb           JSONB        NOT NULL DEFAULT '{}'::jsonb,
    activo                  BOOLEAN      NOT NULL DEFAULT TRUE,
    id_municipio            INTEGER      NOT NULL REFERENCES municipios (id_municipio),
    id_subarea              INTEGER,
    fecha_alta              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    fecha_modificacion      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    id_usuario_alta         INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    id_usuario_modificacion INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    CONSTRAINT ck_ciudadano_cuenta_movimiento_tipo CHECK (tipo IN ('baja', 'reapertura')),
    CONSTRAINT ck_ciudadano_cuenta_movimiento_origen CHECK (origen IN ('vecino', 'municipio'))
    -- Sin CHECK «origen = 'municipio' ⇒ id_usuario»: id_usuario es ON DELETE SET NULL y el vaciado del grupo
    -- «usuarios» borra cuentas; el código ya lo garantiza al escribir.
);
COMMENT ON TABLE ciudadano_cuenta_movimiento IS
    'Bajas y reaperturas de la cuenta del portal del vecino. Append-only (mig 152).';
CREATE UNIQUE INDEX IF NOT EXISTS uq_ciudadano_cuenta_movimiento_mun_id
    ON ciudadano_cuenta_movimiento (id_municipio, id_ciudadano_cuenta_movimiento);
CREATE INDEX IF NOT EXISTS idx_ciudadano_cuenta_movimiento_ciudadano
    ON ciudadano_cuenta_movimiento (id_ciudadano, fecha_alta DESC);

-- 3. Versiones del aviso de privacidad.
CREATE TABLE IF NOT EXISTS municipio_privacidad_version (
    id_municipio_privacidad_version SERIAL     PRIMARY KEY,
    resumen                 TEXT         NOT NULL,
    texto                   TEXT         NOT NULL,
    activo                  BOOLEAN      NOT NULL DEFAULT TRUE,
    id_municipio            INTEGER      NOT NULL REFERENCES municipios (id_municipio),
    id_subarea              INTEGER,
    fecha_alta              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    fecha_modificacion      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    id_usuario_alta         INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL,
    id_usuario_modificacion INTEGER      REFERENCES usuarios (id_usuario) ON DELETE SET NULL
);
COMMENT ON TABLE municipio_privacidad_version IS
    'Aviso de privacidad del municipio (Ley 25.326 art. 6), una fila por versión; la vigente es la de mayor id activa (mig 152).';
CREATE UNIQUE INDEX IF NOT EXISTS uq_municipio_privacidad_version_mun_id
    ON municipio_privacidad_version (id_municipio, id_municipio_privacidad_version);
CREATE INDEX IF NOT EXISTS idx_municipio_privacidad_version_vigente
    ON municipio_privacidad_version (id_municipio, id_municipio_privacidad_version DESC);

-- FK simple y compuesta del movimiento a la ficha (§10).
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ciudadano_cuenta_movimiento_id_ciudadano_fkey') THEN
        ALTER TABLE ciudadano_cuenta_movimiento ADD CONSTRAINT ciudadano_cuenta_movimiento_id_ciudadano_fkey
            FOREIGN KEY (id_ciudadano) REFERENCES ciudadanos (id_ciudadano);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fkm_ciudadano_cuenta_movimiento_id_ciudadano_fkey') THEN
        ALTER TABLE ciudadano_cuenta_movimiento ADD CONSTRAINT fkm_ciudadano_cuenta_movimiento_id_ciudadano_fkey
            FOREIGN KEY (id_municipio, id_ciudadano) REFERENCES ciudadanos (id_municipio, id_ciudadano);
    END IF;
END $$;

-- 4. Clasificación, RLS y segunda barrera (patrón de la 150).
INSERT INTO municipio_tabla_clase (tabla, clase, grupo, nota) VALUES
    ('ciudadano_cuenta_movimiento', 'operativo', 'contactos',
     'Bajas y reaperturas de la cuenta del portal del vecino, append-only (mig 152).'),
    ('municipio_privacidad_version', 'catalogo', 'configuracion',
     'Versiones del aviso de privacidad del municipio (Ley 25.326, mig 152).')
ON CONFLICT (tabla) DO UPDATE SET clase = EXCLUDED.clase, grupo = EXCLUDED.grupo, nota = EXCLUDED.nota;

ALTER TABLE public.ciudadano_cuenta_movimiento ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.municipio_privacidad_version ENABLE ROW LEVEL SECURITY;

DO $$
DECLARE
    barrera CONSTANT text :=
        'id_municipio = (SELECT NULLIF(current_setting(''app.id_municipio'', true), '''')::int)';
    t RECORD;
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'zaris_app') THEN
        FOR t IN SELECT * FROM (VALUES
            ('ciudadano_cuenta_movimiento', 'id_ciudadano_cuenta_movimiento'),
            ('municipio_privacidad_version', 'id_municipio_privacidad_version')
        ) AS v(tabla, pk)
        LOOP
            EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.%I TO zaris_app', t.tabla);
            EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO zaris_app',
                           pg_get_serial_sequence('public.' || t.tabla, t.pk));
            IF NOT EXISTS (SELECT 1 FROM pg_policies
                            WHERE schemaname = 'public' AND tablename = t.tabla
                              AND policyname = 'barrera_municipio') THEN
                EXECUTE format('CREATE POLICY barrera_municipio ON public.%I '
                               'FOR ALL TO zaris_app USING (%s) WITH CHECK (%s)', t.tabla, barrera, barrera);
            END IF;
        END LOOP;
    END IF;
END $$;
