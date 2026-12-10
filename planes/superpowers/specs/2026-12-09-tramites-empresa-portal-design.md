# Trámites de empresa desde el portal del vecino — diseño

Fecha: 2026-12-09. Estado: **hecho y en producción el 2026-12-09** (aprobado por César ese día; revisado por un lector externo antes de la aprobación y por un revisor de código al final). Segunda etapa de
[`2026-11-21-tramites-vecino-design.md`](2026-11-21-tramites-vecino-design.md) (la primera, trámites a nombre propio, está en prod).

## 1. Intención

Último punto pendiente del «bloque del vecino» (César, 2026-10-27: «todas las prestaciones del vecino»; la base de
conocimiento quedó para después el 2026-12-07). Que **quien representa a una empresa pueda iniciar, seguir y responder
los trámites de esa empresa desde el portal**, sin ir a la ventanilla, con el mismo circuito que ya usa el vecino para
los suyos.

Hoy (verificado en prod el 2026-12-09):
- San Andrés tiene 8 tipos con `empresa` en `iniciadores_permitidos`: 5 solo de empresa (Habilitación comercial, Cambio
  de domicilio comercial, Transferencia de habilitación comercial, Instalación de cartel publicitario, Solicitud de
  inspección bromatológica; los 5 con `ofrecer_al_vecino = false`) y 3 mixtos (Permiso de uso de espacio público,
  Recurso administrativo, Solicitud de exención de tasas; ofrecidos al vecino solo a nombre propio).
- 372 trámites de empresa de 64 empresas, todos cargados en la ventanilla. `tramite` ya tiene `id_empresa_iniciadora`
  e `id_ciudadano_representante`; `tipo_tramite.permite_representante` gobierna el representante en el backoffice.
- La empresa no tiene cuenta propia: el vecino la registra en «Mis empresas» (`POST /publico/alta/empresa`, 409 si el
  CUIT ya existe: «acercate al municipio para que te vinculen»), y queda una fila en `ciudadano_empresa` con su
  `tipo_representacion` (global: Representante Legal, Apoderado Especial, Contacto Autorizado). El tipo lo **elige el
  propio vecino** al registrar la empresa.
- **En el backoffice no se puede gestionar la vinculación:** la ficha de la empresa (`empresas/views/FormView.tsx`) pide
  el representante solo en el alta; no hay lista de representantes, ni vincular a una persona con una empresa existente,
  ni cambiar el tipo, ni dar de baja. `POST /buc/ciudadano-empresa` existe pero ninguna pantalla lo usa.
- De 561 empresas activas, 1 tiene una vinculación, y es Contacto Autorizado: **hoy nadie puede actuar por ninguna
  empresa.** Ninguna tiene `empresa_credencial` verificada.
- El vecino ve en el portal solo los documentos que subió él (`id_ciudadano_subio`); los 6 documentos de los trámites de
  empresa de prod los subieron agentes.
- El Historial del portal (Vecino 360) ya acepta `?empresa=<id>`: valida la representación (`ciudadano_empresa` activa)
  y responde 404 si no la hay.
- Los avisos del ciclo de vida de un trámite de empresa hoy van por mail a `empresas.email`
  (`ciclo_vida._datos_para_vecino`); los pedidos al iniciador (`services/tramites/pedidos.py`) solo existen para
  iniciador ciudadano (422 para empresa).

## 2. Objetivos, no-objetivos, anti-objetivos

**Objetivos**
1. Un vecino que actúa por una empresa inicia, a nombre de ella, cualquier tipo ofrecido que admita empresa.
2. Quien está vinculado a la empresa ve todos sus trámites (también los de ventanilla), con el mismo detalle que los
   suyos.
3. Quien actúa por la empresa sube los documentos del paso y responde los pedidos del municipio.
4. El municipio puede «Pedir al iniciador» también en trámites de empresa, y validar la representación de una persona.

**No-objetivos**
- Reclamos, turnos o entradas a nombre de una empresa (descartado el «modo empresa» del portal, enfoque C).
- Que el vecino desista, cancele o edite un trámite ya iniciado (igual que la primera etapa).
- Verificar el correo de la empresa o crearle cuenta propia (decisión de César, ver §3).
- Cambiar la regla de la ventanilla (registro previo F2: con representante, el representante necesita cuenta; sin
  representante, no se pide cuenta a nadie). No se reabre.

