"""
ZARIS API — Rutas del módulo BUC (Base Única de Ciudadanos).
Endpoints: /api/v1/buc/
"""
import logging
from datetime import date, datetime, time, timedelta
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy import select, or_, and_, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db
from app.core.auth import cortar_sesiones, get_current_user, require_admin
from app.core.municipio import municipio_actual
from app.services.municipios.modulos import modulos_permitidos_lote
from app.services.municipios.tope import cupo, exigir_cupo
from app.models.buc import (
    Usuario, Nacionalidad, TipoRepresentacion, Actividad,
    Ciudadano, Empresa, CiudadanoEmpresa
)
import bcrypt

from app.schemas.buc import (
    UsuarioCreate, UsuarioUpdate, UsuarioOut,
    NacionalidadOut, TipoRepresentacionOut, ActividadOut,
    CiudadanoCreate, CiudadanoUpdate, CiudadanoOut, CiudadanoConNacionalidad,
    EmpresaCreate, EmpresaUpdate, EmpresaOut, EmpresaConActividad,
    CiudadanoEmpresaCreate, CiudadanoEmpresaOut, CiudadanoEmpresaTipoIn, RepresentanteEmpresaOut,
    CuentaZarisIn, CuentaZarisOut, CuentasCiudadanoOut, CuentaVecinoEstado, CuentaZarisEstado,
    IdentidadValidarIn, IdentidadRevocarIn, BajaCuentaVecinoIn,
)
from app.services import identidad as svc_identidad
from app.services import representacion as svc_representacion
from app.services.tramites import auth as svc_tramites_auth
from app.services import baja_cuenta as svc_baja
from app.services.cuenta_vecino import (
    MSG_FICHA_DEMO, asegurar_cuenta_vecino, cuenta_de_baja, es_ficha_demo, vecinos_con_cuenta, vecinos_de_baja,
)
from app.services.cuenta_zaris import (
    MSG_FALTAN_DATOS_ZARIS, crear_cuenta_zaris_desde_ficha, crear_usuario_interno,
    exigir_admin_funcionario, sincronizar_agente_desde_ficha,
)
from app.services.notificaciones import notificar_agente_nuevo
from app.services.super_admin import EMAIL_RESERVADO, email_reservado_super_admin
from app.services.alcance_datos import SOLO_SUPERVISOR
from app.utils.orden import clausula_orden, descripcion_orden

# Guard a nivel router: TODO endpoint del módulo BUC exige JWT válido (scope agente).
# Esto cubre los GET de búsqueda/catálogo además de las mutaciones — ningún
# consumidor es público (la App Vecinos usa el router /publico/*, no /buc/*).
# Cualquier endpoint nuevo en este router queda protegido por defecto.
router = APIRouter(
    prefix="/api/v1/buc",
    tags=["BUC"],
    dependencies=[Depends(get_current_user)],
)
logger = logging.getLogger("zaris.buc")


async def exigir_escritura_padron(current_user: dict = Depends(get_current_user)) -> None:
    """El Consultor (nivel 5) es de solo lectura (CLAUDE.md §3). Va en TODA mutación del padrón: el
    módulo Padrones lo ven los cinco niveles, así que el sidebar no alcanza."""
    if int(current_user.get("nivel_acceso", 99)) > 4:
        raise HTTPException(403, "El perfil Consultor es de solo lectura: no puede modificar el padrón.")


ESCRITURA_PADRON = [Depends(exigir_escritura_padron)]


# ═══════════════════════════════════════════════════════════════
# USUARIOS
# ═══════════════════════════════════════════════════════════════

# SELECT base que enriquece cada usuario con el nombre de su subárea (LEFT JOIN,
# porque los usuarios externos / sin subárea tienen id_subarea NULL). La gestión
# que se muestra es la del AGENTE 1:1 (fuente del scope, §3); la de la tabla
# usuarios queda de respaldo para los externos sin agente (2026-10-21).
_USUARIO_SELECT = """
    SELECT u.id_usuario, u.nombre, u.nivel_acceso, u.username, u.email, u.id_cargo,
           u.id_municipio, u.activo, u.cuil, u.buc_acceso,
           COALESCE(ag.id_subarea, u.id_subarea) AS id_subarea, s.nombre AS subarea_nombre, u.es_externo,
           u.es_jerarquico,
           u.debe_cambiar_password, u.id_ciudadano,
           u.fecha_alta, u.fecha_modif, u.fecha_ultimo_login
    FROM usuarios u
    LEFT JOIN agentes ag ON ag.id_usuario = u.id_usuario AND ag.activo = TRUE
    LEFT JOIN subarea s ON s.id_subarea = COALESCE(ag.id_subarea, u.id_subarea)
"""


async def _modulos_permitidos_batch(db: AsyncSession, usuarios: list[dict], id_municipio: int) -> None:
    """Puebla in-place `modulos_permitidos` en cada dict de usuario (modelo híbrido §30 sobre los
    módulos habilitados del municipio, IT-01 F4), con dos consultas para todo el lote."""
    lote = await modulos_permitidos_lote(db, [(u["id_usuario"], u["nivel_acceso"]) for u in usuarios],
                                         id_municipio)
    for u in usuarios:
        u["modulos_permitidos"] = lote.get(u["id_usuario"], [])


