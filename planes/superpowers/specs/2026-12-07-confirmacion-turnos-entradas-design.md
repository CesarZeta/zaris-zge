# Confirmación de turnos y entradas, desistimiento y quién canceló — diseño

**Fecha:** 2026-12-07 · **Pedido y decisiones:** César · **Repos:** `zaris-zge` (backend, backoffice) y `zaris-vecinos` (portal del vecino)

## 1. Por qué

César va a medir la gestión con dos KPI (proyecto siguiente, ver §11):

- **Eventuales** (reclamos y trámites): 45 % satisfacción + 35 % tasa de cierre + 20 % cumplimiento del SLA.
- **Programados** (turnos y entradas): sin SLA; su fórmula se arma sobre los datos que deja este proyecto.

Para medir los programados con justicia hacen falta dos datos que hoy no existen:

1. **Quién canceló** un turno o una entrada: el vecino o el municipio. Hoy un turno cancelado no lo dice, y el aviso al vecino siempre dice «El municipio canceló tu turno», aunque lo haya pedido él por teléfono.
2. **Si el vecino iba a venir.** César decidió que todo turno y toda entrada se confirma: se le pide al vecino que confirme y, si no lo hace a tiempo, el turno o la entrada queda **desistido** y el lugar se libera para otro vecino.

## 2. Objetivos, no-objetivos y anti-objetivos

**Objetivos**
- Pedido de confirmación por **aviso en la app (Alertas + notificación del teléfono) y correo**, 48 h antes del turno o del evento.
- El vecino confirma o cancela con un clic: desde el correo (sin iniciar sesión) o desde la app.
- Sin confirmación 24 h antes: queda **desistido**, el lugar se libera y se le avisa.
- Toda cancelación registra **quién**: vecino, municipio o falta de confirmación.
- El vecino y el municipio pueden cancelar turnos y entradas (ya pueden; se suma el registro de quién).

**No-objetivos**
- El tablero del KPI (proyecto siguiente).
- Cambiar las métricas de Datos → Atención (ver §9.4: solo se cuida que no se rompan).
- Historial de movimientos de cada turno (enfoque 3, descartado).

**Anti-objetivos (sería un fracaso aunque funcione)**
- Que un vecino pierda el turno sin haber podido enterarse del pedido (por eso la excepción de §4.2).
- Que un clic automático de un antivirus de correo confirme o cancele un turno (por eso el correo lleva a una página con botones, nunca a un link que actúe solo; §6.3).
- Que el municipio cargue en el KPI con cancelaciones que pidió el vecino.

## 3. Enfoques considerados

1. **Columnas nuevas en `turnos` y `evento_reservas`** (elegido por César). El cambio más chico, sigue lo existente (avisos, links con código, proceso diario). No guarda historia: queda el último dato de cada cosa, que alcanza para el KPI.
2. **Tabla aparte de confirmaciones** compartida por turnos y entradas. Ordena la historia, pero es una tabla más que listados, tablero y vaciado deben cruzar, y quién canceló igual va en cada tabla.
3. **Registro de movimientos** por turno y reserva, como el historial de reclamos. El más completo y el más caro; ninguna pantalla lo usaría hoy.

## 4. Reglas de negocio (decididas por César, salvo las marcadas)

### 4.1 Plazos
- **Pedido:** 48 h antes del inicio (fecha + hora de inicio del turno o del evento, hora local del municipio).
- **Vencimiento:** 24 h antes del inicio. Sin confirmación → desistido.
- **El lugar del desistido se libera** para otro vecino.
- Mismos plazos para turnos y entradas *(decisión de Claude; César no objetó)*.

### 4.2 Quién recibe el pedido
- Solo los vecinos con **cuenta activada** (la misma regla de hoy para el correo y el recordatorio).
- **Cuenta sin activar → el turno o la entrada NO pide confirmación y queda reservado como hoy** (decisión de César, opción A). Nunca se desiste.
- Si el vecino activa la cuenta después de las 48 h previas pero antes de las 24 h, el pedido sale en la próxima corrida *(decisión de Claude)*. Pasadas las 24 h previas, ya no se pide.

### 4.3 Cuándo la reserva ya cuenta como confirmada *(decisión de Claude)*
- Si el turno o la entrada se reserva **cuando faltan menos de 48 h**, reservar es confirmar: `confirmado_en` = momento de la reserva. No se pide nada.
- Si el municipio **cambia** día u hora: con el nuevo inicio a más de 48 h, la confirmación vuelve a quedar pendiente (se pedirá de nuevo); a menos de 48 h, queda confirmada (el vecino recibe el aviso de cambio y puede cancelar). Mismo criterio que hoy usa `marca_recordatorio`.