**Anti-objetivos (aunque funcione, sería un fracaso si…)**
- Un vecino ve o toca trámites de una empresa que no representa, o una que representaba y le dieron de baja.
- Un Contacto autorizado inicia, sube o responde algo.
- Un tipo que exige representación validada se inicia con una representación sin validar.
- El municipio pide algo a una empresa y ningún representante se entera.
- Los avisos que hoy llegan a la casilla de las empresas de ventanilla dejan de llegar.

## 3. Decisiones de César (2026-12-09)

1. **Quién actúa:** solo **Representante legal** y **Apoderado especial** inician, suben documentos y responden. El
   **Contacto autorizado** ve los trámites de la empresa pero no actúa.
2. **Representación validada, por tipo:** casilla «Exige representación validada en el municipio» en el configurador del
   tipo, igual que la identidad validada del vecino (decisión del 2026-11-21).
3. **Correo de la empresa:** no se exige verificado. Los avisos van a las cuentas de los representantes; la casilla de
   la empresa recibe copia.
4. **Enfoque A** (§4).
5. Aprobó las propuestas de Claude de la playback (inicio «¿A nombre de quién?», todos los trámites de la empresa
   visibles, avisos a todos los vinculados, validación como la de identidad, baja de vinculación corta el acceso).
6. **Entra la gestión de representantes en el backoffice** (§5.0), como primera fase: sin ella nadie puede actuar.
7. **Documentos:** el representante ve, como el vecino, solo los que subió algún representante desde el portal. Los
   trámites de ventanilla se ven sin documentos. Abrir los documentos de ventanilla es otra decisión, para vecino y
   empresa a la vez.
8. **Correo de la empresa:** sigue recibiendo los avisos como hoy (verificado o no); las cuentas de los representantes
   se suman. Reemplaza el «copia si está verificada» del punto 3.

## 4. Enfoques considerados

- **A. Los mismos endpoints de `/publico/tramites` con la empresa como parámetro opcional** — **elegido por César.** Un
  control único resuelve el titular (el vecino o una empresa que representa) y el rol (actúa / solo ve). Sigue el
  precedente del Historial (`?empresa=`). Riesgo: que una ruta no pase por el control; se cubre con un smoke que recorre
  todas las rutas con una empresa ajena.
- **B. Rutas propias `/publico/empresas/{id}/tramites/...`.** La empresa explícita en cada ruta, pero duplica casi todo
  `publico_tramites.py` y las dos copias divergen. Descartado.
- **C. «Modo empresa» en todo el portal** (reclamos, turnos, trámites cambian de titular). Más grande y nadie lo pidió.
  Descartado.

## 5. Diseño

### 5.0 Representantes de la empresa (backoffice)
- Ficha de la empresa (Empresas): sección «Representantes» con la lista de vinculaciones activas (persona, tipo de
  representación, si tiene cuenta del portal, estado de la validación) y las acciones:
  - **Vincular** a una persona existente (`CiudadanoSearch` con `exigirCuenta`, que permite completar la ficha y la
    cuenta en la misma ventana) con un tipo de representación.
  - **Cambiar el tipo:** da de baja la vinculación vieja y crea una nueva (el único de la tabla incluye el tipo). La
    validación de la vieja cae con ella.
  - **Dar de baja** la vinculación (`activo = false`, nunca DELETE): la persona deja de ver y de actuar.
  - **Validar / revocar la representación** (§5.2).
- Endpoints nuevos en `buc.py`: listar las vinculaciones de una empresa, cambiar el tipo y dar de baja; el alta usa el
  `POST /buc/ciudadano-empresa` que ya existe (revisarlo: municipio, duplicados, guard `ESCRITURA_PADRON`). Todos con
  `ESCRITURA_PADRON` y el municipio de la request.
- Una persona no puede tener dos vinculaciones activas con la misma empresa: vincular a quien ya está vinculado responde
  409 «Ya está vinculada a esta empresa: cambiale el tipo de representación». *(Decisión de Claude.)*
- La ficha del ciudadano (`EmpresaVinculadaPanel`) muestra sus empresas con el tipo y el estado de la validación, sin
  acciones.

