"""
Schemas Pydantic para el ALTA PÚBLICA de vecinos (autoregistro).

Endpoints bajo /api/v1/publico/alta/*. A diferencia de publico_auth.py (donde el alta
la hace un agente municipal), acá el ciudadano se da de alta él mismo desde una URL
pública diferenciada por municipio (slug validado).

Paridad de campos con el alta oficial del backoffice (módulos React ciudadanos/empresas):
datos personales completos + domicilio normalizado por OSM (calle/localidad/provincia +
lat/lon). CUIL/CUIT reales con validación de dígito verificador (módulo 11), reusando el
validador del BUC.

Flujo:
  1. GET  /identidad?m=<slug>      -> branding del municipio para el header.
  2. GET  /actividades?m=<slug>    -> catálogo de actividades (select de empresa).
  3. GET  /geo/buscar?m=&q=        -> geocoding OSM público (autocompletado de domicilio).
  4. POST /ciudadano               -> crea ciudadano + credencial (cuenta) en una tx. Mail.
  5. POST /empresa                 -> (requiere ciudadano) empresa + vínculo + credencial. Mail.
  6. GET  /verificar?token=        -> marca verificado (ciudadano o empresa) y activa la cuenta.
"""
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.buc import _validar_modulo11, _validar_telefono_arg


# ─── Identidad del municipio (header de la página pública) ───────────────────

class IdentidadAltaOut(BaseModel):
    municipio_slug: str
    municipio_nombre: str
    municipio_logo_url: str | None = None
    municipio_color_primary: str | None = None
    municipio_color_accent: str | None = None
    # Portal del Ciudadano (PWA): la página de alta lo muestra como botón al terminar.
    # None si APP_VECINOS_FRONTEND_URL no está configurada (fail-closed, core/urls.py).
    app_vecinos_url: str | None = None


# ─── Alta en UN PASO con ficha COMPLETA (decisión 2026-06-12) ─────────────────
# El vecino carga TODA su ficha (con las validaciones canónicas del ciudadano) en la
# página pública. NUNCA se escriben placeholders falsos en la BUC (fecha 1900, CUIL
# inventado): el registro nace completo y válido. Reemplaza al modelo de 2 pasos de la
# Fase 4 (paso 2 "completar ficha" en la app, eliminado).

class AltaCuentaIn(BaseModel):
    # Opcional (IT-01 F4): sin slug, el municipio sale del Origin de la página.
    municipio_slug: Optional[str] = Field(None, min_length=1, max_length=20)

    # Identificación: los mismos tipos que el alta del backoffice. DNI = 7 u 8 dígitos.
    doc_tipo: Literal["DNI", "PASAPORTE"] = "DNI"
    doc_nro: str = Field(..., min_length=6, max_length=15)   # digit-only, se normaliza en el endpoint
    cuil: str = Field(..., min_length=10, max_length=15)     # acepta guiones, se valida módulo 11

    # Datos personales
    nombre: str = Field(..., min_length=1, max_length=100)
    apellido: str = Field(..., min_length=1, max_length=100)
    sexo: Literal["HOMBRE", "MUJER", "OTROS"]
    fecha_nac: str = Field(..., description="YYYY-MM-DD")
    id_nacionalidad: int

    # Domicilio (lo completa el buscador OSM en el front; lat/lon opcionales)
    calle: str = Field(..., min_length=1, max_length=200)
    localidad: str = Field(..., min_length=1, max_length=100)
    provincia: str = Field(..., min_length=1, max_length=100)
    latitud: float | None = None
    longitud: float | None = None

    # Contacto. La contraseña no va acá: se elige al generar el usuario, después de confirmar el
    # correo (planes/PLAN_REGISTRO_PREVIO.md §6). Una página vieja que la mande, se ignora.
    telefono: str = Field(..., min_length=6, max_length=20)
    email: EmailStr

    observaciones: str | None = Field(None, max_length=500)

    @field_validator("cuil")
    @classmethod
    def _val_cuil(cls, v: str) -> str:
        return _validar_modulo11(v)

    @field_validator("telefono")
    @classmethod
    def _val_telefono(cls, v: str) -> str:
        return _validar_telefono_arg(v)


class AltaCuentaOut(BaseModel):
    id_ciudadano: int
    email: str
    verificacion_enviada: bool = True
    mensaje: str = (
        "Recibimos tus datos. Te enviamos un correo para confirmar tu casilla: revisá la bandeja "
        "de entrada (y el correo no deseado) y abrí el enlace. Ahí generás tu usuario y elegís tu "
        "contraseña."
    )


