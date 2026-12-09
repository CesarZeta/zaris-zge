# PLAN — Registro previo del vecino y de la empresa en toda transacción

> **Estado: F1 hecha el 2026-11-23; F2, F3, F4 y F5 el 2026-11-24. COMPLETO. César eligió la opción B (§4): la cuenta es requisito en todo. Cuentas de §5
> creadas el 2026-11-23.**
> Avance en [`ESTADO.md`](../ESTADO.md).

## 1. Definiciones de César (2026-11-21 y 2026-11-23)

1. **Todo empieza por el registro de la persona** y después, eventualmente, de sus empresas. Vale igual cuando el
   vecino se autogestiona y cuando lo atiende un agente municipal.
2. Para cargar **cualquier transacción** (reclamo, turno, entrada, trámite) el dato del vecino es obligatorio y tiene
   que estar **previamente cargado** en el sistema.
3. **Call center:** el agente exige los datos, da de alta a la persona y recién ahí registra el reclamo.
4. **Única excepción: las emergencias.** También pueden buscar al vecino (es recomendable), pero por el apremio se
   permite seguir sin ese dato.
5. **El alta de persona humana y jurídica** se hace con una interfaz similar en el backoffice y del lado del vecino,
   ocultando algún dato si hiciera falta (no se espera que haga falta).
6. **Vocabulario:** reclamo, relevamiento, turno, entrada y trámite son **tipos de transacción**. El **canal** es la
   interfaz por la que se registra: call center, app del vecino, web del portal del vecino, app de agentes.

## 2. Realidad verificada (2026-11-23, código y producción)

| Circuito | Persona obligatoria | Exige cuenta del portal |
|---|---|---|
| Trámites (backoffice y portal) | Sí | **Sí** (`services/tramites/alta.py`) |
| Reclamos (backoffice) | Sí (`POST /reclamos` pide `id_ciudadano`) | No |
| Turnos (backoffice) | Sí (0 turnos sin persona) | No |
| Entradas (backoffice) | Sí (0 reservas sin persona) | No |
| Reclamos, turnos y entradas (app del vecino) | Sí, sale del token | Sí, por definición |
| **Página pública de turnos** (`#/turnos-autoservicio`) | **La crea con solo el DNI y datos de relleno** | No |
| **Página pública de un evento** (`#/autoservicio/<token>`) | **La crea con solo el DNI y datos de relleno** | No |
| Relevamientos | No lleva vecino | No corresponde |
| Emergencias | Opcional | Exceptuadas |

- En producción no hay ningún reclamo, turno ni reserva sin persona. Los que no tienen cuenta son fichas anteriores:
  de 953 vecinos activos de San Andrés, 7 tienen cuenta (250 son del generador demo y 91 fichas demo de funcionarios,
  que por regla no reciben cuenta nunca).
- Las dos páginas públicas usan `buscar_o_crear_ciudadano_por_dni` (fecha 1900-01-01, CUIL = DNI, correo inventado).
  En producción crearon **1** vecino así.
- **Alta de persona:** los mismos datos de los dos lados, salvo el tipo de documento (solo en el backoffice) y la
  contraseña (solo del lado del vecino). El alta del backoffice crea la cuenta y manda el correo de activación.
- **Alta de empresa:** existe en el backoffice. Del lado del vecino **no hay pantalla** (el endpoint
  `POST /publico/alta/empresa` está en el backend y ninguna app lo usa).

## 3. Fases propuestas

- **F1 — Cerrar el alta con solo el DNI. HECHA (2026-11-23).** Las dos páginas públicas dejan de reservar: muestran la prestación o el
  evento y llevan a ingresar o a registrarse en el portal del vecino. El backend responde 410 en los dos POST anónimos
  y se retira `buscar_o_crear_ciudadano_por_dni`. Los links ya emitidos para ver o cancelar un turno o una reserva
  siguen funcionando. Los botones «copiar enlace» de Turnos, Entradas y Agenda pasan a dar la URL del portal.
- **F2 — Backoffice: atender empieza por el registro. HECHA (2026-11-24; detalle en §7).** En reclamos, turnos, entradas y trámites, el buscador de
  vecino ofrece dar de alta a la persona **sin perder lo que se estaba cargando** (modal, no otra pantalla) y vuelve
  con el vecino elegido. Mismo control en el backend para los cuatro circuitos (según §4).
