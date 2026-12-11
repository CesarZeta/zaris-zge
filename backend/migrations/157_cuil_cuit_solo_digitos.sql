-- 157 — CUIL de ciudadanos y CUIT de empresas: solo dígitos (2026-12-11)
--
-- La API guarda CUIL/CUIT sin guiones (schemas/buc.py, _validar_modulo11), pero quedaban filas viejas
-- importadas con guiones (prod: 600 ciudadanos y 1 empresa, todas de San Andrés). Los controles de
-- «ya existe ese CUIL» comparan exacto (buc.py, publico_alta.py, publico_auth.py) y el único
-- uqmun_ciudadanos_cuil también: con la misma persona guardada «20-12345678-9» y pedida «20123456789»,
-- no se detectaba el repetido y se podía dar de alta dos veces.
--
-- Se verificó antes, en local y prod: normalizar no genera choques con los únicos por municipio, todos los
-- valores con guiones tienen 11 dígitos, y ningún agente ni usuario tiene guiones. Los 4 CUIL de 8 dígitos
-- (marcadores: CUIL = DNI, publico_perfil._cuil_es_placeholder) son solo dígitos y no se tocan.
--
-- Los triggers de la tabla se apagan durante la corrección: el de fecha_modif (solo existe en prod) la
-- pondría en «hoy» y es un cambio de formato, no una edición; el de municipio por defecto es inerte en un
-- UPDATE. DISABLE TRIGGER USER y no por nombre porque los nombres difieren entre local y prod; antes se
-- verificó que ninguno estuviera apagado (ENABLE TRIGGER USER los prende todos).

CREATE TABLE IF NOT EXISTS _backup_cuil_cuit_2026_12_11 AS
    SELECT 'ciudadanos'::text AS tabla, id_ciudadano AS id, id_municipio, cuil AS valor
      FROM ciudadanos WHERE cuil ~ '[^0-9]'
    UNION ALL
    SELECT 'empresas', id_empresa, id_municipio, cuit
      FROM empresas WHERE cuit ~ '[^0-9]';
ALTER TABLE _backup_cuil_cuit_2026_12_11 ENABLE ROW LEVEL SECURITY;

ALTER TABLE ciudadanos DISABLE TRIGGER USER;
UPDATE ciudadanos SET cuil = regexp_replace(cuil, '[^0-9]', '', 'g') WHERE cuil ~ '[^0-9]';
ALTER TABLE ciudadanos ENABLE TRIGGER USER;

ALTER TABLE empresas DISABLE TRIGGER USER;
UPDATE empresas SET cuit = regexp_replace(cuit, '[^0-9]', '', 'g') WHERE cuit ~ '[^0-9]';
ALTER TABLE empresas ENABLE TRIGGER USER;

-- Que no vuelvan: un seed o una vía nueva que guarde guiones falla al escribir, no en silencio al buscar.
-- El de empresas se limita a doc_pais 'AR' (el identificador de otro país puede tener letras).
ALTER TABLE ciudadanos DROP CONSTRAINT IF EXISTS ck_ciudadanos_cuil_digitos;
ALTER TABLE ciudadanos ADD CONSTRAINT ck_ciudadanos_cuil_digitos CHECK (cuil IS NULL OR cuil ~ '^[0-9]*$');
ALTER TABLE empresas DROP CONSTRAINT IF EXISTS ck_empresas_cuit_digitos;
ALTER TABLE empresas ADD CONSTRAINT ck_empresas_cuit_digitos
    CHECK (doc_pais IS DISTINCT FROM 'AR' OR cuit IS NULL OR cuit ~ '^[0-9]*$');