@router.get("/usuarios/{id}/login-log")
async def historial_logins(
    id: int,
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Historial de accesos (auditoría) de un usuario, más reciente primero.

    IDOR guard: solo el Administrador (nivel 1) puede ver logs ajenos; el resto
    solo el propio (IP + user-agent son datos sensibles de trazabilidad).
    """
    if not await db.scalar(text("SELECT 1 FROM usuarios WHERE id_usuario = :id AND id_municipio = :mun"),
                           {"id": id, "mun": id_municipio}):
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    if current_user.get("nivel_acceso") != 1 and current_user.get("id_usuario") != id:
        raise HTTPException(
            status_code=403,
            detail="Sin permiso para ver este historial de accesos",
        )
    r = await db.execute(text("""
        SELECT id_login_log, fecha_login, ip, user_agent
        FROM usuario_login_log
        WHERE id_usuario = :id AND id_municipio = :mun
        ORDER BY fecha_login DESC
        LIMIT :lim
    """), {"id": id, "lim": limit, "mun": id_municipio})
    return [dict(row._mapping) for row in r.fetchall()]


# Lectura de cuentas internas: solo el administrador (2026-10-21). Las consume
# únicamente el módulo Usuarios (min_nivel 1); antes cualquier logueado veía el
# email, CUIL, nivel y último acceso de todas las cuentas.
@router.get("/usuarios/buscar", response_model=list[UsuarioOut],
            responses={403: {"description": "Solo el administrador lee las cuentas internas"}})
async def buscar_usuario(
    q: str = Query(..., min_length=1, description="Nombre, username o CUIL"),
    tipo: str = Query("auto", description="'numero' para CUIL/username, 'texto' para nombre, 'auto' para detectar"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
    id_municipio: int = Depends(municipio_actual),
):
    """Buscar usuarios por nombre, username o CUIL."""
    es_numerico = tipo == "numero" or (tipo == "auto" and q.replace("-", "").isdigit())
    if es_numerico:
        cond = "(u.cuil ILIKE :q OR u.username ILIKE :q)"
    else:
        cond = "(u.nombre ILIKE :q OR u.username ILIKE :q)"
    r = await db.execute(text(
        _USUARIO_SELECT + f" WHERE u.id_municipio = :mun AND {cond} ORDER BY u.nombre OFFSET :off LIMIT :lim"
    ), {"q": f"%{q}%", "off": offset, "lim": limit, "mun": id_municipio})
    rows = [dict(row._mapping) for row in r.fetchall()]
    await _modulos_permitidos_batch(db, rows, id_municipio)
    return rows


@router.get("/usuarios", response_model=list[UsuarioOut],
            responses={403: {"description": "Solo el administrador lee las cuentas internas"}})
async def listar_usuarios(
    solo_activos: bool = Query(True, description="Filtrar solo usuarios activos"),
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
    id_municipio: int = Depends(municipio_actual),
):
    """Listar usuarios del municipio (maestro del módulo Usuarios)."""
    where = " WHERE u.id_municipio = :mun" + (" AND u.activo = TRUE" if solo_activos else "")
    r = await db.execute(text(_USUARIO_SELECT + where + " ORDER BY u.nombre"), {"mun": id_municipio})
    rows = [dict(row._mapping) for row in r.fetchall()]
    await _modulos_permitidos_batch(db, rows, id_municipio)
    return rows


@router.get("/usuarios/cupo",
            responses={403: {"description": "Solo el administrador lee las cuentas internas"}})
async def cupo_usuarios(db: AsyncSession = Depends(get_db), _admin: dict = Depends(require_admin),
                        id_municipio: int = Depends(municipio_actual)):
    """Cuentas internas activas del municipio y su tope (`maximo` null = sin tope); `aviso` desde el 90 %."""
    return await cupo(db, id_municipio)


@router.get("/usuarios/{id}", response_model=UsuarioOut,
            responses={403: {"description": "Solo el administrador lee las cuentas internas"}})
async def obtener_usuario(id: int, db: AsyncSession = Depends(get_db),
                          _admin: dict = Depends(require_admin),
                          id_municipio: int = Depends(municipio_actual)):
    """Obtener usuario por ID."""
    r = await db.execute(text(_USUARIO_SELECT + " WHERE u.id_usuario = :id AND u.id_municipio = :mun"),
                         {"id": id, "mun": id_municipio})
    row = r.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    d = dict(row._mapping)
    await _modulos_permitidos_batch(db, [d], id_municipio)
    return d


@router.get("/subareas/buscar")
async def buscar_subareas(
    q: str = Query("", description="Texto libre sobre nombre de subárea o área"),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Buscador predictivo de subáreas (para el form de Usuarios).
    Devuelve id, nombre de subárea y nombre del área a la que pertenece."""
    params = {"lim": limit, "mun": id_municipio}
    where = "WHERE s.activo = TRUE AND s.id_municipio = :mun"
    if q.strip():
        where += " AND (s.nombre ILIKE :q OR a.nombre ILIKE :q)"
        params["q"] = f"%{q.strip()}%"
    r = await db.execute(text(f"""
        SELECT s.id_subarea, s.nombre, a.nombre AS area_nombre
        FROM subarea s
        LEFT JOIN area a ON a.id_area = s.id_area
        {where}
        ORDER BY s.nombre
        LIMIT :lim
    """), params)
    return [dict(row._mapping) for row in r.fetchall()]


@router.post("/usuarios", response_model=UsuarioOut, status_code=201)
async def crear_usuario(
    data: UsuarioCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
    id_municipio: int = Depends(municipio_actual),
):
    """Alta de usuario interno (Maestros → Usuarios), en el municipio de quien la crea.

    El sistema genera una contraseña temporal aleatoria, la manda por email y marca
    `debe_cambiar_password=TRUE` (Fase 3): el usuario deberá elegir una nueva en su
    primer ingreso. Si el cliente igualmente manda `password` (seeds/compat), se
    respeta y NO se fuerza el cambio. La lógica vive en `services/cuenta_zaris.py`,
    compartida con el alta desde la ficha del ciudadano (`/ciudadanos/{id}/cuenta-zaris`).
    """
    usuario = await crear_usuario_interno(db, data=data, background_tasks=background_tasks,
                                          id_municipio=id_municipio)
    await db.commit()
    await db.refresh(usuario)
    await notificar_agente_nuevo(usuario.id_usuario, background_tasks=background_tasks)
    return usuario


@router.put("/usuarios/{id}", response_model=UsuarioOut)
async def modificar_usuario(
    id: int,
    data: UsuarioUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
    id_municipio: int = Depends(municipio_actual),
):
    """Modificar datos de usuario. Si se envía 'password', se re-hashea."""
    result = await db.execute(select(Usuario).where(Usuario.id_usuario == id,
                                                    Usuario.id_municipio == id_municipio))
    usuario = result.scalars().first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    update_data = data.model_dump(exclude_unset=True)
    if update_data.get("id_subarea") is not None and not await db.scalar(text(
            "SELECT 1 FROM subarea WHERE id_subarea = :s AND id_municipio = :m"),
            {"s": update_data["id_subarea"], "m": id_municipio}):
        raise HTTPException(status_code=422, detail="Subárea inexistente")
    if update_data.get("email") and await email_reservado_super_admin(db, update_data["email"]):
        raise HTTPException(status_code=409, detail=EMAIL_RESERVADO)
    if "password" in update_data:
        update_data["password_hash"] = bcrypt.hashpw(update_data.pop("password").encode(), bcrypt.gensalt()).decode()

    # Tilde «Jerárquico» (mig 147, spec Vecino 360 §8.1b): solo vale para un supervisor (nivel 2).
    # Marcarlo en otro nivel es un error; cambiar de nivel lo apaga, así no reaparece si vuelve a 2.
    nivel_final = update_data.get("nivel_acceso", usuario.nivel_acceso)
    if update_data.get("es_jerarquico") and nivel_final != 2:
        raise HTTPException(status_code=422, detail=SOLO_SUPERVISOR)
    if nivel_final != 2 and usuario.es_jerarquico:
        update_data["es_jerarquico"] = False
    if update_data.get("es_jerarquico") is None:
        update_data.pop("es_jerarquico", None)

    campos_modificados = list(update_data.keys())
    for field, value in update_data.items():
        setattr(usuario, field, value)

    # Gestión con una sola fuente: la del AGENTE, que es la que usa el scoping
    # (§3). Si se cambia desde Usuarios, se escribe también en el agente 1:1
    # (antes quedaban distintas — pendiente de ESTADO 2026-10-13).
    if update_data.get("id_subarea") is not None:
        await db.execute(text("""
            UPDATE agentes SET id_subarea = :s, fecha_modificacion = NOW()
             WHERE id_usuario = :id AND activo = TRUE
        """), {"s": update_data["id_subarea"], "id": id})

    # Email de contacto del agente = el de la cuenta, salvo que la persona tenga
    # ficha en la BUC (ahí manda la ficha, services/cuenta_zaris.py). 2026-10-21.
    if update_data.get("email") and usuario.id_ciudadano is None:
        await db.execute(text("""
            UPDATE agentes SET email = :e, fecha_modificacion = NOW()
             WHERE id_usuario = :id AND activo = TRUE
        """), {"e": update_data["email"], "id": id})

    # Politica de renovacion (mig 96): un reset de password por admin tambien
    # reinicia el reloj de vigencia. UPDATE crudo porque el modelo ORM puede no
    # mapear la columna nueva (reference_columna_db_no_mapeada_en_orm).
    if "password_hash" in update_data:
        await db.execute(text(
            "UPDATE usuarios SET password_actualizada_en = NOW() WHERE id_usuario = :id"
        ), {"id": id})
        await cortar_sesiones(db, id)  # IT-01 F6.1: la clave nueva corta las sesiones abiertas

    await db.commit()
    await db.refresh(usuario)
    logger.info("MODIFICACION usuario | id=%s | username=%s | campos=%s",
                usuario.id_usuario, usuario.username, campos_modificados)
    return usuario


@router.put("/usuarios/{id}/estado", response_model=UsuarioOut)
async def cambiar_estado_usuario(
    id: int,
    activo: bool = Query(..., description="true para reactivar, false para dar de baja"),
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_admin),
    id_municipio: int = Depends(municipio_actual),
):
    """Dar de alta o de baja a un usuario (soft delete).

    Guards anti-lockout (hallazgo 2026-07-16, pasó en QA local): un admin se
    desactivó a sí mismo y quedó afuera (401 en el próximo request, reactivado
    por DB). Ni auto-baja ni dejar el municipio sin administradores activos.
    """
    result = await db.execute(select(Usuario).where(Usuario.id_usuario == id,
                                                    Usuario.id_municipio == id_municipio))
    usuario = result.scalars().first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    if not activo:
        if usuario.id_usuario == admin["id_usuario"]:
            raise HTTPException(
                status_code=422,
                detail="No podés desactivar tu propio usuario (te quedarías sin acceso). Pedile a otro administrador que lo haga.",
            )
        if usuario.activo and usuario.nivel_acceso == 1:
            otros_admins = await db.scalar(
                select(func.count()).select_from(Usuario).where(
                    Usuario.nivel_acceso == 1,
                    Usuario.activo == True,  # noqa: E712
                    Usuario.id_usuario != id,
                    Usuario.id_municipio == id_municipio,
                )
            )
            if not otros_admins:
                raise HTTPException(
                    status_code=422,
                    detail="No se puede desactivar al último administrador activo del municipio.",
                )

    if activo and not usuario.activo:
        await exigir_cupo(db, id_municipio)
    usuario.activo = activo
    await db.commit()
    await db.refresh(usuario)
    accion = "REACTIVACION" if activo else "BAJA"
    logger.info("%s usuario | id=%s | username=%s", accion, usuario.id_usuario, usuario.username)
    return usuario


