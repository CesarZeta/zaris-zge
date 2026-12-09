---
name: modulo-permisos
description: "Usar al trabajar en el sistema de permisos por módulo de ZARIS (archivos: backend/app/core/auth.py, routes/admin_permisos.py, frontend/js/menu.js, web-app/src/shell/Sidebar/Sidebar.tsx, ModuleManifest; tablas: modulos, usuario_modulos). Modelo híbrido nivel mínimo por módulo + override por usuario. Cubre el catálogo de módulos, modulos_permitidos/require_modulo, los endpoints /admin/permisos, el filtrado del sidebar (data-modulo + data-modulo-fallback) y la trampa de seguridad (ocultar en UI NO protege endpoints). Invocar ANTES de tocar el catálogo de módulos, overrides por usuario, o el filtrado de items del sidebar por permiso."
---

# Permisos por módulo — §30

§3 define `nivel_acceso ∈ {1=Administrador, 2=Supervisor, 3=Atención, 4=Gestión, 5=Consultor}` (modelo de 5 niveles post-mig 92, 2026-07-02; antes eran 4, con "Operador"=3 y "Consultor"=4) — un rol único, jerárquico. **OJO al leer `min_nivel_acceso` del catálogo:** interpretarlo con el modelo de 5 niveles, no el viejo de 4 (un guard que crea que "4 = solo lectura" otorgaría permisos operativos por error — hoy 4=Gestión opera, 5=Consultor es solo lectura). Para control fino del tipo "Juan es supervisor pero solo de Reclamos, no debe ver Agenda ni Admin Tablas" se aplica el modelo híbrido descripto acá. **Implementado** en mig 38 (2026-05-12) + mig 44 (2026-05-14 separa `agenda`/`turnos`/`entradas`). Las subsecciones que mencionan "schema futuro" o "cuando se implemente" son textos heredados del diseño; el "Estado actual" al final de la sección es la referencia operativa.

### Modelo: nivel mínimo por módulo + override por usuario

Cada módulo declara su **nivel mínimo de acceso** (default). Si el `nivel_acceso` del usuario lo alcanza, ve el módulo. Adicionalmente, una tabla nueva `usuario_modulos` permite **override** explícito por usuario:

- Fila con `permitido = TRUE` → el usuario ve el módulo aunque su nivel sea más alto que el mínimo (otorga acceso).
- Fila con `permitido = FALSE` → el usuario NO ve el módulo aunque su nivel sí lo permitiría (bloquea acceso).
- Sin fila → cae al default por nivel.

### Implementación (mig 38 + 44, local + prod)

Tablas `modulos` (catálogo: `modulo_codigo` PK, `nombre`, `descripcion`, `min_nivel_acceso` SMALLINT default 4) + `usuario_modulos` (override por usuario: `(id_usuario, modulo_codigo)` UNIQUE, `permitido` BOOL, §10). Catálogo (filas principales — la fuente real es la tabla `modulos`, que además tiene `tramites`, `encuestas`, `bi`):

| Código | Nombre | min_nivel_acceso | Cubre |
|---|---|---|---|
| `emergencias` | Emergencias | 3 | módulo React `emergencias` — COM (mig 84, §44) |
| `reclamos` | Reclamos | 4 | módulo React `reclamos` |
| `padrones` | Padrones | 4 | módulos React `ciudadanos` + `empresas` |
| `ot_agente` | OT - Agente | 3 | módulo React `ot` (vista Agente) |
| `agenda` | Agenda | 3 | módulo React `agenda` — sustrato de disponibilidad horaria de agentes/espacios |
| `turnos` | Turnos | 3 | módulo React `turnos` — backoffice de turnos de atención (tabla `turnos`, mig 45) |
| `entradas` | Entradas | 3 | módulo React `entradas` — backoffice de eventos con cupo en espacios físicos |
| `ot_supervisor` | OT - Supervisor | 2 | módulo React `ot` (vista Supervisor) |
| `ot_auditoria` | OT - Auditoría | 2 | módulo React `ot` (vista Auditoría) |
| `usuarios` | Usuarios | 1 | `web-app/dist/index.html#/usuarios` (módulo React desde 2026-07-16: maestro + permisos + catálogo de módulos) |
| `admin_tablas` | Maestros | 1 | resto de `frontend/admin_tablas.html?tabla=*` |

**Backend (`core/auth.py`):** `modulos_permitidos(db, id_usuario, nivel) -> list[str]` (defaults por nivel + overrides) · `require_modulo(modulo)` dependency factory (devuelve `current_user`, 403 si falta). `POST /auth/login` y `GET /auth/me` incluyen `modulos_permitidos`.