### 5.1 Quién actúa y quién ve (migración)
- Columna `tipo_representacion.puede_actuar BOOLEAN NOT NULL DEFAULT FALSE` (tabla `global`). La migración la prende
  **por nombre** en «Representante Legal» y «Apoderado Especial»; el código lee solo la columna (regla de CLAUDE.md §21:
  sembrar por nombre, leer por columna). Fail-closed: un tipo de representación nuevo no actúa hasta que lo marcan.
  *(Decisión de Claude: columna, no lista de nombres en el código.)*
- Una sola función de servicio (p. ej. `services/tramites/titular.py::resolver_titular`) recibe el `id_ciudadano` del
  token, el municipio y el `empresa` opcional, y devuelve el titular (`ciudadano` o `empresa` + id), el rol (`actua` /
  `ve`) y, si el tipo lo exige, si la representación está validada. Empresa no vinculada, vinculación inactiva o empresa
  de otro municipio → **404** igual que lo inexistente. **Toda ruta de `/publico/tramites` pasa por ella**; las que
  escriben exigen `actua` (403 «Tu representación no te permite actuar en nombre de esta empresa.» para el Contacto
  autorizado). *(Decisión de Claude: 403 y no 404 para el Contacto autorizado, porque sí ve el trámite.)*
- Sin `empresa`, todo se comporta exactamente como hoy (trámites a nombre propio).

### 5.2 Representación validada
- Tabla nueva `ciudadano_empresa_validacion` (append-only, mismo modelo que `ciudadano_identidad_validacion`), atada a
  **la fila de vinculación** (no al par persona–empresa): `id_ciudadano_empresa` (FK compuesta), `id_agente`, `fecha`, `documento_presentado` (texto corto: «Estatuto», «Poder»),
  `observacion`, `activo`, `motivo_revocacion`, `id_agente_revoca`, `fecha_revocacion`, campos §10. Clase `operativo`,
  grupo `contactos` (como la de identidad), política `barrera_municipio`, RLS.
- Valida un agente de nivel ≤ 3 con agente vinculado; revoca nivel ≤ 2 con motivo. La representación está validada si
  hay una fila activa **y** la vinculación sigue activa. *(Decisiones de Claude, espejo de la identidad.)*
- Como cambiar el tipo crea una vinculación nueva (§5.0), la validación no pasa a la nueva: lo validado era otro rol.
  *(Decisión de Claude.)*
- `tipo_tramite.exige_representacion_validada BOOLEAN NOT NULL DEFAULT FALSE` + casilla en el configurador, visible solo
  si `iniciadores_permitidos` incluye `empresa`. La migración no la prende en ningún tipo: lo decide cada gestión.
- Un tipo que la exige: se lista igual con `puede_iniciar=false` y el texto «Para iniciar este trámite a nombre de la
  empresa, tu representación tiene que estar validada en el municipio. Acercate con el estatuto o el poder.»; el alta,
  la subida de documentos y la respuesta a pedidos responden 422 con ese texto. *(Decisión de Claude: la exigencia vale
  para toda acción, no solo para iniciar.)*
- `exige_identidad_validada` sigue valiendo para la persona que actúa, también cuando actúa por una empresa.

### 5.3 Qué tipos se ofrecen
- Se ofrece a nombre de una empresa si cumple lo de hoy (activo, versión publicada, `ofrecer_al_vecino`, gestión activa,
  sin campos internos) **y** `empresa` está en `iniciadores_permitidos`. A nombre propio, lo de hoy con `ciudadano`.
- La migración prende `ofrecer_al_vecino`, **por código**, en los 5 tipos solo de empresa de San Andrés y en los que
  existan de esa lista en el modelo. Los 3 mixtos ya están prendidos.
- `GET /publico/tramites/tipos?empresa=<id>` devuelve los ofrecidos para esa empresa; sin `empresa`, los de hoy. La app
  muestra los solo de empresa únicamente si el vecino representa alguna.

