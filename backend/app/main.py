"""
ZARIS API — FastAPI Application Entry Point.
"""
import logging
import sys
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.services.municipios.modulos import MODULOS_POR_ROUTER, modulo_habilitado
from app.api.routes.auth import router as auth_router
from app.api.routes.segundo_factor import router as segundo_factor_router
from app.api.routes.invitacion import router as invitacion_router
from app.api.routes.buc import router as buc_router
from app.api.routes.interacciones import router as interacciones_router
from app.api.routes.agenda_v2 import router as agenda_v2_router
from app.api.routes.agenda_publico import router as agenda_publico_router
from app.api.routes.agenda_espacios import router as agenda_espacios_router
from app.api.routes.agenda_disponibilidad import router as agenda_disponibilidad_router
from app.api.routes.agenda_novedades import router as agenda_novedades_router
from app.api.routes.turnos import router as turnos_router
from app.api.routes.turnos_publico import router as turnos_publico_router
from app.api.routes.admin_tablas import router as admin_tablas_router
from app.api.routes.admin_permisos import router as admin_permisos_router
from app.api.routes.reclamos import router as reclamos_router
from app.api.routes.bi import router as bi_router
from app.api.routes.bi_ejecutivo import router as bi_ejecutivo_router
from app.api.routes.bi_atencion import router as bi_atencion_router
from app.api.routes.bi_vecino360 import router as bi_vecino360_router
from app.api.routes.bi_tramites import router as bi_tramites_router
from app.api.routes.bi_kpi import router as bi_kpi_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.reclamo_adjuntos import router as reclamo_adjuntos_router
from app.api.routes.agentes_app import (
    entradas_router as agentes_entradas_router,
    relevamientos_router as agentes_relevamientos_router,
)
from app.api.routes.ordenes_trabajo import router as ot_router
from app.api.routes.ot_adjuntos import router as ot_adjuntos_router
from app.api.routes.geo import router as geo_router
from app.api.routes.activos import router as activos_router
from app.api.routes.config_identidad import router as config_identidad_router
from app.api.routes.config_privacidad import router as config_privacidad_router
from app.api.routes.contorno import router as contorno_router
from app.services.contorno import ContornoInvalido
from app.api.routes.super_admin import router as super_admin_router
from app.api.routes.auditoria_super import router as auditoria_super_router
from app.api.routes.emergencias import router as emergencias_router
from app.api.routes.tramites import router as tramites_router
from app.api.routes.tramites_admin import router as tramites_admin_router
from app.api.routes.avisos_mantenimiento import router as avisos_mantenimiento_router
from app.api.routes.tramites_mantenimiento import router as tramites_mantenimiento_router
from app.api.routes.municipios_mantenimiento import router as municipios_mantenimiento_router
from app.api.routes.usuarios_mantenimiento import router as usuarios_mantenimiento_router
from app.api.routes.demo_datos import router as demo_datos_router
from app.api.routes.encuestas_admin import router as encuestas_admin_router
from app.api.routes.encuestas_admin import dispatcher_router as encuestas_dispatcher_router
from app.api.routes.encuestas_publico import router as encuestas_publico_router
from app.api.routes.notificaciones import router as notificaciones_router
from app.api.routes.publico_auth import router as publico_auth_router
from app.api.routes.publico_alta import router as publico_alta_router
from app.api.routes.publico_identidad import router as publico_identidad_router
from app.api.routes.publico_ayuda import router as publico_ayuda_router
from app.api.routes.noticias import router as noticias_router
from app.api.routes.publico_noticias import router as publico_noticias_router
from app.api.routes.ayuda import router as ayuda_router
from app.api.routes.publico_reclamos import router as publico_reclamos_router
from app.api.routes.publico_tramites import router as publico_tramites_router
from app.api.routes.publico_reclamos_adjuntos import router as publico_reclamos_adjuntos_router
from app.api.routes.publico_portal import router as publico_portal_router
from app.api.routes.publico_turnos_vecino import router as publico_turnos_vecino_router
from app.api.routes.publico_entradas_vecino import router as publico_entradas_vecino_router
from app.api.routes.publico_emergencias import router as publico_emergencias_router
from app.api.routes.publico_push import router as publico_push_router
from app.api.routes.usuario_push import router as usuario_push_router
from app.api.routes.publico_empresas import router as publico_empresas_router
from app.api.routes.publico_interacciones import router as publico_interacciones_router
from app.api.routes.publico_perfil import router as publico_perfil_router
from app.api.routes.publico_cuenta import router as publico_cuenta_router
from app.api.routes.publico_avisos import router as publico_avisos_router
from app.init_db import create_tables

