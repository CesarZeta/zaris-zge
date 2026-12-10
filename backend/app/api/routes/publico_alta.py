"""
ZARIS API - ALTA PÚBLICA de vecinos (autoregistro desde URL pública).

Bajo /api/v1/publico/alta/*. SIN JWT (es público), rate-limited por IP.

A diferencia de publico_auth.py (donde un agente municipal da de alta al ciudadano),
acá el vecino se da de alta él mismo entrando a una URL pública diferenciada por
municipio mediante un slug (?m=<codigo_corto>).

Municipio (IT-01, R11): el slug de la URL (?m=<codigo_corto>) elige el municipio del alta
(404 si no existe). Documento, CUIL, correo y CUIT se controlan contra los registros de ese
municipio. El alta de empresa es del vecino logueado: va a SU municipio. La verificación
toma el municipio de la fila del token.

Marcas de verificación (reusan columnas existentes):
  - ciudadano: ciudadanos.email_chk=TRUE + estado_validacion='verificado' + credencial activada.
  - empresa:   empresas.email_chk=TRUE + empresa_credencial.verificado=TRUE.

El alta de empresa EXIGE un ciudadano ya creado (BUC §2): la empresa se vincula a él
vía ciudadano_empresa.
"""
import re
import uuid
import html as _html
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from app.core.sistema import fijar_por_token
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_ciudadano
from app.core.config import settings
from app.core.config_municipio import leer_configs
from app.core.database import get_db
from app.core.municipio import municipio_de_slug_u_origen, municipio_por_slug, resolver_municipio_de_origen
from app.core.urls import url_alta_publica, url_portal_vecino
from app.middleware.rate_limit import check_rate_limit
from app.utils.request_helpers import get_real_ip
from app.api.routes.geo import geocodificar_direccion
from app.services.municipios.defectos import id_tipo_representacion_defecto
from app.services.email import (
    enviar_mail_verificacion_alta_ciudadano,
    enviar_mail_verificacion_alta_empresa,
)
from app.services.cuenta_vecino import asegurar_cuenta_vecino, asignar_numero_usuario
from app.schemas.publico_alta import (
    IdentidadAltaOut,
    AltaCuentaIn,
    AltaCuentaOut,
    ActivarExistenteIn,
    ActivarExistenteOut,
    AltaEmpresaIn,
    AltaEmpresaOut,
)

router = APIRouter(prefix="/api/v1/publico/alta", tags=["publico-alta"])

DIAS_VERIFICACION = 7
RATE_MAX = 5          # altas por ventana
RATE_WINDOW = 60      # segundos


# ─── helpers ────────────────────────────────────────────────────────────────

