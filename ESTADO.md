# ESTADO — zaris-zge (backoffice + backend)

> **Hilo conductor común Cesar ↔ Roy.** Este archivo es la **fuente de verdad compartida y versionada** del estado de avance. Es lo PRIMERO que se lee al retomar y lo que se ACTUALIZA al cerrar cada sesión (regla CLAUDE.md §45). Es un documento **vivo y corto** — foto del estado actual, NO bitácora histórica (esa vive en [`HISTORIAL_MIGRACIONES.md`](HISTORIAL_MIGRACIONES.md) y, para Cesar, en su memoria privada de Claude Code).
>
> **Reglas de mantenimiento:**
> - Actualizar al cerrar sesión (la skill `/cierre-sesion` lo hace antes de tocar la memoria privada).
> - "En curso" y "Pendientes" reflejan lo REAL — si terminás algo, movelo a "Hecho reciente" (y podá lo viejo de ahí: máx ~10 líneas).
> - Convertir fechas relativas a absolutas.
> - Verificar contra git/prod antes de declarar algo hecho (`feedback_verificar_siempre_antes_de_opinar`).
> - La PWA App Vecinos tiene su **propio** `ESTADO.md` en el repo `zaris-vecinos`. Acá va solo backoffice/backend.
> - **Tamaño objetivo: ~12 KB.** Si "Última actualización" o "Hecho reciente" crecen más de eso, se podan (lo viejo ya está en el historial y en los `PLAN_*.md`).

**Última actualización:** 2026-12-05 (Cesar). Vecino 360: fases 2, 3 y 4a en producción (la 4a: quién ve Datos y Encuestas, con el tilde «Jerárquico»). Sigue la fase 4b (tablero en Datos). Vuelta atrás de la barrera: `DB_BARRERA=false` en Railway.

---

## ❓ Preguntas abiertas para César — se plantean en la PRIMERA respuesta de la próxima sesión

> Regla de César (2026-10-20): al cerrar se anota todo lo abierto; al arrancar se pregunta primero. Lo sensible (seguridad) tiene el detalle en la memoria privada de Cesar, no acá (este archivo es público).

1. **Sigue: Vecino 360, fase 4b** (tablero «Vecino 360» en Datos). Plan de la fase 3: [`docs/superpowers/plans/2026-12-05-vecino-360-fase-3.md`](docs/superpowers/plans/2026-12-05-vecino-360-fase-3.md).
   - **Fase 3, sin verificar en prod:** el selector de empresas (el vecino demo no representa ninguna; se recorrió en local). Menores sin hacer: un 404 de empresa (representación dada de baja con la pantalla abierta) dice «Revisá tu conexión»; los turnos muestran el número del llamador como número. Spec: [`docs/superpowers/specs/2026-11-24-vecino-360-design.md`](docs/superpowers/specs/2026-11-24-vecino-360-design.md); plan de la fase 2: [`docs/superpowers/plans/2026-12-05-vecino-360-fase-2.md`](docs/superpowers/plans/2026-12-05-vecino-360-fase-2.md).
   - **Fase 2, sin recorrer en prod:** con un administrador (pide su segundo factor) y con un agente de Atención (nivel 3: no hay cuenta de prueba de ese nivel en la planilla). Menores anotados en la revisión final, sin hacer: el aviso de cambios sin guardar no cubre el panel de empresa vinculada; el menú marca la última coincidencia (depende del orden del sidebar).
   - **Sin verificar en prod:** un aviso real de turno (César: sacar un turno con su cuenta y mirar «Alertas» y el correo); un reporte real con el catálogo nuevo; las pantallas nuevas del catálogo (se recorrieron en local); Datos con un administrador (pide su segundo factor). El cron `recordatorios.yml` corre bien todos los días desde el 2026-11-25 (verificado 2026-12-05).
   - **De César:** teléfonos de «Violencia familiar o de género» (Maestros → Opciones (app del vecino) → Texto de ayuda) · borrar la rama remota `tramites-vecino-fase1`.
   - **Fase 4a en prod el 2026-12-05** (`a8d8ec1`, migs 147 y 147b): administrador y «jerárquico» (supervisor con el tilde que marca un administrador en Usuarios) ven Datos y Encuestas de todo el municipio; supervisor sin tilde, Datos solo de su gestión y sin Encuestas; niveles 3 a 5, nada. Spec §8.1b. **Sin recorrer en prod con cuentas reales** (César: entrar como supervisor a Datos y ver «solo tu gestión»; como administrador, marcar el tilde a uno y ver que le aparece Encuestas tras volver a ingresar). **Pedidos de contacto (decisión de César, mig 148):** el supervisor sin tilde ve en Encuestas solo esa pestaña, con los reclamos de su gestión; jerárquicos y administradores, todos. El correo va a los jerárquicos y a los supervisores de la gestión del reclamo (sin ninguno, a los administradores).