### 4.4 Desistimiento
- Corre cuando faltan 24 h o menos y el pedido salió y no hubo respuesta.
- **Margen mínimo** *(decisión de Claude)*: si el pedido salió tarde (proceso demorado o cuenta activada a último momento), el vecino tiene al menos **12 h** desde el pedido antes de desistir, siempre que eso no pase del inicio. Si no hay 12 h antes del inicio, no se desiste.
- Al desistir: se cancela con causa «sin confirmar» (§5), se libera el lugar (la ocupación espejo del turno, el cupo de la entrada) y se avisa al vecino por los mismos canales.

### 4.5 Cancelar
- **Vecino:** desde la app («Mis turnos», «Mis entradas» y el aviso del pedido) y desde la página del correo. Causa = vecino.
- **Municipio (backoffice):** el agente elige **«A pedido del vecino»** o **«Por decisión del municipio»**, con motivo opcional (texto libre, 500 caracteres) *(propuesta de Claude que César no objetó)*. El aviso al vecino dice lo que corresponde (§7).
- **Evento suspendido por el municipio** (`eventos` → cancelar): es del municipio; las reservas siguen como hoy (el evento cancelado ya las invalida).

### 4.6 Confirmar desde el backoffice *(decisión de Claude)*
- Un agente puede marcar «Confirmó» cuando el vecino avisa por teléfono o en ventanilla. Mismo guard que cancelar en cada módulo.

### 4.7 Aviso de la reserva y recordatorios
- **Aviso de la reserva** *(decisión de Claude)*: hoy se titula «Turno confirmado» / «Entrada confirmada», lo que haría que el vecino ignore el pedido posterior. Pasa a **«Turno reservado» / «Entrada reservada»**; si va a pedir confirmación (cuenta activada, inicio a más de 48 h), suma «48 h antes te vamos a pedir que lo confirmes».
- **Segundo pedido** (César, opción A): a quien no confirmó, **36 h antes** del inicio (12 h antes del vencimiento), una sola vez. Mismos canales y textos que el primero, con «Último aviso:» en el título.
- **Recordatorio del día anterior** (César, opción A): a quien **confirmó**, como hoy («Mañana tenés un turno» / «Mañana es tu evento»), usando `recordado_en`. Lo confirmado al reservar (§4.3) también lo recibe, si la reserva fue antes del día anterior.

## 5. Modelo de datos (migración 149, sin DROP: va por MCP)

**El estado «desistido» se guarda como una cancelación con causa** *(decisión de Claude)*: `turnos.estado = 'cancelado'` y `evento_reservas` en `cancelada`, más la causa `sin_confirmar`. La pantalla lo muestra como **«Desistido»**. Motivo: hoy hay ~20 lugares que liberan el lugar o cuentan el cupo con «no cancelado» (los únicos parciales de slot `uq_turnos_slot_*`, el de una reserva vigente por vecino, los conteos de cupo en Agenda, Entradas y el portal). Con un estado nuevo habría que tocar todos y recrear índices (con DROP); como cancelación, liberan solos.

Columnas nuevas, iguales en `turnos` y `evento_reservas` (todas NULL):

| Columna | Tipo | Qué guarda |
|---|---|---|
| `confirmacion_pedida_en` | `TIMESTAMPTZ` | Cuándo salió el pedido. NULL = no se pidió (aún, o no corresponde). |
| `confirmado_en` | `TIMESTAMPTZ` | Cuándo confirmó (vecino, agente o la propia reserva, §4.3). |
| `cancelado_en` | `TIMESTAMPTZ` | Cuándo se canceló (hoy solo queda `fecha_modificacion`, que cambia con otras cosas). |
| `causa_cancelacion` | `VARCHAR(20)` + CHECK `IN ('vecino','municipio','sin_confirmar')` | Quién. NULL en lo no cancelado y en lo viejo sin dato. |
| `confirmacion_reiterada_en` | `TIMESTAMPTZ` | Cuándo salió el segundo pedido (§4.7). |
| `motivo_cancelacion` | `TEXT` (≤ 500, validado en el backend) | Motivo opcional del agente. **Interno** (César): nunca sale en avisos, correos, el portal ni la página del correo; solo backoffice. |

