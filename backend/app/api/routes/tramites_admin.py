"""
ZARIS API - Router admin del catalogo de Tramites.

CRUD de:
- tipo_tramite (POST/PUT/DELETE)
- tipo_tramite_version (crear borrador, publicar, archivar)
- tipo_tramite_campo
- tipo_tramite_estado
- tipo_tramite_transicion
- tipo_tramite_documento_requerido

Permisos: nivel_acceso <= 2 (Admin + Supervisor) para todas las mutaciones.
Borrado: soft-delete (activo=FALSE) siempre. Coherente con regla §5.

IMPORTANTE: registrar en main.py BAJO /api/v1/admin/tramites para que NO
choque con /api/v1/tramites (router de instancias) ni con admin_tablas
({tabla} greedy).
"""
from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_db
from app.core.municipio import municipio_actual
from pydantic import BaseModel

from app.schemas.tramites import (
    AprobacionRequeridaIn,
    CampoIn,
    CampoOut,
    CampoUpdateIn,
    DocumentoRequeridoIn,
    DocumentoRequeridoOut,
    DocumentoRequeridoUpdateIn,
    EstadoIn,
    EstadoOut,
    EstadoUpdateIn,
    TipoTramiteAdminListItem,
    TipoTramiteAdminListOut,
    TipoTramiteAdminOut,
    TipoTramiteCreateIn,
    TipoTramiteUpdateIn,
    TransicionIn2,
    TransicionOut,
    TransicionUpdateIn,
    VersionAdminOut,
    VersionOut,
)
from app.services.municipios.cruces import ids_en_json
from app.services.tramites import alta as svc_alta
from app.services.tramites import auth as svc_auth
from app.services.tramites import versionado as svc_ver

router = APIRouter(prefix="/api/v1/admin/tramites", tags=["tramites-admin"])


# ---------------------------------------------------------------------------
# Helpers de permiso
# ---------------------------------------------------------------------------

