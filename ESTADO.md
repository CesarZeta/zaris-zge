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

**Última actualización:** 2026-12-12 (Cesar). Menores de IT-01 cerrados en cuatro tandas (`6705533`, `46a8669`, `4a7167f`, `a8ca670`; migs 161 y 162): errores 500, corte de sesiones con el mismo reloj, bcrypt en un hilo, vaciado que no toca configuración, registro del super con nombres, inicio del super que espera la elección del municipio, y la prueba de aislamiento cubre noticias y vinculaciones. Todo en producción.

---

## ❓ Preguntas abiertas para César — se plantean en la PRIMERA respuesta de la próxima sesión

> Regla de César (2026-10-20): al cerrar se anota todo lo abierto; al arrancar se pregunta primero. Lo sensible (seguridad) tiene el detalle en la memoria privada de Cesar, no acá (este archivo es público).

1. **Datos de demostración en San Andrés (2026-12-11, mig 159):** el aviso de privacidad tiene un domicilio legal FICTICIO y las redes sociales son ficticias (mig 158b): reemplazarlos por los reales en `https://zge.zaris.com.ar` → Configuración → Identidad cuando el municipio sea real. Los teléfonos de «Violencia familiar o de género» son las líneas nacionales reales (911, 144, 137).
3. **Recorridos en prod con cuentas reales (Claude no puede: no lee la planilla de credenciales).** Todo publicado y verificado en local; los caminos y las decisiones de Claude están en cada spec o plan:
   - **Baja de cuenta** (portal → Configuración → «Privacidad y cuenta»; backoffice → ficha) — spec `2026-12-10-baja-cuenta-privacidad-design.md`.
   - **KPI de gestión** (Datos → «KPI de gestión», administrador y supervisor) — `planes/PLAN_KPI_GESTION_DISENO.md`.
   - **Confirmación de turnos y entradas** (Turnos, Entradas, Vecino 360; portal → Mis turnos / Mis entradas).
   - **Trámites de empresa** (Empresas → «Representantes»; portal → selector de CUIT) y **Vecino 360** (tilde «Jerárquico», pedidos de contacto).
   - **Ayudas con sesión:** la lupa del portal, la del personal (administrador, supervisor y Atención) y la de la app de agentes en un teléfono real (paso del código de 6 dígitos; el lector de QR no valida con la ayuda abierta).
   - **Redes y emergencias en el inicio** (2026-12-11 noche): Configuración → Identidad → «Redes sociales del municipio» como administrador; en el portal con sesión, la tarjeta de redes y los números de Emergencias.
   - **De los días 11 y 12 de diciembre** (verificados en local; en prod solo el deploy): Usuarios → «Accesos a historias clínicas» y «Registro del super administrador» (nombres de las acciones) como administrador; Datos → Atención → Ubicaciones, «Ocupación de la agenda» con el mes en curso; como super, la ficha de un municipio («Editar datos», aviso al cambiar el subdominio) y un ingreso nuevo (el inicio espera la elección del municipio).