2. **Bloque del vecino — después de F4 (orden de César, 2026-10-27):**
   1. La web del ciudadano con todo lo que tiene la app (supuesto de Claude, sin confirmar: es el modo escritorio del portal, ver En curso).
   2. Todas las prestaciones del vecino: trámites, turnos y entradas ya se hacen desde la app (trámites desde el 2026-11-22). Quedan los trámites de empresa (segunda etapa del spec).
   3. **Vecino 360** (vecino y municipio): en curso, pregunta 1.
   4. **Base de conocimiento de ayudas**, con dos capítulos: canales del vecino y gestión interna. Ya hay un relevamiento inicial de los canales del vecino (2026-10-27). Mientras tanto no se tocan manuales.
3. **App de agentes: circuito aprobado por César el 2026-11-23, cerrado** ([`PLAN_APP_AGENTES_RECLAMOS_ENTRADAS.md`](PLAN_APP_AGENTES_RECLAMOS_ENTRADAS.md)); no pedir más pruebas, lo cubre `smoke_agentes_app.py`. REL-SAN-2026-000001 queda sin asignar («Calles y veredas» asigna a mano y no tiene agentes de nivel Gestión). Para otra sesión (César, 2026-10-23): PWA modo escritorio (falta plan) · ¿app del vecino con email además de DNI? · mapa del inicio en oscuro · el mapa del inicio tira «Attempted to load an infinite number of tiles» si el iframe arranca casi sin tamaño (visto en local con el navegador angosto, 2026-12-05).
4. **Arreglos que dejó la prueba de cierre:** quedan menores del 10 y 11 (el 9, hecho el 2026-11-24), en `PLAN_MULTI_MUNICIPIO_F4_F5.md` → «Prueba de cierre — hallazgos» → «2026-11-19».

---

## 🔵 En curso

- **IT-01 multi-municipio: completa en prod (F1-F6).** Planes y decisiones en los `PLAN_MULTI_MUNICIPIO*.md`, reglas en CLAUDE.md §1/§3/§10. Quedan los arreglos de la prueba de cierre (pregunta 4) y los menores diferidos.
  - **Para quien trabaje en local (Roy incluido):** sumar a `backend/.env.local` `SEGUNDO_FACTOR_OBLIGATORIO=false` y una `SEGUNDO_FACTOR_CLAVE` de desarrollo (comando en `backend/.env.example`). Sin eso, las cuentas de nivel 0/1 reciben 503 y los smokes que entran con un administrador fallan.
- **PWA `zaris-vecinos` — modo escritorio del portal: diseño aprobado el 2026-10-12 (3ª), falta plan + código.** Solo toca el repo de la PWA; spec y pasos en su `ESTADO.md` → En curso.
- **App de agentes** publicada en `https://agentes.zaris.com.ar` (color del municipio, instalación desde «Mi perfil»); el vecino instala la suya desde su portal. Detalle en `zaris-agentes/ESTADO.md`.

> **PWA `zaris-vecinos`:** consume todo lo que el backend entregó. Falta backend nuevo: noticias, redes, emergencias en `mi-resumen` y baja de cuenta ([`docs/contrato_api_publica.md`](docs/contrato_api_publica.md)).

---

## 🟠 Pendientes (backoffice / backend)

**Aprobado por César el 2026-11-23, sin empezar**
- 🟠 **Tablero de trámites en Datos.**
- 🟠 **KPI de gestión** (lo define César): coeficiente que combina los indicadores de gestión con la encuesta de cierre, solo para las interacciones que tienen un vecino: reclamos, turnos, entradas y trámites. **Emergencias, relevamientos y la Guardia quedan afuera** del modelo de análisis y sin encuesta. Por eso no se proponen ni el tablero ni la encuesta de emergencias.
- 🟢 **Modo escritorio del portal** (ya en «En curso»). La agenda en la app de agentes no se promete.

