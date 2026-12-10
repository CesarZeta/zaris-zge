# ESTADO — zaris-zge (backoffice + backend)

> **Hilo conductor común Cesar ↔ Roy.** Este archivo es la **fuente de verdad compartida y versionada** del estado de avance. Es lo PRIMERO que se lee al retomar y lo que se ACTUALIZA al cerrar cada sesión (regla CLAUDE.md §45). Es un documento **vivo y corto** — foto del estado actual, NO bitácora histórica (esa vive en [`HISTORIAL_MIGRACIONES.md`](HISTORIAL_MIGRACIONES.md) y, para Cesar, en su memoria privada de Claude Code).
>
> **Reglas de mantenimiento:**
> - Actualizar al cerrar sesión (la skill `/cierre-sesion` lo hace antes de tocar la memoria privada).
> - "En curso" y "Pendientes" reflejan lo REAL — si terminás algo, movelo a "Hecho reciente" (y podá lo viejo de ahí: máx ~10 líneas).
> - Convertir fechas relativas a absolutas.
> - Verificar contra git/prod antes de declarar algo hecho (`feedback_verificar_siempre_antes_de_opinar`).
> - La PWA App Vecinos tiene su **propio** `ESTADO.md` en el repo `zaris-vecinos`. Acá va solo backoffice/backend.
> - **Tamaño objetivo: ~12 KB.** Si "Última actualización" o "Hecho reciente" crecen más de eso, se podan (lo viejo ya está en el historial y en los `planes/PLAN_*.md`).

**Última actualización:** 2026-12-10 noche (Cesar). Baja de la cuenta del vecino y aviso de privacidad (Ley 25.326): mig 152 en prod, backend, backoffice y portal publicados.

---

## ❓ Preguntas abiertas para César — se plantean en la PRIMERA respuesta de la próxima sesión

> Regla de César (2026-10-20): al cerrar se anota todo lo abierto; al arrancar se pregunta primero. Lo sensible (seguridad) tiene el detalle en la memoria privada de Cesar, no acá (este archivo es público).

00. **KPI de gestión (publicado el 2026-12-09), sin recorrer con cuentas reales:** `https://zge.zaris.com.ar` → Datos → «KPI de gestión», como administrador y como supervisor. Decisiones de Claude para revisar (`planes/PLAN_KPI_GESTION_DISENO.md`):
   - **b)** La tabla de gestiones muestra KPI + casos; los componentes quedan en las tarjetas y en el CSV (en pantallas angostas no entraban).
   - **c)** Las entradas de un evento cancelado por el municipio cuentan como falla suya (cancelar un evento no cancela sus reservas).
   - **d)** «Evolución» alterna KPI / KPI por fuente, no componentes por mes.
0. **Confirmación de turnos y entradas (en prod desde el 2026-12-09), sin recorrer con cuentas reales:**
   - **a)** Backoffice → Turnos (cancelar con causa, «Confirmó», filtro «Desistido»), Entradas y Vecino 360; portal → Mis turnos / Mis entradas.
01. **Pendientes chicos cerrados el 2026-12-09 (tarde) — decisiones de Claude para revisar:**
   - **a)** Datos → Atención → Eventos: dona nueva «Niveles de satisfacción» de las entradas; para que entre, el histograma pasó a todo el ancho y las dos donas quedaron juntas debajo.
   - **b)** La lectura del QR en la puerta desde la app de agentes **no** controla la gestión del evento (quien controla la entrada puede ser de otra gestión); las tres vías del backoffice sí. Recomendación: dejarla así.
   - **c)** «Atención del día» muestra solo «Confirmado» (no «No requiere», que el día del turno saldría en todas las filas).
1. **Modo escritorio del portal (publicado el 2026-12-06):** que César lo mire en la PC (`https://vecinos.zaris.com.ar`, ancha y por debajo de 900 px) y en el celular. Decisión de Claude: en «Mis emergencias» del teléfono la barra del 911 sigue antes del botón de reportar. La base de conocimiento queda para después (César, 2026-12-07).
2. **Vecino 360 (en prod desde el 2026-12-05), sin recorrer con cuentas reales:** Datos → «Vecino 360» como administrador y supervisor; tilde «Jerárquico» en Usuarios; pedidos de contacto como supervisor; «Interacciones» con un nivel 3. **Sin verificar de antes:** un aviso real de turno y un reporte real con el catálogo nuevo de emergencias. **De César:** teléfonos de «Violencia familiar o de género» (Maestros → Opciones (app del vecino)) · borrar la rama remota `tramites-vecino-fase1`.
02. **Trámites de empresa desde el portal (en prod desde el 2026-12-09; menores corregidos el 2026-12-10), sin recorrer con cuentas reales:** backoffice → Empresas → ficha → «Representantes» (vincular, validar, cambiar tipo, baja); configurador → «Exige representación validada»; portal → inicio (aviso «Le piden algo a <empresa>»), Mis trámites con selector de CUIT y «¿A nombre de quién?». Decisiones de Claude para revisar (spec `planes/superpowers/specs/2026-12-09-tramites-empresa-portal-design.md` → «Pendientes menores»):
   - **a)** «Mi resumen» sigue sumando los trámites de las empresas (como dice el spec) y suma el detalle por empresa: el inicio nombra la empresa del pedido y, si solo hay pedidos de una, «Ver» lleva a ella.
   - **b)** Al Contacto autorizado los avisos de pedido y de plazo de espera le dicen que «lo puede presentar/responder un representante legal o apoderado»; los títulos siguen diciendo «tu trámite».
