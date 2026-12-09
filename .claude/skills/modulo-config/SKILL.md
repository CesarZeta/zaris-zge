---
name: modulo-config
description: "Usar al trabajar en el módulo Config (React, admin-only) de ZARIS (archivos: web-app/src/modules/config/ — IdentidadView, SistemaView, ParametrosSistemaView, api/configApi.ts, hooks/useConfig.ts; helper compartido web-app/src/lib/shellNav.ts; endpoints: /api/v1/config/identidad, /api/v1/admin/permisos/*, /api/v1/admin/configuracion_general). Cubre los 2 tabs (Sistema tipado, Identidad — permisos/catálogo de módulos se mudaron al módulo Usuarios 2026-07-16), los bugs de navegación en iframe (window.location absoluto, NavLink relativo) y el quirk de configuracion_general.tipo NOT NULL en prod. Invocar ANTES de tocar cualquier tab, endpoint o navegación del módulo Config."
---

# Módulo Config (React) + estándar de verificación en la interfaz — §41

> **Nota:** el "Estándar OBLIGATORIO: verificar navegación/UI en la interfaz" (parte de §41) es una regla **transversal** y permanece en CLAUDE.md §41 — aplica a cualquier módulo React, no solo Config. Acá vive solo lo específico del módulo Config.

Módulo React `web-app/src/modules/config/` (ítem "configuración" del sidebar, `data-modulo="admin_tablas"` desde §39). Es admin-only — el backend exige `nivel_acceso=1` en `require_admin` (los endpoints de identidad y permisos). **Desde 2026-07-16 son 2 tabs** (Sistema · Identidad, en ese orden): "Permisos por usuario" y "Catálogo de módulos" se mudaron al módulo **Usuarios** (`web-app/src/modules/usuarios/`, ítem propio del sidebar); los paths viejos `/config/permisos` y `/config/modulos` redirigen. La tab Identidad ahora incluye también descripción + colores de marca de la App Vecinos (antes en Sistema). Tabla histórica de las 4 tabs (endpoints siguen válidos):

| Tab | Vista | Endpoint backend | Qué hace |
|---|---|---|---|
| Identidad | `IdentidadView` | `GET/PUT /api/v1/config/identidad` (+ `/logo-upload-url`) | Nombre y logo del municipio en el topbar. `app_nombre` ('GESTION ESTADO') es interno, NO editable (§14) — el PUT lo ignora. |
| Permisos por usuario | `UsuariosPermisosView` | `GET /api/v1/admin/permisos/usuarios/{id}/modulos` + `PUT` | Matriz de overrides por módulo (§30). Lista usuarios vía `GET /api/v1/admin/usuarios` (handler genérico admin_tablas). |
| Catálogo de módulos | `CatalogoModulosView` | `GET /api/v1/admin/permisos/modulos` + `PUT /{codigo}` | Editar `min_nivel_acceso` de cada módulo. |
| Sistema | `SistemaView` + `ParametrosSistemaView` | `GET /api/v1/admin/configuracion_general` + `PUT /{id_config}` | **Desde 2026-05-25:** pantalla de ajustes agrupada y tipada (toggle/number/text/color) sobre `configuracion_general`, secciones Encuestas / Reclamos y OT / App Vecinos / Otros. Debajo, atajos a Municipios/Maestros. Ver [[reference_config_sistema_pantalla_tipada]]. Clave nueva: seed (mig) + leer backend + sumar a `SECCIONES`. Sección «Reclamos y Órdenes de Trabajo»: desde 2026-10-23 incluye el toggle **`reclamos_asignacion_automatica`** (asignación automática general del municipio, mig 121; las excepciones por gestión van en Maestros → Subáreas, `asignacion_manual`). **`configuracion_general.tipo` y `activo` son NOT NULL SIN default en PROD** — al insertar una clave nueva, **pasarlos explícitos** o el INSERT falla. En local `tipo` existe con default `'string'` desde algún momento entre 2026-06-01 (cuando faltaba, patrón de detección en `migrations/75b_tramites_retencion_config.sql`) y 2026-10-23 (verificado); con ambos explícitos el mismo INSERT corre en los dos entornos (patrón `121b`). `municipio_nombre`/`logo` ocultos acá (se editan en Identidad). La gestión de usuarios NO vive en Config: es el módulo React Usuarios (`web-app/src/modules/usuarios/`, ítem propio del sidebar `#/usuarios`); el atajo "Usuarios del sistema" fue removido en la reorganización 2026-07-16. |

**Cliente API:** `web-app/src/modules/config/api/configApi.ts` + hooks en `hooks/useConfig.ts`. Los 3 endpoints existen, están registrados en `main.py` y las shapes coinciden. Verificado end-to-end en navegador 2026-05-22.

### Bugs de navegación cazados y resueltos (2026-05-22) — referencia para módulos React en iframe

Tres bugs distintos en este módulo, todos de **navegación**, ninguno detectable leyendo el código solo (ver estándar en CLAUDE.md §41):