def _solo_digitos(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def _validar_dni(dni: str) -> str:
    limpio = _solo_digitos(dni)
    if not (7 <= len(limpio) <= 8):
        raise HTTPException(status_code=400, detail="DNI inválido: debe tener 7 u 8 dígitos")
    return limpio


def _validar_documento(tipo: str, numero: str) -> str:
    """DNI: 7 u 8 dígitos. Pasaporte: hasta 10, como en el alta del backoffice."""
    if tipo == "DNI":
        return _validar_dni(numero)
    limpio = _solo_digitos(numero)
    if not (6 <= len(limpio) <= 10):
        raise HTTPException(status_code=400, detail="Número de pasaporte inválido")
    return limpio


def _validar_cuit(cuit: str) -> str:
    limpio = _solo_digitos(cuit)
    if len(limpio) != 11:
        raise HTTPException(status_code=400, detail="CUIT inválido: debe tener 11 dígitos")
    return limpio


def _cuil_desde_cuit(cuit_digits: str) -> str:
    """Para el ciudadano representante no pedimos CUIL real; placeholder digit-only basado
    en su DNI lo arma el alta del ciudadano. Acá no se usa, queda por claridad."""
    return cuit_digits


MSG_DUPLICADO = "Ya existe un registro con ese documento, CUIL o correo."
MSG_EMPRESA_PROPIA = "Ya tenés registrada esa empresa."
MSG_EMPRESA_EXISTENTE = (
    "Ya hay una empresa registrada con ese CUIT. Si la representás, acercate al municipio para que te vinculen."
)


async def _branding(db: AsyncSession, id_municipio: int) -> dict:
    """Branding del municipio: sus claves de configuración y, si no tiene nombre cargado,
    el de la tabla municipios."""
    cfg = {k: (v or None) for k, v in (await leer_configs(db, [
        "municipio_nombre", "municipio_logo_url", "municipio_color_primary", "municipio_color_accent",
    ], id_municipio)).items()}
    if not cfg.get("municipio_nombre"):
        cfg["municipio_nombre"] = await db.scalar(text(
            "SELECT nombre FROM municipios WHERE id_municipio = :m"), {"m": id_municipio})
    return cfg


def _frontend_verificar_url(slug: str, token: str) -> str:
    """
    Link de verificación que se manda por mail. Apunta al endpoint público del backend
    (que devuelve la página de confirmación), así que la base es API_PUBLIC_BASE_URL.
    Hasta 2026-10-10 usaba FRONTEND_BASE_URL (GitHub Pages) y el link daba 404.
    """
    base = settings.API_PUBLIC_BASE_URL.rstrip("/")
    return f"{base}/api/v1/publico/alta/verificar?token={token}&m={slug}"


def _pagina_confirmacion(
    titulo: str,
    mensaje: str,
    ok: bool,
    municipio_nombre: str,
    cta_url: str | None = None,
    cta_texto: str | None = None,
) -> str:
    """
    HTML mínimo y autocontenido para la pantalla de verificación (la abre el navegador).

    `cta_url` + `cta_texto` agregan un botón al pie: el vecino llega acá desde el mail (en
    el navegador del celular, sin la pestaña del portal a mano), así que la página tiene
    que darle a dónde seguir — el Portal del Ciudadano si verificó, la página de alta si
    el enlace venció. Sin URL configurada no se pinta nada (fail-closed).
    """
    color = "#1f8a65" if ok else "#cf2d56"
    icono = "&#10003;" if ok else "&#10007;"
    t = _html.escape(titulo)
    m = _html.escape(mensaje)
    mn = _html.escape(municipio_nombre or "")
    boton = ""
    if cta_url and cta_texto:
        bg = "#1f8a65" if ok else "#26251e"
        boton = (
            f'<a href="{_html.escape(cta_url, quote=True)}" style="display:inline-block;margin-top:28px;'
            f'padding:14px 28px;background:{bg};color:#fff;text-decoration:none;font-weight:600;'
            f'font-size:15px;border-radius:8px;">{_html.escape(cta_texto)}</a>'
        )
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t}</title></head>
<body style="margin:0;padding:48px 16px;background:#f2f1ed;font-family:'Helvetica Neue',Arial,sans-serif;color:#26251e;">
  <div style="max-width:480px;margin:0 auto;background:#fff;border:1px solid rgba(38,37,30,.1);border-radius:10px;padding:40px 32px;text-align:center;">
    <div style="font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:rgba(38,37,30,.6);margin-bottom:24px;">{mn}</div>
    <div style="width:64px;height:64px;border-radius:50%;background:{color};color:#fff;font-size:34px;line-height:64px;margin:0 auto 20px;">{icono}</div>
    <h1 style="margin:0 0 12px;font-size:22px;font-weight:600;">{t}</h1>
    <p style="margin:0;font-size:15px;line-height:1.55;color:rgba(38,37,30,.85);">{m}</p>
    {boton}
  </div>