3. **Bloque del vecino (orden de César, 2026-10-27):** hechos el modo escritorio del portal, las prestaciones del vecino desde la app (también los trámites de empresa, 2026-12-09) y Vecino 360. Falta la **base de conocimiento de ayudas** (canales del vecino y gestión interna; relevamiento inicial del 2026-10-27), que **queda para después** (César, 2026-12-07). Mientras tanto no se tocan manuales.
4. **App de agentes:** aprobada y cerrada (no pedir pruebas).
03. **Lo publicado el 2026-12-10 (tarde), sin mirar en prod con cuentas reales** (verificado navegando en local):
   - **Datos** (`https://zge.zaris.com.ar` → Datos, con la ventana angosta): las tablas que no entran pasan a fichas y las tarjetas de KPIs a 3+3. Decisión de Claude para revisar: fichas en lugar de ocultar columnas (como Vecino 360); recomendación: dejarlo.
   - **Mapa del inicio en modo oscuro** (menú del avatar → «Modo oscuro»).
   - **Portal del vecino con el correo** (`https://vecinos.zaris.com.ar` → «Iniciar sesión» con el correo y la clave). Decisión de Claude: un correo que figura en dos fichas del municipio no entra a ninguna (con el DNI sí); recomendación: dejarlo.
04. **Baja de la cuenta del vecino y aviso de privacidad (Ley 25.326, publicado el 2026-12-10 noche), sin recorrer en prod con cuentas reales** (spec `planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md`):
   - **De César, antes que nada:** completar el domicilio legal en el aviso de San Andrés (`https://zge.zaris.com.ar` → Configuración → Identidad → «Aviso de privacidad»: el texto modelo dice «[completar: domicilio legal de la Municipalidad]», y así lo ve hoy el vecino en `https://vecinos.zaris.com.ar/privacidad`). Que lo revise el área legal.
   - **Recorrido:** portal → Configuración → «Privacidad y cuenta» → «Dar de baja mi cuenta» (con la clave); ingresar de nuevo (dice que está de baja) → «Volver a usar el portal» → correo → clave nueva. Backoffice → ficha del vecino → «Dar de baja la cuenta del portal» (solo administrador, con motivo) y «Reenviar correo de activación»; buscar a ese vecino desde el alta de un reclamo (avisa la baja y ofrece reenviar).
   - **Decisiones de Claude para revisar:** la reapertura se concreta recién cuando la persona elige la clave (con solo un DNI nadie reabre la cuenta de otro); las sesiones de antes de la baja no reviven; la cuenta de baja tiene el mismo bloqueo por intentos; el aviso no lleva casilla «Acepto» (la ley exige informar, no consentir); los menores diferidos están en el registro de ejecución (`.superpowers/sdd/2026-12-10-baja-cuenta-privacidad/progress.md`, local).
5. **Prueba de cierre del multi-municipio: TERMINADA el 2026-12-10** (`planes/PLAN_MULTI_MUNICIPIO_F4_F5.md` → «2026-12-10»). Sin preguntas abiertas; lo único sin verificar sigue siendo un alta real con el clonador nuevo (pide el OK de César porque crea un municipio).

---

## 🔵 En curso

- **IT-01 multi-municipio: completa en prod (F1-F6).** Planes y decisiones en los `PLAN_MULTI_MUNICIPIO*.md`, reglas en CLAUDE.md §1/§3/§10. Quedan los arreglos de la prueba de cierre (pregunta 5) y los menores diferidos.
  - **Para quien trabaje en local (Roy incluido):** sumar a `backend/.env.local` `SEGUNDO_FACTOR_OBLIGATORIO=false` y una `SEGUNDO_FACTOR_CLAVE` de desarrollo (comando en `backend/.env.example`). Sin eso, las cuentas de nivel 0/1 reciben 503 y los smokes que entran con un administrador fallan.
- **App de agentes** publicada en `https://agentes.zaris.com.ar` (color del municipio, instalación desde «Mi perfil»); el vecino instala la suya desde su portal. Detalle en `zaris-agentes/ESTADO.md`.