# ── Logging ──────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("zaris")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle hook: startup/shutdown."""
    logger.info(f"Iniciando {settings.PROJECT_NAME}")
    await create_tables()
    yield
    logger.info("Cerrando aplicación")


# Versión de la publicación (planes/PLAN_VERSIONADO.md): en Railway, el commit desplegado y la fecha y
# hora de Argentina del arranque del proceso (un deploy nuevo = un arranque nuevo), con el mismo
# formato que los frontends. En local, «dev».
import os as _os
from datetime import datetime as _dt
from app.utils.fechas import TZ_MUNICIPIO as _TZ_AR

API_COMMIT = (_os.environ.get("RAILWAY_GIT_COMMIT_SHA") or "")[:7]
API_VERSION = (_dt.now(_TZ_AR).strftime("%Y.%m.%d.%H%M")
               if API_COMMIT or _os.environ.get("RAILWAY_ENVIRONMENT_NAME") else "dev")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=API_VERSION,
    description="API para ZARIS Gestión Estatal - Módulo BUC",
    lifespan=lifespan,
)


# Un contorno que no sirve (services/contorno.py) responde 422 con el mensaje y el `paso`, que es la
# sección del instructivo que lo explica (planes/PLAN_CONTORNO_MUNICIPIO_DISENO.md §4.3).
@app.exception_handler(ContornoInvalido)
async def _contorno_invalido(_request: Request, e: ContornoInvalido) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": e.mensaje, "paso": e.paso})

# CORS
# Subdominios de municipio (<sub>.zge|vecinos|agentes.zaris.com.ar, mismo patron que _PATRON_HOST de
# core/municipio.py) y proyectos de Cloudflare Pages (incluidas sus vistas previas <hash>.zaris-*.pages.dev).
# Solo https. Starlette lo evalua con fullmatch.
ORIGEN_ZARIS_REGEX = (
    r"^https://([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)?(zge|vecinos|agentes)\.zaris\.com\.ar$"
    r"|^https://([a-z0-9-]+\.)?zaris-(zge|vecinos|agentes)\.pages\.dev$"
)
# Tope del cuerpo de TODO POST de trámites del vecino (antes del parseo multipart; CORS queda por
# fuera). Se topa el prefijo entero y no cada ruta con su id: FastAPI acepta como int ids que una
# regex de dígitos no cubre (`0012`, `+12`, `1_2`, más de 10 dígitos) y esos saltaban el tope.
# `[\s\S]*` y no `.*`: uvicorn decodifica el path (`%0A` -> salto de línea) y el ruteo lo acepta
# (el `$` de la regex de Starlette calza antes de un salto final); con `.*` ese path saltaba el tope.
from app.middleware.limite_cuerpo import LimiteCuerpoMiddleware  # noqa: E402
from app.api.routes.publico_tramites import MAX_CUERPO_BYTES as _TRAMITES_MAX_CUERPO  # noqa: E402
app.add_middleware(LimiteCuerpoMiddleware,
                   limites={},
                   patrones=[("POST", r"/api/v1/publico/tramites[\s\S]*", _TRAMITES_MAX_CUERPO)])
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=ORIGEN_ZARIS_REGEX,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:8080",
        "http://localhost:8090",
        # App de agentes (5175 = vite dev local)
        "http://localhost:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Rutas
# Módulos por municipio (IT-01 F4): cada router de un módulo deshabilitable responde 404 si el
# módulo está apagado en el municipio de la request (mapa en services/municipios/modulos.py).
def _modulo(router: str) -> list:
    return [Depends(modulo_habilitado(*MODULOS_POR_ROUTER[router]))]


# Prueba de la segunda barrera (IT-01 F6.2): consulta sin filtro de municipio. SOLO en local.
from app.core.config import _es_entorno_local  # noqa: E402
if _es_entorno_local():
    from app.api.routes.prueba_barrera import router as prueba_barrera_router  # noqa: E402
    app.include_router(prueba_barrera_router)