</body></html>"""


# ─── endpoints ──────────────────────────────────────────────────────────────

@router.get("/identidad", response_model=IdentidadAltaOut)
async def identidad_alta(request: Request, m: Optional[str] = None, db: AsyncSession = Depends(get_db)):
    """Branding del municipio para pintar el header de la página pública. Valida el slug; sin
    slug, el municipio del Origin (IT-01 F4)."""
    muni = await municipio_de_slug_u_origen(db, request, m)
    cfg = await _branding(db, muni["id_municipio"])
    return IdentidadAltaOut(
        municipio_slug=muni["slug"],
        municipio_nombre=cfg.get("municipio_nombre") or muni["nombre"],
        municipio_logo_url=cfg.get("municipio_logo_url"),
        municipio_color_primary=cfg.get("municipio_color_primary"),
        municipio_color_accent=cfg.get("municipio_color_accent"),
        app_vecinos_url=await url_portal_vecino(db, muni["id_municipio"]) or None,
    )


@router.get("/actividades")
async def listar_actividades(request: Request, m: Optional[str] = None, db: AsyncSession = Depends(get_db)):
    """
    Lista de actividades para el select de empresa de la página pública. Valida el slug.
    Público (sin JWT). Devuelve {actividades: [{id, descripcion}]}.
    """
    await municipio_de_slug_u_origen(db, request, m)
    res = await db.execute(
        text("""
            SELECT id, descripcion FROM actividades
             WHERE activo IS NOT FALSE
             ORDER BY descripcion
        """)
    )
    return {"actividades": [{"id": r.id, "descripcion": r.descripcion} for r in res.fetchall()]}


@router.get("/nacionalidades")
async def listar_nacionalidades(request: Request, m: Optional[str] = None, db: AsyncSession = Depends(get_db)):
    """Catálogo de nacionalidades para el select del alta de ciudadano. Valida el slug."""
    await municipio_de_slug_u_origen(db, request, m)
    res = await db.execute(
        text("SELECT id, pais FROM nacionalidades WHERE activo IS NOT FALSE ORDER BY pais")
    )
    return {"nacionalidades": [{"id": r.id, "pais": r.pais} for r in res.fetchall()]}


@router.get("/geo/buscar")
async def geo_buscar_publico(
    request: Request,
    m: Optional[str] = None,
    q: str = Query(..., min_length=3, description="Texto a geocodificar"),
    limit: int = Query(5, ge=1, le=10),
    db: AsyncSession = Depends(get_db),
):
    """
    Geocoding OSM público para el buscador de domicilio del alta de vecinos.
    Reusa la lógica de filtrado de POIs de geo.py (solo_direcciones=True).
    Valida el slug + rate-limit por IP (Nominatim ya tiene su rate-limit global).
    """
    muni = await municipio_de_slug_u_origen(db, request, m)
    check_rate_limit(get_real_ip(request), max_requests=20, window_seconds=60)
    return await geocodificar_direccion(q, limit, solo_direcciones=True, id_municipio=muni["id_municipio"])


@router.post("/cuenta", response_model=AltaCuentaOut, status_code=201)
async def alta_cuenta(
    data: AltaCuentaIn,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Registro del vecino con la ficha COMPLETA. El registro BUC nace completo y válido:
    NUNCA se escriben placeholders falsos (fecha 1900, CUIL inventado).

    Validaciones canónicas del ciudadano: CUIL módulo 11 (schema), fecha de nacimiento
    plausible, nacionalidad existente, DNI/CUIL/email sin duplicar contra activos.
    La credencial nace sin contraseña y con el token del correo; activado=FALSE. El link
    del correo confirma la casilla (alta) y recién ahí el vecino genera su usuario y elige
    la contraseña (planes/PLAN_REGISTRO_PREVIO.md §6). ficha_completa=TRUE desde el origen.
    """
    check_rate_limit(get_real_ip(request), max_requests=RATE_MAX, window_seconds=RATE_WINDOW)

    muni = await municipio_de_slug_u_origen(db, request, data.municipio_slug)
    id_municipio = muni["id_municipio"]
    doc_nro = _validar_documento(data.doc_tipo, data.doc_nro)
    email = data.email.lower().strip()
    cuil = data.cuil  # validado módulo 11 por el schema (digit-only)
    telefono = _solo_digitos(data.telefono) or "0"

    # Fecha de nacimiento plausible
    try:
        fecha_nac = date.fromisoformat(data.fecha_nac)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Fecha de nacimiento inválida (formato YYYY-MM-DD)")
    if fecha_nac >= date.today() or fecha_nac.year < 1900:
        raise HTTPException(status_code=400, detail="La fecha de nacimiento no es válida.")

    # Nacionalidad debe existir
    res = await db.execute(
        text("SELECT id FROM nacionalidades WHERE id = :id LIMIT 1"),
        {"id": data.id_nacionalidad},
    )
    if not res.fetchone():
        raise HTTPException(status_code=400, detail="La nacionalidad seleccionada no es válida.")

    # Documento ya existe en BUC -> no creamos duplicado: la vía correcta es
    # "activar cuenta existente" (POST /alta/activar-existente).
    res = await db.execute(
        text("""SELECT id_ciudadano FROM ciudadanos
                 WHERE doc_tipo = :tipo AND doc_nro = :doc AND activo = TRUE AND id_municipio = :mun LIMIT 1"""),
        {"tipo": data.doc_tipo, "doc": doc_nro, "mun": id_municipio},
    )
    if res.fetchone():
        raise HTTPException(
            status_code=409,
            detail="Ya hay una persona registrada con ese documento. Si sos vos, usá la opción "
                   "«Ya estoy registrado en el municipio» para generar tu usuario.",
        )

    # CUIL ya registrado por otro ciudadano activo (es UNIQUE)
    res = await db.execute(
        text("""SELECT id_ciudadano FROM ciudadanos
                 WHERE cuil = :cuil AND activo = TRUE AND id_municipio = :mun LIMIT 1"""),
        {"cuil": cuil, "mun": id_municipio},
    )
    if res.fetchone():
        raise HTTPException(status_code=409, detail="Ese CUIL ya está registrado.")

    # Email ya usado por otra credencial activa
    res = await db.execute(
        text("""
            SELECT cc.id_ciudadano FROM ciudadano_credencial cc
              JOIN ciudadanos c ON c.id_ciudadano = cc.id_ciudadano
             WHERE LOWER(c.email) = :email AND cc.activo = TRUE AND c.activo = TRUE
               AND c.id_municipio = :mun
             LIMIT 1
        """),
        {"email": email, "mun": id_municipio},
    )
    if res.fetchone():
        raise HTTPException(status_code=409, detail="Ya hay una cuenta registrada con ese correo.")

    try:
        id_ciudadano, token = await _insertar_ciudadano_autoregistrado(db, data, {
            "doc_nro": doc_nro,
            "cuil": cuil,
            "fecha_nac": fecha_nac,
            "telefono": telefono,
            "email": email,
            "id_municipio": id_municipio,
        })
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail=MSG_DUPLICADO)

    cfg = await _branding(db, id_municipio)
    portal = await url_portal_vecino(db, id_municipio)
    cta_url = f"{portal}/activar?token={token}" if portal else _frontend_verificar_url(muni["slug"], token)
    background_tasks.add_task(
        enviar_mail_verificacion_alta_ciudadano,
        email,
        data.nombre.strip(),
        data.apellido.strip(),
        cta_url,
        cfg.get("municipio_nombre") or muni["nombre"],
        cfg.get("municipio_logo_url"),
        id_municipio=id_municipio,
    )

    return AltaCuentaOut(id_ciudadano=id_ciudadano, email=email, verificacion_enviada=True)