> **PWA `zaris-vecinos`:** consume todo lo que el backend entregó. Falta backend nuevo: noticias, redes y emergencias en `mi-resumen` ([`docs/contrato_api_publica.md`](docs/contrato_api_publica.md)).

---

## 🟠 Pendientes (backoffice / backend)

**KPI de gestión y agenda**
- La agenda en la app de agentes no se promete.

**Decisiones de negocio pendientes (César)**
- 🟠 **Prueba de cierre — hallazgos que quedan**, con detalle en [`planes/PLAN_MULTI_MUNICIPIO_F4_F5.md`](planes/PLAN_MULTI_MUNICIPIO_F4_F5.md) → «Prueba de cierre — hallazgos»: (6) pantalla para que el super elija municipio, (7) encuestas en «Promociones» de Gmail, (10) tres verificaciones pendientes, (11) menores.
- 🟢 **Contorno — 9 menores de la revisión final (2026-10-28), ninguno rompe:** lista en [`planes/PLAN_CONTORNO_MUNICIPIO.md`](planes/PLAN_CONTORNO_MUNICIPIO.md) → «Menores diferidos» (el más visible: la fecha del origen en UTC).
- 🟡 **Botón de pánico de la PWA:** sin probar con el vecino de prueba (dispara una alerta REAL al COM). Las pruebas de vecino y funcionario están hechas (2026-10-12 y 2026-10-23).
- 🟢 **Alta (2026-10-10):** la clave temporal del funcionario no vence si no la usa; la app de agentes no tiene «olvidé mi contraseña».
- 🟠 **Atención — residuos del plan (§4):** "ocupación vs disponibilidad efectiva" en el BI de atención · etapa 2 de HC (vista admin de `historia_clinica_acceso`, break-the-glass, ficha ampliada) · walk-in de Guardia sin evento de Emergencias.
- 🟠 **Trámites — residuo:** los 4 tipos sin circuito (exención de tasas, permiso de espacio público, arbolado urbano, inscripción profesional) tienen la gestión asignada por criterio de Claude, cambiable desde el builder.
- 🟠 **Config/UX — reunión 2026-07-06** (ClickUp, lista CONFIGURACION y UX): **IT-01** (ver En curso) · **IT-08** botón SOS de la PWA · **IT-07** accesibilidad móvil (PWA) · **IT-09** módulo de Obras (backlog sin alcance).
- 🟠 **IT-01 — menores diferidos de las revisiones finales (F1+F2, F3, F3b, F4+F5):** lista en [`planes/PLAN_MULTI_MUNICIPIO.md`](planes/PLAN_MULTI_MUNICIPIO.md) → «Menores diferidos». Ninguno afecta a San Andrés solo.
- 🟢 **Docs desactualizadas** (2026-10-30): `docs/flujos_operativos_zge.md` (estados de OT, turnos y eventos) y las skills `modulo-encuestas`, `modulo-permisos`, `modulo-usuarios`; revisar al tocar cada módulo. Textos de la PWA que prometen de más: `zaris-vecinos/ESTADO.md`.

**Infra / operativo**
- 🟡 **Barrido visual de modo oscuro** en los módulos React restantes y el mapa del inicio (el contorno de los reclamos casi no se ve): **POSPUESTO por César 2026-09-20**.

**Decisiones cerradas — NO re-proponer**
- **Marketing va en sus propias conversaciones** (César, 2026-11-24): en las de desarrollo no se plantea ni se mezcla.
- **Ayudas: una sola página de base de conocimiento con preguntas, no manuales por módulo** (César, 2026-10-22). No se crean ni actualizan `docs/manual_*.html` mientras tanto (CLAUDE.md §36). Diseño pendiente (pregunta 3).
- **Multi-municipio: UNA base para todos con `id_municipio`** (César, 2026-10-23; decisiones de cada fase en los `PLAN_MULTI_MUNICIPIO*.md`). **Documentos de identidad por país: tema reservado**, lo trae César.
- **Orden por columnas: quedan afuera** las colas operativas, las tablas con orden propio y la configuración (César, 2026-10-22; lista en CLAUDE.md §23).
- **Cron de confirmación = Worker de Cloudflare** `zaris-cron-recordatorios` (2026-12-09; GitHub lo corría una vez por día) · **KPI de un área = promedio de sus gestiones por volumen** (César) · **São Paulo DESCARTADO** (2026-09-26, CLAUDE.md §9) · «la ubicación» de Buscar actualizaciones (PWA) innecesaria · no se rotan `DISPATCHER_TOKEN` ni las claves push · el vecino no cambia su email desde la app · los reclamos **no se agendan**.
- Purgas del historial git HECHAS el 2026-09-20 y el 2026-10-21 (mapas en `docs/commit-map-purga-*.txt`). Roy tiene que re-clonar.
- **Cuentas de administrador sin segundo factor:** la de Roy se habilita cuando César lo indique (no preguntar); la otra cuenta de administrador de César (id 1) queda sin habilitar (César, 2026-10-26).
- **Asignación automática: sin cambios** (César, 2026-10-30); volver a mirarla con un segundo municipio o volumen real.
- **Santa Cruz y Santiago del Estero sin gobiernos locales en Georef: se espera** a que un municipio real lo pida (César, 2026-10-30).
- **Guardia: el motivo de derivación sigue visible en la mesa** (César, 2026-10-26).
- **El super administrador no opera trámites** (César, 2026-11-02): cadena de custodia; solo se corrige el mensaje.
- **Encuestas fijas hasta nuevo aviso** (César, 2026-11-03): todo municipio arranca con las preguntas por defecto, en el formato de dos positivas, la neutra y dos negativas, y no se editan. El alta las copia siempre y el vaciado no las toca. Sin editor por municipio. Completar las ramas de la encuesta estándar sí se hace.
- Fase 3 de roles (mig 92) y la auditoría de seguridad 2026-07 (48/48) COMPLETAS.

