-- Migración 149b — Backfill de la confirmación (spec §5 y §9.6). Solo datos; va DESPUÉS de la 149.
--
-- Solo filas NO demo: se excluyen las cargadas por el usuario `generador.demo` (resuelto por username,
-- los ids difieren entre entornos). Una fila con id_usuario_alta NULL no es demo. Las filas demo las
-- completa el generador (Task 7).
--   1. Cancelados/canceladas: cancelado_en = fecha_modificacion; causa = 'vecino' si nadie con usuario
--      los modificó (id_usuario_modificacion NULL = autoservicio), sin causa si los canceló un usuario.
--   2. Reservados/reservadas con inicio entre ahora y ahora + 48 h (hora local del municipio, UTC-3 fijo
--      como app/utils/fechas.py): confirmado_en = NOW() — ya están dentro de la ventana del pedido y no
--      se les pide confirmación retroactiva.
-- Backups: _backup_confirmacion_<tabla>_2026_12_07 (las filas que toca, antes de tocarlas).
-- Re-aplicable: cada UPDATE solo toca filas todavía sin marcar. Sin DROP: en prod, por MCP.

CREATE TABLE IF NOT EXISTS _backup_confirmacion_turnos_2026_12_07 AS
SELECT t.* FROM turnos t
WHERE (t.id_usuario_alta IS NULL
       OR t.id_usuario_alta NOT IN (SELECT id_usuario FROM usuarios WHERE username = 'generador.demo'))
  AND (t.estado IN ('cancelado', 'reservado'));
ALTER TABLE _backup_confirmacion_turnos_2026_12_07 ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS _backup_confirmacion_evento_reservas_2026_12_07 AS
SELECT r.* FROM evento_reservas r
WHERE (r.id_usuario_alta IS NULL
       OR r.id_usuario_alta NOT IN (SELECT id_usuario FROM usuarios WHERE username = 'generador.demo'))
  AND r.id_estado_reserva IN (SELECT id_estado_reserva FROM estado_reserva WHERE codigo IN ('cancelada', 'reservada'));
ALTER TABLE _backup_confirmacion_evento_reservas_2026_12_07 ENABLE ROW LEVEL SECURITY;

-- Turnos cancelados
UPDATE turnos t
SET cancelado_en = t.fecha_modificacion,
    causa_cancelacion = CASE WHEN t.id_usuario_modificacion IS NULL THEN 'vecino' END
WHERE t.estado = 'cancelado' AND t.cancelado_en IS NULL
  AND (t.id_usuario_alta IS NULL
       OR t.id_usuario_alta NOT IN (SELECT id_usuario FROM usuarios WHERE username = 'generador.demo'));

-- Reservas canceladas
UPDATE evento_reservas r
SET cancelado_en = r.fecha_modificacion,
    causa_cancelacion = CASE WHEN r.id_usuario_modificacion IS NULL THEN 'vecino' END
WHERE r.id_estado_reserva = (SELECT id_estado_reserva FROM estado_reserva WHERE codigo = 'cancelada')
  AND r.cancelado_en IS NULL
  AND (r.id_usuario_alta IS NULL
       OR r.id_usuario_alta NOT IN (SELECT id_usuario FROM usuarios WHERE username = 'generador.demo'));

-- Turnos reservados próximos: dados por confirmados
UPDATE turnos t
SET confirmado_en = NOW()
WHERE t.estado = 'reservado' AND t.activo AND t.confirmado_en IS NULL
  AND (t.fecha + t.hora_inicio) >= (NOW() AT TIME ZONE 'America/Argentina/Buenos_Aires')
  AND (t.fecha + t.hora_inicio) <= (NOW() AT TIME ZONE 'America/Argentina/Buenos_Aires') + INTERVAL '48 hours'
  AND (t.id_usuario_alta IS NULL
       OR t.id_usuario_alta NOT IN (SELECT id_usuario FROM usuarios WHERE username = 'generador.demo'));

-- Reservas de entrada reservadas, con evento próximo
UPDATE evento_reservas r
SET confirmado_en = NOW()
FROM eventos e
WHERE e.id_evento = r.id_evento AND e.id_municipio = r.id_municipio
  AND r.id_estado_reserva = (SELECT id_estado_reserva FROM estado_reserva WHERE codigo = 'reservada')
  AND r.activo AND r.confirmado_en IS NULL
  AND (e.fecha + e.hora_inicio) >= (NOW() AT TIME ZONE 'America/Argentina/Buenos_Aires')
  AND (e.fecha + e.hora_inicio) <= (NOW() AT TIME ZONE 'America/Argentina/Buenos_Aires') + INTERVAL '48 hours'
  AND (r.id_usuario_alta IS NULL
       OR r.id_usuario_alta NOT IN (SELECT id_usuario FROM usuarios WHERE username = 'generador.demo'));
