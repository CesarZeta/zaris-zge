"""
ZARIS API — Configuracion central (Pydantic Settings).
Soporta tanto variables POSTGRES_* individuales como DATABASE_URL de Railway.
"""
import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "ZARIS API"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = ""
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: str = "5432"
    POSTGRES_DB: str = "postgres"
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    CORS_ORIGINS: list[str] = ["*"]
    DATABASE_URL: str = ""

    # Supabase Storage (adjuntos de reclamos)
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_KEY: str = ""
    SUPABASE_ADJUNTOS_BUCKET: str = "reclamos-adjuntos"

    # Email via Resend (API HTTP, puerto 443). Migrado desde SMTP Zoho porque Railway
    # bloquea el egress SMTP saliente (587/465 dan timeout). Si RESEND_API_KEY queda vacia,
    # el sender corre en modo MOCK (log a stdout, no envia). Ver app/services/email.py.
    RESEND_API_KEY: str = ""         # API key de Resend (empieza con "re_"). Set via env var; NO commitear.
    RESEND_FROM: str = "no-reply@zaris.com.ar"  # Remitente por defecto. Debe usar el dominio VERIFICADO en Resend (zaris.com.ar raíz, NO el subdominio send.*). Override via env var en Railway.
    APP_BASE_URL: str = "https://zge.zaris.com.ar"  # URL para links en mails (apunta al shell vanilla en prod)

    # App Vecinos (PWA publica de ciudadanos)
    APP_VECINOS_FRONTEND_URL: str = "http://localhost:5174"  # URL del frontend PWA para links de activacion/recovery
    JWT_PUBLICO_EXPIRA_DIAS: int = 30  # Vigencia del JWT scope=publico (mas largo que el de agente)

    # App de agentes (PWA interna zaris-agentes, login con las credenciales de ZARIS).
    # La muestra "Mi perfil" del backoffice (QR + link). Default VACIO a proposito: sin
    # la env var la tarjeta dice "no configurada" en vez de mostrar un QR a localhost.
    # Local: .env.local -> http://localhost:5175 · Prod (Railway): https://agentes.zaris.com.ar
    APP_AGENTES_FRONTEND_URL: str = ""

    # Web Push (App Vecinos etapa E). Si quedan vacias, services/push.py cae a
    # las claves vapid_* de configuracion_general (sembradas por entorno — NO
    # viven en el repo porque es publico). Env vars = override.
    VAPID_PUBLIC_KEY: str = ""
    VAPID_PRIVATE_KEY: str = ""
    VAPID_CLAIMS_EMAIL: str = "mailto:notificaciones@zaris.com.ar"

    # Encuestas (CSAT) — mig 57
    # Base del frontend del producto (shell vanilla) para armar el link publico de la encuesta.
    # En prod apunta al dominio real (§6). El form publico vive en /frontend/encuesta.html.
    FRONTEND_BASE_URL: str = "https://zge.zaris.com.ar"
    # Base PUBLICA de esta API, para links de mail que apuntan a un endpoint del backend
    # (ej. GET /publico/alta/verificar, que devuelve la pagina HTML de confirmacion).
    # NO usar FRONTEND_BASE_URL para eso: es GitHub Pages (estatico) y /api/... da 404
    # (cazado 2026-10-10: el mail de verificacion del autoregistro llevaba a un 404).
    # Local: .env.local -> http://127.0.0.1:8000 · otro deploy: su URL de Railway.
    API_PUBLIC_BASE_URL: str = "https://zaris-api-production-bf0b.up.railway.app"
    # Dominio de las direcciones por municipio (IT-01 F4+F5): <sub>.zge|vecinos|agentes.<DOMINIO_BASE>.
    DOMINIO_BASE: str = "zaris.com.ar"
    # Token compartido para autenticar el job dispatcher de encuestas (cron externo que
    # dispara procesar_envios_pendientes/expirar_envios_vencidos). Set via env var en Railway;
    # NO commitear el valor real. Vacio => el endpoint dispatcher debe rechazar (cuando exista).
    DISPATCHER_TOKEN: str = ""

    # Segundo factor de los niveles 0 y 1 (IT-01 F3b, planes/PLAN_MULTI_MUNICIPIO_F3B_DISENO.md).
    # Prendido por defecto: si la env var falta en Railway, se exige igual. Solo .env.local lo
    # apaga, para que los smokes locales sigan logueando con una sola llamada.
    SEGUNDO_FACTOR_OBLIGATORIO: bool = True
    # Clave Fernet que cifra los secretos de las apps de autenticación. Vacía o inválida con el
    # segundo factor prendido = las cuentas de nivel 0/1 reciben 503 (nunca un token sin código).
    # Set via env var en Railway; NO commitear el valor real.
    SEGUNDO_FACTOR_CLAVE: str = ""

    # Segunda barrera (IT-01 F6): con DB_BARRERA=true, las requests se conectan como el usuario
    # APP_DB_USER (sin permiso para saltear RLS) y la base filtra por municipio. Con false, todo
    # como antes. En el pooler de Supabase el usuario va como `zaris_app.<ref>`.
    # Set via env var en Railway; NO commitear la clave.
    DB_BARRERA: bool = False
    APP_DB_USER: str = ""
    APP_DB_PASSWORD: str = ""

    @property
    def ASYNC_DATABASE_URI(self) -> str:
        # Si existe DATABASE_URL (Railway la provee), usarla
        db_url = self.DATABASE_URL or os.environ.get("DATABASE_URL", "")
        if db_url:
            # Convertir postgres:// a postgresql+asyncpg://
            if db_url.startswith("postgres://"):
                db_url = db_url.replace("postgres://", "postgresql+asyncpg://", 1)
            elif db_url.startswith("postgresql://"):
                db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)
            return db_url
        # Fallback a variables individuales
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def ASYNC_DATABASE_URI_APP(self) -> str:
        """Conexión de las requests (IT-01 F6). Con DB_BARRERA, la misma base con el usuario
        APP_DB_USER (sujeto a la barrera); si no, la de siempre. Sin usuario o sin clave con la
        barrera prendida: error, el backend no arranca."""
        if not self.DB_BARRERA:
            return self.ASYNC_DATABASE_URI
        if not (self.APP_DB_USER and self.APP_DB_PASSWORD):
            raise RuntimeError("DB_BARRERA=true exige APP_DB_USER y APP_DB_PASSWORD")
        from sqlalchemy.engine import make_url
        url = make_url(self.ASYNC_DATABASE_URI).set(username=self.APP_DB_USER, password=self.APP_DB_PASSWORD)
        return url.render_as_string(hide_password=False)

    class Config:
        # Permite seleccionar el archivo de entorno con la variable ENV_FILE
        # (ej: ENV_FILE=.env.local para desarrollo local). Default: .env
        env_file = os.getenv("ENV_FILE", ".env")
        # Ignorar env vars desconocidas (ej. las SMTP_* deprecadas que aun viven en
        # .env.local y Railway tras migrar a Resend). Sin esto, pydantic-settings rechaza
        # extras y el backend no arranca hasta limpiar las vars en TODOS los entornos.
        extra = "ignore"


