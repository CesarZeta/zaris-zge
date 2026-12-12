"""
ZARIS API — Registro del super administrador visto por el municipio (IT-01 F3, Tarea 5).

GET /api/v1/auditoria/accesos-super → lo que hizo el super administrador en el municipio de la
request (spec §4: el administrador de cada municipio ve el registro de todo lo que hizo el super
administrador en su municipio). Solo lectura, nivel administrador. Las acciones globales
(id_municipio NULL) no las ve ningún municipio.

GET /api/v1/auditoria/accesos-historia-clinica → quién consultó cada historia clínica del municipio
(historia_clinica_acceso, mig 107). Solo el administrador; sin contenido clínico.
"""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_admin
from app.core.database import get_db
# Segunda barrera (IT-01 F6, excepción 5): pantallas globales del super y su registro de accesos.
from app.core.sistema import get_db_sistema
from app.core.municipio import municipio_actual
from app.services.accesos_super import ACCIONES, ETIQUETAS_ACCION
from app.utils.orden import clausula_orden, descripcion_orden

router = APIRouter(prefix="/api/v1/auditoria", tags=["Auditoría"])

# El orden por acción sigue al nombre que se ve, no al código interno.
_ETIQUETA_SQL = "CASE a.accion " + " ".join(
    f"WHEN '{k}' THEN '{v}'" for k, v in ETIQUETAS_ACCION.items()) + " ELSE a.accion END"
_ORDEN = {"fecha": "a.fecha_hora", "accion": _ETIQUETA_SQL, "usuario": "u.nombre"}


class AccesoSuperOut(BaseModel):
    id_super_admin_acceso: int
    fecha_hora: str
    id_municipio: int
    usuario: Optional[str] = None
    accion: str
    accion_etiqueta: Optional[str] = None
    metodo: Optional[str] = None
    ruta: Optional[str] = None
    detalle: Optional[str] = None


@router.get("/accesos-super", response_model=list[AccesoSuperOut])
async def listar_accesos_super(
    response: Response,
    desde: Optional[date] = Query(None, description="Fecha local del municipio, inclusive"),
    hasta: Optional[date] = Query(None, description="Fecha local del municipio, inclusive"),
    accion: Optional[str] = Query(None, max_length=30),
    orden: Optional[str] = Query(None, description=descripcion_orden(_ORDEN, "fecha, la más nueva primero")),
    dir: str = Query("asc", pattern="^(asc|desc)$"),
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0, le=1_000_000),
    db: AsyncSession = Depends(get_db_sistema),
    _admin: dict = Depends(require_admin),
    id_municipio: int = Depends(municipio_actual),
):
    if accion is not None and accion not in ACCIONES:
        raise HTTPException(422, f"accion inválida: {accion}")
    conds = ["a.id_municipio = :mun"]
    params: dict = {"mun": id_municipio, "lim": limit, "off": offset}
    if desde is not None:
        conds.append("(a.fecha_hora AT TIME ZONE m.zona_horaria)::date >= :desde")
        params["desde"] = desde
    if hasta is not None:
        conds.append("(a.fecha_hora AT TIME ZONE m.zona_horaria)::date <= :hasta")
        params["hasta"] = hasta
    if accion is not None:
        conds.append("a.accion = :accion")
        params["accion"] = accion
    where = " AND ".join(conds)
    desde_sql = """FROM super_admin_acceso a
                   JOIN municipios m ON m.id_municipio = a.id_municipio
                   LEFT JOIN usuarios u ON u.id_usuario = a.id_usuario"""
    orden_sql = clausula_orden(orden, dir, _ORDEN, desempate="a.id_super_admin_acceso",
                               por_defecto="a.fecha_hora DESC, a.id_super_admin_acceso DESC")
    total = await db.scalar(text(f"SELECT count(*) {desde_sql} WHERE {where}"), params)
    rows = await db.execute(text(f"""
        SELECT a.id_super_admin_acceso, to_char(a.fecha_hora AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS fecha_hora,
               a.id_municipio, u.nombre AS usuario, a.accion, {_ETIQUETA_SQL} AS accion_etiqueta,
               a.metodo, a.ruta, a.detalle
          {desde_sql}
         WHERE {where}
         ORDER BY {orden_sql}
         LIMIT :lim OFFSET :off"""), params)
    response.headers["X-Total-Count"] = str(int(total or 0))
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return [dict(r._mapping) for r in rows.fetchall()]


