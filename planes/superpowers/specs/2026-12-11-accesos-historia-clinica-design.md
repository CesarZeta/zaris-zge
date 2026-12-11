# Accesos a historias clínicas — vista del administrador (2026-12-11)

## Para qué

Cada consulta a una historia clínica queda en `historia_clinica_acceso` (mig 107, append-only), pero hoy solo se
lee con SQL. La Ley 25.326 trata los datos de salud como sensibles: el municipio tiene que poder mostrar quién
consultó cada historia, cuándo y con qué resultado. Es la «Etapa 2 HC: vista admin» de
`planes/PLAN_MODULO_ATENCION.md` §4.

## Decisiones de César (2026-12-11)

- **Solo el administrador** (nivel 1, incluido el super administrador). El supervisor de Salud no: es parte de
  lo que se audita.

## Objetivos

- Pantalla de solo lectura con los accesos del municipio: fecha y hora, usuario, paciente, desde dónde se pidió,
  resultado, cuántos registros vio, si fue para exportar a PDF, IP y navegador.
- Filtros por fecha (desde/hasta, día local del municipio), por usuario, por paciente y por resultado.

## No objetivos

- No muestra contenido clínico (intervenciones, recomendaciones): solo que hubo un acceso.
- No edita ni borra nada (la tabla es append-only por triggers).
- Ni el motivo break-the-glass, ni el aviso al vecino, ni la ficha ampliada: son otras piezas de la etapa 2.

## Anti-objetivos

- Que la vean el supervisor o el personal de Salud (decisión de César).
- Que muestre accesos de otro municipio.
- Que un usuario que no es administrador sepa que la pantalla existe por la API (403, igual que el registro del
  super administrador).

## Enfoques

1. **Endpoint de lectura en el router de auditoría + pestaña en Usuarios** (elegido). Mismo patrón que
   «Registro del super administrador» (`/api/v1/auditoria/accesos-super`, `AccesosSuperView`): los dos son
   registros de auditoría de solo lectura del administrador, y quedan juntos.
2. Habilitar la tabla en Maestros (`admin_tablas`): descartado. La skill del módulo dice que no se la whitelistea
   por defecto, y Maestros no tiene los JOIN (nombre del usuario y del paciente) ni los filtros.
3. Pestaña dentro de Turnos: descartado. Turnos lo usa el personal de Salud; la auditoría va donde están las
   cuentas.

## Diseño

**Backend** — `GET /api/v1/auditoria/accesos-historia-clinica` en `routes/auditoria_super.py`:
- `require_admin` (nivel efectivo 1: incluye al super), municipio de `municipio_actual`; filtra
  `h.id_municipio = :mun`.
- Query params: `desde`, `hasta` (fecha local con `m.zona_horaria`, como el registro del super), `id_usuario`,
  `id_ciudadano` (los dos acotados a int32), `resultado` (lista cerrada `ok|denegado|inexistente`, 422 fuera de
  ella), `orden` + `dir` contra lista cerrada (`fecha`, `usuario`, `paciente`, `resultado`; por defecto la más
  nueva primero), `limit` (1-200, default 100) y `offset`, con `X-Total-Count`.
- JOIN a `usuarios` (nombre) y LEFT JOIN a `ciudadanos` **del mismo municipio** (apellido, nombre, documento):
  un acceso a un id inexistente sigue apareciendo, con «Paciente inexistente (#id)».
- Devuelve también `contexto`, `origen`, `motivo` (el código que dejó el guard), `n_registros`, `ip`, `user_agent`.
- Conexión: la misma que el registro del super. Leer este registro **no** se registra a su vez (no expone contenido
  clínico); si lo abre el super administrador, ya queda en `super_admin_acceso` como toda request suya.

**Frontend** — `web-app/src/modules/usuarios/views/AccesosHistoriaClinicaView.tsx`, pestaña «Accesos a historias
clínicas» al lado de «Registro del super administrador» (las dos ya visibles solo para el administrador).
- Búsqueda diferida y orden por columnas (§23), aviso de tope «se muestran los primeros N de M».
- Filtros: desde, hasta, resultado (select), paciente (`CiudadanoSearch` de Agenda) y usuario (buscador de
  cuentas del municipio).
- Columnas: fecha y hora · usuario · paciente (apellido, nombre y documento) · dónde (Consultas, detalle de turno,
  Guardia, mesa, otro) · resultado (Vio la historia / Acceso denegado / Paciente inexistente) con el motivo en
  palabras (p. ej. «fuera de la gestión Salud») · registros · «PDF» si fue exportación · IP, con el navegador en
  el título.
- Fila del super administrador: «Super administrador», con el aviso de que el motivo que declaró está en
  «Registro del super administrador».

## Decisiones de Claude (revisables)

- Lugar: Usuarios, al lado del registro del super.
- Sin registro de quién mira este registro.
- Pruebas: smoke in-process con un acceso de cada resultado, el filtro por municipio (no ve los de otro), el 403
  para niveles 2-5 y el 422 de los parámetros fuera de lista.

## Lo que queda al implementador

Textos exactos de los motivos y de los contextos, estilos (los de `AccesosSuperView`) y cómo se elige al usuario
en el filtro, si el buscador de cuentas existente sirve tal cual.
