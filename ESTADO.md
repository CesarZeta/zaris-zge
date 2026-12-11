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

**Última actualización:** 2026-12-11, cierre de la tarde (Cesar). Noticias del municipio en el portal del vecino, en producción (migs 156/156b/156c): módulo «Noticias» del backoffice, `/noticias` público en el portal, 8 preguntas de ayuda. Antes, ese mismo día: ayuda de la app de agentes (fase 3).

---

## ❓ Preguntas abiertas para César — se plantean en la PRIMERA respuesta de la próxima sesión

> Regla de César (2026-10-20): al cerrar se anota todo lo abierto; al arrancar se pregunta primero. Lo sensible (seguridad) tiene el detalle en la memoria privada de Cesar, no acá (este archivo es público).

1. **Datos de demostración en San Andrés (2026-12-11, mig 159):** el aviso de privacidad tiene un domicilio legal FICTICIO y las redes sociales son ficticias (mig 158b): reemplazarlos por los reales en `https://zge.zaris.com.ar` → Configuración → Identidad cuando el municipio sea real. Los teléfonos de «Violencia familiar o de género» son las líneas nacionales reales (911, 144, 137).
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
4. **De César:** un alta real de municipio con el clonador nuevo (crea un municipio; pide su OK).
5. **Próximo trabajo y decisiones de Claude para revisar:** las tres ayudas (vecino, personal, app de agentes) están en producción; sus decisiones, en la sección «Ejecución» de cada spec (fase 3: sin ayuda del super en la app, sin ayuda guardada sin conexión, 42 preguntas). Recomendación: dejarlas. Del lado del vecino no queda nada sin backend: redes del municipio y emergencias en «Mi resumen» hechas el 2026-12-11.
6. **Noticias del municipio (2026-12-11, en producción) — recorrido con un administrador de prod (Claude no puede: no lee la planilla de credenciales):** `https://zge.zaris.com.ar` → Noticias → «+ Nueva» con una **foto real de teléfono** (la subida a Storage no se probó nunca: el Storage local es el de prod), publicarla, verla en `https://vecinos.zaris.com.ar` (inicio y `/noticias`, con y sin sesión), editarla cambiando la foto (la vieja se borra) y darla de baja. Las decisiones de Claude quedan como están (César, 2026-12-11) y los 10 menores se resolvieron esa noche (detalle en `planes/superpowers/specs/2026-12-11-noticias-portal-design.md` → «Ejecución»).

---

## 🔵 En curso

- **IT-01 multi-municipio: completa en prod (F1-F6).** Planes y decisiones en los `PLAN_MULTI_MUNICIPIO*.md`, reglas en CLAUDE.md §1/§3/§10. La prueba de cierre terminó el 2026-12-10; quedan los menores diferidos y un alta real con el clonador nuevo (pregunta 4).
  - **Para quien trabaje en local (Roy incluido):** sumar a `backend/.env.local` `SEGUNDO_FACTOR_OBLIGATORIO=false` y una `SEGUNDO_FACTOR_CLAVE` de desarrollo (comando en `backend/.env.example`). Sin eso, las cuentas de nivel 0/1 reciben 503 y los smokes que entran con un administrador fallan.
- **App de agentes** publicada en `https://agentes.zaris.com.ar` (color del municipio, instalación desde «Mi perfil»); el vecino instala la suya desde su portal. Detalle en `zaris-agentes/ESTADO.md`.

> **PWA `zaris-vecinos`:** consume todo lo que el backend entregó ([`docs/contrato_api_publica.md`](docs/contrato_api_publica.md)); las emergencias de «Mi resumen» y las redes del municipio, desde el 2026-12-11.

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

- **2026-12-11 (noche):** emergencias en «Mi resumen» del portal (`/portal/mi-resumen` → `emergencias {vigentes, total}`, el mismo universo que su listado; la app ya no pide el listado, que cortaba el total en 50).
- **2026-12-11 (noche):** redes sociales del municipio en el portal (migs 158/158b): se cargan en Configuración → Identidad, `identidad-municipio` las publica y la tarjeta «Accedé a nuestras redes» vuelve al inicio del portal. San Andrés tiene redes de DEMOSTRACIÓN (ficticias, a reemplazar por las reales).
- **2026-12-11 (noche):** mig 157 — CUIL y CUIT solo con dígitos (prod: 600 ciudadanos y 1 empresa tenían guiones y los controles de CUIL repetido no los veían), con CHECK para que no vuelvan; los dos seeds de ciudadanos que los generaban, corregidos.
- **2026-12-11 (noche):** noticias — los 10 menores de la revisión final (fotos sin guardar que se descartan, fechas en hora de Argentina, orden por estado, búsqueda que se conserva, «Ver más» del portal, enlaces con paréntesis).
- **2026-12-11:** noticias del municipio en el portal del vecino (migs 156/156b/156c). Backoffice: módulo «Noticias» (nivel 1; listado ordenable, formulario con foto que se achica antes de subir, texto con negrita y enlaces, vista previa, publicar ahora / programar / «visible hasta», baja y reactivación; publicar no manda avisos). API: `/api/v1/noticias` y `/api/v1/publico/noticias` (contrato §16). Portal: `/noticias` y `/noticias/:id` públicas, las últimas tres al pie del inicio, pestaña solo en escritorio, enlace en el ingreso. Nueva convención del shell para cambios sin guardar (`window.zarisConfirmarSalida`, CLAUDE.md §14). Spec `planes/superpowers/specs/2026-12-11-noticias-portal-design.md`; decisiones y menores pendientes en «Ejecución» de ese spec.
- **2026-12-11:** ayuda de la app de agentes (base de conocimiento, fase 3; migs 155/155b/155c): audiencia `agentes`, lupa en `zaris-agentes`, 42 preguntas; manual de la app retirado. Detalle en el spec `planes/superpowers/specs/2026-12-11-base-conocimiento-agentes-design.md` y en el historial.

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