async def _insertar_ciudadano_autoregistrado(db: AsyncSession, data: AltaCuentaIn, v: dict) -> tuple[int, str]:
    """Ficha + credencial (sin contraseña, con el token del correo) + canal preferido, y commit.
    Devuelve (id_ciudadano, token)."""
    id_municipio = v["id_municipio"]
    ins = await db.execute(
        text("""
            INSERT INTO ciudadanos
                (doc_tipo, doc_nro, cuil, nombre, apellido, sexo, fecha_nac,
                 id_nacionalidad, ren_chk, calle, localidad, provincia,
                 latitud, longitud, telefono, email, email_chk, emp_chk,
                 observaciones, activo, estado_validacion, ficha_completa, id_municipio,
                 fecha_alta, fecha_modificacion)
            VALUES
                (:doc_tipo, :doc_nro, :cuil, :nombre, :apellido, :sexo, :fecha_nac,
                 :id_nacionalidad, FALSE, :calle, :localidad, :provincia,
                 :latitud, :longitud, :telefono, :email, FALSE, FALSE,
                 :observaciones, TRUE, 'auto_registrado', TRUE, :id_municipio,
                 NOW(), NOW())
            RETURNING id_ciudadano
        """),
        {
            "doc_tipo": data.doc_tipo,
            "doc_nro": v["doc_nro"],
            "cuil": v["cuil"],
            "nombre": data.nombre.strip(),
            "apellido": data.apellido.strip(),
            "sexo": data.sexo,
            "fecha_nac": v["fecha_nac"],
            "id_nacionalidad": data.id_nacionalidad,
            "calle": data.calle.strip(),
            "localidad": data.localidad.strip(),
            "provincia": data.provincia.strip(),
            "latitud": data.latitud,
            "longitud": data.longitud,
            "telefono": v["telefono"],
            "email": v["email"],
            "observaciones": (data.observaciones or "").strip() or None,
            "id_municipio": id_municipio,
        },
    )
    id_ciudadano = ins.fetchone().id_ciudadano

    # Credencial sin contraseña: la elige al generar el usuario desde el link del correo.
    res = await db.execute(
        text(f"""
            INSERT INTO ciudadano_credencial
                (id_ciudadano, password_hash, token_activacion, token_activacion_expira,
                 activado, debe_cambiar_password, fecha_ultimo_email_activacion,
                 activo, id_municipio, fecha_alta, fecha_modificacion)
            VALUES
                (:id_ciudadano, NULL, gen_random_uuid(), NOW() + INTERVAL '{DIAS_VERIFICACION} days',
                 FALSE, FALSE, NOW(),
                 TRUE, :id_municipio, NOW(), NOW())
            RETURNING token_activacion
        """),
        {"id_ciudadano": id_ciudadano, "id_municipio": id_municipio},
    )
    token = str(res.fetchone().token_activacion)

    # Canal preferido con defaults
    await db.execute(
        text("""
            INSERT INTO ciudadano_canal_preferido
                (id_ciudadano, canal_email, canal_push, canal_whatsapp, canal_sms,
                 activo, id_municipio, fecha_alta, fecha_modificacion)
            VALUES
                (:id_ciudadano, TRUE, TRUE, FALSE, FALSE, TRUE, :id_municipio, NOW(), NOW())
            ON CONFLICT (id_ciudadano) DO NOTHING
        """),
        {"id_ciudadano": id_ciudadano, "id_municipio": id_municipio},
    )

    await db.commit()
    return id_ciudadano, token