- **F3 — Registro del vecino en el portal y en la app, y después su usuario** (§6). **HECHA (2026-11-24; detalle en §8).**
- **F4 — Alta de empresa del lado del vecino** (portal y app), con los mismos datos que el backoffice, para el vecino
  ya registrado. **HECHA (2026-11-24; detalle en §9).**
- **F5 — Igualar las dos altas de persona** (tipo de documento, textos y validaciones) y documentar. **HECHA (2026-11-24; detalle en §9).**

**No cambia:** emergencias (incluidos SOS y pánico), Guardia (viene de una emergencia), relevamientos, subreclamos y
retrabajos (heredan el vecino del reclamo original). Lo ya cargado no se toca.

## 4. Decisión de César (2026-11-23): la cuenta es requisito

«Es requisito para cualquier vecino tener un usuario, como así también un agente municipal: cualquiera que opere con una
cuenta tiene que tener los datos de ciudadano. Nadie puede estar no identificado con sus datos completos en la base de
personas; por lo tanto ninguna transacción es válida si no tiene un contacto de vecino o empresa en su remitente.»

- **Vecino:** sin cuenta no hay reclamo, turno, entrada ni trámite, por ninguna vía (opción B).
- **Agente:** toda cuenta interna tiene su ficha de persona (verificado en prod el 2026-11-23: las 93 cuentas del
  municipio la tienen; la del super administrador no es de ningún municipio).
- **Relevamiento:** su remitente es la persona de quien lo carga. Se deriva de la cuenta (`usuarios.id_ciudadano`) y sin
  ficha vinculada el alta da 403. No se copia en `reclamos.id_ciudadano`, porque esa columna es el vecino al que se le
  avisa y se le encuesta (definición del 2026-11-22: un relevamiento no avisa ni encuesta).
- **Emergencias:** exceptuadas.

## 5. Cuentas para los vecinos ya cargados — HECHO (2026-11-23, OK de César)

**853 cuentas pendientes de activación creadas en prod, sin correos** (backup `_backup_cuentas_vecino_2026_11_23`,
con RLS). Verificado después: 860 de 953 vecinos con cuenta, 0 correos, 0 duplicadas; sin cuenta quedan las 91 fichas
demo de funcionarios y 2 vecinos con datos incompletos. Lo que sigue es la medición previa.

Medido en prod el 2026-11-23 sobre los 953 vecinos activos de San Andrés:

| Grupo | Vecinos | Datos completos | Con cuenta |
|---|---|---|---|
| Cargados | 612 | 610 | 7 |
| Del generador demo | 250 | 250 | 0 |
| Fichas demo de funcionarios (DNI 99.000.000+) | 91 | 0 | 0 (por regla) |

Sin hacer nada, F2 bloquea a 946 hasta abrir y guardar su ficha. **Propuesta:** crear la cuenta pendiente de activación,
**sin mandar correos**, a los 853 que tienen los datos completos y no la tienen. Cada vecino la activa cuando quiera
desde «Ya estoy registrado en el municipio». Quedan por completar a mano 2 vecinos. Las fichas demo de funcionarios
siguen sin cuenta de vecino: no pueden figurar como vecino de una transacción hasta cargar su DNI real.

## 6. El camino del vecino (definición de César, 2026-11-23)

1. Entra por el **portal web en un navegador** o **bajando la aplicación**.
2. **Primero se registra** con sus datos completos, desde ahí mismo.
3. Una vez registrado y dado de alta, **se le ofrece generar su usuario**, que es con lo que ingresa.
4. Ingresa con su **número de usuario o su número de documento** y su contraseña. Si la pierde, la recuperación de
   siempre.

| Paso | Hoy (verificado 2026-11-23) | Qué cambia |
|---|---|---|
| Entrar | Portal y app son la misma PWA (`zaris-vecinos`) | Nada |
| Registrarse | La PWA abre otra página, `frontend/alta-vecino.html`, en otra pestaña | Pantalla de registro **dentro** del portal y de la app; la página vieja redirige ahí |
| Orden | Datos y contraseña juntos; después verifica el correo | Datos → verifica el correo (alta) → **recién ahí genera el usuario y elige la contraseña** |
| Ya cargado por el municipio | «Ya estoy registrado»: correo y elige contraseña | Igual, terminando en la misma pantalla de generar el usuario |
| Ingreso | Solo DNI + contraseña (`LoginCiudadanoIn.dni`) | **DNI o número de usuario** |
| Número de usuario | No existe | Lo asigna el sistema al generar el usuario; se ve en el perfil y en el correo |
| Recuperación | Por DNI, con correo | Igual, aceptando también el número de usuario |

