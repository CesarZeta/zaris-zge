# Baja de cuenta del vecino y aviso de privacidad (Ley 25.326) — diseño

Fecha: 2026-12-10 · Decisiones de César en la conversación del 2026-12-10 · Estado: diseño, sin implementar.

## 1. Intención

Que ZARIS le permita a cada municipio **cumplir con la Ley 25.326 de Protección de Datos Personales** frente a los
vecinos que usan el portal. La ley le da a la persona cuatro derechos: que le informen para qué se piden sus datos
(art. 6), verlos (arts. 14-15), corregirlos y pedir su supresión (art. 16). El responsable de los datos es el
municipio (art. 2); ZARIS le da la herramienta.

Revisado con César:

- **Ver los datos (acceso): ya cubierto.** El vecino ve en el portal su ficha completa (Configuración → Datos
  personales) y todas sus interacciones (reclamos, turnos, entradas, trámites, emergencias, también las de sus
  empresas). El contenido clínico de Salud no se muestra en el portal; su copia se pide en Salud (Ley 26.529).
- **Corregir los datos (rectificación): ya cubierto.** Teléfono y domicilio los edita él; identidad y correo se
  corrigen en el municipio, y la app ya lo dice.
- **Baja (supresión): falta.** César: es una **baja lógica**. Nada se borra: hay transacciones, trazabilidad y
  auditoría que conservar **al menos diez años** (art. 16 inc. 5 de la ley: la supresión no procede cuando existe
  una obligación de conservar).
- **Informar al pedir los datos: falta.** Ni el registro del portal, ni el alta en ventanilla, ni el correo de
  bienvenida informan nada. Se incluye en este trabajo (César).

Fuente de la ley: texto actualizado en `https://www.argentina.gob.ar/normativa/nacional/ley-25326-64790/actualizacion`
(leído el 2026-12-10; Infoleg estaba caído).

## 2. Objetivos

1. El vecino da de baja su cuenta del portal desde su perfil, en el momento.
2. Un administrador da la baja desde la ficha del vecino, a pedido de él (ventanilla, nota), con motivo.
3. La persona puede volver cuando quiera, siempre con un paso suyo.
4. Después de la baja no se le manda ningún correo ni aviso al celular, salvo el que confirma la baja.
5. Todo vecino ve, antes de dar sus datos, para qué se usan, quién los guarda, qué es obligatorio y qué derechos
   tiene; y puede releerlo en cualquier momento.
6. Cada municipio edita su texto de privacidad, y queda la historia de lo que decía en cada momento.

## 3. Fuera de alcance

- Borrar o anonimizar datos (ni al dar la baja ni pasados los diez años). No hay purga automática.
- Pedidos de acceso o de corrección por fuera de lo que ya existe.
- Casilla «Acepto» en el registro (ver §5.4).
- Baja de cuentas de funcionarios (cuenta ZARIS): no cambia nada.
- Publicar la app en las tiendas.

## 4. Anti-objetivos (fracasaría aunque «funcione»)

- Que algo se borre físicamente.
- Que una persona dada de baja reciba un correo o un aviso al celular por un camino que se olvidó (encuestas,
  recordatorios, trámites…).
- Que la cuenta se reabra sin un paso de la persona (por ejemplo, porque un agente guardó su ficha).
- Que un agente quede sin salida ante una persona dada de baja (mensaje que lo manda a hacer algo que no funciona).
- Que la baja afecte la ficha del padrón, la cuenta ZARIS de un funcionario o las transacciones ya registradas.

## 5. Decisiones

### 5.1 Qué es la baja (César)

- **Baja lógica de la cuenta del portal** (`ciudadano_credencial`). La ficha del padrón (`ciudadanos`) no se toca:
  sigue activa, porque de ella cuelgan las transacciones y, si es funcionario, su cuenta ZARIS (son independientes).
- **La hace el vecino** desde su perfil, confirmando con su clave **[Claude]** (evita que la dé cualquiera con el
  celular abierto), **o un administrador** (nivel 1, incluido el super) desde la ficha, con motivo obligatorio
  (César). El efecto es el mismo.