async def _require_admin_supervisor(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Solo Admin (1) o Supervisor (2) pueden tocar el catalogo."""
    nivel = user.get("nivel_acceso", 99)
    if nivel > 2:
        raise HTTPException(403, "Solo Admin o Supervisor pueden modificar el catálogo de trámites")
    return user


_REFERENCIAS = {
    "subarea": ("subarea", "id_subarea", "Subárea"),
    "equipo": ("equipos", "id_equipo", "Equipo"),
    "agente": ("agentes", "id_agente", "Agente"),
}


async def _validar_referencia(db: AsyncSession, tipo: str, valor: Optional[int], id_municipio: int) -> None:
    """422 si un id del body (gestión, aprobador, destino automático) es de otro
    municipio o no existe (R4, IT-01). Sin esto la FK compuesta lo frena con un
    error de base, o el expediente se enruta a un destino que no es del municipio."""
    if valor is None or tipo not in _REFERENCIAS:
        return
    tabla, pk, nombre = _REFERENCIAS[tipo]
    try:
        id_valor = int(valor)
    except (TypeError, ValueError):
        raise HTTPException(422, f"{nombre} inexistente") from None
    if not await db.scalar(text(f"SELECT 1 FROM {tabla} WHERE {pk} = :v AND id_municipio = :m"),
                           {"v": id_valor, "m": id_municipio}):
        raise HTTPException(422, f"{nombre} inexistente")


async def _validar_destino_automatico(db: AsyncSession, destino: Optional[dict], id_municipio: int) -> None:
    if not destino:
        return
    for tipo, valor in ids_en_json("objeto", destino):
        await _validar_referencia(db, tipo, valor, id_municipio)


async def _validar_quien_puede(db: AsyncSession, quien: Any, id_municipio: int) -> None:
    if quien is None:
        return
    if not isinstance(quien, dict):
        raise HTTPException(422, "«Quién puede» tiene un formato inválido")
    for tipo, valor in ids_en_json("por_clave", quien):
        await _validar_referencia(db, tipo, valor, id_municipio)


async def _validar_firmantes(db: AsyncSession, firmantes: Any, id_municipio: int) -> None:
    if firmantes is None:
        return
    if not isinstance(firmantes, list):
        raise HTTPException(422, "Los firmantes tienen un formato inválido")
    for tipo, valor in ids_en_json("lista", firmantes):
        await _validar_referencia(db, tipo, valor, id_municipio)


async def _resolver_agente_publicador(user: dict, db: AsyncSession) -> Optional[int]:
    """Devuelve id_agente del usuario, o None si no tiene agente asociado."""
    info = await svc_auth.resolver_agente_desde_usuario(user["id_usuario"], db)
    return info["id_agente"] if info else None


# ---------------------------------------------------------------------------
# tipo_tramite CRUD
# ---------------------------------------------------------------------------

@router.get("/tipos", response_model=TipoTramiteAdminListOut)
async def listar_tipos_admin(
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Lista TODOS los tipos activos (publicados, en borrador y sin publicar) para
    la pantalla de administracion. A diferencia de GET /api/v1/tramites/tipos
    (publico, solo publicados), este incluye borradores y marca es_sistema +
    estado de la ultima version (publicado/borrador/sin_estados)."""
    filas = (await db.execute(
        text("""
            SELECT tt.id_tipo_tramite, tt.codigo, tt.nombre, tt.prefijo,
                   tt.iniciadores_permitidos,
                   COALESCE(tt.es_sistema, FALSE) AS es_sistema,
                   tt.ofrecer_al_vecino, tt.exige_identidad_validada, tt.exige_representacion_validada,
                   -- mig 104: gestion responsable (area derivada por JOIN, nunca guardada)
                   tt.id_subarea, s.nombre AS subarea_nombre, a.nombre AS area_nombre,
                   tt.id_version_publicada,
                   -- estado de la version mas alta activa
                   (SELECT v.estado
                      FROM tipo_tramite_version v
                     WHERE v.id_tipo_tramite = tt.id_tipo_tramite AND v.activo = TRUE
                     ORDER BY v.version_num DESC
                     LIMIT 1) AS estado_ultima_version,
                   -- cantidad de estados de esa version (para distinguir borrador vacio)
                   (SELECT COUNT(*)
                      FROM tipo_tramite_estado e
                      JOIN tipo_tramite_version v2 ON v2.id_tipo_tramite_version = e.id_tipo_tramite_version
                     WHERE v2.id_tipo_tramite = tt.id_tipo_tramite AND v2.activo = TRUE
                       AND v2.version_num = (
                         SELECT MAX(v3.version_num) FROM tipo_tramite_version v3
                          WHERE v3.id_tipo_tramite = tt.id_tipo_tramite AND v3.activo = TRUE)
                       AND e.activo = TRUE) AS cant_estados
            FROM tipo_tramite tt
            LEFT JOIN subarea s ON s.id_subarea = tt.id_subarea
            LEFT JOIN area a ON a.id_area = s.id_area
            WHERE tt.activo = TRUE AND tt.id_municipio = :m
            ORDER BY a.nombre NULLS LAST, s.nombre NULLS LAST, tt.es_sistema DESC, tt.nombre
        """),
        {"m": id_municipio},
    )).fetchall()

    motivos = await svc_alta.motivos_fuera_del_portal(db, id_municipio)
    items: list[TipoTramiteAdminListItem] = []
    for f in filas:
        if f.id_version_publicada is not None:
            estado = "publicado"
        elif f.estado_ultima_version == "borrador" and int(f.cant_estados or 0) == 0:
            estado = "sin_estados"
        elif f.estado_ultima_version == "borrador":
            estado = "borrador"
        else:
            estado = f.estado_ultima_version or "borrador"
        items.append(TipoTramiteAdminListItem(
            id_tipo_tramite=f.id_tipo_tramite,
            codigo=f.codigo,
            nombre=f.nombre,
            prefijo=f.prefijo,
            iniciadores_permitidos=list(f.iniciadores_permitidos or []),
            es_sistema=bool(f.es_sistema),
            ofrecer_al_vecino=bool(f.ofrecer_al_vecino),
            exige_identidad_validada=bool(f.exige_identidad_validada),
            exige_representacion_validada=bool(f.exige_representacion_validada),
            id_subarea=f.id_subarea,
            subarea_nombre=f.subarea_nombre,
            area_nombre=f.area_nombre,
            id_version_publicada=f.id_version_publicada,
            portal_motivo_excluido=motivos.get(f.id_tipo_tramite),
            estado_version=estado,
        ))
    return TipoTramiteAdminListOut(items=items, total=len(items))


def _exigir_iniciador_ciudadano(iniciadores: list[str]) -> None:
    """mig 139 / 150: solo se ofrece en el portal un tipo que admite iniciador ciudadano o empresa
    (el vecino inicia a su nombre o al de una empresa que representa)."""
    if not ({"ciudadano", "empresa"} & set(iniciadores or [])):
        raise HTTPException(422, "Solo se ofrece en el portal un trámite que admite iniciador ciudadano o empresa")


@router.post("/tipos", status_code=201, response_model=TipoTramiteAdminOut)
async def crear_tipo_tramite(
    body: TipoTramiteCreateIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Crea tipo + v1 en borrador (sin estructura, hay que agregar estados/campos despues)."""
    # 1. Validar codigo unico para el municipio
    existe = (await db.execute(
        text("SELECT 1 FROM tipo_tramite WHERE codigo = :c AND id_municipio = :m"),
        {"c": body.codigo, "m": id_municipio},
    )).fetchone()
    if existe:
        raise HTTPException(409, f"Ya existe un tipo con codigo '{body.codigo}' en este municipio")
    await _validar_referencia(db, "subarea", body.id_subarea or None, id_municipio)
    if body.ofrecer_al_vecino:
        _exigir_iniciador_ciudadano(body.iniciadores_permitidos)

    # 2. Insertar tipo
    nuevo_tipo_id = (await db.execute(
        text("""
            INSERT INTO tipo_tramite
                (codigo, nombre, descripcion, prefijo, incluye_municipio, incluye_anio,
                 largo_correlativo, separador, correlativo_reinicia_anual,
                 iniciadores_permitidos, permite_representante, icono, color,
                 retencion_nunca_depurar, sla_dias, id_subarea,
                 ofrecer_al_vecino, exige_identidad_validada, exige_representacion_validada,
                 activo, id_municipio)
            VALUES (:cod, :nom, :desc, :pre, :imun, :ian, :lc, :sep, :cra,
                    :ini, :pr, :ico, :col, :rnd, :sla, :sub, :ofr, :eiv, :erv, TRUE, :mun)
            RETURNING id_tipo_tramite
        """),
        {
            "cod": body.codigo, "nom": body.nombre, "desc": body.descripcion,
            "pre": body.prefijo, "imun": body.incluye_municipio,
            "ian": body.incluye_anio, "lc": body.largo_correlativo,
            "sep": body.separador, "cra": body.correlativo_reinicia_anual,
            "ini": body.iniciadores_permitidos, "pr": body.permite_representante,
            "ico": body.icono, "col": body.color,
            "rnd": body.retencion_nunca_depurar,
            "sla": body.sla_dias or None,
            "sub": body.id_subarea or None,   # mig 104
            "ofr": body.ofrecer_al_vecino, "eiv": body.exige_identidad_validada,   # mig 139
            "erv": body.exige_representacion_validada,   # mig 150
            "mun": id_municipio,
        },
    )).scalar_one()

    # 3. Crear v1 borrador
    await db.execute(
        text("""
            INSERT INTO tipo_tramite_version
                (id_tipo_tramite, version_num, estado, activo, id_municipio)
            VALUES (:tt, 1, 'borrador', TRUE, :mun)
        """),
        {"tt": nuevo_tipo_id, "mun": id_municipio},
    )

    await db.commit()
    return await _detalle_tipo_admin(db, int(nuevo_tipo_id), id_municipio)


@router.put("/tipos/{id_tipo_tramite}", response_model=TipoTramiteAdminOut)
async def actualizar_tipo_tramite(
    id_tipo_tramite: int,
    body: TipoTramiteUpdateIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Actualiza datos identitarios del tipo (NO toca circuito)."""
    fila = (await db.execute(
        text("SELECT iniciadores_permitidos, ofrecer_al_vecino FROM tipo_tramite WHERE id_tipo_tramite = :id AND id_municipio = :m"),
        {"id": id_tipo_tramite, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Tipo de trámite no encontrado")
    # mig 139: se valida contra el estado RESULTANTE (iniciadores y bandera juntos).
    ofrece = body.ofrecer_al_vecino if body.ofrecer_al_vecino is not None else bool(fila.ofrecer_al_vecino)
    inis = body.iniciadores_permitidos if body.iniciadores_permitidos is not None else list(fila.iniciadores_permitidos or [])
    if ofrece and (body.ofrecer_al_vecino is not None or body.iniciadores_permitidos is not None):
        _exigir_iniciador_ciudadano(inis)
    if body.id_subarea:
        await _validar_referencia(db, "subarea", body.id_subarea, id_municipio)

    sets: list[str] = []
    params: dict[str, Any] = {"id": id_tipo_tramite}
    for field in ("nombre", "descripcion", "prefijo", "permite_representante",
                  "incluye_municipio", "incluye_anio", "largo_correlativo",
                  "separador", "correlativo_reinicia_anual", "icono", "color",
                  "retencion_nunca_depurar", "ofrecer_al_vecino", "exige_identidad_validada",
                  "exige_representacion_validada"):
        val = getattr(body, field)
        if val is not None:
            sets.append(f"{field} = :{field}")
            params[field] = val

    # mig 101: sla_dias; 0 = volver al default global (se guarda NULL).
    if body.sla_dias is not None:
        sets.append("sla_dias = :sla_dias")
        params["sla_dias"] = body.sla_dias if body.sla_dias > 0 else None

    # mig 104: gestion responsable; 0 = desasignar (se guarda NULL).
    if body.id_subarea is not None:
        sets.append("id_subarea = :id_subarea")
        params["id_subarea"] = body.id_subarea if body.id_subarea > 0 else None

    if body.iniciadores_permitidos is not None:
        sets.append("iniciadores_permitidos = :iniciadores_permitidos")
        params["iniciadores_permitidos"] = body.iniciadores_permitidos

    if not sets:
        raise HTTPException(422, "No hay campos para actualizar")

    sets.append("fecha_modificacion = NOW()")
    await db.execute(
        text(f"UPDATE tipo_tramite SET {', '.join(sets)} WHERE id_tipo_tramite = :id"),
        params,
    )
    await db.commit()
    return await _detalle_tipo_admin(db, id_tipo_tramite, id_municipio)


@router.delete("/tipos/{id_tipo_tramite}", status_code=204)
async def eliminar_tipo_tramite(
    id_tipo_tramite: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Soft-delete: activo=FALSE. Si tiene tramites activos asociados, rechaza."""
    fila = (await db.execute(
        text("SELECT 1 FROM tipo_tramite WHERE id_tipo_tramite = :id AND activo = TRUE AND id_municipio = :m"),
        {"id": id_tipo_tramite, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Tipo no encontrado o ya inactivo")

    # Verificar instancias activas
    n = (await db.execute(
        text("""
            SELECT COUNT(*) AS n FROM tramite t
            JOIN tipo_tramite_version ttv ON ttv.id_tipo_tramite_version = t.id_tipo_tramite_version
            WHERE ttv.id_tipo_tramite = :id AND t.activo = TRUE
        """),
        {"id": id_tipo_tramite},
    )).scalar_one()
    if int(n) > 0:
        raise HTTPException(409, f"No se puede desactivar: hay {n} tramite(s) activo(s) de este tipo")

    await db.execute(
        text("UPDATE tipo_tramite SET activo = FALSE, fecha_modificacion = NOW() WHERE id_tipo_tramite = :id"),
        {"id": id_tipo_tramite},
    )
    await db.commit()


@router.get("/tipos/{id_tipo_tramite}/admin", response_model=TipoTramiteAdminOut)
async def detalle_tipo_admin(
    id_tipo_tramite: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Detalle admin: incluye TODAS las versiones (borradores, archivadas, publicada)."""
    return await _detalle_tipo_admin(db, id_tipo_tramite, id_municipio)


async def _detalle_tipo_admin(db: AsyncSession, id_tipo_tramite: int, id_municipio: int) -> TipoTramiteAdminOut:
    tipo = (await db.execute(
        text("""
            SELECT tt.id_tipo_tramite, tt.codigo, tt.nombre, tt.descripcion, tt.prefijo,
                   tt.iniciadores_permitidos, tt.permite_representante,
                   tt.incluye_municipio, tt.incluye_anio, tt.largo_correlativo, tt.separador,
                   tt.correlativo_reinicia_anual, tt.icono, tt.color, tt.activo,
                   COALESCE(tt.es_sistema, FALSE) AS es_sistema,
                   COALESCE(tt.retencion_nunca_depurar, FALSE) AS retencion_nunca_depurar,
                   tt.sla_dias, tt.ofrecer_al_vecino, tt.exige_identidad_validada, tt.exige_representacion_validada,
                   -- mig 104: gestion responsable; el area SIEMPRE derivada por JOIN
                   tt.id_subarea, s.nombre AS subarea_nombre, a.nombre AS area_nombre,
                   tt.id_version_publicada
            FROM tipo_tramite tt
            LEFT JOIN subarea s ON s.id_subarea = tt.id_subarea
            LEFT JOIN area a ON a.id_area = s.id_area
            WHERE tt.id_tipo_tramite = :id AND tt.id_municipio = :m
        """),
        {"id": id_tipo_tramite, "m": id_municipio},
    )).fetchone()
    if not tipo:
        raise HTTPException(404, "Tipo no encontrado")

    versiones = (await db.execute(
        text("""
            SELECT id_tipo_tramite_version, version_num, estado, publicada_en
            FROM tipo_tramite_version
            WHERE id_tipo_tramite = :id AND activo = TRUE
            ORDER BY version_num
        """),
        {"id": id_tipo_tramite},
    )).fetchall()

    return TipoTramiteAdminOut(
        id_tipo_tramite=tipo.id_tipo_tramite,
        codigo=tipo.codigo, nombre=tipo.nombre, descripcion=tipo.descripcion,
        prefijo=tipo.prefijo,
        iniciadores_permitidos=list(tipo.iniciadores_permitidos or []),
        permite_representante=tipo.permite_representante,
        incluye_municipio=tipo.incluye_municipio,
        incluye_anio=tipo.incluye_anio,
        largo_correlativo=tipo.largo_correlativo,
        separador=tipo.separador,
        correlativo_reinicia_anual=tipo.correlativo_reinicia_anual,
        icono=tipo.icono, color=tipo.color, activo=tipo.activo,
        es_sistema=bool(tipo.es_sistema),
        retencion_nunca_depurar=bool(tipo.retencion_nunca_depurar),
        sla_dias=tipo.sla_dias,
        ofrecer_al_vecino=bool(tipo.ofrecer_al_vecino),
        exige_identidad_validada=bool(tipo.exige_identidad_validada),
        exige_representacion_validada=bool(tipo.exige_representacion_validada),
        id_subarea=tipo.id_subarea,
        subarea_nombre=tipo.subarea_nombre,
        area_nombre=tipo.area_nombre,
        id_version_publicada=tipo.id_version_publicada,
        versiones=[
            VersionOut(
                id_tipo_tramite_version=v.id_tipo_tramite_version,
                version_num=v.version_num,
                estado=v.estado,
                publicada_en=v.publicada_en,
            )
            for v in versiones
        ],
    )


# ---------------------------------------------------------------------------
# Detalle de version (cualquier estado, no solo publicada)
# ---------------------------------------------------------------------------

@router.get("/versiones/{id_version}")
async def detalle_version(
    id_version: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """
    Devuelve el contenido completo de una version (campos, estados, transiciones,
    documentos requeridos). Funciona para borrador / publicada / archivada — a
    diferencia de GET /api/v1/tramites/tipos/{id} (Fase 1) que solo trae la
    publicada.
    """
    ver = await svc_ver.cargar_version(db, id_version, id_municipio=id_municipio)
    cant_tramites = await svc_ver.version_tiene_tramites(db, id_version)

    campos = (await db.execute(
        text("""
            SELECT id_tipo_tramite_campo, nombre_interno, etiqueta, tipo_dato,
                   obligatorio, orden, opciones_jsonb, validacion_jsonb,
                   ayuda, visible_en_listado
            FROM tipo_tramite_campo
            WHERE id_tipo_tramite_version = :v AND activo = TRUE
            ORDER BY orden, id_tipo_tramite_campo
        """),
        {"v": id_version},
    )).fetchall()
    estados = (await db.execute(
        text("""
            SELECT id_tipo_tramite_estado, codigo, etiqueta, descripcion, color,
                   orden, es_inicial, es_final, permite_adjuntar, permite_comentar,
                   oculto_para_iniciador, espera_iniciador
            FROM tipo_tramite_estado
            WHERE id_tipo_tramite_version = :v AND activo = TRUE
            ORDER BY orden, id_tipo_tramite_estado
        """),
        {"v": id_version},
    )).fetchall()
    transiciones = (await db.execute(
        text("""
            SELECT id_tipo_tramite_transicion, id_estado_origen, id_estado_destino,
                   etiqueta_accion, tipo_accion, orden, quien_puede_jsonb,
                   requiere_comentario, requiere_adjunto,
                   destino_automatico_jsonb, notifica_iniciador, mensaje_iniciador
            FROM tipo_tramite_transicion
            WHERE id_tipo_tramite_version = :v AND activo = TRUE
            ORDER BY orden, id_tipo_tramite_transicion
        """),
        {"v": id_version},
    )).fetchall()
    docs = (await db.execute(
        text("""
            SELECT id_tipo_tramite_documento_requerido, nombre, descripcion,
                   id_tipo_tramite_estado, obligatorio, formatos_permitidos,
                   tamano_max_mb, requiere_firma, firmantes_jsonb,
                   aporta_quien, cantidad_max_archivos, orden
            FROM tipo_tramite_documento_requerido
            WHERE id_tipo_tramite_version = :v AND activo = TRUE
            ORDER BY orden, id_tipo_tramite_documento_requerido
        """),
        {"v": id_version},
    )).fetchall()

    aprobaciones = (await db.execute(
        text("""
            SELECT id_tipo_tramite_aprobacion_requerida, id_tipo_tramite_estado,
                   aprobador_tipo, id_subarea_aprobadora, id_equipo_aprobador,
                   id_agente_aprobador, etiqueta, bloqueante,
                   id_tipo_tramite_documento_requerido, orden
            FROM tipo_tramite_aprobacion_requerida
            WHERE id_tipo_tramite_version = :v AND activo = TRUE
            ORDER BY orden, id_tipo_tramite_aprobacion_requerida
        """),
        {"v": id_version},
    )).fetchall()

    return {
        "id_tipo_tramite_version": ver["id_tipo_tramite_version"],
        "id_tipo_tramite": ver["id_tipo_tramite"],
        "version_num": ver["version_num"],
        "estado": ver["estado"],
        "publicada_en": ver["publicada_en"],
        "cant_tramites": cant_tramites,
        "campos": [dict(r._mapping) for r in campos],
        "estados": [dict(r._mapping) for r in estados],
        "transiciones": [dict(r._mapping) for r in transiciones],
        "documentos_requeridos": [dict(r._mapping) for r in docs],
        "aprobaciones_requeridas": [dict(r._mapping) for r in aprobaciones],
    }


# ---------------------------------------------------------------------------
# Versiones (crear borrador, publicar, archivar)
# ---------------------------------------------------------------------------

@router.post("/tipos/{id_tipo_tramite}/versiones", status_code=201, response_model=VersionAdminOut)
async def crear_borrador(
    id_tipo_tramite: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """
    Crea una nueva version en borrador.
    - Si hay version publicada anterior, copia su estructura.
    - Falla si ya existe un borrador abierto.
    """
    tipo = (await db.execute(
        text("SELECT id_municipio FROM tipo_tramite WHERE id_tipo_tramite = :id AND activo = TRUE AND id_municipio = :m"),
        {"id": id_tipo_tramite, "m": id_municipio},
    )).fetchone()
    if not tipo:
        raise HTTPException(404, "Tipo no encontrado o inactivo")

    id_ag = await _resolver_agente_publicador(user, db)
    nuevo_id = await svc_ver.crear_borrador_desde_publicada(
        db, id_tipo_tramite, tipo.id_municipio, id_ag
    )
    await db.commit()

    ver = await svc_ver.cargar_version(db, nuevo_id, id_municipio=id_municipio)
    return VersionAdminOut(**ver, cant_tramites=0)


@router.post("/versiones/{id_version}/publicar", response_model=VersionAdminOut)
async def publicar(
    id_version: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Publica una version (debe estar en borrador y tener >= 1 estado inicial + >= 1 final)."""
    id_ag = await _resolver_agente_publicador(user, db)
    ver = await svc_ver.publicar_version(db, id_version, id_ag, id_municipio=id_municipio)
    await db.commit()
    n = await svc_ver.version_tiene_tramites(db, id_version)
    return VersionAdminOut(**ver, cant_tramites=n)


@router.post("/versiones/{id_version}/archivar", response_model=VersionAdminOut)
async def archivar(
    id_version: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """Archiva una version publicada (deja al tipo sin version publicada hasta que se publique otra)."""
    ver = await svc_ver.cargar_version(db, id_version, id_municipio=id_municipio)
    if ver["estado"] == "archivado":
        raise HTTPException(409, "La versión ya está archivada")

    if ver["estado"] == "borrador":
        # Si es borrador, simplemente desactivar (soft-delete)
        await db.execute(
            text("UPDATE tipo_tramite_version SET activo = FALSE, fecha_modificacion = NOW() WHERE id_tipo_tramite_version = :v"),
            {"v": id_version},
        )
    else:
        await db.execute(
            text("UPDATE tipo_tramite_version SET estado = 'archivado', fecha_modificacion = NOW() WHERE id_tipo_tramite_version = :v"),
            {"v": id_version},
        )
        # Si era la publicada, limpiar el puntero del tipo
        await db.execute(
            text("""
                UPDATE tipo_tramite SET id_version_publicada = NULL, fecha_modificacion = NOW()
                WHERE id_tipo_tramite = :tt AND id_version_publicada = :v
            """),
            {"tt": ver["id_tipo_tramite"], "v": id_version},
        )

    await db.commit()
    ver2 = await svc_ver.cargar_version(db, id_version, id_municipio=id_municipio)
    n = await svc_ver.version_tiene_tramites(db, id_version)
    return VersionAdminOut(**ver2, cant_tramites=n)


# ---------------------------------------------------------------------------
# tipo_tramite_campo CRUD
# ---------------------------------------------------------------------------

@router.post("/versiones/{id_version}/campos", status_code=201, response_model=CampoOut)
async def crear_campo(
    id_version: int,
    body: CampoIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    ver = await svc_ver.asegurar_editable(db, id_version, id_municipio=id_municipio)
    # Validar nombre_interno unico
    existe = (await db.execute(
        text("SELECT 1 FROM tipo_tramite_campo WHERE id_tipo_tramite_version = :v AND nombre_interno = :n AND activo = TRUE"),
        {"v": id_version, "n": body.nombre_interno},
    )).fetchone()
    if existe:
        raise HTTPException(409, f"Ya existe un campo activo con nombre_interno '{body.nombre_interno}' en esta version")

    new_id = (await db.execute(
        text("""
            INSERT INTO tipo_tramite_campo
                (id_tipo_tramite_version, nombre_interno, etiqueta, tipo_dato,
                 obligatorio, orden, opciones_jsonb, validacion_jsonb, ayuda,
                 visible_en_listado, activo, id_municipio)
            VALUES (:v, :ni, :et, :td, :ob, :or, CAST(:op AS jsonb), CAST(:va AS jsonb),
                    :ay, :vl, TRUE, :mun)
            RETURNING id_tipo_tramite_campo
        """),
        {
            "v": id_version, "ni": body.nombre_interno, "et": body.etiqueta,
            "td": body.tipo_dato, "ob": body.obligatorio, "or": body.orden,
            "op": json.dumps(body.opciones_jsonb) if body.opciones_jsonb is not None else None,
            "va": json.dumps(body.validacion_jsonb) if body.validacion_jsonb is not None else None,
            "ay": body.ayuda, "vl": body.visible_en_listado, "mun": ver["id_municipio"],
        },
    )).scalar_one()
    await db.commit()
    return await _campo_out(db, int(new_id))


@router.put("/campos/{id_campo}", response_model=CampoOut)
async def actualizar_campo(
    id_campo: int,
    body: CampoUpdateIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    fila = (await db.execute(
        text("SELECT id_tipo_tramite_version FROM tipo_tramite_campo WHERE id_tipo_tramite_campo = :id AND id_municipio = :m"),
        {"id": id_campo, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Campo no encontrado")
    await svc_ver.asegurar_editable(db, fila.id_tipo_tramite_version, id_municipio=id_municipio)

    sets: list[str] = []
    params: dict[str, Any] = {"id": id_campo}
    for field in ("etiqueta", "tipo_dato", "obligatorio", "orden", "ayuda", "visible_en_listado"):
        val = getattr(body, field)
        if val is not None:
            sets.append(f"{field} = :{field}")
            params[field] = val

    if body.opciones_jsonb is not None:
        sets.append("opciones_jsonb = CAST(:opciones_jsonb AS jsonb)")
        params["opciones_jsonb"] = json.dumps(body.opciones_jsonb)
    if body.validacion_jsonb is not None:
        sets.append("validacion_jsonb = CAST(:validacion_jsonb AS jsonb)")
        params["validacion_jsonb"] = json.dumps(body.validacion_jsonb)

    if not sets:
        raise HTTPException(422, "No hay campos para actualizar")

    sets.append("fecha_modificacion = NOW()")
    await db.execute(text(f"UPDATE tipo_tramite_campo SET {', '.join(sets)} WHERE id_tipo_tramite_campo = :id"), params)
    await db.commit()
    return await _campo_out(db, id_campo)


@router.delete("/campos/{id_campo}", status_code=204)
async def eliminar_campo(
    id_campo: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    fila = (await db.execute(
        text("SELECT id_tipo_tramite_version FROM tipo_tramite_campo WHERE id_tipo_tramite_campo = :id AND activo = TRUE AND id_municipio = :m"),
        {"id": id_campo, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Campo no encontrado o ya inactivo")
    await svc_ver.asegurar_editable(db, fila.id_tipo_tramite_version, id_municipio=id_municipio)
    await db.execute(
        text("UPDATE tipo_tramite_campo SET activo = FALSE, fecha_modificacion = NOW() WHERE id_tipo_tramite_campo = :id"),
        {"id": id_campo},
    )
    await db.commit()


async def _campo_out(db: AsyncSession, id_campo: int) -> CampoOut:
    r = (await db.execute(
        text("SELECT * FROM tipo_tramite_campo WHERE id_tipo_tramite_campo = :id"),
        {"id": id_campo},
    )).fetchone()
    return CampoOut(
        id_tipo_tramite_campo=r.id_tipo_tramite_campo,
        nombre_interno=r.nombre_interno, etiqueta=r.etiqueta, tipo_dato=r.tipo_dato,
        obligatorio=r.obligatorio, orden=r.orden,
        opciones_jsonb=r.opciones_jsonb, validacion_jsonb=r.validacion_jsonb,
        ayuda=r.ayuda, visible_en_listado=r.visible_en_listado,
    )


# ---------------------------------------------------------------------------
# tipo_tramite_estado CRUD
# ---------------------------------------------------------------------------

@router.post("/versiones/{id_version}/estados", status_code=201, response_model=EstadoOut)
async def crear_estado(
    id_version: int,
    body: EstadoIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    ver = await svc_ver.asegurar_editable(db, id_version, id_municipio=id_municipio)
    # codigo unico
    existe = (await db.execute(
        text("SELECT 1 FROM tipo_tramite_estado WHERE id_tipo_tramite_version = :v AND codigo = :c AND activo = TRUE"),
        {"v": id_version, "c": body.codigo},
    )).fetchone()
    if existe:
        raise HTTPException(409, f"Ya existe un estado con codigo '{body.codigo}' en esta version")

    # si es_inicial=TRUE, no debe haber otro inicial activo
    if body.es_inicial:
        otro = (await db.execute(
            text("SELECT 1 FROM tipo_tramite_estado WHERE id_tipo_tramite_version = :v AND es_inicial = TRUE AND activo = TRUE"),
            {"v": id_version},
        )).fetchone()
        if otro:
            raise HTTPException(409, "Ya existe un estado inicial en esta versión. Desmarcalo primero.")

    new_id = (await db.execute(
        text("""
            INSERT INTO tipo_tramite_estado
                (id_tipo_tramite_version, codigo, etiqueta, descripcion, color,
                 orden, es_inicial, es_final, permite_adjuntar, permite_comentar,
                 oculto_para_iniciador, espera_iniciador, activo, id_municipio)
            VALUES (:v, :c, :e, :d, :col, :o, :ei, :ef, :pa, :pc, :opi, :esp, TRUE, :mun)
            RETURNING id_tipo_tramite_estado
        """),
        {
            "v": id_version, "c": body.codigo, "e": body.etiqueta,
            "d": body.descripcion, "col": body.color, "o": body.orden,
            "ei": body.es_inicial, "ef": body.es_final,
            "pa": body.permite_adjuntar, "pc": body.permite_comentar,
            "opi": body.oculto_para_iniciador, "esp": body.espera_iniciador,
            "mun": ver["id_municipio"],
        },
    )).scalar_one()
    await db.commit()
    return await _estado_out(db, int(new_id))


@router.put("/estados/{id_estado}", response_model=EstadoOut)
async def actualizar_estado(
    id_estado: int,
    body: EstadoUpdateIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    fila = (await db.execute(
        text("SELECT id_tipo_tramite_version, es_inicial FROM tipo_tramite_estado WHERE id_tipo_tramite_estado = :id AND id_municipio = :m"),
        {"id": id_estado, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Estado no encontrado")
    await svc_ver.asegurar_editable(db, fila.id_tipo_tramite_version, id_municipio=id_municipio)

    # Si va a marcar es_inicial=TRUE y no es ya el inicial, validar unicidad
    if body.es_inicial and not fila.es_inicial:
        otro = (await db.execute(
            text("""
                SELECT 1 FROM tipo_tramite_estado
                WHERE id_tipo_tramite_version = :v AND es_inicial = TRUE
                  AND activo = TRUE AND id_tipo_tramite_estado != :id
            """),
            {"v": fila.id_tipo_tramite_version, "id": id_estado},
        )).fetchone()
        if otro:
            raise HTTPException(409, "Ya existe otro estado inicial en esta versión")

    sets: list[str] = []
    params: dict[str, Any] = {"id": id_estado}
    for field in ("etiqueta", "descripcion", "color", "orden", "es_inicial",
                  "es_final", "permite_adjuntar", "permite_comentar",
                  "oculto_para_iniciador", "espera_iniciador"):
        val = getattr(body, field)
        if val is not None:
            sets.append(f"{field} = :{field}")
            params[field] = val

    if not sets:
        raise HTTPException(422, "No hay campos para actualizar")
    sets.append("fecha_modificacion = NOW()")
    await db.execute(text(f"UPDATE tipo_tramite_estado SET {', '.join(sets)} WHERE id_tipo_tramite_estado = :id"), params)
    await db.commit()
    return await _estado_out(db, id_estado)


class EsperaIniciadorIn(BaseModel):
    espera_iniciador: bool


@router.patch("/estados/{id_estado}/espera-iniciador", response_model=EstadoOut)
async def marcar_espera_iniciador(
    id_estado: int,
    body: EsperaIniciadorIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    """mig 101: marca/desmarca "este estado espera al iniciador" (timer de
    desistimiento). Es METADATA del estado, no estructura del circuito: se
    edita in-place tambien en versiones publicadas con tramites (a diferencia
    del PUT, que exige version editable). No cambia FSM ni transiciones."""
    fila = (await db.execute(
        text("SELECT 1 FROM tipo_tramite_estado WHERE id_tipo_tramite_estado = :id AND activo = TRUE AND id_municipio = :m"),
        {"id": id_estado, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Estado no encontrado")
    await db.execute(
        text("""UPDATE tipo_tramite_estado
                   SET espera_iniciador = :esp, fecha_modificacion = NOW()
                 WHERE id_tipo_tramite_estado = :id"""),
        {"esp": body.espera_iniciador, "id": id_estado},
    )
    await db.commit()
    return await _estado_out(db, id_estado)


@router.delete("/estados/{id_estado}", status_code=204)
async def eliminar_estado(
    id_estado: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    fila = (await db.execute(
        text("SELECT id_tipo_tramite_version FROM tipo_tramite_estado WHERE id_tipo_tramite_estado = :id AND activo = TRUE AND id_municipio = :m"),
        {"id": id_estado, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Estado no encontrado o ya inactivo")
    await svc_ver.asegurar_editable(db, fila.id_tipo_tramite_version, id_municipio=id_municipio)

    # Si tiene transiciones activas, rechazar
    n = (await db.execute(
        text("""
            SELECT COUNT(*) AS n FROM tipo_tramite_transicion
            WHERE (id_estado_origen = :id OR id_estado_destino = :id) AND activo = TRUE
        """),
        {"id": id_estado},
    )).scalar_one()
    if int(n) > 0:
        raise HTTPException(409, f"No se puede desactivar: hay {n} transicion(es) activa(s) que lo referencian")

    await db.execute(
        text("UPDATE tipo_tramite_estado SET activo = FALSE, fecha_modificacion = NOW() WHERE id_tipo_tramite_estado = :id"),
        {"id": id_estado},
    )
    await db.commit()


async def _estado_out(db: AsyncSession, id_estado: int) -> EstadoOut:
    r = (await db.execute(
        text("SELECT * FROM tipo_tramite_estado WHERE id_tipo_tramite_estado = :id"),
        {"id": id_estado},
    )).fetchone()
    return EstadoOut(
        id_tipo_tramite_estado=r.id_tipo_tramite_estado,
        codigo=r.codigo, etiqueta=r.etiqueta, orden=r.orden,
        es_inicial=r.es_inicial, es_final=r.es_final, color=r.color,
        oculto_para_iniciador=r.oculto_para_iniciador,
        espera_iniciador=bool(getattr(r, "espera_iniciador", False)),
    )


# ---------------------------------------------------------------------------
# tipo_tramite_transicion CRUD
# ---------------------------------------------------------------------------

@router.post("/versiones/{id_version}/transiciones", status_code=201, response_model=TransicionOut,
             responses={422: {"description": "Estados de otra versión, o «quién puede» o destino que apuntan a otro municipio"}})
async def crear_transicion(
    id_version: int,
    body: TransicionIn2,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    ver = await svc_ver.asegurar_editable(db, id_version, id_municipio=id_municipio)

    # Validar que ambos estados pertenezcan a esta version
    estados = (await db.execute(
        text("""
            SELECT id_tipo_tramite_estado FROM tipo_tramite_estado
            WHERE id_tipo_tramite_estado IN (:o, :d)
              AND id_tipo_tramite_version = :v AND activo = TRUE
        """),
        {"o": body.id_estado_origen, "d": body.id_estado_destino, "v": id_version},
    )).fetchall()
    ids_validos = {e.id_tipo_tramite_estado for e in estados}
    if body.id_estado_origen not in ids_validos or body.id_estado_destino not in ids_validos:
        raise HTTPException(422, "Origen y destino deben ser estados activos de esta versión")
    await _validar_destino_automatico(db, body.destino_automatico_jsonb, id_municipio)
    await _validar_quien_puede(db, body.quien_puede_jsonb, id_municipio)

    new_id = (await db.execute(
        text("""
            INSERT INTO tipo_tramite_transicion
                (id_tipo_tramite_version, id_estado_origen, id_estado_destino,
                 etiqueta_accion, tipo_accion, orden, quien_puede_jsonb,
                 requiere_comentario, requiere_adjunto,
                 destino_automatico_jsonb, notifica_iniciador, mensaje_iniciador,
                 activo, id_municipio)
            VALUES (:v, :ori, :dst, :eti, :ta, :ord, CAST(:qp AS jsonb), :rc, :ra,
                    CAST(:da AS jsonb), :ni, :mi, TRUE, :mun)
            RETURNING id_tipo_tramite_transicion
        """),
        {
            "v": id_version, "ori": body.id_estado_origen, "dst": body.id_estado_destino,
            "eti": body.etiqueta_accion, "ta": body.tipo_accion, "ord": body.orden,
            "qp": json.dumps(body.quien_puede_jsonb) if body.quien_puede_jsonb is not None else "{}",
            "rc": body.requiere_comentario, "ra": body.requiere_adjunto,
            "da": json.dumps(body.destino_automatico_jsonb) if body.destino_automatico_jsonb is not None else None,
            "ni": body.notifica_iniciador, "mi": body.mensaje_iniciador,
            "mun": ver["id_municipio"],
        },
    )).scalar_one()
    await db.commit()
    return await _transicion_out(db, int(new_id))


@router.put("/transiciones/{id_trans}", response_model=TransicionOut)
async def actualizar_transicion(
    id_trans: int,
    body: TransicionUpdateIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    fila = (await db.execute(
        text("SELECT id_tipo_tramite_version FROM tipo_tramite_transicion WHERE id_tipo_tramite_transicion = :id AND id_municipio = :m"),
        {"id": id_trans, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Transición no encontrada")
    await svc_ver.asegurar_editable(db, fila.id_tipo_tramite_version, id_municipio=id_municipio)

    # Si se cambia origen/destino, validar que pertenezcan a la version
    if body.id_estado_origen is not None or body.id_estado_destino is not None:
        ids_a_validar = []
        if body.id_estado_origen is not None:
            ids_a_validar.append(body.id_estado_origen)
        if body.id_estado_destino is not None:
            ids_a_validar.append(body.id_estado_destino)
        validos = (await db.execute(
            text("""
                SELECT id_tipo_tramite_estado FROM tipo_tramite_estado
                WHERE id_tipo_tramite_estado = ANY(:ids)
                  AND id_tipo_tramite_version = :v AND activo = TRUE
            """),
            {"ids": ids_a_validar, "v": fila.id_tipo_tramite_version},
        )).fetchall()
        if len(validos) != len(set(ids_a_validar)):
            raise HTTPException(422, "Algún estado origen/destino no pertenece a la versión o está inactivo")

    sets: list[str] = []
    params: dict[str, Any] = {"id": id_trans}
    for field in ("id_estado_origen", "id_estado_destino", "etiqueta_accion",
                  "tipo_accion", "orden", "requiere_comentario", "requiere_adjunto",
                  "notifica_iniciador", "mensaje_iniciador"):
        val = getattr(body, field)
        if val is not None:
            sets.append(f"{field} = :{field}")
            params[field] = val

    if body.quien_puede_jsonb is not None:
        await _validar_quien_puede(db, body.quien_puede_jsonb, id_municipio)
        sets.append("quien_puede_jsonb = CAST(:quien_puede_jsonb AS jsonb)")
        params["quien_puede_jsonb"] = json.dumps(body.quien_puede_jsonb)
    if body.destino_automatico_jsonb is not None:
        await _validar_destino_automatico(db, body.destino_automatico_jsonb, id_municipio)
        sets.append("destino_automatico_jsonb = CAST(:destino_automatico_jsonb AS jsonb)")
        params["destino_automatico_jsonb"] = json.dumps(body.destino_automatico_jsonb)

    if not sets:
        raise HTTPException(422, "No hay campos para actualizar")
    sets.append("fecha_modificacion = NOW()")
    await db.execute(text(f"UPDATE tipo_tramite_transicion SET {', '.join(sets)} WHERE id_tipo_tramite_transicion = :id"), params)
    await db.commit()
    return await _transicion_out(db, id_trans)


@router.delete("/transiciones/{id_trans}", status_code=204)
async def eliminar_transicion(
    id_trans: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    fila = (await db.execute(
        text("SELECT id_tipo_tramite_version FROM tipo_tramite_transicion WHERE id_tipo_tramite_transicion = :id AND activo = TRUE AND id_municipio = :m"),
        {"id": id_trans, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Transición no encontrada o ya inactiva")
    await svc_ver.asegurar_editable(db, fila.id_tipo_tramite_version, id_municipio=id_municipio)
    await db.execute(
        text("UPDATE tipo_tramite_transicion SET activo = FALSE, fecha_modificacion = NOW() WHERE id_tipo_tramite_transicion = :id"),
        {"id": id_trans},
    )
    await db.commit()


async def _transicion_out(db: AsyncSession, id_trans: int) -> TransicionOut:
    r = (await db.execute(
        text("SELECT * FROM tipo_tramite_transicion WHERE id_tipo_tramite_transicion = :id"),
        {"id": id_trans},
    )).fetchone()
    return TransicionOut(
        id_tipo_tramite_transicion=r.id_tipo_tramite_transicion,
        id_estado_origen=r.id_estado_origen,
        id_estado_destino=r.id_estado_destino,
        etiqueta_accion=r.etiqueta_accion,
        tipo_accion=r.tipo_accion,
        orden=r.orden,
        requiere_comentario=r.requiere_comentario,
        requiere_adjunto=r.requiere_adjunto,
        quien_puede_jsonb=r.quien_puede_jsonb,
        notifica_iniciador=r.notifica_iniciador,
        mensaje_iniciador=r.mensaje_iniciador,
    )


# ---------------------------------------------------------------------------
# tipo_tramite_documento_requerido CRUD
# ---------------------------------------------------------------------------

@router.post("/versiones/{id_version}/documentos-requeridos", status_code=201, response_model=DocumentoRequeridoOut)
async def crear_documento_requerido(
    id_version: int,
    body: DocumentoRequeridoIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    ver = await svc_ver.asegurar_editable(db, id_version, id_municipio=id_municipio)
    # Si se referencia estado, validar que pertenezca a la version
    if body.id_tipo_tramite_estado is not None:
        ok = (await db.execute(
            text("""
                SELECT 1 FROM tipo_tramite_estado
                WHERE id_tipo_tramite_estado = :e AND id_tipo_tramite_version = :v AND activo = TRUE
            """),
            {"e": body.id_tipo_tramite_estado, "v": id_version},
        )).fetchone()
        if not ok:
            raise HTTPException(422, "El estado referenciado no pertenece a esta versión o está inactivo")
    await _validar_firmantes(db, body.firmantes_jsonb, id_municipio)

    new_id = (await db.execute(
        text("""
            INSERT INTO tipo_tramite_documento_requerido
                (id_tipo_tramite_version, id_tipo_tramite_estado, nombre, descripcion,
                 obligatorio, formatos_permitidos, tamano_max_mb, requiere_firma,
                 firmantes_jsonb, aporta_quien, cantidad_max_archivos, orden,
                 activo, id_municipio)
            VALUES (:v, :est, :nom, :desc, :obl, :for, :tam, :rf,
                    CAST(:fj AS jsonb), :aq, :cma, :ord, TRUE, :mun)
            RETURNING id_tipo_tramite_documento_requerido
        """),
        {
            "v": id_version, "est": body.id_tipo_tramite_estado, "nom": body.nombre,
            "desc": body.descripcion, "obl": body.obligatorio,
            "for": body.formatos_permitidos, "tam": body.tamano_max_mb,
            "rf": body.requiere_firma,
            "fj": json.dumps(body.firmantes_jsonb) if body.firmantes_jsonb is not None else None,
            "aq": body.aporta_quien, "cma": body.cantidad_max_archivos,
            "ord": body.orden, "mun": ver["id_municipio"],
        },
    )).scalar_one()
    await db.commit()
    return await _doc_req_out(db, int(new_id))


@router.put("/documentos-requeridos/{id_doc}", response_model=DocumentoRequeridoOut)
async def actualizar_documento_requerido(
    id_doc: int,
    body: DocumentoRequeridoUpdateIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    fila = (await db.execute(
        text("SELECT id_tipo_tramite_version FROM tipo_tramite_documento_requerido WHERE id_tipo_tramite_documento_requerido = :id AND id_municipio = :m"),
        {"id": id_doc, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Documento requerido no encontrado")
    await svc_ver.asegurar_editable(db, fila.id_tipo_tramite_version, id_municipio=id_municipio)

    if body.id_tipo_tramite_estado is not None:
        ok = (await db.execute(
            text("""
                SELECT 1 FROM tipo_tramite_estado
                WHERE id_tipo_tramite_estado = :e AND id_tipo_tramite_version = :v AND activo = TRUE
            """),
            {"e": body.id_tipo_tramite_estado, "v": fila.id_tipo_tramite_version},
        )).fetchone()
        if not ok:
            raise HTTPException(422, "El estado referenciado no pertenece a esta versión")

    sets: list[str] = []
    params: dict[str, Any] = {"id": id_doc}
    for field in ("nombre", "descripcion", "id_tipo_tramite_estado", "obligatorio",
                  "tamano_max_mb", "requiere_firma", "aporta_quien",
                  "cantidad_max_archivos", "orden"):
        val = getattr(body, field)
        if val is not None:
            sets.append(f"{field} = :{field}")
            params[field] = val

    if body.formatos_permitidos is not None:
        sets.append("formatos_permitidos = :formatos_permitidos")
        params["formatos_permitidos"] = body.formatos_permitidos
    if body.firmantes_jsonb is not None:
        await _validar_firmantes(db, body.firmantes_jsonb, id_municipio)
        sets.append("firmantes_jsonb = CAST(:firmantes_jsonb AS jsonb)")
        params["firmantes_jsonb"] = json.dumps(body.firmantes_jsonb)

    if not sets:
        raise HTTPException(422, "No hay campos para actualizar")
    sets.append("fecha_modificacion = NOW()")
    await db.execute(text(f"UPDATE tipo_tramite_documento_requerido SET {', '.join(sets)} WHERE id_tipo_tramite_documento_requerido = :id"), params)
    await db.commit()
    return await _doc_req_out(db, id_doc)


@router.delete("/documentos-requeridos/{id_doc}", status_code=204)
async def eliminar_documento_requerido(
    id_doc: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    fila = (await db.execute(
        text("SELECT id_tipo_tramite_version FROM tipo_tramite_documento_requerido WHERE id_tipo_tramite_documento_requerido = :id AND activo = TRUE AND id_municipio = :m"),
        {"id": id_doc, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Documento requerido no encontrado o ya inactivo")
    await svc_ver.asegurar_editable(db, fila.id_tipo_tramite_version, id_municipio=id_municipio)
    await db.execute(
        text("UPDATE tipo_tramite_documento_requerido SET activo = FALSE, fecha_modificacion = NOW() WHERE id_tipo_tramite_documento_requerido = :id"),
        {"id": id_doc},
    )
    await db.commit()


async def _doc_req_out(db: AsyncSession, id_doc: int) -> DocumentoRequeridoOut:
    r = (await db.execute(
        text("SELECT * FROM tipo_tramite_documento_requerido WHERE id_tipo_tramite_documento_requerido = :id"),
        {"id": id_doc},
    )).fetchone()
    return DocumentoRequeridoOut(
        id_tipo_tramite_documento_requerido=r.id_tipo_tramite_documento_requerido,
        nombre=r.nombre, descripcion=r.descripcion, obligatorio=r.obligatorio,
        id_tipo_tramite_estado=r.id_tipo_tramite_estado,
        aporta_quien=r.aporta_quien,
        formatos_permitidos=list(r.formatos_permitidos or []),
        tamano_max_mb=r.tamano_max_mb,
        requiere_firma=r.requiere_firma,
        cantidad_max_archivos=r.cantidad_max_archivos,
        orden=r.orden,
    )


# ===========================================================================
# Aprobaciones por etapa (visados) — catalogo versionado (mig 73)
# ===========================================================================

def _aprob_fks(body: AprobacionRequeridaIn) -> dict:
    """Valida que exactamente la FK del aprobador_tipo este presente; devuelve
    las 3 FKs normalizadas (la elegida + las otras dos en None)."""
    tipo = body.aprobador_tipo
    if tipo not in ("subarea", "equipo", "agente"):
        raise HTTPException(400, "aprobador_tipo debe ser 'subarea', 'equipo' o 'agente'")
    elegida = {
        "subarea": body.id_subarea_aprobadora,
        "equipo": body.id_equipo_aprobador,
        "agente": body.id_agente_aprobador,
    }[tipo]
    if elegida is None:
        raise HTTPException(400, f"Falta el id del aprobador para tipo '{tipo}'")
    return {
        "sa": elegida if tipo == "subarea" else None,
        "eq": elegida if tipo == "equipo" else None,
        "ag": elegida if tipo == "agente" else None,
    }


@router.post("/versiones/{id_version}/aprobaciones-requeridas", status_code=201)
async def crear_aprobacion_requerida(
    id_version: int,
    body: AprobacionRequeridaIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    ver = await svc_ver.asegurar_editable(db, id_version, id_municipio=id_municipio)
    # Validar que el estado pertenezca a la version
    ok = (await db.execute(
        text("""
            SELECT 1 FROM tipo_tramite_estado
            WHERE id_tipo_tramite_estado = :e AND id_tipo_tramite_version = :v AND activo = TRUE
        """),
        {"e": body.id_tipo_tramite_estado, "v": id_version},
    )).fetchone()
    if not ok:
        raise HTTPException(422, "El estado referenciado no pertenece a esta versión o está inactivo")

    fks = _aprob_fks(body)
    await _validar_referencia(db, body.aprobador_tipo, fks["sa"] or fks["eq"] or fks["ag"], id_municipio)
    new_id = (await db.execute(
        text("""
            INSERT INTO tipo_tramite_aprobacion_requerida
                (id_tipo_tramite_version, id_tipo_tramite_estado, aprobador_tipo,
                 id_subarea_aprobadora, id_equipo_aprobador, id_agente_aprobador,
                 etiqueta, bloqueante, id_tipo_tramite_documento_requerido,
                 orden, activo, id_municipio)
            VALUES (:v, :est, :tipo, :sa, :eq, :ag, :eti, :blo, :doc,
                    :ord, TRUE, :mun)
            RETURNING id_tipo_tramite_aprobacion_requerida
        """),
        {
            "v": id_version, "est": body.id_tipo_tramite_estado,
            "tipo": body.aprobador_tipo, "sa": fks["sa"], "eq": fks["eq"], "ag": fks["ag"],
            "eti": body.etiqueta, "blo": body.bloqueante,
            "doc": body.id_tipo_tramite_documento_requerido, "ord": body.orden,
            "mun": ver["id_municipio"],
        },
    )).scalar_one()
    await db.commit()
    return {"id_tipo_tramite_aprobacion_requerida": int(new_id)}


@router.put("/aprobaciones-requeridas/{id_aprob_req}")
async def actualizar_aprobacion_requerida(
    id_aprob_req: int,
    body: AprobacionRequeridaIn,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    fila = (await db.execute(
        text("SELECT id_tipo_tramite_version FROM tipo_tramite_aprobacion_requerida WHERE id_tipo_tramite_aprobacion_requerida = :id AND id_municipio = :m"),
        {"id": id_aprob_req, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Aprobación requerida no encontrada")
    await svc_ver.asegurar_editable(db, fila.id_tipo_tramite_version, id_municipio=id_municipio)

    ok = (await db.execute(
        text("""
            SELECT 1 FROM tipo_tramite_estado
            WHERE id_tipo_tramite_estado = :e AND id_tipo_tramite_version = :v AND activo = TRUE
        """),
        {"e": body.id_tipo_tramite_estado, "v": fila.id_tipo_tramite_version},
    )).fetchone()
    if not ok:
        raise HTTPException(422, "El estado referenciado no pertenece a esta versión")

    fks = _aprob_fks(body)
    await _validar_referencia(db, body.aprobador_tipo, fks["sa"] or fks["eq"] or fks["ag"], id_municipio)
    await db.execute(
        text("""
            UPDATE tipo_tramite_aprobacion_requerida SET
                id_tipo_tramite_estado = :est, aprobador_tipo = :tipo,
                id_subarea_aprobadora = :sa, id_equipo_aprobador = :eq, id_agente_aprobador = :ag,
                etiqueta = :eti, bloqueante = :blo,
                id_tipo_tramite_documento_requerido = :doc, orden = :ord,
                fecha_modificacion = NOW()
            WHERE id_tipo_tramite_aprobacion_requerida = :id
        """),
        {
            "id": id_aprob_req, "est": body.id_tipo_tramite_estado,
            "tipo": body.aprobador_tipo, "sa": fks["sa"], "eq": fks["eq"], "ag": fks["ag"],
            "eti": body.etiqueta, "blo": body.bloqueante,
            "doc": body.id_tipo_tramite_documento_requerido, "ord": body.orden,
        },
    )
    await db.commit()
    return {"ok": True}


@router.delete("/aprobaciones-requeridas/{id_aprob_req}", status_code=204)
async def eliminar_aprobacion_requerida(
    id_aprob_req: int,
    user: dict = Depends(_require_admin_supervisor),
    db: AsyncSession = Depends(get_db),
    id_municipio: int = Depends(municipio_actual),
):
    fila = (await db.execute(
        text("SELECT id_tipo_tramite_version FROM tipo_tramite_aprobacion_requerida WHERE id_tipo_tramite_aprobacion_requerida = :id AND activo = TRUE AND id_municipio = :m"),
        {"id": id_aprob_req, "m": id_municipio},
    )).fetchone()
    if not fila:
        raise HTTPException(404, "Aprobación requerida no encontrada o ya inactiva")
    await svc_ver.asegurar_editable(db, fila.id_tipo_tramite_version, id_municipio=id_municipio)
    await db.execute(
        text("UPDATE tipo_tramite_aprobacion_requerida SET activo = FALSE, fecha_modificacion = NOW() WHERE id_tipo_tramite_aprobacion_requerida = :id"),
        {"id": id_aprob_req},
    )
    await db.commit()
