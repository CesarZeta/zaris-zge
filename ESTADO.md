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

**Última actualización:** 2026-12-11 (Cesar). Ayuda de la app de agentes (base de conocimiento, fase 3): lupa en todas las pantallas de `zaris-agentes`, 42 preguntas propias de la app (migs 155/155b), manual de la app retirado.

---

## ❓ Preguntas abiertas para César — se plantean en la PRIMERA respuesta de la próxima sesión

> Regla de César (2026-10-20): al cerrar se anota todo lo abierto; al arrancar se pregunta primero. Lo sensible (seguridad) tiene el detalle en la memoria privada de Cesar, no acá (este archivo es público).

1. **De César, antes que nada — aviso de privacidad de San Andrés (publicado el 2026-12-10 noche):** el texto modelo dice «[completar: domicilio legal de la Municipalidad]» y así lo ve hoy el vecino en `https://vecinos.zaris.com.ar/privacidad`. Se completa en `https://zge.zaris.com.ar` → Configuración → Identidad → «Aviso de privacidad» (guardar crea una versión nueva); que lo revise el área legal.
2. **Baja de la cuenta del vecino (Ley 25.326, 2026-12-10 noche) — decisiones de Claude para revisar** (spec `planes/superpowers/specs/2026-12-10-baja-cuenta-privacidad-design.md`, con «Pendientes menores»): la reapertura se concreta recién cuando la persona elige la clave (con solo un DNI nadie reabre la cuenta de otro); las sesiones de antes de la baja no reviven; la cuenta de baja tiene el mismo bloqueo por intentos; el aviso no lleva casilla «Acepto» (la ley exige informar, no consentir). Recomendación: dejarlas.
3. **Recorridos en prod con cuentas reales (Claude no puede: no lee la planilla de credenciales).** Todo publicado y verificado navegando en local:
   - **Baja de cuenta:** portal → Configuración → «Privacidad y cuenta» → «Dar de baja mi cuenta»; ingresar de nuevo → «Volver a usar el portal» → correo → clave nueva. Backoffice → ficha → «Dar de baja la cuenta del portal» y «Reenviar correo de activación»; buscar a ese vecino desde el alta de un reclamo.
   - **KPI de gestión** (2026-12-09): Datos → «KPI de gestión» como administrador y supervisor. Decisiones de Claude (`planes/PLAN_KPI_GESTION_DISENO.md`): tabla de gestiones con KPI + casos; entradas de un evento cancelado = falla del municipio; «Evolución» alterna KPI / por fuente.
   - **Confirmación de turnos y entradas** (2026-12-09): Turnos (cancelar con causa, «Confirmó», «Desistido»), Entradas, Vecino 360; portal → Mis turnos / Mis entradas. Decisiones de Claude: dona de satisfacción de entradas en Atención → Eventos; el QR de la puerta (app de agentes) no controla la gestión del evento; «Atención del día» muestra solo «Confirmado».
   - **Trámites de empresa** (2026-12-09/10): Empresas → «Representantes»; configurador → «Exige representación validada»; portal → selector de CUIT y «¿A nombre de quién?». Decisiones de Claude: «Mi resumen» suma las empresas con detalle por empresa; al Contacto autorizado los avisos le dicen que lo presenta un representante.
   - **Vecino 360** (2026-12-05), tilde «Jerárquico» y pedidos de contacto; Datos con la ventana angosta, mapa del inicio en modo oscuro, ingreso al portal con el correo y modo escritorio del portal (PC y celular).
   - **Ayuda del portal** (2026-12-10): la lupa con sesión (Inicio, Nuevo reclamo, Mis turnos; Claude solo la probó sin sesión). Maestros → Ayuda como super y como administrador: cargar una pregunta propia y buscarla desde el portal (hasta un minuto en aparecer).
   - **Ayuda de la app de agentes** (2026-12-11): en un teléfono real, la lupa en el ingreso, Inicio, Mis OT, el detalle de una OT, Nuevo relevamiento y Escanear entrada; que el lector de QR no valide con la ayuda abierta y la lupa del paso del código de 6 dígitos (en local no se pudieron probar: sin cámara y sin segundo factor).
   - **Ayuda del personal** (2026-12-10 noche): la lupa con sesión en Reclamos, Turnos, Trámites y Maestros como administrador, supervisor y Atención (arriba, las preguntas de esa pantalla; cada nivel solo ve sus módulos; Atención no ve Datos). Claude la probó en local como super y en prod solo en el ingreso. Una respuesta que no coincida se corrige en Maestros → «Preguntas de ZARIS».
4. **De César:** teléfonos de «Violencia familiar o de género» (Maestros → Opciones (app del vecino)) · borrar la rama remota `tramites-vecino-fase1` · un alta real de municipio con el clonador nuevo (crea un municipio; pide su OK).
5. **Próximo trabajo:** la ayuda del vecino, la del personal y la de la app de agentes están en producción (2026-12-10 y 2026-12-11). Decisiones de Claude en la fase 3 para revisar (spec `planes/superpowers/specs/2026-12-11-base-conocimiento-agentes-design.md`, «Ejecución de la fase 3»): el super administrador no tiene ayuda en la app (la app tampoco le funciona); sin conexión no hay ayuda guardada; 42 preguntas en vez de ~35. Recomendación: dejarlas. Decisiones de Claude en la fase 2 para revisar (spec, «Ejecución de la fase 2»): se sumó «¿Cómo tomo un reclamo para trabajarlo yo?» (200 y no 199; se desactiva en Maestros si no se quiere); tres pantallas de la Agenda distintas de la lista aprobada (así es la pantalla real); la ayuda del personal no se guarda en el navegador (se pide en cada apertura); la ruta vieja `/guias` muestra la página «No encontramos esta página». Recomendación: dejarlas. Del lado del vecino, sin definir: noticias y redes del municipio en el portal (sin backend) y emergencias en «Mi resumen». Decisiones de Claude en la fase 1 para revisar (detalle y menores diferidos en `planes/superpowers/specs/2026-12-10-base-conocimiento-design.md`): manuales del vecino reemplazados por un aviso, no borrados; orden por `ts_rank_cd`; solo se tocan como teléfono los números cortos de emergencia, los 0800 y los de 8 dígitos o más.