- **Efecto inmediato:**
  - la cuenta queda inactiva y la sesión del celular se corta (`get_current_ciudadano` ya rechaza una credencial
    inactiva);
  - **turnos y entradas futuros** (estado reservado) se cancelan con causa `vecino` (la que ya existe, mig 149),
    liberando el lugar, por las mismas funciones que usa la cancelación del vecino (ocupación espejo, cupo);
  - **reclamos y trámites** siguen su curso, sin avisos. Un trámite que espera algo de él cae en el plazo de espera
    y el desistimiento que ya existen;
  - **empresas**: su vinculación y su representación quedan como están;
  - **suscripciones de push**: se dan de baja (lógica);
  - **comunicaciones**: `ciudadano_canal_preferido.canal_email` y `canal_push` pasan a `FALSE`;
  - **un último correo** confirma la baja: qué pasó con lo que tenía abierto, que sus registros se conservan por
    obligación legal y cómo volver. Es el único correo posterior, y sale también cuando la da un administrador
    **[Claude]** (si la persona no la pidió, así se entera).
- **Si tenía algo abierto**, antes de confirmar el portal (o la ficha, para el administrador) muestra la lista y lo
  que va a pasar con cada cosa (César: opción B).

### 5.2 Nada se manda a una persona dada de baja

Hoy `canal_email` no lo lee nadie, y al vecino le escriben al menos: `push.py` (confirmación de reclamo, retrabajo),
`tramites/ciclo_vida.py`, `notificaciones.py` (trámites), `encuestas_service.py`, `avisos_turnos.py`
(recordatorios y confirmación). El push ya respeta `canal_push`.

- Un único helper (p. ej. `services/cuenta_vecino.py::acepta_correos(db, id_ciudadano)`) que dice si al vecino se le
  puede escribir: credencial activa y `canal_email` distinto de `FALSE`. Sin credencial (vecino viejo, ficha de
  mostrador) se sigue escribiendo como hoy **[Claude]**: la baja es lo único que lo apaga.
- **Todo envío dirigido a un vecino** pasa por ese helper, y la encuesta se marca como no enviada con su motivo (no
  como error). Un barrido en `tools/` (como `barrido_links_mail.py`) falla si aparece un envío al vecino fuera del
  helper **[Claude]**.
- Los avisos de la bandeja «Alertas» (`registrar_aviso_ciudadano`) se dejan de registrar también **[Claude]**: nadie
  los va a leer, y al volver arrancaría con una bandeja limpia de lo ocurrido durante la baja.
- Lo que va al **correo de la empresa** (no de la persona) no cambia.

### 5.3 Volver (César: opción A)

- La persona vuelve **siempre con un paso suyo**:
  - en el portal, «Ya estoy registrado» (`POST /publico/alta/activar-existente`): le llega el correo de activación
    a la dirección de su ficha y elige una clave nueva;
  - en ventanilla, el agente usa «Reenviar correo de activación» de la ficha (`POST /buc/ciudadanos/{id}/cuenta-vecino`)
    con su conformidad. Cualquier nivel que hoy pueda usar ese botón **[Claude]**: es la vía que ya existe y el que
    completa la reapertura es el vecino al abrir el correo.
- **Reabrir** = la misma fila de credencial vuelve a activa, **sin activar** (clave vacía y token nuevo); la cuenta
  queda en uso cuando el vecino elige la clave (`/publico/auth/activar`). Conserva su número de usuario **[Claude]**.
  `canal_email` y `canal_push` vuelven a `TRUE` al activar (no al pedir el correo) **[Claude]**.
- Reabrir controla que el correo no sea ya el de otra cuenta activa del municipio (mismo criterio que el alta;
  si lo es, no se reabre y se registra).
- **Guardar la ficha no reabre nada** (hoy ya es así: el guardado crea cuenta solo si no hay ninguna fila).
- **Login de una cuenta dada de baja:** con la clave correcta responde un mensaje propio («Tu cuenta está dada de
  baja. Si querés volver, usá “Ya estoy registrado”.»); con clave incorrecta, el 401 genérico de siempre
  **[Claude]**: el mensaje solo se muestra a quien probó ser el dueño. La clave guardada se conserva hasta la
  reapertura solo para esto.