# ── Accesos a historias clínicas (spec 2026-12-11-accesos-historia-clinica-design.md) ──────────
# Solo el administrador (decisión de César): el supervisor y el personal de Salud son parte de lo que
# se audita. No devuelve contenido clínico, solo que hubo un acceso; leer este registro no se registra.

_ORDEN_HC = {"fecha": "h.fecha_hora", "usuario": "u.nombre", "paciente": "c.apellido", "resultado": "h.resultado"}
_RESULTADOS_HC = ("ok", "denegado", "inexistente")
_INT32 = 2_147_483_647


class AccesoHistoriaClinicaOut(BaseModel):
    id_historia_clinica_acceso: int
    fecha_hora: str
    id_usuario: int
    usuario: Optional[str] = None
    id_ciudadano: int
    paciente: Optional[str] = None
    documento: Optional[str] = None
    origen: str
    contexto: str
    resultado: str
    motivo: str
    n_registros: Optional[int] = None
    ip: Optional[str] = None
    user_agent: Optional[str] = None


@router.get("/accesos-historia-clinica", response_model=list[AccesoHistoriaClinicaOut],
            responses={403: {"description": "Solo el administrador ve los accesos a historias clínicas"}})
async def listar_accesos_historia_clinica(
    response: Response,
    desde: Optional[date] = Query(None, description="Fecha local del municipio, inclusive"),
    hasta: Optional[date] = Query(None, description="Fecha local del municipio, inclusive"),
    id_usuario: Optional[int] = Query(None, ge=1, le=_INT32),
    id_ciudadano: Optional[int] = Query(None, ge=1, le=_INT32),
    resultado: Optional[str] = Query(None, max_length=20),
    orden: Optional[str] = Query(None, description=descripcion_orden(_ORDEN_HC, "fecha, la más nueva primero")),
    dir: str = Query("asc", pattern="^(asc|desc)$"),
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0, le=1_000_000),
    # Conexión con la barrera por municipio: es un registro del municipio, no una pantalla del super.
    db: AsyncSession = Depends(get_db),
    _admin: dict = Depends(require_admin),
    id_municipio: int = Depends(municipio_actual),
):
    if resultado is not None and resultado not in _RESULTADOS_HC:
        raise HTTPException(422, f"resultado inválido: {resultado}")
    conds = ["h.id_municipio = :mun"]
    params: dict = {"mun": id_municipio, "lim": limit, "off": offset}
    if desde is not None:
        conds.append("(h.fecha_hora AT TIME ZONE m.zona_horaria)::date >= :desde")
        params["desde"] = desde
    if hasta is not None:
        conds.append("(h.fecha_hora AT TIME ZONE m.zona_horaria)::date <= :hasta")
        params["hasta"] = hasta
    if id_usuario is not None:
        conds.append("h.id_usuario = :usuario")
        params["usuario"] = id_usuario
    if id_ciudadano is not None:
        conds.append("h.id_ciudadano = :ciudadano")
        params["ciudadano"] = id_ciudadano
    if resultado is not None:
        conds.append("h.resultado = :resultado")
        params["resultado"] = resultado
    where = " AND ".join(conds)
    # El paciente solo si es del mismo municipio: un id de otro no aporta nombre ni documento.
    desde_sql = """FROM historia_clinica_acceso h
                   JOIN municipios m ON m.id_municipio = h.id_municipio
                   LEFT JOIN usuarios u ON u.id_usuario = h.id_usuario
                   LEFT JOIN ciudadanos c ON c.id_ciudadano = h.id_ciudadano AND c.id_municipio = h.id_municipio"""
    orden_sql = clausula_orden(orden, dir, _ORDEN_HC, desempate="h.id_historia_clinica_acceso",
                               por_defecto="h.fecha_hora DESC, h.id_historia_clinica_acceso DESC")
    total = await db.scalar(text(f"SELECT count(*) {desde_sql} WHERE {where}"), params)
    rows = await db.execute(text(f"""
        SELECT h.id_historia_clinica_acceso,
               to_char(h.fecha_hora AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS fecha_hora,
               h.id_usuario, u.nombre AS usuario, h.id_ciudadano,
               CASE WHEN c.id_ciudadano IS NULL THEN NULL ELSE c.apellido || ', ' || c.nombre END AS paciente,
               c.doc_nro AS documento, h.origen, h.contexto, h.resultado, h.motivo, h.n_registros, h.ip, h.user_agent
          {desde_sql}
         WHERE {where}
         ORDER BY {orden_sql}
         LIMIT :lim OFFSET :off"""), params)
    response.headers["X-Total-Count"] = str(int(total or 0))
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    return [dict(r._mapping) for r in rows.fetchall()]