- CHECK de coherencia: `causa_cancelacion` no nula solo si está cancelado (en reservas, la coherencia se valida en el backend porque el estado es FK a catálogo).
- Índice parcial para el proceso automático, en cada tabla: activos, sin cancelar, `confirmado_en IS NULL`.
- Tablas ya clasificadas (`operativo`), con su barrera; no hay tablas nuevas.
- **Datos viejos** (backfill en `149b`, con backup `_backup_causa_cancelacion_2026_12_XX`): cancelados sin usuario de modificación → `vecino` (solo pueden venir del portal o del link); con usuario → NULL («sin dato», el KPI los deja afuera). Turnos y reservas futuros a menos de 48 h → `confirmado_en = NOW()` para que el primer desistimiento no caiga sobre gente a la que nunca se le pidió nada. `cancelado_en` de los viejos = `fecha_modificacion`.
- `recordado_en` sigue en uso: marca el recordatorio del día anterior a lo confirmado (§4.7).

## 6. Backend

### 6.1 Un solo camino para cancelar y confirmar
Servicio `services/turnos_entradas_estado.py` (nombre a criterio del builder) con `cancelar_turno(db, id, causa, motivo, uid)`, `cancelar_reserva(...)`, `confirmar_turno(db, id, uid)`, `confirmar_reserva(...)`. Lo usan todas las vías: backoffice, portal, página del correo y el proceso automático. Conserva los CAS de estado y locks de la mig 95, libera la ocupación espejo del turno, y deja el aviso para después del commit.

### 6.2 Vías existentes que cambian
| Vía | Archivo | Cambio |
|---|---|---|
| Cancelar turno (backoffice) | `turnos.py` `PATCH /{id}/cancelar` | Body con `causa` (`vecino`/`municipio`, obligatorio) y `motivo`. **Compatibilidad §9 CLAUDE.md:** sin body, toma `municipio` hasta que el frontend nuevo esté publicado. |
| Cancelar reserva (backoffice) | `agenda_v2.py` `PATCH /reservas/{id}/cancelar` | Ídem. |
| Cancelar turno/entrada (portal) | `publico_turnos_vecino.py`, `publico_entradas_vecino.py` | Causa `vecino`. |
| Cancelar por link (sin cuenta) | `turnos_publico.py` `DELETE /turno/{token}`, `agenda_publico.py` `DELETE /reserva/{token}` | Causa `vecino`. |
| Reservar (todas las vías) | backoffice, portal | `confirmado_en` = ahora si faltan menos de 48 h (§4.3). |
| Cambiar fecha/hora | `turnos.py`, `agenda_v2.py` (eventos) | Regla §4.3 en lugar de `marca_recordatorio`. |

### 6.3 Vías nuevas
- **Confirmar (backoffice):** `PATCH /turnos/{id}/confirmar` y `PATCH /agenda/reservas/{id}/confirmar`, mismo guard que cancelar.
- **Confirmar (portal, con sesión):** `PATCH /publico/turnos/{id}/confirmar`, `PATCH /publico/entradas/{id}/confirmar`.
- **Página del correo (sin sesión, por código):** `GET` del turno o la reserva por su `token_turno` / `token_reserva` (ya existen en `turnos_publico.py` y `agenda_publico.py`) + `POST .../confirmar` nuevo; cancelar usa el `DELETE` existente. Validar el token con `uuid.UUID` antes de la consulta (404, nunca 500), rate limit con clave prefijada (`confpub:{ip}`). **El correo NUNCA confirma ni cancela con un GET**: los antivirus de correo abren los links.
- Respuestas idempotentes: confirmar algo ya confirmado devuelve OK; confirmar algo cancelado o pasado devuelve 409 con texto claro («Este turno ya fue cancelado»).

### 6.4 Proceso automático
- El endpoint de `avisos_mantenimiento.py` (`/mantenimiento/recordatorios`) pasa a hacer, por municipio (`por_cada_municipio`, módulo habilitado, `resumen_municipios`, `error_publico`):
  1. **Pedidos:** activos, sin cancelar, sin `confirmado_en`, sin `confirmacion_pedida_en`, cuenta activada, inicio entre ahora+24 h y ahora+48 h → aviso «confirmar» y `confirmacion_pedida_en = NOW()`.
  2. **Segundo pedido:** con pedido, sin confirmar, sin `confirmacion_reiterada_en`, inicio entre ahora+24 h y ahora+36 h → aviso «confirmar» (último aviso) y `confirmacion_reiterada_en = NOW()`.
  3. **Recordatorio:** confirmados, sin `recordado_en`, inicio mañana (mismo criterio de hoy) → aviso «recordatorio».
  4. **Desistimientos:** con pedido, sin confirmar, inicio ≤ ahora+24 h, pedido hace ≥ 12 h, inicio > ahora → cancelar con causa `sin_confirmar` + aviso «desistido».
  - Tope por corrida como hoy (`TOPE_POR_CORRIDA`); sigue donde quedó.