- **Backoffice:** `exigir_cuenta_vecino` con una cuenta dada de baja responde un mensaje propio («El vecino dio de
  baja su cuenta del portal. Para cargarle algo, tiene que volver: reenviale el correo de activación con su
  conformidad.»). Los chips de la ficha (`GET /buc/ciudadanos/{id}/cuentas`, `CuentasChips`) muestran «Dada de baja
  por el vecino / por <administrador>» con fecha y el botón de reenvío. Las emergencias siguen exceptuadas.

### 5.4 Aviso de privacidad (César)

- **Resumen corto** visible antes de enviar los datos en el registro del portal (`/registro`) y en el correo de
  activación (alta en ventanilla y autoregistro); **texto completo** en una página pública «Privacidad» del portal,
  enlazada desde el registro, desde Configuración (perfil), desde el pie de los correos al vecino y desde la
  pantalla de baja.
- **Sin casilla «Acepto»** **[Claude]**: el art. 5 inc. 2 b exime al Estado del consentimiento para sus funciones;
  lo que exige el art. 6 es informar. Una casilla sugeriría que la base es el consentimiento. Si el área legal de un
  municipio la pide, se suma después.
- El texto lo edita **cada municipio** (administrador, en Configuración → Identidad) **[Claude: dónde]**. ZARIS trae
  un **texto modelo** con marcadores (nombre y dirección del municipio) que cubre los cinco puntos del art. 6; el
  área legal del municipio lo revisa. El modelo vive en el municipio modelo y el alta lo copia.
- **Con versiones** (César: opción B): cada guardado crea una versión nueva (resumen, texto completo, fecha, quién);
  la página muestra la vigente con «Actualizado el <fecha>». Las versiones no se editan ni se borran.

### 5.5 Registro histórico de la baja (César: opción A)

- Tabla de movimientos, **append-only**, una fila por baja y por reapertura: vecino, tipo (`baja` | `reapertura`),
  quién (`vecino` | id del administrador), motivo (obligatorio si es administrador), lo que se canceló (ids de turnos
  y reservas), fecha. Ninguna vía la edita ni la borra.
- La credencial guarda además el estado actual para las consultas rápidas (inactiva = dada de baja).

## 6. Enfoques considerados

**Cómo guardar la baja**
- **A (elegido):** credencial inactiva + tabla de movimientos append-only. Las validaciones existentes (sesión,
  registro previo, duplicados de correo) funcionan sin cambios porque ya filtran por `activo`; la tabla da la historia
  completa aunque la persona se vaya y vuelva varias veces.
- B: solo columnas de la última baja en la credencial. Más simple, pero cada reapertura pisa la anterior.
- Descartado: borrar la credencial (César: baja lógica; además, guardar la ficha volvería a crear la cuenta y a
  mandarle correo).

**Dónde vive el texto de privacidad**
- **B (elegido):** tabla con versiones por municipio. Permite mostrar qué decía el aviso en una fecha dada.
- A: dos claves en `configuracion_general`. Más simple, pero se pierde la versión anterior al editar.

## 7. Datos (a confirmar contra la base al implementar, §24)

- Migración **152+** (el número se asigna al aplicar).
- `ciudadano_cuenta_movimiento` (nombre a criterio del builder): `id`, `id_ciudadano` FK, `tipo` CHECK, `origen`
  CHECK (`vecino` | `administrador`), `id_usuario` (NULL si fue el vecino), `motivo`, `detalle_jsonb` (lo cancelado),
  `fecha`, campos §10. Clase `operativo`, grupo `contactos` (el mismo de `ciudadano_credencial` y
  `ciudadano_canal_preferido`, verificado en local el 2026-12-10). RLS + política `barrera_municipio` (patrón 138).
  Sin UPDATE/DELETE en el código.
- Credencial: `baja_en` (TIMESTAMPTZ) para la consulta rápida y los chips **[Claude]**; el resto sale de la tabla de
  movimientos.
- `municipio_privacidad_version`: `id`, `id_municipio`, `resumen` (texto corto), `texto` (completo), `vigente_desde`,
  `id_usuario_alta`, campos §10. Clase `catalogo`, grupo `configuracion` (el vaciado no la toca). El alta copia
  tablas por una lista explícita (`CATALOGOS_COPIABLES` / `CATALOGOS_OBLIGATORIOS` de
  `services/municipios/alta.py`): sumarla como obligatoria, copiando solo la versión vigente del modelo. La vigente =
  la última. Política de barrera. Un municipio sin ninguna versión (no debería pasar tras el alta) muestra el texto
  modelo con sus datos, nunca una página vacía **[Claude]**.