---

## 🔵 En curso

- **IT-01 multi-municipio: completa en prod (F1-F6).** Planes y decisiones en los `PLAN_MULTI_MUNICIPIO*.md`, reglas en CLAUDE.md §1/§3/§10. La prueba de cierre terminó el 2026-12-10; quedan los menores diferidos y un alta real con el clonador nuevo (pregunta 4).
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

- 🟡 **Ayuda del portal — cerrar dos veces saca de la pantalla:** en `zaris-vecinos/src/components/Ayuda.tsx`, dos toques seguidos en ✕ (o en el fondo) hacen dos «atrás» y sacan al vecino de lo que estaba cargando. En la app de agentes se corrigió el 2026-12-11 (guard `cerrando`); falta portarlo al portal.

**Infra / operativo**
- 🟡 **Barrido visual de modo oscuro** en los módulos React restantes y el mapa del inicio (el contorno de los reclamos casi no se ve): **POSPUESTO por César 2026-09-20**.

**Decisiones cerradas — NO re-proponer**
- **Marketing va en sus propias conversaciones** (César, 2026-11-24): en las de desarrollo no se plantea ni se mezcla.
- **Multi-municipio: UNA base para todos con `id_municipio`** (César, 2026-10-23; decisiones de cada fase en los `PLAN_MULTI_MUNICIPIO*.md`). **Documentos de identidad por país: tema reservado**, lo trae César.
- **Orden por columnas: quedan afuera** las colas operativas, las tablas con orden propio y la configuración (César, 2026-10-22; lista en CLAUDE.md §23).
- **Cron de confirmación = Worker de Cloudflare** `zaris-cron-recordatorios` (2026-12-09; GitHub lo corría una vez por día) · **KPI de un área = promedio de sus gestiones por volumen** (César) · **São Paulo DESCARTADO** (2026-09-26, CLAUDE.md §9) · «la ubicación» de Buscar actualizaciones (PWA) innecesaria · no se rotan `DISPATCHER_TOKEN` ni las claves push · el vecino no cambia su email desde la app · los reclamos **no se agendan**.
- **Cuentas de administrador sin segundo factor:** la de Roy se habilita cuando César lo indique (no preguntar); la otra cuenta de administrador de César (id 1) queda sin habilitar (César, 2026-10-26).
- **Asignación automática: sin cambios** (César, 2026-10-30); volver a mirarla con un segundo municipio o volumen real.
- **Santa Cruz y Santiago del Estero sin gobiernos locales en Georef: se espera** a que un municipio real lo pida (César, 2026-10-30).
- **Guardia: el motivo de derivación sigue visible en la mesa** (César, 2026-10-26).
- **El super administrador no opera trámites** (César, 2026-11-02): cadena de custodia; solo se corrige el mensaje.
- **Encuestas fijas hasta nuevo aviso** (César, 2026-11-03): todo municipio arranca con las preguntas por defecto, en el formato de dos positivas, la neutra y dos negativas, y no se editan. El alta las copia siempre y el vaciado no las toca. Sin editor por municipio. Completar las ramas de la encuesta estándar sí se hace.

---

## ✅ Hecho reciente (últimas sesiones)

- **2026-12-11:** ayuda de la app de agentes (base de conocimiento, fase 3; migs 155/155b): audiencia propia `agentes`, `GET /api/v1/ayuda/agentes` (solo las preguntas de las pestañas de la cuenta) y `GET /api/v1/publico/ayuda/agentes/ingreso`, lupa en `zaris-agentes` (panel portado del portal), 42 preguntas aprobadas por César; `docs/manual_app_agentes.html` → aviso, «Mi perfil» sin el enlace, `urlDocs` borrado. `smoke_ayuda_agentes.py` 29, `smoke_ayuda.py` 57 (ahora compara también las listas de las dos apps). La app se publica en Cloudflare Pages (sus docs decían Vercel).
- **2026-12-10 (cierre de la noche):** ayuda del personal (base de conocimiento, fase 2; migs 154/154b, `2e92612`…`e058d54`): `GET /api/v1/ayuda` (con sesión, solo los módulos de la cuenta, sin caché) y `GET /api/v1/publico/ayuda/ingreso` (sin sesión, solo «Ingresar a ZARIS»), lupa en el shell, el ingreso y el shell de desarrollo (`frontend/js/ayuda.js`), 200 preguntas, Maestros con las dos audiencias; manuales del backoffice → aviso, módulo Guías y skills `modulo-guias`/`generar-manual` retirados. `smoke_ayuda.py` 45, `smoke_ayuda_interna.py` 27, `tools/prueba_ayuda_pantallas.js`. Revisión independiente: 0 críticos; corregido Maestros sin `.html` en prod.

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
