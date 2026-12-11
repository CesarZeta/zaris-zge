"""
Schemas Pydantic para auth publico de ciudadanos (App Vecinos).
Endpoints bajo /api/v1/publico/auth/* y /api/v1/publico/identidad-municipio.
"""
from pydantic import AliasChoices, BaseModel, Field


class CiudadanoBasicoOut(BaseModel):
    id_ciudadano: int
    dni: str
    nombre: str
    apellido: str
    email: str
    estado_validacion: str
    # TRUE = el vecino ya completó su ficha real (paso 2). FALSE = solo el mínimo del
    # paso 1 → el portal lo lleva a completar la ficha al ingresar (Fase 4).
    ficha_completa: bool = False
    # Mig 143: lo asigna el sistema cuando el vecino genera su usuario.
    numero_usuario: int | None = None


class ActivarIn(BaseModel):
    token: str
    password: str = Field(..., min_length=8, max_length=72)


class ActivarOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    ciudadano: CiudadanoBasicoOut


class ConfirmarCorreoIn(BaseModel):
    token: str


class ConfirmarCorreoOut(BaseModel):
    """El correo quedó confirmado; el token sigue sirviendo para generar el usuario."""
    nombre: str
    apellido: str


class ReenviarActivacionIn(BaseModel):
    dni: str = Field(..., min_length=7, max_length=8)


class LoginCiudadanoIn(BaseModel):
    """`identificador` = DNI (7 u 8 dígitos), número de usuario (6) o correo. `dni` es el nombre viejo."""
    identificador: str = Field(..., min_length=6, max_length=254,
                               validation_alias=AliasChoices("identificador", "dni"))
    password: str = Field(..., min_length=1, max_length=72)


class LoginCiudadanoOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    ciudadano: CiudadanoBasicoOut


class RecuperarPasswordIn(BaseModel):
    """Mismo identificador que el ingreso: DNI, número de usuario o correo."""
    identificador: str = Field(..., min_length=6, max_length=254,
                               validation_alias=AliasChoices("identificador", "dni"))


class ResetearPasswordIn(BaseModel):
    token: str
    password: str = Field(..., min_length=8, max_length=72)


class ResetearPasswordOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    ciudadano: CiudadanoBasicoOut


class RedMunicipioOut(BaseModel):
    red: str
    etiqueta: str
    url: str


class IdentidadMunicipioOut(BaseModel):
    municipio_nombre: str | None
    municipio_logo_url: str | None
    municipio_descripcion: str | None
    municipio_color_primary: str | None
    municipio_color_accent: str | None
    # URL de la pagina publica de alta de vecinos (FRONTEND_BASE_URL + slug).
    # La PWA la linkea en la bienvenida ("¿No tenes cuenta?"). None si el
    # deploy no tiene municipio activo con codigo_corto.
    url_alta_publica: str | None = None
    # Módulos habilitados en el municipio (IT-01 F4): la PWA oculta lo deshabilitado.
    # Lista vacía = backend viejo: la PWA muestra todo.
    modulos_habilitados: list[str] = []
    # Redes sociales del municipio (services/redes.py), solo las cargadas y en el orden de la tarjeta.
    # Lista vacía = no tiene ninguna (o backend viejo): la PWA no muestra la tarjeta.
    redes: list[RedMunicipioOut] = []


class GenericoOkOut(BaseModel):
    enviado: bool = True