# ═══════════════════════════════════════════════════════════════
# CATÁLOGOS
# ═══════════════════════════════════════════════════════════════

@router.get("/nacionalidades", response_model=list[NacionalidadOut])
async def listar_nacionalidades(db: AsyncSession = Depends(get_db)):
    """Listar todas las nacionalidades."""
    result = await db.execute(select(Nacionalidad).order_by(Nacionalidad.pais))
    return result.scalars().all()


@router.get("/actividades", response_model=list[ActividadOut])
async def listar_actividades(db: AsyncSession = Depends(get_db)):
    """Listar todas las actividades CLAE."""
    result = await db.execute(select(Actividad).order_by(Actividad.descripcion))
    return result.scalars().all()


@router.get("/tipo-representacion", response_model=list[TipoRepresentacionOut])
async def listar_tipo_representacion(db: AsyncSession = Depends(get_db)):
    """Listar tipos de representación ciudadano-empresa."""
    result = await db.execute(select(TipoRepresentacion).order_by(TipoRepresentacion.id))
    return result.scalars().all()


# ═══════════════════════════════════════════════════════════════
# CIUDADANOS
# ═══════════════════════════════════════════════════════════════

def _filtro_alta(col, desde: Optional[date], hasta: Optional[date]) -> list:
    """Rango de `fecha_alta` (timestamp sin zona): [desde 00:00, hasta+1 00:00)."""
    conds = []
    if desde is not None:
        conds.append(col >= datetime.combine(desde, time.min))
    if hasta is not None:
        conds.append(col < datetime.combine(hasta + timedelta(days=1), time.min))
    return conds


# Listado del padrón (§23): texto, fechas y orden los resuelve el SQL — con un
# padrón real, filtrar u ordenar en pantalla solo lo cargado escondería filas.
_ORDEN_CIUDADANOS = {
    "nombre": ("lower(ciudadanos.apellido)", "lower(ciudadanos.nombre)"),
    "documento": "lpad(ciudadanos.doc_nro, 12, '0')",
    "cuil": "ciudadanos.cuil",
    "email": "lower(ciudadanos.email)",
    "estado": "ciudadanos.activo",
    "alta": "ciudadanos.fecha_alta",
}


@router.get("/ciudadanos", response_model=list[CiudadanoOut])
async def listar_ciudadanos(
    response: Response,
    solo_activos: bool = Query(True),
    q: Optional[str] = Query(None, max_length=100, description="Cada palabra debe aparecer en apellido, nombre, email, documento o CUIL"),
    desde: Optional[date] = Query(None, description="Fecha de alta desde (inclusive)"),
    hasta: Optional[date] = Query(None, description="Fecha de alta hasta (inclusive)"),
    orden: Optional[str] = Query(None, description=descripcion_orden(_ORDEN_CIUDADANOS, "más reciente primero")),
    dir: str = Query("asc", pattern="^(asc|desc)$"),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=1_000_000),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Listar ciudadanos (vista previa y listado). Header `X-Total-Count`: total sin paginar."""
    order_sql = clausula_orden(orden, dir, _ORDEN_CIUDADANOS,
                               desempate="ciudadanos.id_ciudadano",
                               por_defecto="ciudadanos.id_ciudadano DESC")
    conds = _filtro_alta(Ciudadano.fecha_alta, desde, hasta)
    conds.append(Ciudadano.id_municipio == id_municipio)
    if solo_activos:
        conds.append(Ciudadano.activo == True)
    for tok in (q or "").split():
        conds.append(or_(
            Ciudadano.apellido.ilike(f"%{tok}%"),
            Ciudadano.nombre.ilike(f"%{tok}%"),
            Ciudadano.email.ilike(f"%{tok}%"),
            Ciudadano.doc_nro.ilike(f"%{tok}%"),
            Ciudadano.cuil.ilike(f"%{tok}%"),
        ))

    total = (await db.execute(select(func.count()).select_from(Ciudadano).where(*conds))).scalar_one()
    stmt = select(Ciudadano).where(*conds).order_by(text(order_sql)).offset(offset).limit(limit)
    result = await db.execute(stmt)
    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return result.scalars().all()


@router.get("/ciudadanos/buscar", response_model=list[CiudadanoOut])
async def buscar_ciudadano(
    response: Response,
    q: str = Query(..., min_length=1, description="DNI, CUIL, teléfono, email o nombre/apellido"),
    tipo: str = Query("auto", description="'numero' (DNI/CUIL/tel), 'texto' (nombre/apellido/email), 'auto'"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """
    Búsqueda flexible de ciudadanos del municipio. En modo `auto`:
    - Si el query es solo dígitos (ignorando guiones/espacios/paréntesis),
      busca en `doc_nro`, `cuil` y `telefono` — todos comparados con dígitos
      normalizados (matchea "(11) 6429-5018" con "1164295018").
    - Si tiene letras, hace `AND` multi-palabra: cada palabra debe matchear
      en alguno de `apellido`, `nombre` o `email`. "calabro elisa" encuentra
      "Calabro Elisabeth Graciela" — el OR del comportamiento previo daba
      muchos falsos positivos.

    Header `X-Total-Count`: total de matches sin paginar (para mostrar
    "y N más" en el frontend).
    """
    q_clean = q.strip()
    soloDigits = q_clean.translate(str.maketrans("", "", " -()._"))
    es_numerico = tipo == "numero" or (tipo == "auto" and soloDigits.isdigit() and len(soloDigits) >= 3)

    if es_numerico:
        # Normalizamos las columnas removiendo separadores comunes
        digits_expr = lambda col: func.regexp_replace(col, r"[^0-9]", "", "g")
        cond = or_(
            digits_expr(Ciudadano.doc_nro).ilike(f"%{soloDigits}%"),
            digits_expr(Ciudadano.cuil).ilike(f"%{soloDigits}%"),
            digits_expr(Ciudadano.telefono).ilike(f"%{soloDigits}%"),
        )
    else:
        # AND multi-palabra: cada token debe matchear en algún campo de texto
        tokens = [t for t in q_clean.split() if t]
        if not tokens:
            response.headers["X-Total-Count"] = "0"
            return []
        cond = and_(*[
            or_(
                Ciudadano.apellido.ilike(f"%{tok}%"),
                Ciudadano.nombre.ilike(f"%{tok}%"),
                Ciudadano.email.ilike(f"%{tok}%"),
            )
            for tok in tokens
        ])

    base_filter = (Ciudadano.activo == True, Ciudadano.id_municipio == id_municipio, cond)

    # Total sin paginar (para X-Total-Count)
    total_q = select(func.count()).select_from(Ciudadano).where(*base_filter)
    total = (await db.execute(total_q)).scalar_one()

    page_q = (
        select(Ciudadano)
        .where(*base_filter)
        .order_by(Ciudadano.apellido, Ciudadano.nombre)
        .offset(offset)
        .limit(limit)
    )
    vecinos = (await db.execute(page_q)).scalars().all()
    ids = [v.id_ciudadano for v in vecinos]
    con_cuenta = await vecinos_con_cuenta(db, ids)
    de_baja = await vecinos_de_baja(db, ids)
    for v in vecinos:
        v.tiene_cuenta = v.id_ciudadano in con_cuenta
        v.cuenta_de_baja = v.id_ciudadano in de_baja
    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return vecinos


@router.get("/ciudadanos/verificar-duplicado")
async def verificar_duplicado_ciudadano(
    campo: str = Query(..., description="Campo a verificar: email, teléfono, cuil, doc_nro"),
    valor: str = Query(..., description="Valor a buscar"),
    excluir_id: Optional[int] = Query(None, description="ID a excluir (para edición)"),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Verificar si ya existe un ciudadano del municipio con ese valor en el campo dado."""
    campo_map = {
        "email": Ciudadano.email,
        "telefono": Ciudadano.telefono,
        "cuil": Ciudadano.cuil,
        "doc_nro": Ciudadano.doc_nro,
    }
    if campo not in campo_map:
        raise HTTPException(status_code=400, detail=f"Campo '{campo}' no soportado")

    col = campo_map[campo]
    q = select(Ciudadano).where(col == valor, Ciudadano.activo == True, Ciudadano.id_municipio == id_municipio)
    if excluir_id:
        q = q.where(Ciudadano.id_ciudadano != excluir_id)
    result = await db.execute(q)
    c = result.scalars().first()
    if c:
        return {"existe": True, "id": c.id_ciudadano, "nombre": f"{c.apellido}, {c.nombre}", "cuil": c.cuil}
    return {"existe": False}