- Workflow `recordatorios.yml`: de `0,30 12,13 * * *` a **cada 30 minutos** (`*/30 * * * *`). La demora de GitHub no rompe nada: un pedido tardío lo cubre el margen de 12 h.

## 7. Avisos (`services/avisos_turnos.py`)

Momentos nuevos y textos (aprobables en la revisión):

| Momento | Título | Cuerpo | Botón del correo |
|---|---|---|---|
| `confirmar` | «Confirmá tu turno» / «Confirmá tu entrada» | «{prestación/evento}, {cuándo}, en {lugar}. Confirmalo antes del {inicio − 24 h}: si no, el turno se libera para otro vecino.» | «Confirmar o cancelar» → página §8.2 |
| `desistido` | «Tu turno quedó sin efecto» / «Tu entrada quedó sin efecto» | «No lo confirmaste a tiempo y el lugar se liberó. Si todavía lo necesitás, podés reservar de nuevo.» | «Ver mis turnos» / «Ver mis entradas» |
| `cancelado` (cambia) | Causa municipio: «El municipio canceló tu turno» (como hoy). Causa vecino desde el backoffice: «Cancelamos tu turno, como pediste». | igual que hoy | igual que hoy |

- El motivo del agente **no** aparece en ningún aviso (interno, §5); los serializadores del portal y de la página pública no lo devuelven (el smoke lo verifica).
- Canales: Alertas siempre, notificación del teléfono si la tiene activada, correo solo con cuenta activada (regla vigente). Lo que cancela el propio vecino desde la app o la página del correo no avisa (la pantalla ya lo dice).
- **Salud:** el correo y la notificación no nombran prestación ni lugar (regla vigente); el detalle queda en la app y en la página del correo, que lo muestra solo con el código.
- Links del correo con los helpers de `app/core/urls.py` (`url_portal_vecino`); `tools/barrido_links_mail.py` en verde; el smoke sigue el link y comprueba la página (§10).

## 8. Pantallas

### 8.1 Portal del vecino (`zaris-vecinos`)
- **Mis turnos / Mis entradas:** en lo pendiente de confirmar, aviso destacado «Confirmalo antes del {fecha y hora}» con botones **«Confirmo»** y **«No voy a ir»** (este pide confirmación con el mismo modal que hoy cancelar). Lo confirmado muestra «Confirmado». Lo desistido muestra el estado **«Desistido»**, distinto de «Cancelado».
- **Alertas:** el aviso «Confirmá tu turno» lleva a «Mis turnos».
- **Inicio:** sin cambios (los conteos de vigentes ya excluyen lo cancelado).

### 8.2 Página del correo (pública, en el portal)
- Ruta pública del portal, accesible con o sin sesión: `/confirmar/turno/:token` y `/confirmar/entrada/:token`.
- Muestra qué, cuándo y dónde (con el código alcanza: es el dueño del correo), y dos botones: **«Confirmo que voy»** y **«No voy a ir»**. Resultado en la misma página, con link a «Mis turnos»/«Mis entradas» (regla de flujos públicos por mail, CLAUDE.md §23).
- Estados: ya confirmado, ya cancelado o desistido, ya pasó, código inválido → mensaje propio, nunca error genérico.

```
┌──────────────────────────────────────┐
│ [logo]  Municipalidad de …           │
│                                      │
│ Confirmá tu turno                    │
│ Licencia de conducir — renovación    │
│ jueves 10 de diciembre, 10:30 h      │
│ Centro Cívico, Av. Maipú 2502        │
│                                      │
│ Confirmalo antes del miércoles 9,    │
│ 10:30 h.                             │
│                                      │
│ [ Confirmo que voy ]  [ No voy a ir ]│
└──────────────────────────────────────┘
```

