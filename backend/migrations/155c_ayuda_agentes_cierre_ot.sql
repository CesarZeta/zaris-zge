-- 155c — Ayuda de la app de agentes: dos respuestas de la 155b describían el cierre de antes de la mig 112.
-- Terminar la OT deja el reclamo «Resuelto» (la auditoría es posterior y manual) y los relevamientos pasan por la
-- asignación automática. Hallado en la revisión final de la fase 3 (2026-12-11).
-- Parte del texto de prod (verificado igual al de la 155b el 2026-12-11) y solo lo reemplaza si sigue siendo ese:
-- si alguien lo editó en Maestros, no se toca.

UPDATE ayuda_pregunta_global SET
    respuesta = $t$En el detalle de la orden tocá «Cambiar estado», elegí «Terminada» y tocá «Confirmar». Si la orden está «Pendiente», primero pasala a «En gestión».

En «Resolución para el vecino» podés contar qué se hizo: si el reclamo lo hizo un vecino, lo recibe en su app y en el aviso de cierre.

Al terminar la orden, el reclamo queda resuelto. Una orden terminada no se puede reabrir: subí las fotos antes.$t$,
    fecha_modificacion = NOW()
WHERE codigo = 'agentes.ot.terminar' AND md5(respuesta) = '8482b67039a813a020c29f8e23500604';

UPDATE ayuda_pregunta_global SET
    respuesta = $t$Recibe un número y va a la gestión que corresponde al tipo. Desde ahí sigue como cualquier reclamo: se asigna (en muchas gestiones, solo), se trabaja con una orden y se cierra.

En «Relevamientos» ves los que cargaste y, en el detalle de cada uno, su estado y su historial.$t$,
    fecha_modificacion = NOW()
WHERE codigo = 'agentes.relevamientos.despues' AND md5(respuesta) = 'bf28a7c02636d2272d4e7c4613ef657e';