4. **De César:** un alta real de municipio con el clonador nuevo (crea un municipio; pide su OK).
5. **Próximo trabajo:** los menores de IT-01 y del contorno quedaron cerrados. Lo que sigue pendiente y verificado en el código: la etapa 2 de la historia clínica (motivo obligatorio para quien nunca atendió al paciente, aviso al vecino, ficha ampliada), que necesita decisiones de César, y la atención en Guardia de quien llega sin pasar por Emergencias. Recomendación: empezar por la historia clínica, con las decisiones primero.
6. **Noticias del municipio (2026-12-11, en producción) — recorrido con un administrador de prod (Claude no puede: no lee la planilla de credenciales):** `https://zge.zaris.com.ar` → Noticias → «+ Nueva» con una **foto real de teléfono** (la subida a Storage no se probó nunca: el Storage local es el de prod), publicarla, verla en `https://vecinos.zaris.com.ar` (inicio y `/noticias`, con y sin sesión), editarla cambiando la foto (la vieja se borra) y darla de baja. Sumar: subir una foto y cancelar (tiene que borrarse de Storage) y mirar la vista previa con foto (tarjeta de 168 px). Las decisiones de Claude quedan como están (César, 2026-12-11) y los 10 menores se resolvieron esa noche (detalle en `planes/superpowers/specs/2026-12-11-noticias-portal-design.md` → «Ejecución»).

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
- 🟢 **Prueba de cierre — hallazgos resueltos** (detalle en [`planes/PLAN_MULTI_MUNICIPIO_F4_F5.md`](planes/PLAN_MULTI_MUNICIPIO_F4_F5.md) → «Prueba de cierre — hallazgos»): el 6 sin pantalla previa por decisión de César (el super arranca en el municipio de la dirección, `4f9393c`, 2026-11-19); el 7 cerrado el 2026-11-19; el 10 y el 11, el 2026-12-10. Solo falta verificar con una sesión de super el mensaje de trámites (punto 3) y el alta real con el clonador nuevo (pregunta 4).
- 🟡 **Botón de pánico de la PWA:** sin probar con el vecino de prueba (dispara una alerta REAL al COM). Las pruebas de vecino y funcionario están hechas (2026-10-12 y 2026-10-23).
- 🟢 **Alta (2026-10-10):** la clave temporal del funcionario no vence si no la usa; la app de agentes no tiene «olvidé mi contraseña».
- 🟠 **Atención — residuos del plan (§4):** etapa 2 de HC (break-the-glass, ficha ampliada; la vista de accesos ya está) · walk-in de Guardia sin evento de Emergencias.
- 🟢 **Base local con nombres sin tilde** (2026-12-11): 1165 áreas y subáreas ACTIVAS de `zaris_dev` (sobre todo municipios de prueba copiados del modelo local) dicen «Secretaria …» sin tilde; en prod solo quedan en filas de baja. Corregirlas exige tocar también `backend/seed_subareas_tipos_csv.py`, que busca «Secretaria de Seguridad» por nombre.
- 🟠 **Trámites — residuo:** los 4 tipos sin circuito (exención de tasas, permiso de espacio público, arbolado urbano, inscripción profesional) tienen la gestión asignada por criterio de Claude, cambiable desde el builder.
- 🟠 **Config/UX — reunión 2026-07-06** (ClickUp, lista CONFIGURACION y UX): **IT-01** (ver En curso) · **IT-08** botón SOS de la PWA · **IT-07** accesibilidad móvil (PWA) · **IT-09** módulo de Obras (backlog sin alcance).
- 🟢 **IT-01 — menores diferidos:** cerrados el 2026-12-12 (resueltos o decididos por César; detalle en [`planes/PLAN_MULTI_MUNICIPIO.md`](planes/PLAN_MULTI_MUNICIPIO.md) → «Menores diferidos»). Quedan solo los drifts de esquema local/prod, a alinear al tocar esas tablas.
- 🟢 **`smoke_publico_adjuntos.py` cambiado el 2026-12-12 y sin correr** (ahora el administrador entra antes de crear nada y la limpieza corre siempre): sube un archivo al Storage, que en local es el de prod. Correrlo cuando haga falta: deja el archivo borrado al terminar.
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

- **2026-12-12:** menores diferidos de IT-01 cerrados (cuatro tandas: `6705533`, `46a8669`, `4a7167f`, `a8ca670`; migs 161 y 162; decisiones de César sobre los cuatro abiertos en `planes/PLAN_MULTI_MUNICIPIO.md`). La prueba de aislamiento cubre noticias y vinculaciones persona-empresa.
- **2026-12-11 (cierre del día):** ocupación de la agenda en Datos → Atención → Ubicaciones, «ya pasó» y «desde hoy» por separado (endpoint `/bi/atencion/ocupacion`; spec `planes/superpowers/specs/2026-12-11-ocupacion-agenda-atencion-design.md`). Falta mirarla en prod.
- **2026-12-11 (cierre del día):** Usuarios → «Accesos a historias clínicas», solo el administrador (endpoint `/auditoria/accesos-historia-clinica`, migs 160/160b de la ayuda; spec `planes/superpowers/specs/2026-12-11-accesos-historia-clinica-design.md`). Falta recorrerla en prod con un administrador real.
- **2026-12-11 (cierre del día):** los 9 menores del contorno resueltos (detalle en `planes/PLAN_CONTORNO_MUNICIPIO.md`); `guardar_config` reactiva una fila de baja; arreglada la prueba de redes, que al terminar borraba las redes que había.
- **2026-12-11 (noche):** emergencias en «Mi resumen» del portal; redes sociales del municipio (Configuración → Identidad → portal, migs 158/158b); CUIL/CUIT solo con dígitos con CHECK (mig 157: 600 ciudadanos y 1 empresa); datos de demostración de privacidad y violencia (mig 159); los 10 menores de Noticias. Detalle en `HISTORIAL_MIGRACIONES.md` y en el spec de noticias.
- **2026-12-11:** noticias del municipio en el portal (migs 156/156b/156c; spec `planes/superpowers/specs/2026-12-11-noticias-portal-design.md`) y ayuda de la app de agentes (migs 155/155b/155c).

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