### 8.3 Backoffice (`web-app`)
- **Turnos** (listado, Mesa del día, Consultas) y **Entradas** (reservas de un evento): columna o marca de confirmación — «Confirmado», «Pendiente (vence {fecha})», «No requiere» (sin pedido por cuenta sin activar), y estado **«Desistido»** para la causa `sin_confirmar`. Filtro de estado con «Desistido» como opción propia.
- **Cancelar:** el modal suma el selector obligatorio «A pedido del vecino» / «Por decisión del municipio» y el motivo opcional; se cierra al confirmar (patrón §23).
- **Confirmar:** acción «Confirmó» en el detalle/acciones del turno y de la reserva.
- **Vecino 360 / Interacciones** (`services/interacciones/fuentes.py`): etiqueta «Desistido» y su color.

## 9. Lo que no se puede romper

1. **Lugar liberado:** el desistido libera la ocupación espejo del turno y el cupo de la entrada por la misma vía que cancelar. Probado con «otro vecino reserva ese lugar después».
2. **Concurrencia (mig 95):** confirmar, cancelar, cumplir y desistir sobre el mismo turno no se pisan (CAS de estado; el desistimiento no cancela algo confirmado, cumplido o llamado un segundo antes).
3. **Multi-municipio:** el proceso respeta `por_cada_municipio`, módulo `turnos`/`entradas` habilitado y la barrera (`sesion_municipio`).
4. **Datos → Atención** sigue contando bien: los desistidos entran hoy como cancelados; el KPI (proyecto siguiente) los separa. No cambiar fórmulas en este proyecto.
5. **Encuestas:** un turno desistido o cancelado no dispara encuesta (regla vigente: solo `cumplido`).
6. **Datos de demostración** *(decisión de Claude)*: los datos de prod son de demostración y el KPI necesita historia.
   - `services/demo_atencion.py` escribe las columnas nuevas al generar: confirmaciones, desistimientos y las tres causas, en proporciones creíbles. Los valores se escriben directamente, sin pasar por el proceso ni por los avisos: no sale ningún correo, y la regla de la cuenta activada no aplica a datos simulados.
   - Una pasada única completa las filas de demostración ya generadas: las reconoce por el usuario del generador en `id_usuario_alta`/`id_usuario_modificacion`. Con eso hay historia desde el primer día, sin regenerar nada.
   - El backfill de §5 («con usuario → sin dato») corre solo sobre las filas que NO son de demostración.

## 10. Verificación

- **Smoke nuevo** (`backend/smoke_confirmacion_turnos.py`, in-process, `DB_BARRERA` true y false, mail MOCK): pedido a las 48 h; reserva a < 48 h queda confirmada; cuenta sin activar no recibe pedido ni desiste; confirmar por app, por código y por backoffice; «No voy a ir» libera el lugar y otro vecino lo toma; segundo pedido a las 36 h solo a quien no confirmó; recordatorio del día anterior solo a lo confirmado; desistimiento con margen de 12 h; el motivo del agente no sale en ninguna respuesta del portal ni de la página pública; causa correcta por cada vía; token basura = 404; el link del correo abre la página y la página trae el link siguiente.
- Smokes existentes de turnos, entradas, avisos y Agenda en verde.
- **Navegando** (regla §41): backoffice (cancelar con causa, confirmar, «Desistido» en listados) y portal (Mis turnos, Alertas, página del correo) en local; después en prod.
- Prod: migración por MCP antes del código (columnas que el código lee); `/openapi.json` con los endpoints nuevos; workflow corriendo cada 30 min con resumen por municipio.

## 11. Fuera de este proyecto (siguiente)

**Tablero del KPI de gestión:** tarjeta grande y evolución del KPI de eventuales (45/35/20) y del de programados, con ranking por gestión. La fórmula de programados la cierra César con los datos de este proyecto (propuesta en conversación: satisfacción, cumplimiento del municipio sin contar lo cancelado por el vecino, puntualidad). Incluye sumar la satisfacción de entradas a Datos, que hoy no se muestra.

## 12. Lo que queda al builder
- Nombres de archivos, del servicio y de los componentes.
- Cómo partir el trabajo en tareas y el orden de commits (migración → backend → backoffice → portal → proceso → demo).
- El diseño visual de las marcas de confirmación, dentro del DS y los patrones vigentes.

## 13. Decisiones de César del 2026-12-07 (resueltas)

- Plazos: pedido 48 h antes, vencimiento 24 h antes; el lugar del desistido se libera.
- Cuenta sin activar: no pide confirmación, queda reservado como hoy.
- Segundo pedido 36 h antes a quien no confirmó, y recordatorio del día anterior a quien confirmó.
- Motivo de cancelación: interno.
- Enfoque 1 (columnas en cada tabla).