**Decisiones de negocio pendientes (César)**
- 🟠 **Prueba de cierre — hallazgos que quedan**, con detalle en [`PLAN_MULTI_MUNICIPIO_F4_F5.md`](PLAN_MULTI_MUNICIPIO_F4_F5.md) → «Prueba de cierre — hallazgos»: (6) pantalla para que el super elija municipio, (7) encuestas en «Promociones» de Gmail, (10) tres verificaciones pendientes, (11) menores.
- 🟢 **Contorno — 9 menores de la revisión final (2026-10-28), ninguno rompe:** lista en [`PLAN_CONTORNO_MUNICIPIO.md`](PLAN_CONTORNO_MUNICIPIO.md) → «Menores diferidos» (el más visible: la fecha del origen en UTC).
- 🟡 **Botón de pánico de la PWA:** sin probar con el vecino de prueba (dispara una alerta REAL al COM). Las pruebas de vecino y funcionario están hechas (2026-10-12 y 2026-10-23).
- 🟢 **Alta (2026-10-10):** la clave temporal del funcionario no vence si no la usa; la app de agentes no tiene «olvidé mi contraseña».
- 🟠 **Atención — residuos del plan (§4):** "ocupación vs disponibilidad efectiva" en el BI de atención · etapa 2 de HC (vista admin de `historia_clinica_acceso`, break-the-glass, ficha ampliada) · walk-in de Guardia sin evento de Emergencias.
- 🟠 **Trámites — residuo:** los 4 tipos sin circuito (exención de tasas, permiso de espacio público, arbolado urbano, inscripción profesional) tienen la gestión asignada por criterio de Claude, cambiable desde el builder.
- 🟠 **Config/UX — reunión 2026-07-06** (ClickUp, lista CONFIGURACION y UX): **IT-01** (ver En curso) · **IT-08** botón SOS de la PWA · **IT-07** accesibilidad móvil (PWA) · **IT-09** módulo de Obras (backlog sin alcance).
- 🟢 **Baja de cuenta del vecino:** sin endpoint ni definición; obligatoria si la app va a las stores.
- 🟠 **IT-01 — menores diferidos de las revisiones finales (F1+F2, F3, F3b, F4+F5):** lista en [`PLAN_MULTI_MUNICIPIO.md`](PLAN_MULTI_MUNICIPIO.md) → «Menores diferidos». Ninguno afecta a San Andrés solo.
- 🟢 **`smoke_publico_turnos.py` en rojo por datos locales** (el 6.º intento choca con el límite de 5 reservas por minuto); no es del código.
- 🟢 **Docs desactualizadas** (2026-10-30): `docs/flujos_operativos_zge.md` (estados de OT, turnos y eventos) y las skills `modulo-encuestas`, `modulo-permisos`, `modulo-usuarios`; revisar al tocar cada módulo. Textos de la PWA que prometen de más: `zaris-vecinos/ESTADO.md`.

**Infra / operativo**
- 🟡 **Barrido visual de modo oscuro** en los módulos React restantes y el mapa del inicio (el contorno de los reclamos casi no se ve): **POSPUESTO por César 2026-09-20**.

**Decisiones cerradas — NO re-proponer**
- **Marketing va en sus propias conversaciones** (César, 2026-11-24): en las de desarrollo no se plantea ni se mezcla.
- **Ayudas: una sola página de base de conocimiento con preguntas, no manuales por módulo** (César, 2026-10-22). No se crean ni actualizan `docs/manual_*.html` mientras tanto (CLAUDE.md §36). Diseño pendiente (pregunta 2).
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

