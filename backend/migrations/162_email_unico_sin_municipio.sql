-- 162 — Email único entre las cuentas sin municipio (super administradores), 2026-12-12.
--
-- Menor diferido de la revisión final de F3: la 129 puso el único del username de estas cuentas
-- (uq_usuarios_username_sin_municipio), pero no el del email. Hoy lo frena solo el código
-- (services/municipios/super_admins.py::crear_super, 409 «Ese email ya es de otra cuenta»); este índice es la
-- segunda barrera. Sin DROP. Verificado antes: 0 emails repetidos entre las cuentas sin municipio, en local
-- y en prod.

CREATE UNIQUE INDEX IF NOT EXISTS uq_usuarios_email_sin_municipio
    ON usuarios (lower(email)) WHERE id_municipio IS NULL;