**Endpoints (`admin_permisos.py`, `/api/v1/admin/permisos`):** GET `/modulos` · PUT `/modulos/{codigo}` (editar `min_nivel_acceso`) · GET `/usuarios/{id}/modulos` · PUT `/usuarios/{id}/modulos` (set bulk overrides). **Orden crítico**: `admin_permisos_router` ANTES de `admin_tablas_router` en `main.py` (sino `/{tabla}` greedy atrapa `/permisos/*` → 422 `int_parsing`, §5).

**Frontend vanilla (`menu.js`):** filtra items por `data-modulo` ∉ `modulos_permitidos`. **`data-modulo-fallback="cod1,cod2"`** (CSV): el item se muestra si CUALQUIER código (principal + fallback) está permitido — necesario cuando un bundle cubre varios sub-permisos (OT supervisor/agente/auditoría). Sin fallback, OT desaparecía para el operador (cazado 2026-05-12). Sesión vieja sin `modulos_permitidos` cacheado → refresca contra `/me`, fail-open en UI (el guard real está en backend).

**Frontend React (`localhost:5173`):** `ModuleManifest.moduloCodigo?: string` (lo usan agenda/turnos/entradas/padrones); `Sidebar.tsx` filtra, fail-open; `useAuthStore.refreshSession()` rehidrata desde `/me`.

> **TRAMPA DE SEGURIDAD recurrente:** que el sidebar oculte un módulo NO protege sus endpoints. `require_modulo` casi no se usa — la mayoría de routers aplican su nivel con helpers locales (`_require_gestion`, `_require_supervisor`). Hasta 2026-05-20 el router OT no chequeaba nivel y un operador con JWT creaba OT por curl (QA #2). **Antes de asumir "el router ya valida nivel", leé el handler.** Ver [[guard_nivel_endpoint_no_solo_ui]].

### Super administrador (IT-01 F3, planes/PLAN_MULTI_MUNICIPIO_F3.md)

- **Catálogo de módulos:** `modulos` es global, así que `PUT /admin/permisos/modulos/{codigo}` exige `require_super_admin` (cambiarlo afecta a todos los municipios) y queda en el registro (`catalogo_global`).
- **Módulos de `min_nivel_acceso = 0`** (hoy `municipios`) son exclusivos del super administrador:
  - `GET /modulos` no se los lista a los demás;
  - no se otorgan por permiso individual (`PUT /usuarios/{id}/modulos` → 422 «Ese módulo es exclusivo del super administrador»);
  - su nivel no se edita (422).
- **`modulos_permitidos` se llama con `nivel_real`**, no con el nivel efectivo: el super administrador tiene nivel efectivo 1 pero real 0, y solo así recibe los módulos de nivel 0. Lo hacen `require_modulo`, `/auth/me` y el login.
- **El sidebar oculta lo no permitido** con `[hidden]` sobre `.nav-flat__item`. Hasta el 2026-10-25 el `display: flex` del ítem pisaba el hidden y se veía todo (un nivel 4 veía ocho módulos ajenos): ahora hay una regla `.nav-flat__item[hidden] { display: none }` en `frontend/css/menu.css`.

## Supervisor jerárquico (mig 147, 2026-12-05)

`usuarios.es_jerarquico` (tilde que marca un administrador en Usuarios, solo vale para el nivel 2): `_resolver` de `services/municipios/modulos.py` le suma `MODULOS_JERARQUICO` (`bi`, `encuestas`) si el municipio los tiene; un override `permitido = FALSE` los sigue quitando. El alcance (todo el municipio o su gestión) no es un módulo: lo decide `services/alcance_datos.py` (ver skill `modulo-bi`).

## Módulos por municipio (IT-01 F4, 2026-10-27)

- `municipio_modulo (id_municipio, modulo_codigo, habilitado, min_nivel_acceso)`: cada municipio tiene sus módulos y su nivel mínimo. `modulos` queda como catálogo global (nombre, nivel por defecto).
- **Un módulo deshabilitado da 404** en todos sus endpoints: cada router lleva `dependencies=[Depends(modulo_habilitado(...))]` (tabla `MODULOS_POR_ROUTER` en `services/municipios/modulos.py`). Router nuevo de un módulo deshabilitable ⇒ sumarlo ahí. Los efectos sin request (cron, dispatcher, avisos, autoasignación) consultan `modulo_esta_habilitado` antes de actuar.
- `modulos_permitidos(db, id_usuario, nivel, id_municipio)` combina el municipio con el override por usuario. El sidebar del shell oculta además los módulos que la identidad no lista (`modulos_habilitados`).
- Fijos (`MODULOS_FIJOS`: usuarios, admin_tablas, padrones, municipios) no se deshabilitan (422). Dependencias (`DEPENDENCIAS_MODULOS`): 422 «{modulo} necesita {dependencia} habilitado.». La Guardia vive en `turnos` y exige `emergencias`.
- **Quién toca qué:** el administrador del municipio edita el nivel (1-5) en Usuarios → Catálogo de módulos; solo el super habilita o deshabilita (403 para el resto), desde ahí o desde la ficha del municipio.