@router.post("/ciudadanos", response_model=CiudadanoOut, status_code=201,
             dependencies=ESCRITURA_PADRON)
async def crear_ciudadano(
    data: CiudadanoCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Alta de ciudadano en el municipio de quien la carga.

    Además de crear la persona en el padrón (BUC), crea automáticamente su CUENTA
    de App Vecinos (credencial sin password + token de activación) y dispara el mail
    de activación al email cargado. El vecino abre el mail, se loguea y elige su
    propia clave (§38 Camino B). El email es obligatorio (lo exige CiudadanoCreate).

    Con el tilde «funcionario del municipio» (mig 110) el mismo guardado crea también
    su cuenta ZARIS (backoffice + app de agentes) con `cuenta_zaris` (nivel, subárea,
    usuario): solo Administrador (403) y los tres datos son obligatorios (422).
    """
    if data.es_funcionario:
        exigir_admin_funcionario(current_user)
        if data.cuenta_zaris is None:
            raise HTTPException(status_code=422, detail=MSG_FALTAN_DATOS_ZARIS)

    existing = await db.execute(
        select(Ciudadano).where(
            Ciudadano.doc_tipo == data.doc_tipo,
            Ciudadano.doc_nro == data.doc_nro,
            Ciudadano.id_municipio == id_municipio,
        )
    )
    if existing.scalars().first():
        raise HTTPException(
            status_code=409,
            detail=f"Ya existe un ciudadano con {data.doc_tipo} {data.doc_nro}"
        )

    existing_cuil = await db.execute(
        select(Ciudadano).where(Ciudadano.cuil == data.cuil, Ciudadano.id_municipio == id_municipio)
    )
    if existing_cuil.scalars().first():
        raise HTTPException(status_code=409, detail=f"Ya existe un ciudadano con CUIL {data.cuil}")

    # El email debe ser único entre cuentas de App Vecinos activas (lo exige la
    # cuenta de portal que vamos a crear). Mismo criterio que POST /publico/auth/registrar.
    email_norm = (data.email or "").lower().strip()
    dup_email = await db.execute(
        text("""
            SELECT cc.id_ciudadano FROM ciudadano_credencial cc
              JOIN ciudadanos c ON c.id_ciudadano = cc.id_ciudadano
             WHERE LOWER(c.email) = :email AND cc.activo = TRUE AND c.activo = TRUE
               AND c.id_municipio = :mun
             LIMIT 1
        """),
        {"email": email_norm, "mun": id_municipio},
    )
    if dup_email.fetchone():
        raise HTTPException(
            status_code=409,
            detail="Ya existe una cuenta de App Vecinos con ese email.",
        )

    ciudadano = Ciudadano(**data.model_dump(exclude={"cuenta_zaris"}), id_municipio=id_municipio)
    db.add(ciudadano)
    await db.flush()  # obtener id_ciudadano sin cerrar la tx (la cuenta va en la misma)

    # El agente cargó la ficha completa en el form → el vecino NO pasa por el paso 2
    # (completar ficha) al loguearse: entra directo al portal. ficha_completa NO está
    # mapeada en el modelo ORM, por eso UPDATE directo (igual que estado_validacion).
    await db.execute(
        text("UPDATE ciudadanos SET ficha_completa = TRUE WHERE id_ciudadano = :id"),
        {"id": ciudadano.id_ciudadano},
    )

    # Crear la cuenta de App Vecinos + encolar mail de activación (idempotente).
    await asegurar_cuenta_vecino(
        db,
        id_ciudadano=ciudadano.id_ciudadano,
        nombre=ciudadano.nombre,
        apellido=ciudadano.apellido,
        email=email_norm,
        id_municipio=id_municipio,
        id_usuario_alta=current_user.get("id_usuario"),
        background_tasks=background_tasks,
    )

    # Funcionario: la cuenta ZARIS nace en la misma transacción (la de vecino ya está).
    usuario_zaris = None
    if data.es_funcionario and data.cuenta_zaris is not None:
        usuario_zaris, _ = await crear_cuenta_zaris_desde_ficha(
            db, ciudadano=ciudadano, data=data.cuenta_zaris, admin=current_user,
            background_tasks=background_tasks,
        )

    await db.commit()
    await db.refresh(ciudadano)
    if usuario_zaris is not None:
        await notificar_agente_nuevo(usuario_zaris.id_usuario, background_tasks=background_tasks)

    logger.info(
        "ALTA ciudadano + cuenta vecino | id=%s | doc=%s %s | cuil=%s | nombre=%s %s | email=%s | usuario_zaris=%s",
        ciudadano.id_ciudadano, ciudadano.doc_tipo, ciudadano.doc_nro,
        ciudadano.cuil, ciudadano.apellido, ciudadano.nombre, email_norm,
        getattr(usuario_zaris, "username", None),
    )
    return ciudadano


@router.post(
    "/ciudadanos/{id}/cuenta-vecino",
    dependencies=ESCRITURA_PADRON,
    responses={422: {"description": "El ciudadano no tiene email, o es una ficha demo (DNI de prueba)"},
               409: {"description": "El correo de la ficha ya es de otra cuenta del portal"}},
)
async def crear_cuenta_vecino_existente(
    id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """
    Crea (o reenvía la activación de) la cuenta de App Vecinos para un ciudadano YA
    existente en la BUC. Es la vía de mostrador para vecinos pre-existentes que no
    pasaron por el alta unificada (que ya crea la cuenta automáticamente).

    Idempotente vía asegurar_cuenta_vecino: cuenta ya activada -> no toca nada
    (enviado=False); credencial sin activar -> regenera el token y reenvía el mail.
    """
    result = await db.execute(
        select(Ciudadano).where(Ciudadano.id_ciudadano == id, Ciudadano.activo == True,
                                Ciudadano.id_municipio == id_municipio)
    )
    ciudadano = result.scalars().first()
    if not ciudadano:
        raise HTTPException(status_code=404, detail="Ciudadano no encontrado")
    if es_ficha_demo(ciudadano.doc_tipo, ciudadano.doc_nro):
        raise HTTPException(status_code=422, detail=MSG_FICHA_DEMO)

    email = (ciudadano.email or "").strip()
    if not email:
        raise HTTPException(
            status_code=422,
            detail="El ciudadano no tiene email cargado. Cargale el email primero (es el canal de activación).",
        )

    enviado = await asegurar_cuenta_vecino(
        db,
        id_ciudadano=ciudadano.id_ciudadano,
        nombre=ciudadano.nombre or "",
        apellido=ciudadano.apellido or "",
        email=email,
        id_municipio=ciudadano.id_municipio,
        id_usuario_alta=current_user.get("id_usuario"),
        background_tasks=background_tasks,
        reabrir=True,  # con la conformidad del vecino, reabre una cuenta dada de baja (mig 152)
    )
    if not enviado and await cuenta_de_baja(db, ciudadano.id_ciudadano):
        # Sigue de baja: el correo de la ficha ya es de otra cuenta activa del municipio.
        await db.rollback()
        raise HTTPException(status_code=409,
                            detail="Ese correo ya es de otra cuenta del portal. Corregí el correo de la ficha.")
    await db.commit()
    return {"enviado": enviado, "ya_activada": not enviado, "email": email}


@router.post(
    "/ciudadanos/{id}/cuenta-zaris",
    response_model=CuentaZarisOut,
    status_code=201,
    responses={
        403: {"description": "Solo el Administrador (nivel 1) crea cuentas de funcionario"},
        409: {"description": "El ciudadano ya tiene cuenta ZARIS, o el username/email ya existen"},
        422: {"description": "El ciudadano no está marcado como funcionario o no tiene email"},
    },
)
async def crear_cuenta_zaris(
    id: int,
    data: CuentaZarisIn,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(require_admin),
    id_municipio: int = Depends(municipio_actual),
):
    """
    Crea la cuenta ZARIS (backoffice + app de agentes) de un ciudadano marcado como
    FUNCIONARIO del municipio (mig 110, planes/PLAN_CUENTAS_FUNCIONARIO.md). Un clic, dos
    credenciales: el usuario interno (clave temporal por mail + cambio forzado, agente 1:1
    con los datos reales de la ficha) y, si la persona todavía no la tenía, la cuenta de
    vecino (activación por link). La clave de vecino NO sirve para entrar a ZARIS.
    """
    result = await db.execute(
        select(Ciudadano).where(Ciudadano.id_ciudadano == id, Ciudadano.activo == True,
                                Ciudadano.id_municipio == id_municipio)
    )
    ciudadano = result.scalars().first()
    if not ciudadano:
        raise HTTPException(status_code=404, detail="Ciudadano no encontrado")
    usuario, cuenta_vecino_creada = await crear_cuenta_zaris_desde_ficha(
        db, ciudadano=ciudadano, data=data, admin=admin, background_tasks=background_tasks,
    )
    await db.commit()
    await notificar_agente_nuevo(usuario.id_usuario, background_tasks=background_tasks)
    return CuentaZarisOut(
        id_usuario=usuario.id_usuario,
        username=usuario.username,
        email=usuario.email,
        nivel_acceso=usuario.nivel_acceso,
        mail_enviado=bool(usuario.debe_cambiar_password),
        cuenta_vecino_creada=cuenta_vecino_creada,
    )


@router.get("/ciudadanos/{id}/cuentas", response_model=CuentasCiudadanoOut)
async def estado_cuentas_ciudadano(id: int, db: AsyncSession = Depends(get_db),
                                   id_municipio: int = Depends(municipio_actual)):
    """Estado de las dos cuentas de una persona de la BUC: App Vecinos (sin cuenta /
    pendiente de activar / activa) y ZARIS (usuario vinculado por mig 110, o ninguno).
    Alimenta los chips de la ficha del ciudadano."""
    doc = (await db.execute(
        text("SELECT doc_tipo, doc_nro FROM ciudadanos WHERE id_ciudadano = :id AND activo = TRUE "
             "AND id_municipio = :mun"), {"id": id, "mun": id_municipio}
    )).fetchone()
    if not doc:
        raise HTTPException(status_code=404, detail="Ciudadano no encontrado")
    ficha_demo = es_ficha_demo(doc.doc_tipo, doc.doc_nro)

    cred = (await db.execute(
        text("""SELECT cc.activado, cc.activo, cc.baja_en, c.email, m.origen AS baja_origen,
                       NULLIF(TRIM(u.nombre), '') AS baja_por
                  FROM ciudadano_credencial cc
                  JOIN ciudadanos c ON c.id_ciudadano = cc.id_ciudadano
                  LEFT JOIN LATERAL (
                        SELECT mv.origen, mv.id_usuario FROM ciudadano_cuenta_movimiento mv
                         WHERE mv.id_ciudadano = cc.id_ciudadano AND mv.tipo = 'baja'
                         ORDER BY mv.id_ciudadano_cuenta_movimiento DESC LIMIT 1) m ON NOT cc.activo
                  LEFT JOIN usuarios u ON u.id_usuario = m.id_usuario
                 WHERE cc.id_ciudadano = :id
                 LIMIT 1"""),
        {"id": id},
    )).fetchone()
    if not cred:
        vecino = CuentaVecinoEstado(estado="sin_cuenta", ficha_demo=ficha_demo)
    elif not cred.activo:
        vecino = CuentaVecinoEstado(estado="baja", email=cred.email, ficha_demo=ficha_demo, baja_en=cred.baja_en,
                                    baja_origen=cred.baja_origen, baja_por=cred.baja_por)
    else:
        vecino = CuentaVecinoEstado(estado="activa" if cred.activado else "pendiente", email=cred.email,
                                    ficha_demo=ficha_demo)

    usr = (await db.execute(
        text("""SELECT id_usuario, username, nivel_acceso, activo, debe_cambiar_password
                  FROM usuarios WHERE id_ciudadano = :id
                 ORDER BY activo DESC, id_usuario DESC LIMIT 1"""),
        {"id": id},
    )).fetchone()
    zaris = CuentaZarisEstado(**dict(usr._mapping)) if usr else None
    return CuentasCiudadanoOut(vecino=vecino, zaris=zaris,
                               identidad_validada=await svc_identidad.identidad_validada(db, id))


@router.get("/ciudadanos/{id}", response_model=CiudadanoConNacionalidad)
async def obtener_ciudadano(id: int, db: AsyncSession = Depends(get_db),
                            id_municipio: int = Depends(municipio_actual)):
    """Obtener ciudadano por ID con datos de nacionalidad."""
    result = await db.execute(
        select(Ciudadano)
        .options(selectinload(Ciudadano.nacionalidad))
        .where(Ciudadano.id_ciudadano == id, Ciudadano.activo == True, Ciudadano.id_municipio == id_municipio)
    )
    ciudadano = result.scalars().first()
    if not ciudadano:
        raise HTTPException(status_code=404, detail="Ciudadano no encontrado")
    out = CiudadanoConNacionalidad.model_validate(ciudadano)
    out.identidad_validada = await svc_identidad.identidad_validada(db, id)
    return out


@router.get("/ciudadanos/{id}/cuenta-vecino/baja/previa",
            responses={403: {"description": "Solo el administrador da de baja la cuenta del portal"}})
async def previa_baja_cuenta_vecino(id: int, db: AsyncSession = Depends(get_db),
                                    _admin: dict = Depends(require_admin),
                                    id_municipio: int = Depends(municipio_actual)):
    """Lo que el vecino tiene en curso y qué le pasa con la baja de su cuenta del portal (mig 152)."""
    await _ciudadano_del_municipio(db, id, id_municipio)
    return await svc_baja.abierto_del_vecino(db, id, id_municipio)


@router.post("/ciudadanos/{id}/cuenta-vecino/baja",
             responses={403: {"description": "Solo el administrador da de baja la cuenta del portal"},
                        409: {"description": "La cuenta ya está dada de baja"}})
async def baja_cuenta_vecino(id: int, data: BajaCuentaVecinoIn, background_tasks: BackgroundTasks,
                             db: AsyncSession = Depends(get_db), admin: dict = Depends(require_admin),
                             id_municipio: int = Depends(municipio_actual)):
    """Un administrador da de baja la cuenta del portal a pedido del vecino (ventanilla, nota), con motivo.
    Mismo efecto que la baja que hace el vecino desde su perfil (Ley 25.326, mig 152)."""
    await _ciudadano_del_municipio(db, id, id_municipio)
    out = await svc_baja.dar_baja_cuenta(db, id_ciudadano=id, id_municipio=id_municipio, origen="municipio",
                                         id_usuario=admin.get("id_usuario"), motivo=data.motivo,
                                         background_tasks=background_tasks)
    await db.commit()
    return out


async def _ciudadano_del_municipio(db: AsyncSession, id: int, id_municipio: int) -> None:
    ok = (await db.execute(
        text("SELECT 1 FROM ciudadanos WHERE id_ciudadano = :id AND activo = TRUE AND id_municipio = :mun"),
        {"id": id, "mun": id_municipio})).fetchone()
    if not ok:
        raise HTTPException(status_code=404, detail="Ciudadano no encontrado")


@router.post(
    "/ciudadanos/{id}/identidad/validar",
    status_code=201,
    responses={
        403: {"description": "Solo Atención, Supervisor o Administrador con perfil de agente validan identidad"},
        409: {"description": "La identidad del vecino ya está validada"},
    },
)
async def validar_identidad_ciudadano(
    id: int,
    data: IdentidadValidarIn,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """El agente vio el documento del vecino en persona y deja constancia en su ficha."""
    if current_user.get("nivel_acceso", 99) > 3:
        raise HTTPException(status_code=403, detail="Tu nivel no permite validar la identidad de un vecino")
    agente = await svc_tramites_auth.resolver_agente_desde_usuario(current_user["id_usuario"], db)
    if not agente:
        raise HTTPException(status_code=403, detail="Tu usuario no tiene un perfil de agente municipal: "
                                                    "validar una identidad lo firma un agente")
    await _ciudadano_del_municipio(db, id, id_municipio)
    await svc_identidad.validar_identidad(
        db, id_ciudadano=id, id_municipio=id_municipio, id_agente=agente["id_agente"],
        id_usuario=current_user["id_usuario"], documento_presentado=data.documento_presentado.strip(),
        observacion=(data.observacion or "").strip() or None)
    await db.commit()
    return {"identidad_validada": await svc_identidad.identidad_validada(db, id)}


@router.post(
    "/ciudadanos/{id}/identidad/revocar",
    responses={
        403: {"description": "Solo Supervisor o Administrador revocan una validación de identidad"},
        404: {"description": "El vecino no tiene una validación de identidad activa"},
    },
)
async def revocar_identidad_ciudadano(
    id: int,
    data: IdentidadRevocarIn,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    if current_user.get("nivel_acceso", 99) > 2:
        raise HTTPException(status_code=403, detail="Solo un Supervisor o un Administrador revoca una validación de identidad")
    agente = await svc_tramites_auth.resolver_agente_desde_usuario(current_user["id_usuario"], db)
    await _ciudadano_del_municipio(db, id, id_municipio)
    await svc_identidad.revocar_identidad(
        db, id_ciudadano=id, id_agente=(agente or {}).get("id_agente"),
        id_usuario=current_user["id_usuario"], motivo=data.motivo.strip())
    await db.commit()
    return {"identidad_validada": None}


@router.put(
    "/ciudadanos/{id}",
    response_model=CiudadanoOut,
    dependencies=ESCRITURA_PADRON,
    responses={
        403: {"description": "Perfil Consultor (solo lectura), o tilde de funcionario sin ser Administrador"},
        422: {"description": "Funcionario sin cuenta ZARIS: faltan nivel, subárea y usuario"},
    },
)
async def modificar_ciudadano(
    id: int,
    data: CiudadanoUpdate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Modificar ciudadano existente (update parcial).

    Guardar la ficha también garantiza sus cuentas (§38 Camino B + mig 110):
    - App Vecinos: si la persona no tiene NINGUNA credencial y tiene email, se le crea
      y se le manda la activación (fichas anteriores a la unificación de junio). Si ya
      existe, activa o pendiente, no se toca: editar un teléfono no manda mails.
    - ZARIS: con el tilde «funcionario» y sin usuario vinculado, el guardado crea la
      cuenta con `cuenta_zaris` (nivel, subárea, usuario). Solo Administrador: un nivel
      2-5 no puede poner el tilde (403) y, si la ficha ya lo tenía sin cuenta, guarda
      igual sin crearla. Si la persona ya tiene cuenta, `cuenta_zaris` se ignora.
    """
    result = await db.execute(
        select(Ciudadano).where(Ciudadano.id_ciudadano == id, Ciudadano.activo == True,
                                Ciudadano.id_municipio == id_municipio)
    )
    ciudadano = result.scalars().first()
    if not ciudadano:
        raise HTTPException(status_code=404, detail="Ciudadano no encontrado")

    update_data = data.model_dump(exclude_unset=True)
    update_data.pop("cuenta_zaris", None)  # no es columna: se procesa aparte
    es_admin = current_user.get("nivel_acceso") == 1
    if update_data.get("es_funcionario") is True and not ciudadano.es_funcionario:
        exigir_admin_funcionario(current_user)

    campos_modificados = list(update_data.keys())
    for field, value in update_data.items():
        setattr(ciudadano, field, value)
    await db.flush()

    email = (ciudadano.email or "").strip().lower()

    # Cuenta de App Vecinos: solo si no existe ninguna credencial (ni activa ni dada de
    # baja). Un email ya usado por la cuenta de OTRA persona no frena el guardado: queda
    # «sin cuenta» (los chips lo muestran) y se registra en el log.
    cuenta_vecino_creada = False
    if email:
        tiene_cred = await db.scalar(
            text("SELECT 1 FROM ciudadano_credencial WHERE id_ciudadano = :id LIMIT 1"), {"id": id}
        )
        if not tiene_cred:
            dup_email = await db.scalar(
                text("""
                    SELECT 1 FROM ciudadano_credencial cc
                      JOIN ciudadanos c ON c.id_ciudadano = cc.id_ciudadano
                     WHERE LOWER(c.email) = :email AND cc.activo = TRUE AND c.activo = TRUE
                       AND c.id_ciudadano <> :id AND c.id_municipio = :mun
                     LIMIT 1
                """),
                {"email": email, "id": id, "mun": id_municipio},
            )
            if dup_email:
                logger.warning("MODIFICACION ciudadano %s: sin cuenta de App Vecinos, el email %s ya "
                               "pertenece a la cuenta de otra persona", id, email)
            else:
                cuenta_vecino_creada = await asegurar_cuenta_vecino(
                    db,
                    id_ciudadano=ciudadano.id_ciudadano,
                    nombre=ciudadano.nombre or "",
                    apellido=ciudadano.apellido or "",
                    email=email,
                    id_municipio=id_municipio,
                    id_usuario_alta=current_user.get("id_usuario"),
                    background_tasks=background_tasks,
                )

    # Cuenta ZARIS del funcionario (mig 110).
    usuario_zaris = None
    if ciudadano.es_funcionario:
        tiene_usuario = await db.scalar(
            text("SELECT 1 FROM usuarios WHERE id_ciudadano = :id LIMIT 1"), {"id": id}
        )
        if not tiene_usuario:
            if data.cuenta_zaris is not None:
                exigir_admin_funcionario(current_user)
                usuario_zaris, _ = await crear_cuenta_zaris_desde_ficha(
                    db, ciudadano=ciudadano, data=data.cuenta_zaris, admin=current_user,
                    background_tasks=background_tasks,
                )
            elif es_admin:
                raise HTTPException(status_code=422, detail=MSG_FALTAN_DATOS_ZARIS)

    # La ficha es la única fuente de los datos personales del agente (2026-10-20).
    agentes_sync = await sincronizar_agente_desde_ficha(db, ciudadano)

    await db.commit()
    await db.refresh(ciudadano)
    if usuario_zaris is not None:
        await notificar_agente_nuevo(usuario_zaris.id_usuario, background_tasks=background_tasks)

    logger.info(
        "MODIFICACION ciudadano | id=%s | cuil=%s | campos=%s | por=%s | cuenta_vecino_creada=%s | usuario_zaris=%s | agente_sync=%s",
        ciudadano.id_ciudadano, ciudadano.cuil, campos_modificados, current_user.get("id_usuario"),
        cuenta_vecino_creada, getattr(usuario_zaris, "username", None), agentes_sync,
    )
    return ciudadano


@router.put("/ciudadanos/{id}/estado", response_model=CiudadanoOut,
            dependencies=ESCRITURA_PADRON)
async def cambiar_estado_ciudadano(
    id: int,
    activo: bool = Query(..., description="true para reactivar, false para dar de baja"),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Dar de baja o reactivar un ciudadano (soft delete)."""
    result = await db.execute(select(Ciudadano).where(Ciudadano.id_ciudadano == id,
                                                      Ciudadano.id_municipio == id_municipio))
    ciudadano = result.scalars().first()
    if not ciudadano:
        raise HTTPException(status_code=404, detail="Ciudadano no encontrado")
    ciudadano.activo = activo
    await db.commit()
    await db.refresh(ciudadano)
    accion = "REACTIVACION" if activo else "BAJA"
    logger.info("%s ciudadano | id=%s | cuil=%s", accion, ciudadano.id_ciudadano, ciudadano.cuil)
    return ciudadano


@router.get("/ciudadanos/{id}/empresas-vinculadas")
async def obtener_empresas_vinculadas(id: int, db: AsyncSession = Depends(get_db),
                                      id_municipio: int = Depends(municipio_actual)):
    """Obtener las empresas vinculadas a un ciudadano (via tabla ciudadano_empresa)."""
    if not await db.scalar(text("SELECT 1 FROM ciudadanos WHERE id_ciudadano = :id AND id_municipio = :mun"),
                           {"id": id, "mun": id_municipio}):
        raise HTTPException(status_code=404, detail="Ciudadano no encontrado")
    result = await db.execute(
        select(CiudadanoEmpresa)
        .options(
            selectinload(CiudadanoEmpresa.empresa),
            selectinload(CiudadanoEmpresa.tipo_representacion)
        )
        .where(
            CiudadanoEmpresa.id_ciudadano == id,
            CiudadanoEmpresa.activo == True
        )
    )
    relaciones = result.scalars().all()
    datos = []
    for rel in relaciones:
        emp = rel.empresa
        if emp and emp.activo:
            datos.append({
                "id_relacion":            rel.id,
                "id_empresa":             emp.id_empresa,
                "cuit":                   emp.cuit,
                "nombre":                 emp.nombre,
                "telefono":               emp.telefono,
                "email":                  emp.email,
                "calle":                  emp.calle,
                "localidad":              emp.localidad,
                "provincia":              emp.provincia,
                "id_actividad":           emp.id_actividad,
                "tipo_representacion":    rel.tipo_representacion.tipo if rel.tipo_representacion else None,
                "id_tipo_representacion": rel.id_tipo_representacion,
                "puede_actuar":           bool(rel.tipo_representacion and rel.tipo_representacion.puede_actuar),
                "validacion":             await svc_representacion.representacion_validada(db, rel.id),
            })
    return datos


# ═══════════════════════════════════════════════════════════════
# EMPRESAS
# ═══════════════════════════════════════════════════════════════

_ORDEN_EMPRESAS = {
    "nombre": "lower(empresas.nombre)",
    "cuit": "empresas.cuit",
    "localidad": "lower(empresas.localidad)",
    "provincia": "lower(empresas.provincia)",
    "estado": "empresas.activo",
    "alta": "empresas.fecha_alta",
}


@router.get("/empresas", response_model=list[EmpresaOut])
async def listar_empresas(
    response: Response,
    solo_activos: bool = Query(True),
    q: Optional[str] = Query(None, max_length=100, description="Cada palabra debe aparecer en el nombre, el email o el CUIT (con o sin guiones)"),
    desde: Optional[date] = Query(None, description="Fecha de alta desde (inclusive)"),
    hasta: Optional[date] = Query(None, description="Fecha de alta hasta (inclusive)"),
    orden: Optional[str] = Query(None, description=descripcion_orden(_ORDEN_EMPRESAS, "más reciente primero")),
    dir: str = Query("asc", pattern="^(asc|desc)$"),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=1_000_000),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Listar empresas (vista previa y listado). Header `X-Total-Count`: total sin paginar."""
    order_sql = clausula_orden(orden, dir, _ORDEN_EMPRESAS,
                               desempate="empresas.id_empresa",
                               por_defecto="empresas.id_empresa DESC")
    conds = _filtro_alta(Empresa.fecha_alta, desde, hasta)
    conds.append(Empresa.id_municipio == id_municipio)
    if solo_activos:
        conds.append(Empresa.activo == True)
    cuit_digitos = func.regexp_replace(Empresa.cuit, r"[^0-9]", "", "g")
    for tok in (q or "").split():
        alternativas = [Empresa.nombre.ilike(f"%{tok}%"), Empresa.email.ilike(f"%{tok}%")]
        tok_digitos = "".join(ch for ch in tok if ch.isdigit())
        if tok_digitos:
            alternativas.append(cuit_digitos.ilike(f"%{tok_digitos}%"))
        conds.append(or_(*alternativas))

    total = (await db.execute(select(func.count()).select_from(Empresa).where(*conds))).scalar_one()
    stmt = select(Empresa).where(*conds).order_by(text(order_sql)).offset(offset).limit(limit)
    result = await db.execute(stmt)
    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return result.scalars().all()

@router.get("/empresas/buscar", response_model=list[EmpresaOut])
async def buscar_empresa(
    q: str = Query(..., min_length=1, description="CUIT, Email o Nombre"),
    tipo: str = Query("auto", description="'numero' para CUIT, 'texto' para nombre, 'auto' para detectar"),
    limit: int = Query(20, ge=1, le=100, description="Máximo de resultados"),
    offset: int = Query(0, ge=0, description="Desplazamiento para paginación"),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Buscar empresa del municipio por CUIT, email o nombre (contains)."""
    es_numerico = tipo == "numero" or (tipo == "auto" and q.replace("-", "").isdigit())
    if es_numerico:
        q_normalizado = q.replace("-", "")
        cond = func.replace(Empresa.cuit, "-", "").ilike(f"%{q_normalizado}%")
    else:
        cond = or_(
            Empresa.nombre.ilike(f"%{q}%"),
            Empresa.email.ilike(f"%{q}%"),
        )
    query = (
        select(Empresa)
        .where(Empresa.activo == True, Empresa.id_municipio == id_municipio, cond)
        .order_by(Empresa.nombre)
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/empresas/verificar-duplicado")
async def verificar_duplicado_empresa(
    campo: str = Query(..., description="Campo a verificar: email, teléfono, cuit"),
    valor: str = Query(..., description="Valor a buscar"),
    excluir_id: Optional[int] = Query(None, description="ID a excluir (para edición)"),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Verificar si ya existe una empresa del municipio con ese valor en el campo dado."""
    campo_map = {
        "email": Empresa.email,
        "telefono": Empresa.telefono,
        "cuit": Empresa.cuit,
    }
    if campo not in campo_map:
        raise HTTPException(status_code=400, detail=f"Campo '{campo}' no soportado")

    col = campo_map[campo]
    q = select(Empresa).where(col == valor, Empresa.activo == True, Empresa.id_municipio == id_municipio)
    if excluir_id:
        q = q.where(Empresa.id_empresa != excluir_id)
    result = await db.execute(q)
    e = result.scalars().first()
    if e:
        return {"existe": True, "id": e.id_empresa, "nombre": e.nombre, "cuit": e.cuit}
    return {"existe": False}


@router.post("/empresas", response_model=EmpresaOut, status_code=201,
             dependencies=ESCRITURA_PADRON)
async def crear_empresa(
    data: EmpresaCreate,
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """
    Alta de empresa CON su vecino representante, en una sola transacción.

    Regla de negocio (BUC §2): toda empresa DEBE nacer vinculada a un vecino (persona
    física) como representante/contacto — no existen empresas huérfanas. El vínculo
    ciudadano_empresa se crea en la misma transacción que la empresa: si algo falla,
    no queda ni empresa suelta ni vínculo colgado.
    """
    # El vecino representante DEBE existir y estar activo
    cid = await db.execute(
        select(Ciudadano).where(
            Ciudadano.id_ciudadano == data.id_ciudadano, Ciudadano.activo == True,
            Ciudadano.id_municipio == id_municipio,
        )
    )
    if not cid.scalars().first():
        raise HTTPException(
            status_code=422,
            detail="La empresa requiere un vecino representante/contacto válido y activo.",
        )

    # Hay filas viejas con el CUIT con guiones: se compara por dígitos.
    existing = await db.execute(
        select(Empresa).where(func.regexp_replace(Empresa.cuit, r"\D", "", "g") == data.cuit,
                              Empresa.id_municipio == id_municipio)
    )
    if existing.scalars().first():
        raise HTTPException(status_code=409, detail=f"Ya existe una empresa con CUIT {data.cuit}")

    # Separar los campos del vínculo (no son columnas de Empresa)
    payload = data.model_dump()
    id_ciudadano = payload.pop("id_ciudadano")
    id_tipo_representacion = payload.pop("id_tipo_representacion")
    if id_tipo_representacion is None:
        from app.services.municipios.defectos import id_tipo_representacion_defecto
        id_tipo_representacion = await id_tipo_representacion_defecto(db, id_municipio)

    empresa = Empresa(**payload, id_municipio=id_municipio)
    db.add(empresa)
    await db.flush()  # obtiene empresa.id_empresa sin cerrar la transacción

    vinculo = CiudadanoEmpresa(
        id_ciudadano=id_ciudadano,
        id_empresa=empresa.id_empresa,
        id_tipo_representacion=id_tipo_representacion,
        id_municipio=id_municipio,
    )
    db.add(vinculo)

    await db.commit()
    await db.refresh(empresa)

    logger.info(
        "ALTA empresa | id=%s | cuit=%s | nombre=%s | representante=%s | tipo_rep=%s",
        empresa.id_empresa, empresa.cuit, empresa.nombre, id_ciudadano, id_tipo_representacion
    )
    return empresa


@router.get("/empresas/{id}", response_model=EmpresaConActividad)
async def obtener_empresa(id: int, db: AsyncSession = Depends(get_db),
                          id_municipio: int = Depends(municipio_actual)):
    """Obtener empresa por ID con datos de actividad."""
    result = await db.execute(
        select(Empresa)
        .options(selectinload(Empresa.actividad))
        .where(Empresa.id_empresa == id, Empresa.activo == True, Empresa.id_municipio == id_municipio)
    )
    empresa = result.scalars().first()
    if not empresa:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")
    return empresa


@router.put("/empresas/{id}", response_model=EmpresaOut,
            dependencies=ESCRITURA_PADRON)
async def modificar_empresa(
    id: int,
    data: EmpresaUpdate,
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Modificar empresa existente."""
    result = await db.execute(
        select(Empresa).where(Empresa.id_empresa == id, Empresa.activo == True,
                              Empresa.id_municipio == id_municipio)
    )
    empresa = result.scalars().first()
    if not empresa:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")

    update_data = data.model_dump(exclude_unset=True)
    campos_modificados = list(update_data.keys())
    for field, value in update_data.items():
        setattr(empresa, field, value)

    await db.commit()
    await db.refresh(empresa)

    logger.info(
        "MODIFICACION empresa | id=%s | cuit=%s | campos=%s | usuario=%s",
        empresa.id_empresa, empresa.cuit, campos_modificados, empresa.modificado_por
    )
    return empresa


@router.put("/empresas/{id}/estado", response_model=EmpresaOut,
            dependencies=ESCRITURA_PADRON)
async def cambiar_estado_empresa(
    id: int,
    activo: bool = Query(..., description="true para reactivar, false para dar de baja"),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Dar de baja o reactivar una empresa (soft delete)."""
    result = await db.execute(select(Empresa).where(Empresa.id_empresa == id,
                                                    Empresa.id_municipio == id_municipio))
    empresa = result.scalars().first()
    if not empresa:
        raise HTTPException(status_code=404, detail="Empresa no encontrada")
    empresa.activo = activo
    await db.commit()
    await db.refresh(empresa)
    accion = "REACTIVACION" if activo else "BAJA"
    logger.info("%s empresa | id=%s | cuit=%s", accion, empresa.id_empresa, empresa.cuit)
    return empresa


# ═══════════════════════════════════════════════════════════════
# CIUDADANO-EMPRESA (relación)
# ═══════════════════════════════════════════════════════════════

@router.get("/empresas/{id}/representantes", response_model=list[RepresentanteEmpresaOut])
async def listar_representantes_empresa(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Vinculaciones activas de la empresa con su tipo, si actúan, si tienen cuenta y su validación."""
    return await svc_representacion.listar_vinculaciones(db, id, id_municipio)


@router.post("/ciudadano-empresa", response_model=CiudadanoEmpresaOut, status_code=201,
             dependencies=ESCRITURA_PADRON,
             responses={409: {"description": svc_representacion.MSG_YA_VINCULADA}})
async def crear_relacion_ciudadano_empresa(
    data: CiudadanoEmpresaCreate,
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Vincula a una persona con cuenta del portal a una empresa (una vinculación activa por persona)."""
    id_rel = await svc_representacion.vincular(
        db, id_empresa=data.id_empresa, id_ciudadano=data.id_ciudadano,
        id_tipo_representacion=data.id_tipo_representacion, id_municipio=id_municipio)
    await db.commit()
    relacion = (await db.execute(select(CiudadanoEmpresa).where(CiudadanoEmpresa.id == id_rel))).scalars().first()
    logger.info(
        "VINCULACION ciudadano-empresa | ciudadano_id=%s | empresa_id=%s | tipo_rep=%s",
        relacion.id_ciudadano, relacion.id_empresa, relacion.id_tipo_representacion
    )
    return relacion


@router.put("/ciudadano-empresa/{id}/tipo", response_model=CiudadanoEmpresaOut, dependencies=ESCRITURA_PADRON)
async def cambiar_tipo_representacion(
    id: int,
    data: CiudadanoEmpresaTipoIn,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Cambia el tipo de representación: da de baja la vinculación y crea la nueva (la validación no pasa)."""
    id_rel = await svc_representacion.cambiar_tipo(
        db, id_vinculacion=id, id_tipo_representacion=data.id_tipo_representacion,
        id_municipio=id_municipio, id_usuario=current_user["id_usuario"])
    await db.commit()
    return (await db.execute(select(CiudadanoEmpresa).where(CiudadanoEmpresa.id == id_rel))).scalars().first()


@router.post(
    "/ciudadano-empresa/{id}/validar",
    status_code=201,
    responses={
        403: {"description": "Solo Atención, Supervisor o Administrador con perfil de agente validan una representación"},
        409: {"description": svc_representacion.MSG_YA_VALIDADA},
    },
)
async def validar_representacion_empresa(
    id: int,
    data: IdentidadValidarIn,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """El agente vio el estatuto o el poder y deja constancia de que la persona representa a la empresa."""
    if current_user.get("nivel_acceso", 99) > 3:
        raise HTTPException(status_code=403, detail="Tu nivel no permite validar una representación")
    agente = await svc_tramites_auth.resolver_agente_desde_usuario(current_user["id_usuario"], db)
    if not agente:
        raise HTTPException(status_code=403, detail="Tu usuario no tiene un perfil de agente municipal: "
                                                    "validar una representación lo firma un agente")
    await svc_representacion.validar_representacion(
        db, id_vinculacion=id, id_municipio=id_municipio, id_agente=agente["id_agente"],
        id_usuario=current_user["id_usuario"], documento_presentado=data.documento_presentado.strip(),
        observacion=(data.observacion or "").strip() or None)
    await db.commit()
    return {"validacion": await svc_representacion.representacion_validada(db, id)}


@router.post(
    "/ciudadano-empresa/{id}/revocar",
    responses={
        403: {"description": "Solo Supervisor o Administrador revocan una representación"},
        404: {"description": svc_representacion.MSG_SIN_VALIDACION},
    },
)
async def revocar_representacion_empresa(
    id: int,
    data: IdentidadRevocarIn,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    if current_user.get("nivel_acceso", 99) > 2:
        raise HTTPException(status_code=403, detail="Solo un Supervisor o un Administrador revoca una representación")
    agente = await svc_tramites_auth.resolver_agente_desde_usuario(current_user["id_usuario"], db)
    await svc_representacion.revocar_representacion(
        db, id_vinculacion=id, id_municipio=id_municipio, id_agente=(agente or {}).get("id_agente"),
        id_usuario=current_user["id_usuario"], motivo=data.motivo.strip())
    await db.commit()
    return {"validacion": None}


@router.put("/ciudadano-empresa/{id}/baja", dependencies=ESCRITURA_PADRON)
async def baja_vinculacion_empresa(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    id_municipio: int = Depends(municipio_actual),
):
    """Baja lógica de la vinculación: la persona deja de ver y de actuar en nombre de la empresa."""
    await svc_representacion.dar_de_baja(db, id_vinculacion=id, id_municipio=id_municipio,
                                         id_usuario=current_user["id_usuario"])
    await db.commit()
    return {"id": id, "activo": False}