app.include_router(auth_router)
app.include_router(segundo_factor_router)
# invitacion: /auth/invitacion/aceptar (IT-01 F4: primer administrador y super administradores)
app.include_router(invitacion_router)
# usuario_push: /auth/push/* — Web Push de usuarios internos (App de agentes, mig 108)
app.include_router(usuario_push_router)
app.include_router(buc_router)
# Vecino 360: interacciones de una persona o empresa (ficha del padrón).
app.include_router(interacciones_router)
# usuarios_mantenimiento: /usuarios/mantenimiento/integridad-cuentas (cron, sin JWT)
app.include_router(usuarios_mantenimiento_router)
# demo_datos: /demo/poblar (cron semanal de datos demo BI; X-Dispatcher-Token o admin JWT)
app.include_router(demo_datos_router)
app.include_router(agenda_v2_router, dependencies=_modulo("agenda_v2_router"))
app.include_router(agenda_publico_router, dependencies=_modulo("agenda_publico_router"))
# Orden: los routers especificos (/agenda/espacios, /agenda/disponibilidad)
# DESPUES del general /agenda. FastAPI matchea por orden de registro y
# /agenda/{path} no es greedy, asi que el orden es indiferente aca — pero
# mantenemos especificos despues por convencion.
app.include_router(agenda_espacios_router, dependencies=_modulo("agenda_espacios_router"))
app.include_router(agenda_disponibilidad_router, dependencies=_modulo("agenda_disponibilidad_router"))
app.include_router(agenda_novedades_router, dependencies=_modulo("agenda_novedades_router"))
# turnos_publico ANTES de turnos: /turnos/publico/* lo atraparia /turnos/{id_turno} (int) -> 422
app.include_router(turnos_publico_router, dependencies=_modulo("turnos_publico_router"))
app.include_router(turnos_router, dependencies=_modulo("turnos_router"))
# tramites_mantenimiento: /tramites/mantenimiento/ejecutar (segmento fijo, sin
# guard JWT — auth por X-Dispatcher-Token). DEBE ir ANTES de tramites_router o
# el /{numero_o_id} greedy lo atrapa como numero_o_id='mantenimiento' (S5).
app.include_router(tramites_mantenimiento_router)
app.include_router(municipios_mantenimiento_router)
# avisos_mantenimiento: recordatorio de turnos y entradas (cron, X-Dispatcher-Token)
app.include_router(avisos_mantenimiento_router)
# tramites_router ANTES de admin_tablas (que tiene /{tabla} greedy).
# /tramites/* no colisiona con otros routers pero lo dejamos arriba por convención.
app.include_router(tramites_router, dependencies=_modulo("tramites_router"))
# tramites_admin: CRUD del catalogo de tipos. Prefix /api/v1/admin/tramites.
# DEBE ir ANTES de admin_tablas_router (/api/v1/admin/{tabla} greedy lo atraparia).
app.include_router(tramites_admin_router, dependencies=_modulo("tramites_admin_router"))
# encuestas_admin: prefix /api/v1/admin/encuestas. ANTES de admin_tablas_router
# (/api/v1/admin/{tabla} greedy atraparia /admin/encuestas como {tabla}='encuestas').
app.include_router(encuestas_admin_router, dependencies=_modulo("encuestas_admin_router"))
app.include_router(noticias_router, dependencies=_modulo("noticias_router"))
# dispatcher: mismo prefix pero router sin guard JWT (auth por X-Dispatcher-Token).
# Tambien ANTES de admin_tablas_router por el /{tabla} greedy.
app.include_router(encuestas_dispatcher_router)
app.include_router(notificaciones_router)
# IMPORTANTE: admin_permisos_router debe registrarse ANTES de admin_tablas_router.
# admin_tablas usa /api/v1/admin/{tabla} y /api/v1/admin/{tabla}/{id}, que sin un
# orden explicito atrapan rutas como /api/v1/admin/permisos/* como si {tabla}='permisos'.
app.include_router(admin_permisos_router)
app.include_router(admin_tablas_router, prefix="/api/v1/admin")
app.include_router(reclamos_router, dependencies=_modulo("reclamos_router"))
# BI: /api/v1/bi/* (agregaciones de analisis). No colisiona con otros prefijos.
app.include_router(bi_router, dependencies=_modulo("bi_router"))
# BI Ejecutivo: /api/v1/bi/ejecutivo/* (tablero de demanda ciudadana, 2026-08-30).
app.include_router(bi_ejecutivo_router, dependencies=_modulo("bi_ejecutivo_router"))
# BI Atencion: /api/v1/bi/atencion/* (tablero de atencion por gestion, F6 2026-09-19).
app.include_router(bi_atencion_router, dependencies=_modulo("bi_atencion_router"))
app.include_router(bi_vecino360_router, dependencies=_modulo("bi_vecino360_router"))
# BI Trámites: /api/v1/bi/tramites/* (Operativo y Ejecutivo de trámites, 2026-12-06).
app.include_router(bi_tramites_router, dependencies=_modulo("bi_tramites_router"))
# BI KPI de gestión: /api/v1/bi/kpi/* (planes/PLAN_KPI_GESTION_DISENO.md, 2026-12-09).
app.include_router(bi_kpi_router, dependencies=_modulo("bi_kpi_router"))
# Dashboard home: /api/v1/dashboard/resumen (conteos + capas geo). Prefijo propio.
app.include_router(dashboard_router)
app.include_router(reclamo_adjuntos_router, dependencies=_modulo("reclamo_adjuntos_router"))
# App de agentes (mig 141): /api/v1/agentes/relevamientos/* (módulo reclamos) y
# /api/v1/agentes/entradas/* (módulo entradas). Prefijos propios, sin colisiones.
app.include_router(agentes_relevamientos_router, dependencies=_modulo("agentes_relevamientos_router"))
app.include_router(agentes_entradas_router, dependencies=_modulo("agentes_entradas_router"))
# ot_adjuntos ANTES de ot_router: /ot/{id_ot}/adjuntos no debe ser atrapado por
# el /{id_ot} greedy del router de OT (mismo quirk §5 de orden de routers).
app.include_router(ot_adjuntos_router, dependencies=_modulo("ot_adjuntos_router"))
app.include_router(ot_router, dependencies=_modulo("ot_router"))
app.include_router(geo_router)
app.include_router(activos_router)
app.include_router(config_identidad_router)
app.include_router(config_privacidad_router)
app.include_router(contorno_router)
# Super administrador (IT-01 F3): /api/v1/super/* y /api/v1/auditoria/* — prefijos propios,
# fuera de /api/v1/admin (no los atrapa el /{tabla} greedy de admin_tablas).
app.include_router(super_admin_router)
app.include_router(auditoria_super_router)
# Emergencias (COM): /api/v1/emergencias/* — prefijo propio, sin colisiones.
# Fase 3 sumara rutas con {id} greedy: las de segmento fijo deberan ir antes (§5).
app.include_router(emergencias_router, dependencies=_modulo("emergencias_router"))
# App Vecinos (PWA publica de ciudadanos)
app.include_router(publico_auth_router)
# Alta publica de vecinos (autoregistro desde URL publica por municipio, sin JWT, rate-limited)
app.include_router(publico_alta_router)
app.include_router(publico_identidad_router)
app.include_router(publico_ayuda_router)
app.include_router(publico_noticias_router)
app.include_router(ayuda_router)
# Adjuntos publicos ANTES del router de reclamos publicos (su GET /{id_reclamo} es greedy, §5)
app.include_router(publico_reclamos_adjuntos_router, dependencies=_modulo("publico_reclamos_adjuntos_router"))
app.include_router(publico_reclamos_router, dependencies=_modulo("publico_reclamos_router"))
app.include_router(publico_portal_router)
# Trámites del vecino logueado (scope publico): tipos ofrecidos + alta atómica multipart
app.include_router(publico_tramites_router, dependencies=_modulo("publico_tramites_router"))
# Turnos del vecino logueado (App Vecinos etapa C, scope publico)
app.include_router(publico_turnos_vecino_router, dependencies=_modulo("publico_turnos_vecino_router"))
# Entradas del vecino logueado (App Vecinos etapa D, scope publico — cartelera + QR)
app.include_router(publico_entradas_vecino_router, dependencies=_modulo("publico_entradas_vecino_router"))
# Emergencias del vecino (App Vecinos, scope publico — plan COM Fase 5)
app.include_router(publico_emergencias_router, dependencies=_modulo("publico_emergencias_router"))
# Suscripciones Web Push del vecino (App Vecinos etapa E, scope publico)
app.include_router(publico_push_router)
# Perfil del vecino logueado (ficha BUC + edicion de contacto/domicilio, scope publico)
app.include_router(publico_empresas_router)
# Vecino 360, fase 3: «Historial» del vecino (lo suyo y lo de las empresas que representa).
app.include_router(publico_interacciones_router)
app.include_router(publico_perfil_router)
app.include_router(publico_cuenta_router)
# Bandeja de avisos del vecino (mig 99, scope publico)
app.include_router(publico_avisos_router)
# Encuestas publicas (form del ciudadano, sin JWT, rate-limited por IP)
app.include_router(encuestas_publico_router, dependencies=_modulo("encuestas_publico_router"))


# Health check
@app.get("/api/health", tags=["Health"])
@app.get("/health",     tags=["Health"])
@app.get("/healthz",    tags=["Health"])
async def health_check():
    return {
        "status": "ok",
        "service": settings.PROJECT_NAME,
        "version": API_VERSION,
        "commit": API_COMMIT,
        "module": "BUC"
    }