### 5.4 Iniciar
- `POST /publico/tramites` acepta `empresa` (en el multipart). Con empresa: `iniciador_tipo='empresa'`,
  `id_empresa_iniciadora`, `id_ciudadano_representante` = el del token (siempre, aunque `permite_representante` esté
  apagado: ese flag gobierna la opción del backoffice), movimientos con `id_ciudadano_actor` = el del token. El resto,
  igual que hoy (atómico, documentos del alta, numerador, notificación a la bandeja). *(Decisión de Claude sobre
  `permite_representante`: hoy `resolver_iniciador` responde 400 si el tipo lo tiene apagado; la vía del portal no pasa
  por esa validación. Todos los tipos de empresa de prod lo tienen prendido.)*
- `alta.motivos_fuera_del_portal` (lo que el configurador explica cuando un tipo no se ofrece) deja de decir «no admite
  iniciador ciudadano» para los tipos que admiten empresa.
- La app, en un tipo mixto, pregunta primero «¿A nombre de quién?» (vos / cada empresa en la que actúa); en un tipo solo
  de empresa, la empresa (directo si hay una sola).

### 5.5 Ver
- `GET /publico/tramites?empresa=<id>`: **todos** los trámites con `id_empresa_iniciadora = <id>` del municipio, se
  hayan iniciado en la ventanilla o en el portal. Sin `empresa`, los de hoy (solo `id_ciudadano_iniciador`; los de sus
  empresas no se mezclan).
- Detalle, historial y documentos: mismas reglas que para el vecino (lista cerrada de movimientos, nada interno). En
  «sus documentos» entran **solo los que subió algún representante desde el portal** (`id_ciudadano_subio` de alguien
  vinculado a la empresa al momento de subirlo); lo que subió un agente no se muestra (decisión de César, §3.7).
- El historial muestra quién actuó solo como «la empresa» o el nombre del representante: **el nombre del representante**,
  porque los demás vinculados necesitan saber quién respondió. *(Decisión de Claude.)*
- `GET /publico/portal/mi-resumen`: la tarjeta «Trámites» suma los de las empresas en las que el vecino actúa
  (vigentes y pedidos abiertos), para que un pedido a la empresa se vea en el inicio. *(Decisión de Claude.)*
- La app: «Mis trámites» con el selector de CUIT (el mismo componente del Historial) cuando el vecino tiene empresas.
  El Contacto autorizado ve los botones de acción ocultos y la leyenda «Solo lectura: tu representación no te permite
  actuar.».

### 5.6 Pedidos del municipio
- `crear_pedido` admite iniciador `empresa`: exige que haya **alguien que pueda responderlo**, es decir, al menos un
  vinculado que actúa, con cuenta de vecino y, si el tipo exige representación validada, con la representación validada;
  si no, 422 «Nadie puede responder este pedido en nombre de la empresa: revisá sus representantes en la ficha de la
  empresa». El botón del backoffice pasa a «Pedir al iniciador». *(Decisión de Claude: sin esa regla el pedido saldría,
  nadie podría responder y el trámite terminaría desistido.)*
- Responde cualquiera que actúe (con la representación validada si el tipo la exige). El pedido guarda quién respondió.
- Desistimiento por pedido: igual que hoy (mismo reloj, mismos escalones).

### 5.7 Avisos
- Trámite de empresa: aviso en la bandeja de la app, push y mail a **cada vinculado activo con cuenta activada**
  (incluido el Contacto autorizado), con link `/tramites/{id}?empresa=<id>`. **Además, el mail a `empresas.email` sigue
  saliendo como hoy** (verificada o no; decisión de César, §3.8), sin tocar la rama de empresa de
  `ciclo_vida._avisar_vecino`, `notificar_inicio_a_iniciador` y `notificar_estado_final_a_iniciador`.
- Aplica a todos los avisos de trámites (inicio, cambio de estado, pendiente, pedido nuevo y cancelado, desistimiento),
  vengan del portal o de la ventanilla.
- **Encuesta de satisfacción** al terminar un trámite de empresa: al representante que figura en el trámite
  (`id_ciudadano_representante`), con las mismas reglas que la del vecino (cuenta, anti-fatiga); sin representante, no
  sale. Hoy `al_terminar` la crea solo para iniciador ciudadano. *(Decisión de Claude.)*

### 5.8 Backoffice
- Configurador de tipos: casilla «Exige representación validada en el municipio» (§5.2).
- Validar y revocar viven en la sección «Representantes» de la ficha de la empresa (§5.0), donde están el estatuto y
  los poderes. *(Decisión de Claude.)*
