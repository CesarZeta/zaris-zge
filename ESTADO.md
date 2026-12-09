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

**Última actualización:** 2026-12-09 (Cesar). **Tablero «KPI de gestión» en Datos** (`/bi/kpi`, sin migración; diseño y plan en `planes/PLAN_KPI_GESTION*.md`) y arreglo de las encuestas de turnos demo que el cron diario dejaba sin crear desde el 21/10. Antes, ese mismo día: confirmación de turnos y entradas en producción.

---

## ❓ Preguntas abiertas para César — se plantean en la PRIMERA respuesta de la próxima sesión

> Regla de César (2026-10-20): al cerrar se anota todo lo abierto; al arrancar se pregunta primero. Lo sensible (seguridad) tiene el detalle en la memoria privada de Cesar, no acá (este archivo es público).

00. **KPI de gestión: publicado el 2026-12-09, sin recorrer con cuentas reales.** `https://zge.zaris.com.ar` → Datos → «KPI de gestión». Decisiones de Claude para revisar (detalle en `planes/PLAN_KPI_GESTION_DISENO.md`):
   - **a)** El KPI de un área o del municipio junta los casos de todas sus gestiones (como el score de los Ejecutivos), no promedia la tabla. Con encuestas escasas, una sola respuesta pesa mucho. Alternativa: promedio de las gestiones según su volumen.
   - **b)** La tabla de gestiones muestra el KPI de cada familia con sus casos; los componentes (satisfacción, cierre, plazo…) quedan en las tarjetas del resumen y en el CSV, porque en pantallas angostas no entraban.
   - **c)** Las entradas de un evento que el municipio canceló cuentan como falla del municipio (cancelar un evento no cancela sus reservas).
   - **d)** En «Evolución», el selector muestra el KPI de cada fuente, no los componentes por mes.
0. **Confirmación de turnos y entradas: en producción desde el 2026-12-09, sin recorrer con cuentas reales.** Para César:
   - **a) Recorrido en prod:** backoffice `https://zge.zaris.com.ar` → Turnos (cancelar eligiendo la causa, «Confirmó», filtro «Desistido»), Entradas (modal de reservas) y Vecino 360; portal `https://vecinos.zaris.com.ar` → Mis turnos / Mis entradas. Recomendación: recorrerlo.
   - **b) PWA vieja ya instalada:** el link del correo muestra «No encontramos esta página» hasta tocar «Actualizar». Recomendación: que la página 404 del portal se actualice sola cuando hay una versión nueva esperando (cambio chico en `zaris-vecinos`).
   - **d) Sin verificar:** que el cron «Confirmación y recordatorio» corra solo cada 30 min. El horario nuevo llegó a `main` el 9/12 a las 15:05 (hora argentina) y hasta las 16:30 no había corrido ninguna vez por horario (solo el disparo a mano de las 15:10, OK). Si sigue sin correr, mirar en GitHub → Actions si el workflow quedó desactivado.
   - **c) Planes y specs de `docs/superpowers/`** se publican en zge.zaris.com.ar y la regla nueva dice que los planes van en `planes/`. ¿Se mueven todos? Recomendación: moverlos a `planes/superpowers/` en una sesión aparte.
1. **Modo escritorio del portal: publicado el 2026-12-06** (`zaris-vecinos` `9974404`). César lo mira en la PC (`https://vecinos.zaris.com.ar`, ventana ancha y achicándola por debajo de 900 px) y en el celular (igual que antes, salvo el botón «Nuevo» de reclamos y trámites debajo del título). Decisión de Claude a revisar: en «Mis emergencias» del teléfono la barra del 911 sigue antes del botón de reportar. Desde el 2026-12-07 los conteos largos de la tarjeta del teléfono bajan de línea en vez de cortarse. **La base de conocimiento queda para después** (César, 2026-12-07).
2. **Vecino 360: todas las fases en producción (2026-12-05).** Spec: [`docs/superpowers/specs/2026-11-24-vecino-360-design.md`](docs/superpowers/specs/2026-11-24-vecino-360-design.md) (§8.1b quién ve Datos y Encuestas; §8.2 el tablero).
   - **Sin recorrer en prod con cuentas reales:** Datos → «Vecino 360» y los otros tableros como administrador y como supervisor («solo tu gestión»); el tilde «Jerárquico» en Usuarios (Encuestas aparece al volver a ingresar); los pedidos de contacto como supervisor; la pestaña «Interacciones» con un nivel 3; el selector de empresas del portal (el vecino demo no representa ninguna).
   - **Sin verificar en prod (de antes):** un aviso real de turno (César: sacar un turno con su cuenta y mirar «Alertas» y el correo); un reporte real con el catálogo nuevo de emergencias.
   - **De César:** teléfonos de «Violencia familiar o de género» (Maestros → Opciones (app del vecino) → Texto de ayuda) · borrar la rama remota `tramites-vecino-fase1`.