- Endpoint público sin token para leer la vigente del municipio de la dirección (como `identidad-municipio`); en el
  backoffice, leer historial y guardar versión nueva (nivel 1).

## 8. Pantallas

**Portal (`zaris-vecinos`)**
- Configuración (perfil): al pie, «Privacidad» y «Dar de baja mi cuenta».
- Baja: explica qué pasa, lista lo abierto y su destino, pide la clave, confirma. Luego, pantalla final con el
  enlace a «Ya estoy registrado» y la sesión cerrada.
- Registro: el resumen de privacidad arriba del botón final, con enlace a la página completa.
- Página pública «Privacidad» (sin sesión).
- Login: el mensaje de cuenta dada de baja.

**Backoffice**
- Ficha del ciudadano: chip de estado de la cuenta del portal con «dada de baja», botón «Dar de baja la cuenta del
  portal» (solo administrador; ventana con lo abierto y motivo obligatorio) y el reenvío de activación.
- Configuración → Identidad: editor de privacidad (resumen + texto completo), vista previa y lista de versiones.

## 9. Lo que queda al builder

- El nombre exacto de tablas, columnas y endpoints, y su orden de declaración (rutas greedy, §5).
- El inventario completo de envíos al vecino (empezar por los de §5.2 y `grep` de `enviar_mail`) y el barrido.
- El redactado del texto modelo (cinco puntos del art. 6) y de los correos, con acentos (§5 Ortografía).
- Smokes: baja por el vecino y por administrador (efectos, cancelaciones, historial), ningún envío posterior por
  cada vía, reapertura por las dos vías, login con clave buena y mala, `exigir_cuenta_vecino`, guardado de ficha que
  no reabre, versiones de privacidad, barrera con `DB_BARRERA=true` y `false`.
- Contrato nuevo en `docs/contrato_api_publica.md` y actualización de las skills `modulo-app-vecinos` y
  `modulo-usuarios`.

## 10. Ejecución (2026-12-10)

Implementado según el plan `planes/superpowers/plans/2026-12-10-baja-cuenta-privacidad.md`. La revisión final
cambió dos cosas del diseño:
- **La reapertura se concreta cuando la persona elige la clave** (`/publico/auth/activar`), no cuando se pide: el
  pedido («Ya estoy registrado» o el reenvío desde la ficha) solo manda el correo, y la cuenta sigue de baja hasta
  ese momento. Así nadie con solo un DNI le reabre la cuenta a otro.
- **Las sesiones anteriores a la reactivación no reviven** (`iat` en el token del vecino) y la cuenta de baja pasa
  por el mismo bloqueo por intentos que una activa.

### Pendientes menores (diferidos)

- Los permisos de `zaris_app` en las dos tablas nuevas incluyen UPDATE/DELETE (convención de la barrera); el
  «append-only» lo cumple el código, no la base.
- `acepta_correos` responde «sí» si la barrera esconde la fila (sesión sin municipio).
- Con un correo que figura en una cuenta de baja y en otra activa, el ingreso **por correo** del dueño nuevo da 401
  (con el DNI entra).
- `_url_privacidad` arma la dirección recortando el enlace que recibe; conviene pasarle la base del portal.
- El correo de baja usa `href="#"` si el municipio no tiene portal configurado, y da cantidades, no la lista.
- Colores literales en `PrivacidadView` (`#b35c00`, `#fff`).
- `canal_push` no vuelve a TRUE al activar (lo prende `/push/subscribe` cuando el teléfono se suscribe).
- El aviso interno de trámite pendiente dice «se le envió el aviso» aunque la cuenta esté de baja.
- El barrido de correos no ve un `import … as` con otro nombre.
- Una reserva creada en el mismo instante que la baja puede quedar reservada.
- `previa` y `baja` comparten el cupo de rate limit por IP.
- Turnos de hoy ya pasados y todavía «reservado» también se cancelan con la baja.
- El texto modelo dice «[completar: domicilio legal de la Municipalidad]» hasta que cada municipio lo complete.
- (Previo) La vista previa del encabezado en Configuración → Identidad desborda 8 px con la ventana de 600 px.