1. **`window.location.href` absoluto rompe bajo `/zaris-zge/`** (commit `2246ada`). `SistemaView` e `ConfigLayout` (botón INICIO) caían a `window.location.href = '/${href}'` en el fallback → salta a `cesarzeta.github.io/${href}` SIN el subpath → 404 de GH Pages en el iframe (§32 Quirk 13). **Fix:** helper compartido `web-app/src/lib/shellNav.ts` (`shellNavigate` + `shellGoInicio`) que delega en `window.parent.shellNavigate` y solo en standalone dev resuelve el subpath. **Reusar este helper en cualquier módulo React que navegue al shell** en vez de reinventar el patrón.
2. **`NavLink to="x"` relativo expulsa al dashboard** (commit `ff7b0d4`). Los tabs usaban `to="permisos"` (relativo): estando en `/config/identidad`, React Router lo resolvía a `/config/identidad/permisos` (ruta inexistente) → catch-all `path:'*'` en `routes.tsx` → redirect a `/dashboard`. Solo se notaba **al clickear una tab** (la primera carga directa por URL funcionaba). **Fix:** paths ABSOLUTOS `to="/config/<tab>"`. **Regla:** en layouts con tabs internas usar paths absolutos, no relativos — el relativo anida contra la ruta actual completa.
3. **Tipos del API mentían** (commit `185f36d`, deuda menor): `app_nombre` figuraba en `IdentidadUpdate` (lo ignora el PUT) y `listarUsuarios` mandaba `?limit=200` que el handler genérico ignora. Alineados con el backend real.

### `admin_tablas` configuracion_general — mostrar `descripcion` en la preview (2026-05-22)

La tabla `configuracion_general` tiene columna `descripcion` con texto útil por parámetro, pero la vista previa de `admin_tablas.html` mostraba solo `clave` + `valor` (vía `composeLabel`/`composeMeta` genéricos). El admin veía claves crudas sin saber qué hacen. **Fix** (commit `fbda282`): caso especial en `renderVistaPrevia` para `tablaActual === 'configuracion_general'` que renderiza clave + descripción en gris debajo + valor a la derecha. `configuracion_general` **no tiene columna `activo`** (sin baja lógica) — borrar registros de basura es DELETE físico, no soft-delete.

### Super administrador (IT-01 F3, planes/PLAN_MULTI_MUNICIPIO_F3.md)

- **Sistema:** el super administrador ve dos solapas, «Del municipio» (el elegido en el selector «Operando en») y «Parámetros globales» (`ParametrosGlobalesView`, `GET`/`PUT /api/v1/super/config-global`).
  - Las globales son las filas sin municipio, salvo las `vapid_*`. Hoy es `password_renovacion_dias`, que ningún municipio sobrescribe.
  - El PUT valida por tipo en el servidor y queda en el registro (`config_global`).
- **Atajo «Municipios»:** lleva al módulo `/municipios` y solo lo ve el super administrador. Maestros → municipios quedó en solo lectura.
- **Identidad:** la pantalla lee `GET /config/identidad/actual` (autenticado, `municipio_actual`), que es el mismo municipio donde guarda el `PUT`. La identidad pública (`GET /config/identidad`) resuelve por la dirección, y para el super administrador mostraría otro municipio. El inicio y Mi perfil también usan `/actual`.

## Claves faltantes y valores por defecto (IT-01 F4, 2026-10-27)

- `guardar_config(db, clave, valor, id_municipio, tipo)` **inserta o actualiza** (antes solo actualizaba): Identidad ya no da 409 por una clave que el municipio no tiene.
- Config → Sistema muestra cada clave conocida aunque falte, con el valor que usa el backend (`DEFECTOS` en `ParametrosSistemaView.tsx`) y la nota «No está cargada…»; guardarla la crea (`POST /admin/configuracion_general` con su `tipo`). Clave nueva en la pantalla ⇒ sumar su default y su tipo a `DEFECTOS`.
- Claves que apuntan por id: `id_area_salud`, `id_espacio_guardia`, `id_nacionalidad_defecto`, `id_tipo_representacion_defecto`. Las siembra por nombre `resembrar_claves_por_id` (`services/municipios/alta.py`) en el alta y después de un vaciado.
- Geocoding: sin las tres `geo_bbox_*` válidas, **cualquier** municipio recibe 409 «El municipio no tiene configurada su zona de búsqueda» (desde 2026-10-28 tampoco San Andrés tiene respaldo).
- Zona de búsqueda en Sistema (2026-10-28): los tres campos se editan y se guardan juntos (`ZonaBusqueda`), con la validación de `lib/zonaBusqueda.ts` (espejo de `backend/app/core/geo_zona.py`, que además rechaza con 422 en `admin_tablas`). Pegar «lat, lon» de Google Maps en la latitud se reparte en los dos campos; la coma decimal se normaliza. `ParamRow` muestra el error del guardado (antes fallaba en silencio).