- **2026-12-05:** **Vecino 360, fase 4a en prod** (`a8d8ec1`): `services/alcance_datos.py`; Datos recortado por gestión en los tres tableros (dependencia `alcance_bi`), Encuestas solo administrador y jerárquico, tilde en Usuarios. `smoke_alcance_datos.py` 32/32 con y sin barrera; regresiones de Datos, Encuestas, Usuarios, super y alta en verde.
- **2026-12-05:** **Vecino 360, fase 3 en prod** (servidor `616c978`, app `zaris-vecinos` `6553129`): `GET /api/v1/publico/interacciones` (contrato §13) con la vista del vecino del mismo servicio (estados y colores como en cada pantalla, nada interno: ni auditoría, ni estados ocultos, ni asunto, gestión o canal) y «Historial» nuevo en la app (trámites, filtros, «Ver más», selector «Míos | CUIT · razón social»; lo de la empresa se lista sin abrirse; 404 si no la representa). Las consultas viejas siguen vivas. `smoke_interacciones.py` 86/86 con y sin barrera; prod verificado con el vecino demo (API y recorrida a 390 px).
- **2026-12-05:** **Vecino 360, fase 2 en prod** (`f6d4709`): `services/interacciones` (línea de tiempo por persona o empresa con el alcance de cada módulo; turnos de Salud enmascarados), `/api/v1/interacciones/*` y pestaña «Datos | Interacciones» en las dos fichas. `shellNavigate` marca el ítem del menú del destino.
- **2026-11-24 (4.ª, cierre):** Vecino 360: construcción, fases y diseño aprobados; **fase 1 en prod** (`2a7522e`: los tres tableros de Datos exigen el módulo, `smoke_bi_acceso.py` 15/15; verificado en prod con niveles 2, 3 y 5). «Objeto sospechoso» en P2 (mig 146). `smoke_emergencias.ps1` 65/65.
- **2026-11-24 (4.ª):** catálogo de emergencias del vecino (migs 145 y 145b): 10 grupos y 34 opciones en la app, editables en Maestros; los SOS se resuelven en el servidor («Asistencia» → Emergencia de salud P1; «Seguridad» → Alerta de pánico P1); tipo nuevo «Violencia familiar o de género» P1; el COM ve lo que eligió el vecino. `smoke_catalogo_emergencias.py` 50/50 con y sin barrera; leído en prod con el vecino demo.

> Lo anterior: `HISTORIAL_MIGRACIONES.md` y las skills de cada módulo.

---

## 🔗 Mapa de fuentes de verdad (para no buscar a ciegas)

| Querés saber… | Mirá… |
|---|---|
| Reglas de cómo se trabaja (mandatorias, transversales) | [`CLAUDE.md`](CLAUDE.md) |
| Detalle de UN módulo (tablas/endpoints/FSM/quirks) | la skill `.claude/skills/modulo-<nombre>/` — carga sola al tocar ese módulo (ver `PLAN_REFACTOR_SKILLS.md`) |
| Estado de avance / pendientes HOY (backoffice) | **este archivo** |
| Estado de avance / pendientes HOY (PWA) | `zaris-vecinos/ESTADO.md` |
| Roadmap detallado de la App Vecinos | [`PLAN_APP_VECINOS.md`](PLAN_APP_VECINOS.md) |
| Roadmap detallado de Emergencias | [`PLAN_MODULO_EMERGENCIAS.md`](PLAN_MODULO_EMERGENCIAS.md) |
| Roadmap de Atención por ubicación (Turnos, colero, Guardia, historia clínica, BI) + decisiones por fase | [`PLAN_MODULO_ATENCION.md`](PLAN_MODULO_ATENCION.md) |
| Auditoría de reclamos posterior al cierre (decisiones de César + fases) | [`PLAN_AUDITORIA_RECLAMOS.md`](PLAN_AUDITORIA_RECLAMOS.md) |
| Multi-municipio y super administrador (IT-01: decisiones de César + fases) | [`PLAN_MULTI_MUNICIPIO.md`](PLAN_MULTI_MUNICIPIO.md) |
| Versionado y «Acerca de» | [`PLAN_VERSIONADO.md`](PLAN_VERSIONADO.md) |
| Qué migración hace qué / cuándo se aplicó | [`HISTORIAL_MIGRACIONES.md`](HISTORIAL_MIGRACIONES.md) |
| Contrato de la API pública que consume la PWA | [`docs/contrato_api_publica.md`](docs/contrato_api_publica.md) |
| Cómo arrancar local / colaborar | [`ONBOARDING.md`](ONBOARDING.md) · [`CONTRIBUTING.md`](CONTRIBUTING.md) |
| Quirks/patrones/decisiones (foto de las memorias) | [`docs/memoria-proyecto/`](docs/memoria-proyecto/) |