---

## ✅ Hecho reciente (últimas sesiones)

- **2026-12-10 (noche):** baja de la cuenta del vecino y aviso de privacidad por municipio con versiones (Ley 25.326, mig 152; `b7ba705` … ). Controles `smoke_baja_cuenta.py` (67) y `smoke_privacidad.py` (12) y barrido `tools/barrido_correos_vecino.py`.
- **2026-12-10 (tarde):** Datos sin desborde a lo ancho (tablas → fichas, tarjetas de KPIs 3+3, grillas sin mínimo fijo) · prueba de cierre del multi-municipio TERMINADA (inactividad compartida entre pestañas, vaciado que protegía de más, vaciar Operativo reinicia la numeración) · mapa del inicio en modo oscuro y sin caerse con el mapa casi sin tamaño · el vecino entra y recupera la clave con su correo (`4c97274` … `fe3c8ae`, `zaris-vecinos` `149990d`).
- **2026-12-09/10:** trámites de empresa desde el portal y sus menores (migs 150/151), KPI de gestión, confirmación de turnos y entradas (migs 149), cron en un Worker de Cloudflare.

> Lo anterior: `HISTORIAL_MIGRACIONES.md` y las skills de cada módulo.

---

## 🔗 Mapa de fuentes de verdad (para no buscar a ciegas)

| Querés saber… | Mirá… |
|---|---|
| Reglas de cómo se trabaja (mandatorias, transversales) | [`CLAUDE.md`](CLAUDE.md) |
| Detalle de UN módulo (tablas/endpoints/FSM/quirks) | la skill `.claude/skills/modulo-<nombre>/` — carga sola al tocar ese módulo (ver `planes/PLAN_REFACTOR_SKILLS.md`) |
| Estado de avance / pendientes HOY (backoffice) | **este archivo** |
| Estado de avance / pendientes HOY (PWA) | `zaris-vecinos/ESTADO.md` |
| Roadmap detallado de la App Vecinos | [`planes/PLAN_APP_VECINOS.md`](planes/PLAN_APP_VECINOS.md) |
| Roadmap detallado de Emergencias | [`planes/PLAN_MODULO_EMERGENCIAS.md`](planes/PLAN_MODULO_EMERGENCIAS.md) |
| Roadmap de Atención por ubicación (Turnos, colero, Guardia, historia clínica, BI) + decisiones por fase | [`planes/PLAN_MODULO_ATENCION.md`](planes/PLAN_MODULO_ATENCION.md) |
| Auditoría de reclamos posterior al cierre (decisiones de César + fases) | [`planes/PLAN_AUDITORIA_RECLAMOS.md`](planes/PLAN_AUDITORIA_RECLAMOS.md) |
| Multi-municipio y super administrador (IT-01: decisiones de César + fases) | [`planes/PLAN_MULTI_MUNICIPIO.md`](planes/PLAN_MULTI_MUNICIPIO.md) |
| Versionado y «Acerca de» | [`planes/PLAN_VERSIONADO.md`](planes/PLAN_VERSIONADO.md) |
| Qué migración hace qué / cuándo se aplicó | [`HISTORIAL_MIGRACIONES.md`](HISTORIAL_MIGRACIONES.md) |
| Contrato de la API pública que consume la PWA | [`docs/contrato_api_publica.md`](docs/contrato_api_publica.md) |
| Cómo arrancar local / colaborar | [`ONBOARDING.md`](ONBOARDING.md) · [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| Quirks/patrones/decisiones (foto de las memorias) | [`docs/memoria-proyecto/`](docs/memoria-proyecto) |