3. **Bloque del vecino (orden de César, 2026-10-27):** hechos el modo escritorio del portal, las prestaciones del vecino desde la app (quedan los trámites de empresa, segunda etapa del spec) y Vecino 360. Falta la **base de conocimiento de ayudas** (canales del vecino y gestión interna; relevamiento inicial del 2026-10-27), que **queda para después** (César, 2026-12-07). Mientras tanto no se tocan manuales.
4. **App de agentes: circuito aprobado por César el 2026-11-23, cerrado** ([`planes/PLAN_APP_AGENTES_RECLAMOS_ENTRADAS.md`](planes/PLAN_APP_AGENTES_RECLAMOS_ENTRADAS.md)); no pedir más pruebas, lo cubre `smoke_agentes_app.py`. REL-SAN-2026-000001 queda sin asignar («Calles y veredas» asigna a mano y no tiene agentes de nivel Gestión). Para otra sesión (César, 2026-10-23): ¿app del vecino con email además de DNI? · mapa del inicio en oscuro · el mapa del inicio tira «Attempted to load an infinite number of tiles» si el iframe arranca casi sin tamaño (visto en local con el navegador angosto, 2026-12-05).
5. **Arreglos que dejó la prueba de cierre:** quedan menores del 10 y 11 (el 9, hecho el 2026-11-24), en `planes/PLAN_MULTI_MUNICIPIO_F4_F5.md` → «Prueba de cierre — hallazgos» → «2026-11-19».

---

## 🔵 En curso

- **IT-01 multi-municipio: completa en prod (F1-F6).** Planes y decisiones en los `PLAN_MULTI_MUNICIPIO*.md`, reglas en CLAUDE.md §1/§3/§10. Quedan los arreglos de la prueba de cierre (pregunta 5) y los menores diferidos.
  - **Para quien trabaje en local (Roy incluido):** sumar a `backend/.env.local` `SEGUNDO_FACTOR_OBLIGATORIO=false` y una `SEGUNDO_FACTOR_CLAVE` de desarrollo (comando en `backend/.env.example`). Sin eso, las cuentas de nivel 0/1 reciben 503 y los smokes que entran con un administrador fallan.
- **App de agentes** publicada en `https://agentes.zaris.com.ar` (color del municipio, instalación desde «Mi perfil»); el vecino instala la suya desde su portal. Detalle en `zaris-agentes/ESTADO.md`.

> **PWA `zaris-vecinos`:** consume todo lo que el backend entregó. Falta backend nuevo: noticias, redes, emergencias en `mi-resumen` y baja de cuenta ([`docs/contrato_api_publica.md`](docs/contrato_api_publica.md)).

---

## 🟠 Pendientes (backoffice / backend)

**Aprobado por César el 2026-11-23, sin empezar**
- 🟢 **KPI de gestión — menores diferidos de la revisión final (2026-12-09):** el catálogo de gestiones dadas de baja usa otra regla que los conteos (puede faltar una en el selector) · `/resumen` y `/gestiones` cuentan dos veces (actual y anterior) · el smoke no cuadra `ant` ni `/evolucion` · la satisfacción de entradas todavía no tiene su propia vista en Datos (sí entra en el KPI).
- La agenda en la app de agentes no se promete.