@router.post("/activar-existente", response_model=ActivarExistenteOut)
async def activar_cuenta_existente(
    data: ActivarExistenteIn,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Vecino que YA figura en la BUC (cargado por el municipio o por un agente) pide su
    cuenta de portal: se crea la credencial sobre el MISMO registro (nunca duplica) y
    se manda el mail de activación al email que YA figura en la BUC — el click en ese
    mail prueba la identidad y ahí elige su contraseña.

    Anti-enumeración: SIEMPRE devuelve 200 con el mismo mensaje (exista o no el DNI,
    tenga o no email, esté o no ya activada la cuenta). Reusa asegurar_cuenta_vecino
    (idempotente: cuenta activada -> no toca nada; sin activar -> regenera token).
    """
    check_rate_limit(get_real_ip(request), max_requests=RATE_MAX, window_seconds=RATE_WINDOW)
    muni = await municipio_de_slug_u_origen(db, request, data.municipio_slug)

    doc_nro = _solo_digitos(data.doc_nro)
    if not (6 <= len(doc_nro) <= 10):
        return ActivarExistenteOut()  # documento inválido: misma respuesta genérica

    res = await db.execute(
        text("""
            SELECT id_ciudadano, nombre, apellido, email
              FROM ciudadanos
             WHERE doc_nro = :doc AND activo = TRUE AND id_municipio = :mun
             LIMIT 1
        """),
        {"doc": doc_nro, "mun": muni["id_municipio"]},
    )
    row = res.fetchone()
    if not row or not (row.email or "").strip():
        return ActivarExistenteOut()  # no existe o no tiene email: silencio

    await asegurar_cuenta_vecino(
        db,
        id_ciudadano=row.id_ciudadano,
        nombre=row.nombre or "",
        apellido=row.apellido or "",
        email=row.email.strip(),
        id_municipio=muni["id_municipio"],
        id_usuario_alta=None,
        background_tasks=background_tasks,
        reabrir=True,  # la persona pide volver: reabre una cuenta dada de baja (mig 152)
    )
    await db.commit()
    return ActivarExistenteOut()


@router.post("/empresa", response_model=AltaEmpresaOut, status_code=201)
async def alta_empresa(
    data: AltaEmpresaIn,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    ciudadano: dict = Depends(get_current_ciudadano),
):
    """
    Alta de empresa por el vecino LOGUEADO (JWT scope 'publico'). La empresa se vincula
    al ciudadano del token — NUNCA a un id que venga del cliente (BUC §2 + regla "el
    id_ciudadano SIEMPRE sale del JWT": el vecino no puede operar sobre terceros).

    Crea empresa + ciudadano_empresa + empresa_credencial con token de verificación y
    manda mail a la casilla de la empresa.
    """
    check_rate_limit(get_real_ip(request), max_requests=RATE_MAX, window_seconds=RATE_WINDOW)

    muni = await municipio_de_slug_u_origen(db, request, data.municipio_slug)
    id_municipio = ciudadano["id_municipio"]
    if muni["id_municipio"] != id_municipio:
        raise HTTPException(status_code=404, detail="Municipio no encontrado")
    # El representante es el ciudadano del token — get_current_ciudadano ya garantizó
    # que existe, está activo y su credencial está activada.
    id_ciudadano = ciudadano["id_ciudadano"]
    cuit = data.cuit  # ya validado/normalizado (módulo 11) por el schema
    email = data.email.lower().strip()
    telefono = _solo_digitos(data.telefono) or "0"

    # Actividad debe existir (la PK de `actividades` es `id`, no `id_actividad` — tabla legacy)
    res = await db.execute(
        text("SELECT id FROM actividades WHERE id = :id AND activo IS NOT FALSE LIMIT 1"),
        {"id": data.id_actividad},
    )
    if not res.fetchone():
        raise HTTPException(status_code=400, detail="La actividad seleccionada no es válida.")

    if data.id_tipo_representacion is not None and not await db.scalar(
            text("SELECT 1 FROM tipo_representacion WHERE id = :id AND activo IS NOT FALSE"),
            {"id": data.id_tipo_representacion}):
        raise HTTPException(status_code=400, detail="El tipo de representación no es válido.")

    # CUIT ya registrado -> no duplicar. Hay filas viejas con guiones: se compara por dígitos.
    existente = (await db.execute(
        text("""SELECT e.id_empresa, EXISTS (SELECT 1 FROM ciudadano_empresa ce
                        WHERE ce.id_empresa = e.id_empresa AND ce.id_ciudadano = :c AND ce.activo = TRUE) AS mia
                  FROM empresas e
                 WHERE regexp_replace(e.cuit, '\\D', '', 'g') = :cuit AND e.activo = TRUE AND e.id_municipio = :mun
                 LIMIT 1"""),
        {"cuit": cuit, "mun": id_municipio, "c": id_ciudadano},
    )).fetchone()
    if existente:
        raise HTTPException(status_code=409, detail=MSG_EMPRESA_PROPIA if existente.mia else MSG_EMPRESA_EXISTENTE)

    try:
        id_empresa, token = await _insertar_empresa(db, data, id_ciudadano, {
            "cuit": cuit, "email": email, "telefono": telefono, "id_municipio": id_municipio,
        })
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail=MSG_EMPRESA_EXISTENTE)

    cfg = await _branding(db, id_municipio)
    cta_url = _frontend_verificar_url(muni["slug"], token)
    background_tasks.add_task(
        enviar_mail_verificacion_alta_empresa,
        email,
        data.razon_social.strip(),
        cta_url,
        cfg.get("municipio_nombre") or muni["nombre"],
        cfg.get("municipio_logo_url"),
        id_municipio=id_municipio,
    )

    return AltaEmpresaOut(id_empresa=id_empresa, email=email, verificacion_enviada=True)


async def _insertar_empresa(db: AsyncSession, data: AltaEmpresaIn, id_ciudadano: int, v: dict) -> tuple[int, str]:
    """Empresa + vínculo con el representante + credencial de verificación, y commit.
    Devuelve (id_empresa, token)."""
    id_municipio = v["id_municipio"]
    ins = await db.execute(
        text("""
            INSERT INTO empresas
                (cuit, nombre, id_actividad, calle, altura, localidad, provincia,
                 latitud, longitud, telefono, email, email_chk, observaciones,
                 activo, id_municipio, fecha_alta)
            VALUES
                (:cuit, :nombre, :id_actividad, :calle, NULL, :localidad, :provincia,
                 :latitud, :longitud, :telefono, :email, FALSE, :observaciones,
                 TRUE, :id_municipio, NOW())
            RETURNING id_empresa
        """),
        {
            "cuit": v["cuit"],
            "nombre": data.razon_social.strip(),
            "id_actividad": data.id_actividad,
            "calle": data.calle.strip(),
            "localidad": data.localidad.strip(),
            "provincia": data.provincia.strip(),
            "latitud": data.latitud,
            "longitud": data.longitud,
            "telefono": v["telefono"],
            "email": v["email"],
            "observaciones": (data.observaciones or "").strip() or None,
            "id_municipio": id_municipio,
        },
    )
    id_empresa = ins.fetchone().id_empresa

    # Vínculo ciudadano ↔ empresa (representación)
    await db.execute(
        text("""
            INSERT INTO ciudadano_empresa
                (id_ciudadano, id_empresa, id_tipo_representacion, fecha_alta, activo, id_municipio)
            VALUES (:id_ciudadano, :id_empresa, :id_tipo, NOW(), TRUE, :id_municipio)
            ON CONFLICT (id_ciudadano, id_empresa, id_tipo_representacion) DO NOTHING
        """),
        {
            "id_ciudadano": id_ciudadano,
            "id_empresa": id_empresa,
            "id_tipo": data.id_tipo_representacion or await id_tipo_representacion_defecto(db, id_municipio),
            "id_municipio": id_municipio,
        },
    )

    # Credencial de verificación de email de la empresa
    res = await db.execute(
        text(f"""
            INSERT INTO empresa_credencial
                (id_empresa, token_verificacion, token_verificacion_expira,
                 verificado, fecha_ultimo_email_verificacion,
                 activo, id_municipio, fecha_alta, fecha_modificacion)
            VALUES
                (:id_empresa, gen_random_uuid(), NOW() + INTERVAL '{DIAS_VERIFICACION} days',
                 FALSE, NOW(),
                 TRUE, :id_municipio, NOW(), NOW())
            RETURNING token_verificacion
        """),
        {"id_empresa": id_empresa, "id_municipio": id_municipio},
    )
    token = str(res.fetchone().token_verificacion)

    await db.commit()
    return id_empresa, token


@router.get(
    "/verificar",
    response_class=HTMLResponse,
    responses={200: {"description": "Página de confirmación; el link del mail se arma con API_PUBLIC_BASE_URL"}},
)
async def verificar(request: Request, token: str, m: str | None = None, db: AsyncSession = Depends(get_db)):
    """
    Verifica el email del alta (ciudadano o empresa) a partir del token UUID.
    Devuelve una página HTML de confirmación (la abre el navegador del vecino).

    El token puede ser de un ciudadano (ciudadano_credencial.token_activacion) o de una
    empresa (empresa_credencial.token_verificacion). Probamos primero ciudadano. El
    municipio (nombre en la página) es el de la fila del token. Un token que no es un UUID
    es el mismo caso que uno inexistente: página de enlace inválido (400), nunca un 500.
    """
    try:
        token = str(uuid.UUID(token))
    except ValueError:
        return await _pagina_enlace_invalido(db, request, m)

    # ── Ciudadano ──
    await fijar_por_token(db, token, "activacion_vecino", "verificacion_empresa")  # segunda barrera (IT-01 F6): municipio del token
    res = await db.execute(
        text("""
            SELECT cc.id_ciudadano_credencial, cc.id_ciudadano, cc.password_hash, c.nombre, c.apellido, c.id_municipio
              FROM ciudadano_credencial cc
              JOIN ciudadanos c ON c.id_ciudadano = cc.id_ciudadano
             WHERE cc.token_activacion = CAST(:token AS uuid)
               AND cc.token_activacion_expira > NOW()
               AND cc.activo = TRUE AND c.activo = TRUE
        """),
        {"token": token},
    )
    row = res.fetchone()
    # Sin contraseña elegida no hay cuenta que activar: el vecino tiene que generar su usuario.
    if row and not row.password_hash:
        portal = await url_portal_vecino(db, row.id_municipio)
        if not portal:
            return await _pagina_enlace_invalido(db, request, m)
        return RedirectResponse(f"{portal}/activar?token={token}", status_code=303)
    if row:
        await db.execute(
            text("""
                UPDATE ciudadanos
                   SET email_chk = TRUE,
                       estado_validacion = 'verificado',
                       fecha_modificacion = NOW()
                 WHERE id_ciudadano = :id
            """),
            {"id": row.id_ciudadano},
        )
        await db.execute(
            text("""
                UPDATE ciudadano_credencial
                   SET activado = TRUE,
                       activado_en = COALESCE(activado_en, NOW()),
                       token_activacion = NULL,
                       token_activacion_expira = NULL,
                       fecha_modificacion = NOW()
                 WHERE id_ciudadano_credencial = :id
            """),
            {"id": row.id_ciudadano_credencial},
        )
        numero = await asignar_numero_usuario(db, row.id_ciudadano_credencial, row.id_municipio)
        await db.commit()
        municipio_nombre = (await _branding(db, row.id_municipio)).get("municipio_nombre") or "Tu municipio"
        nombre = (row.nombre or "").strip() or row.apellido or "vecino"
        return HTMLResponse(_pagina_confirmacion(
            "¡Correo verificado!",
            f"Listo, {nombre}. Tu correo quedó verificado. Ya podés iniciar sesión en el "
            f"Portal del Ciudadano con tu DNI o tu número de usuario ({numero}) y la contraseña que elegiste.",
            ok=True, municipio_nombre=municipio_nombre,
            cta_url=await url_portal_vecino(db, row.id_municipio) or None, cta_texto="Ir al Portal del Ciudadano",
        ))

    # ── Empresa ──
    res = await db.execute(
        text("""
            SELECT ec.id_empresa_credencial, ec.id_empresa, e.nombre AS razon_social, e.id_municipio
              FROM empresa_credencial ec
              JOIN empresas e ON e.id_empresa = ec.id_empresa
             WHERE ec.token_verificacion = CAST(:token AS uuid)
               AND ec.token_verificacion_expira > NOW()
               AND ec.activo = TRUE AND e.activo = TRUE
        """),
        {"token": token},
    )
    row = res.fetchone()
    if row:
        await db.execute(
            text("UPDATE empresas SET email_chk = TRUE, fecha_modif = NOW() WHERE id_empresa = :id"),
            {"id": row.id_empresa},
        )
        await db.execute(
            text("""
                UPDATE empresa_credencial
                   SET verificado = TRUE,
                       verificado_en = NOW(),
                       token_verificacion = NULL,
                       token_verificacion_expira = NULL,
                       fecha_modificacion = NOW()
                 WHERE id_empresa_credencial = :id
            """),
            {"id": row.id_empresa_credencial},
        )
        await db.commit()
        municipio_nombre = (await _branding(db, row.id_municipio)).get("municipio_nombre") or "Tu municipio"
        return HTMLResponse(_pagina_confirmacion(
            "¡Empresa verificada!",
            f"El alta de {row.razon_social} quedó verificada correctamente.",
            ok=True, municipio_nombre=municipio_nombre,
            cta_url=await url_portal_vecino(db, row.id_municipio) or None, cta_texto="Ir al Portal del Ciudadano",
        ))

    return await _pagina_enlace_invalido(db, request, m)


async def _pagina_enlace_invalido(db: AsyncSession, request: Request, m: str | None) -> HTMLResponse:
    """Token inválido o expirado → botón a la página pública de alta (opción "Activar mi
    cuenta": con el DNI pide un correo de activación nuevo). El municipio es el del `m` de
    la URL si existe; si viene roto o falta, el de la dirección (el municipio base)."""
    try:
        muni = await municipio_por_slug(db, m or "")
        id_municipio, slug_activo = muni["id_municipio"], muni["slug"]
    except HTTPException:
        try:
            id_municipio = await resolver_municipio_de_origen(request, db)
        except HTTPException:
            id_municipio = None
        slug_activo = (await db.scalar(text(
            "SELECT codigo_corto FROM municipios WHERE id_municipio = :m"), {"m": id_municipio})
            if id_municipio is not None else None)
    municipio_nombre = ((await _branding(db, id_municipio)).get("municipio_nombre")
                        if id_municipio is not None else None) or "Tu municipio"
    return HTMLResponse(
        _pagina_confirmacion(
            "Enlace inválido o vencido",
            "Este enlace no es válido o ya expiró. Si te registraste hace poco, entrá al registro, "
            "elegí «Ya estoy registrado» y pedí un correo nuevo con tu DNI.",
            ok=False, municipio_nombre=municipio_nombre,
            cta_url=await url_alta_publica(db, id_municipio), cta_texto="Ir al registro",
        ),
        status_code=400,
    )