settings = Settings()


def _es_entorno_local() -> bool:
    """Local si el ENV_FILE es de dev o si la DB apunta a localhost. En Railway
    (prod) ENV_FILE queda en '.env' y la DB es remota → NO es local."""
    env = os.getenv("ENV_FILE", ".env")
    if env.endswith(".local") or env.endswith(".development"):
        return True
    uri = settings.ASYNC_DATABASE_URI
    return "localhost" in uri or "127.0.0.1" in uri


# Fail-fast de seguridad: si en un entorno NO-local sigue el SECRET_KEY default
# público del repo, un atacante puede forjar JWT de admin. Preferimos que el
# arranque falle ruidosamente a servir auth forjable en silencio. En Railway,
# setear la env var SECRET_KEY (openssl rand -hex 32) antes de deployar.
if not _es_entorno_local() and settings.SECRET_KEY == "dev-secret-key-change-in-production":
    raise RuntimeError(
        "SECRET_KEY usa el valor default público en un entorno no-local. "
        "Setear la env var SECRET_KEY con un secreto aleatorio fuerte "
        "(ej: openssl rand -hex 32) antes de arrancar."
    )

# Fail-fast del segundo factor (IT-01 F3b): solo un entorno local puede apagarlo. Si alguien pone
# SEGUNDO_FACTOR_OBLIGATORIO=false en Railway, mejor que el arranque falle a que los niveles 0 y 1
# entren con la clave sola sin que nadie se entere.
if not _es_entorno_local() and not settings.SEGUNDO_FACTOR_OBLIGATORIO:
    raise RuntimeError(
        "SEGUNDO_FACTOR_OBLIGATORIO=false en un entorno no-local. El segundo factor solo se apaga "
        "en .env.local; en Railway borrar la env var o ponerla en true."
    )