# ─── Activar cuenta de un vecino que YA existe en la BUC ─────────────────────
# El alta pública rechaza DNIs ya registrados (no duplica). Esta vía le permite al
# vecino pre-existente pedir su cuenta de portal: se le manda el mail de activación
# al email que YA figura en la BUC, creando la credencial sobre el MISMO registro.
# Anti-enumeración: SIEMPRE responde 200 con el mismo mensaje, exista o no el DNI.

class ActivarExistenteIn(BaseModel):
    # Opcional (IT-01 F4): sin slug, el municipio sale del Origin de la página.
    municipio_slug: Optional[str] = Field(None, min_length=1, max_length=20)
    doc_nro: str = Field(..., min_length=6, max_length=15)


class ActivarExistenteOut(BaseModel):
    enviado: bool = True
    mensaje: str = (
        "Si tus datos figuran en el registro del municipio, te enviamos un correo a la "
        "casilla que tenemos registrada para que actives tu cuenta. Si no te llega, "
        "acercate a una oficina de atención para actualizar tu email."
    )


# Paso 2: completar la ficha real del vecino ya verificado y logueado (JWT scope publico).
# El id_ciudadano sale SIEMPRE del token, nunca del body (no puede editar a terceros).
class CompletarFichaIn(BaseModel):
    cuil: str = Field(..., min_length=10, max_length=15)  # acepta guiones, se valida módulo 11
    sexo: Literal["HOMBRE", "MUJER", "OTROS"]
    fecha_nac: str = Field(..., description="YYYY-MM-DD")
    id_nacionalidad: int

    # Domicilio (lo completa el buscador OSM en el front)
    calle: str = Field(..., min_length=1, max_length=200)
    localidad: str = Field(..., min_length=1, max_length=100)
    provincia: str = Field(..., min_length=1, max_length=100)
    latitud: float | None = None
    longitud: float | None = None

    telefono: str = Field(..., min_length=6, max_length=20)
    observaciones: str | None = Field(None, max_length=500)

    @field_validator("cuil")
    @classmethod
    def _val_cuil(cls, v: str) -> str:
        return _validar_modulo11(v)


class CompletarFichaOut(BaseModel):
    id_ciudadano: int
    ficha_completa: bool = True
    mensaje: str = "Tus datos quedaron guardados."


# ─── Alta de empresa (requiere ciudadano ya creado) ──────────────────────────

class AltaEmpresaIn(BaseModel):
    # Opcional (IT-01 F4): sin slug, el municipio sale del Origin de la página.
    municipio_slug: Optional[str] = Field(None, min_length=1, max_length=20)
    # NOTA: id_ciudadano (el representante) NO viene del cliente — sale del JWT scope
    # 'publico' del vecino logueado. Antes se tomaba del body y era un IDOR: cualquiera
    # podía vincular una empresa a un id_ciudadano ajeno enumerando IDs secuenciales.

    cuit: str = Field(..., min_length=10, max_length=15)  # acepta guiones, se valida módulo 11
    razon_social: str = Field(..., min_length=1, max_length=100)
    id_actividad: int

    # Domicilio (OSM)
    calle: str = Field(..., min_length=1, max_length=200)
    localidad: str = Field(..., min_length=1, max_length=100)
    provincia: str = Field(..., min_length=1, max_length=100)
    latitud: float | None = None
    longitud: float | None = None

    # Contacto
    telefono: str = Field(..., min_length=6, max_length=20)
    email: EmailStr

    observaciones: str | None = Field(None, max_length=500)
    id_tipo_representacion: Optional[int] = None  # sin dato: el del municipio (Representante Legal)

    @field_validator("cuit")
    @classmethod
    def _val_cuit(cls, v: str) -> str:
        return _validar_modulo11(v)

    @field_validator("telefono")
    @classmethod
    def _val_telefono(cls, v: str) -> str:
        return _validar_telefono_arg(v)


class AltaEmpresaOut(BaseModel):
    id_empresa: int
    email: str
    verificacion_enviada: bool = True
    mensaje: str = (
        "Te enviamos un correo a la casilla de la empresa para verificar el alta. "
        "Revisá la bandeja de entrada y la carpeta de spam."
    )