Reemplaza la decisión del 2026-06-12 («la app no pide datos de ficha»): desde ahora el registro se hace también en la app.
El alta por un agente ya sigue este orden (ficha → correo → el vecino elige su contraseña).

## 7. F2, cómo quedó (2026-11-24)

- **Backend:** un solo control, `exigir_cuenta_vecino` (`services/cuenta_vecino.py`), con tres motivos de 422: sin cuenta, ficha
  con DNI de prueba, vecino dado de baja. Lo llaman el alta de reclamo, el cambio de vecino de un reclamo (que además no puede
  quedar sin vecino), el subreclamo a nombre de otra persona (si hereda, no pide nada), el turno, la reserva, la ocupación de
  tipo turno de la Agenda y el trámite (iniciador y representante). Toda vía nueva lo llama.
- **Pantalla:** `RegistroVecinoModal` abre la ficha completa sobre lo que se está cargando y vuelve con el vecino elegido. La
  usan todos los `CiudadanoSearch`; con `exigirCuenta`, elegir un vecino sin cuenta abre su ficha para completarla. Es la misma
  ficha de la pantalla de Ciudadanos (`useFichaCiudadano`), y con el tilde de representante ofrece cargar la empresa.
- **Datos demo:** el generador crea a sus vecinos con la cuenta pendiente.
- **Smoke:** `backend/smoke_registro_previo.py` (35/35, con barrera y sin ella).
- **Fuera de alcance:** un trámite iniciado por una empresa sin representante no pide cuenta de nadie (la empresa es el remitente).

## 8. F3, cómo quedó (2026-11-24)

- **PWA:** `/registro` (datos completos, sin contraseña), `/activar` (confirma el correo al abrir el enlace y después genera
  el usuario), ingreso y recuperación con DNI o número de usuario; el número se ve en Configuración y llega por correo.
- **Número de usuario:** 6 dígitos desde 100001, correlativo por municipio (mig 143). Formato elegido por Claude para que no se
  confunda con un DNI; las cuentas que ya estaban activas recibieron el suyo.
- **Backend:** `POST /publico/auth/confirmar-correo`, `asignar_numero_usuario`, `identificador` en el ingreso y la recuperación.
- **Página vieja:** `frontend/alta-vecino.html` redirige a `{portal}/registro`; el QR del shell, Config → Identidad y las
  páginas públicas ya usan esa dirección.
- **Domicilio:** en las dos altas, si la sugerencia es la calle sin número, se conserva la altura tipeada.
- **Smokes:** `smoke_alta_portal_links.py` (39/39, con barrera y sin ella) y el circuito navegado en local.

## 9. F4 y F5, cómo quedaron (2026-11-24)

- **Empresas del vecino:** Configuración → «Mis empresas» en la PWA (`/empresas`, `/empresas/nueva`), con los mismos datos que el
  backoffice. Backend `publico_empresas.py` (listado y catálogos); el alta sigue siendo `POST /publico/alta/empresa`, con el
  representante del token. El CUIT se compara por dígitos en las dos altas (hay filas viejas con guiones).
- **Altas igualadas:** tipo de documento (DNI o pasaporte) en las dos, teléfono de 10 dígitos, CUIL que corresponde al DNI y
  fecha de nacimiento posible. En el backoffice, esos controles rigen para el alta; una ficha vieja se sigue pudiendo editar.
- **Nadie se crea con datos de relleno:** `POST /publico/auth/registrar` responde 410, y en Emergencias el contacto eventual se
  vincula a su ficha o se registra con la ficha completa («Registrar como vecino»).
- **Smokes:** `smoke_publico_empresas.py` 16/16, `smoke_publico_auth.py` 15/15, `smoke_emergencias.ps1` 65/65,
  `smoke_aislamiento.py` 0 fallas.
- **Queda afuera:** operar un trámite o un reclamo en nombre de la empresa desde la PWA (segunda etapa de los trámites del vecino).