- Detalle del trámite: «Iniciado por» muestra la empresa y el representante; el panel de pedidos y los chips de las
  bandejas funcionan igual para empresa.

### 5.9 Restricciones
- IT-01: municipio del token del vecino; tabla nueva clasificada y con barrera; FK compuestas; migraciones desde la
  **150**, en local y prod (la columna que el código lee va a prod antes del push).
- Backend primero, verificado en `/openapi.json` de prod; recién después la PWA (CLAUDE.md §9). La app manda `empresa`
  solo cuando el backend ya lo acepta (un backend viejo ignoraría el campo y crearía el trámite a nombre del vecino:
  verificar el schema antes de publicar la app).
- Actualizar `docs/contrato_api_publica.md`.
- Toda vía nueva que escriba a nombre de un vecino sigue pasando por `exigir_cuenta_vecino` donde corresponda.

## 6. Fases
0. **Representantes en el backoffice** (§5.0, sin validar todavía): endpoints y sección de la ficha de la empresa. Sirve
   sola: el municipio ya puede ordenar quién representa a cada empresa.
1. **Backend:** migración (columnas, tabla, clasificación, barrera, siembra por nombre y por código), `resolver_titular`
   en todas las rutas, pedidos, avisos y encuesta para empresa, contrato y smokes (con y sin `DB_BARRERA`). Deploy y
   verificación en prod.
2. **Backoffice:** casilla del configurador, validar/revocar en «Representantes», estado en la ficha del ciudadano,
   «Pedir al iniciador» e «Iniciado por».
3. **App (`zaris-vecinos`):** «¿A nombre de quién?», selector de CUIT en «Mis trámites», solo lectura para el Contacto
   autorizado, avisos con la empresa. Verificación navegando en prod.

## 7. Queda para el builder
Nombres finales; cómo integrar `resolver_titular` en cada handler; cómo se arma la lista de destinatarios de los avisos;
diseño visual dentro del estilo existente; orden interno de tareas. Smokes, como mínimo: empresa ajena en cada ruta
(404), Contacto autorizado que intenta iniciar, subir y responder (403), tipo que exige representación sin validar
(422 sin crear nada), validación revocada y vinculación dada de baja (pierde acceso), cambio de tipo (la validación no
pasa), pedido a empresa sin nadie que pueda responder (422), documentos subidos por un agente que no se muestran,
vincular dos veces a la misma persona (409), trámite a nombre propio sin cambios, y las dos variantes de la barrera.

## Pendientes menores (revisión final, 2026-12-09) — corregidos el 2026-12-10

Detectados en la revisión de cierre y corregidos al día siguiente (mig 151, smokes `smoke_tramites_empresa.py` [17]-[22] y
`smoke_representantes_empresa.py` [8]-[9]; la PWA verificada en el navegador). Cómo quedó cada uno:

- La 150b prendía `ofrecer_al_vecino` en todos los municipios: el archivo ahora se limita a San Andrés y al modelo (en prod el efecto había sido ése); en local se volvió atrás en los demás.
- Dos altas en paralelo: índice `uq_ciudadano_empresa_activa` (mig 151) y 409.
- Ya vinculado y sin cuenta: ahora 409 (se mira la vinculación antes que la cuenta).
- «Mi resumen»: solo empresas activas, y `tramites.empresas` con el detalle; el inicio dice de qué empresa es cada pedido y, si solo hay pedidos de una empresa, «Ver» lleva a esa empresa.
- Mails repetidos: un solo mail por correo, sin distinguir mayúsculas.
- Aviso de pedido al Contacto autorizado: dice que puede responderlo un representante legal o apoderado (pedido nuevo y los tres avisos del timer).
  Lo mismo se corrigió en los tres avisos del plazo de espera del iniciador («necesitamos que completes lo solicitado»),
  que tenían el mismo problema y no estaban en la lista.
- Mail de estado final: nombre, mensaje, tipo, estado y número escapados.
- PWA con `?empresa=` donde no actúa y sin otras: vuelve a «a mi nombre».
- Smokes: casos nuevos de la vinculación vieja validada con Contacto activo y de iniciar, subir y responder después de la baja (404 sin escribir).