**Decisiones de negocio pendientes (César)**
- 🟠 **Prueba de cierre — hallazgos que quedan**, con detalle en [`planes/PLAN_MULTI_MUNICIPIO_F4_F5.md`](planes/PLAN_MULTI_MUNICIPIO_F4_F5.md) → «Prueba de cierre — hallazgos»: (6) pantalla para que el super elija municipio, (7) encuestas en «Promociones» de Gmail, (10) tres verificaciones pendientes, (11) menores.
- 🟢 **Contorno — 9 menores de la revisión final (2026-10-28), ninguno rompe:** lista en [`planes/PLAN_CONTORNO_MUNICIPIO.md`](planes/PLAN_CONTORNO_MUNICIPIO.md) → «Menores diferidos» (el más visible: la fecha del origen en UTC).
- 🟡 **Botón de pánico de la PWA:** sin probar con el vecino de prueba (dispara una alerta REAL al COM). Las pruebas de vecino y funcionario están hechas (2026-10-12 y 2026-10-23).
- 🟢 **Alta (2026-10-10):** la clave temporal del funcionario no vence si no la usa; la app de agentes no tiene «olvidé mi contraseña».
- 🟠 **Atención — residuos del plan (§4):** "ocupación vs disponibilidad efectiva" en el BI de atención · etapa 2 de HC (vista admin de `historia_clinica_acceso`, break-the-glass, ficha ampliada) · walk-in de Guardia sin evento de Emergencias.
- 🟠 **Trámites — residuo:** los 4 tipos sin circuito (exención de tasas, permiso de espacio público, arbolado urbano, inscripción profesional) tienen la gestión asignada por criterio de Claude, cambiable desde el builder.
- 🟠 **Config/UX — reunión 2026-07-06** (ClickUp, lista CONFIGURACION y UX): **IT-01** (ver En curso) · **IT-08** botón SOS de la PWA · **IT-07** accesibilidad móvil (PWA) · **IT-09** módulo de Obras (backlog sin alcance).
- 🟢 **Baja de cuenta del vecino:** sin endpoint ni definición; obligatoria si la app va a las stores.
- 🟠 **IT-01 — menores diferidos de las revisiones finales (F1+F2, F3, F3b, F4+F5):** lista en [`planes/PLAN_MULTI_MUNICIPIO.md`](planes/PLAN_MULTI_MUNICIPIO.md) → «Menores diferidos». Ninguno afecta a San Andrés solo.
- 🟢 **Menores de la confirmación de turnos (2026-12-09):** smokes frágiles con datos locales (`smoke_confirmacion_turnos.py` «portal < 48 h», `smoke_publico_turnos.py` límite de 5 reservas/min; `smoke_interacciones.py` «salud: enmascarado» ya fallaba) · `/asistio`, `acreditar-qr` y crear reserva sin guard de gestión (previo) · `_turno_publico_out` sin uso · «Atención del día» sin marca de confirmación · eventos suspendidos siguen «Reservada» en Mis entradas.
- 🟢 **Docs desactualizadas** (2026-10-30): `docs/flujos_operativos_zge.md` (estados de OT, turnos y eventos) y las skills `modulo-encuestas`, `modulo-permisos`, `modulo-usuarios`; revisar al tocar cada módulo. Textos de la PWA que prometen de más: `zaris-vecinos/ESTADO.md`.

**Infra / operativo**
- 🟡 **Barrido visual de modo oscuro** en los módulos React restantes y el mapa del inicio (el contorno de los reclamos casi no se ve): **POSPUESTO por César 2026-09-20**.

**Decisiones cerradas — NO re-proponer**
- **Marketing va en sus propias conversaciones** (César, 2026-11-24): en las de desarrollo no se plantea ni se mezcla.
- **Ayudas: una sola página de base de conocimiento con preguntas, no manuales por módulo** (César, 2026-10-22). No se crean ni actualizan `docs/manual_*.html` mientras tanto (CLAUDE.md §36). Diseño pendiente (pregunta 3).
- **Multi-municipio: UNA base para todos con `id_municipio`** (César, 2026-10-23; decisiones de cada fase en los `PLAN_MULTI_MUNICIPIO*.md`). **Documentos de identidad por país: tema reservado**, lo trae César.
- **Orden por columnas: quedan afuera** las colas operativas, las tablas con orden propio y la configuración (César, 2026-10-22; lista en CLAUDE.md §23).
- **São Paulo DESCARTADO** (2026-09-26, CLAUDE.md §9) · «la ubicación» de Buscar actualizaciones (PWA) innecesaria · no se rotan `DISPATCHER_TOKEN` ni las claves push · el vecino no cambia su email desde la app · los reclamos **no se agendan**.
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

- **2026-12-09:** **KPI de gestión** en Datos (`bi_kpi.py`, `services/kpi_gestion.py`, `KpiPage`): eventuales 45/35/20 y programados 45/35/20 (entradas 56,25/43,75 sin puntualidad), evolución y comparación entre gestiones; `smoke_kpi_gestion.py` 65/65. Arreglo del generador demo: las encuestas de turnos las decide un sorteo por id desde el 21/10 (`completar_encuestas_turnos`).
- **2026-12-09:** **Confirmación de turnos y entradas en producción** (migs 149/149b, `9fd58c6`, `4eb8b32`; portal `zaris-vecinos` `391a10c`): pedido a 48 h, desistimiento automático, causa de cancelación, «Confirmó» en el backoffice y página pública del correo; el proceso corre cada 30 min (`recordatorios.yml`). Spec y plan en `docs/superpowers/`.
- **2026-12-09:** Los 26 `PLAN_*.md` de la raíz pasaron a `planes/` y lo histórico (prompt de la etapa 1 de la PWA, 2 reportes de QA) a `planes/archivo/` (`cedf6f9`; referencias en los tres repos y en las memorias). En la raíz quedan `CLAUDE.md`, `ESTADO.md`, `HISTORIAL_MIGRACIONES.md`, `CONTRIBUTING.md` y `ONBOARDING.md`; regla nueva al inicio de CLAUDE.md: los planes nunca en `docs/`, que se publica.
- **2026-12-06/07:** Tableros de trámites en Datos (Operativo y Ejecutivo; `bi_tramites.py`), aprobados por César.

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
