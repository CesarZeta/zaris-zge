"""
ZARIS API — Schemas Pydantic para el módulo BUC.
Validación de entrada/salida en los endpoints.
"""
from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator, computed_field, model_validator
import re


# ── Helpers de validación ──────────────────────────────────────

def _validar_modulo11(valor: str) -> str:
    """Valida CUIL/CUIT con algoritmo módulo 11. Retorna el valor limpio (sin guiones)."""
    limpio = re.sub(r"[-\s]", "", valor)
    if not re.match(r"^\d{11}$", limpio):
        raise ValueError("Debe contener 11 dígitos numéricos")

    digitos = [int(d) for d in limpio]
    multiplicadores = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
    suma = sum(d * m for d, m in zip(digitos[:10], multiplicadores))
    resto = suma % 11

    if resto == 0:
        esperado = 0
    elif resto == 1:
        # Caso especial: dígito verificador 9 (o 4 para prefijo 27, pero se acepta 9)
        esperado = 9
    else:
        esperado = 11 - resto

    if digitos[10] != esperado:
        raise ValueError(f"Dígito verificador inválido (se esperaba {esperado})")

    return limpio  # guardar sin guiones


def _validar_telefono_arg(valor: str) -> str:
    """Valida teléfono argentino: 10 dígitos sin 0 de área."""
    limpio = re.sub(r"[-\s()]", "", valor)
    if not re.match(r"^\d{10}$", limpio):
        raise ValueError("El teléfono debe contener exactamente 10 dígitos (código de área sin 0 + número)")
    if limpio.startswith("0"):
        raise ValueError("No incluir el 0 del código de área")
    return limpio


def _validar_email_fmt(valor: str) -> str:
    """Valida formato de email."""
    if not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", valor):
        raise ValueError("Formato de email inválido")
    return valor.lower().strip()


# ═══════════════════════════════════════════════════════════════
# USUARIOS
# ═══════════════════════════════════════════════════════════════

class UsuarioCreate(BaseModel):
    # El usuario (username) es la identidad de la cuenta — el form ya no captura
    # un "nombre completo" aparte. `nombre` es opcional: si no viene, el endpoint
    # lo iguala al username (la columna es NOT NULL en la DB).
    nombre:       Optional[str] = Field(None, max_length=150)
    nivel_acceso: int = Field(..., ge=1, le=5)
    username:     str = Field(..., max_length=50, pattern=r"^[a-zA-Z0-9_.\-]+$")
    # El alta YA NO recibe password del form: el sistema genera una clave temporal
    # aleatoria, la manda por email, y marca debe_cambiar_password=TRUE (Fase 3).
    # `password` queda opcional solo por compat con clientes viejos / seeds; si
    # viene se respeta (sin forzar cambio), si no viene el endpoint la genera.
    password:     Optional[str] = Field(None, min_length=8, max_length=100)
    # Email OBLIGATORIO: es el canal por donde se entrega la clave temporal y el
    # identificador con el que /auth/login busca al usuario.
    email:        str = Field(..., max_length=150)
    id_cargo:     Optional[str] = Field(None, max_length=100)
    # Sin id_municipio: la cuenta nace en el municipio de quien la crea (IT-01, R5).
    cuil:         Optional[str] = Field(None, max_length=11)
    buc_acceso:   bool = False
    id_subarea:   Optional[int] = None
    es_externo:   bool = False

    @field_validator("email")
    @classmethod
    def _email_valido(cls, v: str) -> str:
        return _validar_email_fmt(v.strip())

    @model_validator(mode="after")
    def _subarea_obligatoria_salvo_externo(self):
        if not self.es_externo and self.id_subarea is None:
            raise ValueError("La subárea es obligatoria salvo que el usuario sea externo")
        if self.es_externo:
            self.id_subarea = None  # un externo no pertenece a ninguna subárea
        return self


class UsuarioUpdate(BaseModel):
    nombre:       Optional[str] = Field(None, max_length=150)
    nivel_acceso: Optional[int] = Field(None, ge=1, le=5)
    id_cargo:     Optional[str] = Field(None, max_length=100)
    cuil:         Optional[str] = Field(None, max_length=11)
    buc_acceso:   Optional[bool] = None
    password:     Optional[str] = Field(None, min_length=8, max_length=100)
    email:        Optional[str] = Field(None, max_length=150)
    id_subarea:   Optional[int] = None
    es_externo:   Optional[bool] = None
    # Mig 147: supervisor jerárquico (solo nivel 2; lo marca un administrador).
    es_jerarquico: Optional[bool] = None

    @model_validator(mode="after")
    def _coherencia_subarea_externo(self):
        # Solo validar cuando el update toca alguno de los dos campos relevantes.
        toca_externo = "es_externo" in self.model_fields_set
        toca_subarea = "id_subarea" in self.model_fields_set
        if not toca_externo and not toca_subarea:
            return self
        # Si se marca externo, anular subárea.
        if self.es_externo is True:
            self.id_subarea = None
        # Si se desmarca externo (o ya era no-externo) y se está poniendo subárea NULL → error.
        elif self.es_externo is False and toca_subarea and self.id_subarea is None:
            raise ValueError("La subárea es obligatoria salvo que el usuario sea externo")
        return self


class UsuarioOut(BaseModel):
    id_usuario:   int
    nombre:       str
    nivel_acceso: int
    username:     str
    email:        Optional[str] = None
    id_cargo:     Optional[str]
    id_municipio: int
    activo:       bool
    cuil:         Optional[str]
    buc_acceso:   bool
    id_subarea:   Optional[int]
    subarea_nombre: Optional[str] = None
    es_externo:   bool
    es_jerarquico: bool = False
    debe_cambiar_password: bool = False
    # Mig 110: persona de la BUC vinculada (funcionario dado de alta desde su ficha).
    id_ciudadano: Optional[int] = None
    fecha_alta:   datetime
    fecha_modif:  datetime
    fecha_ultimo_login: Optional[datetime] = None
    # Códigos de módulo a los que el usuario tiene acceso (modelo híbrido §30).
    # Solo lo poblan los endpoints de consulta (listar/buscar/obtener); las
    # mutaciones lo dejan en [] porque la UI recarga la lista tras guardar.
    modulos_permitidos: list[str] = []

    class Config:
        from_attributes = True


# ═══════════════════════════════════════════════════════════════
# NACIONALIDADES
# ═══════════════════════════════════════════════════════════════

class NacionalidadOut(BaseModel):
    id: int
    pais: str
    region: str

    class Config:
        from_attributes = True


# ═══════════════════════════════════════════════════════════════
# TIPO REPRESENTACIÓN
# ═══════════════════════════════════════════════════════════════

class TipoRepresentacionOut(BaseModel):
    id: int
    tipo: str
    descripcion: str

    class Config:
        from_attributes = True


# ═══════════════════════════════════════════════════════════════
# ACTIVIDADES
# ═══════════════════════════════════════════════════════════════

class ActividadOut(BaseModel):
    id: int
    codigo_clae: int
    descripcion: str
    categoria_tasa: str

    class Config:
        from_attributes = True


# ═══════════════════════════════════════════════════════════════
# CIUDADANO
# ═══════════════════════════════════════════════════════════════

class CuentaZarisIn(BaseModel):
    """Datos que la ficha del ciudadano NO tiene y la cuenta ZARIS necesita (mig 110).
    Viajan dentro del alta/edición de la ficha (`cuenta_zaris`) cuando el tilde
    «funcionario del municipio» está puesto y la persona todavía no tiene usuario."""
    nivel_acceso: int = Field(..., ge=1, le=5)
    id_subarea: int
    username: str = Field(..., max_length=50, pattern=r"^[a-zA-Z0-9_.\-]+$")


class CiudadanoBase(BaseModel):
    doc_tipo: str = Field(..., pattern=r"^(DNI|PASAPORTE)$")
    doc_nro: str = Field(..., max_length=10)
    cuil: str = Field(..., max_length=13)
    nombre: str = Field(..., max_length=100)
    apellido: str = Field(..., max_length=100)
    sexo: str = Field(..., pattern=r"^(HOMBRE|MUJER|OTROS)$")
    fecha_nac: date
    id_nacionalidad: int
    calle: Optional[str] = Field(None, max_length=200)
    altura: Optional[str] = Field(None, max_length=20)
    localidad: Optional[str] = Field(None, max_length=100)
    provincia: Optional[str] = Field(None, max_length=100)
    latitud: Optional[float] = Field(None, ge=-90, le=90)
    longitud: Optional[float] = Field(None, ge=-180, le=180)
    telefono: str = Field(..., max_length=15)
    email: str = Field(..., max_length=150)
    emp_chk: bool = False
    # Mig 110: "Este ciudadano es funcionario del municipio". Con el tilde puesto, el
    # guardado de la ficha crea su cuenta ZARIS (solo Administrador) usando `cuenta_zaris`.
    es_funcionario: bool = False
    # Nivel, subárea y usuario de la cuenta ZARIS (la ficha no los tiene). Obligatorio
    # en el alta con `es_funcionario=True`; se ignora si la persona ya tiene usuario.
    cuenta_zaris: Optional[CuentaZarisIn] = None
    observaciones: Optional[str] = Field(None, max_length=500)

    @field_validator("cuil")
    @classmethod
    def validar_cuil(cls, v):
        return _validar_modulo11(v)

    @field_validator("telefono")
    @classmethod
    def validar_telefono(cls, v):
        return _validar_telefono_arg(v)

    @field_validator("email")
    @classmethod
    def validar_email(cls, v):
        return _validar_email_fmt(v)


class CiudadanoCreate(CiudadanoBase):
    # Misma regla que el registro del vecino en el portal (planes/PLAN_REGISTRO_PREVIO.md, F5).
    @field_validator("fecha_nac")
    @classmethod
    def validar_fecha_nac(cls, v: date) -> date:
        if v.year < 1900 or v >= date.today():
            raise ValueError("La fecha de nacimiento no es válida")
        return v


class CiudadanoUpdate(BaseModel):
    """Todos los campos opcionales para update parcial."""
    doc_tipo: Optional[str] = Field(None, pattern=r"^(DNI|PASAPORTE)$")
    doc_nro: Optional[str] = Field(None, max_length=10)
    cuil: Optional[str] = Field(None, max_length=13)
    nombre: Optional[str] = Field(None, max_length=100)
    apellido: Optional[str] = Field(None, max_length=100)
    sexo: Optional[str] = Field(None, pattern=r"^(HOMBRE|MUJER|OTROS)$")
    fecha_nac: Optional[date] = None
    id_nacionalidad: Optional[int] = None
    calle: Optional[str] = Field(None, max_length=200)
    altura: Optional[str] = Field(None, max_length=20)
    localidad: Optional[str] = Field(None, max_length=100)
    provincia: Optional[str] = Field(None, max_length=100)
    latitud: Optional[float] = Field(None, ge=-90, le=90)
    longitud: Optional[float] = Field(None, ge=-180, le=180)
    telefono: Optional[str] = Field(None, max_length=15)
    email: Optional[str] = Field(None, max_length=150)
    emp_chk: Optional[bool] = None
    es_funcionario: Optional[bool] = None
    # Con el tilde puesto y sin usuario vinculado, PUT crea la cuenta ZARIS (solo admin).
    cuenta_zaris: Optional[CuentaZarisIn] = None
    observaciones: Optional[str] = Field(None, max_length=500)
    modificado_por: Optional[int] = None

    @field_validator("cuil")
    @classmethod
    def validar_cuil(cls, v):
        if v is None:
            return v
        return _validar_modulo11(v)

    @field_validator("telefono")
    @classmethod
    def validar_telefono(cls, v):
        if v is None:
            return v
        return _validar_telefono_arg(v)

    @field_validator("email")
    @classmethod
    def validar_email(cls, v):
        if v is None:
            return v
        return _validar_email_fmt(v)


class CiudadanoOut(BaseModel):
    id_ciudadano: int
    fecha_alta: datetime
    doc_tipo: str
    doc_nro: str
    cuil: str
    nombre: str
    apellido: str
    sexo: str
    fecha_nac: date
    id_nacionalidad: int
    ren_chk: bool
    calle: Optional[str]
    altura: Optional[str]
    localidad: Optional[str]
    provincia: Optional[str]
    latitud: Optional[float]
    longitud: Optional[float]
    telefono: str
    email: str
    email_chk: bool
    emp_chk: bool
    # Default False: los SELECT crudos que armen este Out sin la columna no rompen.
    es_funcionario: bool = False
    observaciones: Optional[str]
    fecha_modif: Optional[datetime]
    activo: bool
    modificado_por: Optional[int]
    # Solo lo completa /ciudadanos/buscar (el buscador de los formularios); None = no se consultó.
    tiene_cuenta: Optional[bool] = None
    # Solo /ciudadanos/buscar: el vecino dio de baja su cuenta del portal (mig 152) y hay que reabrirla.
    cuenta_de_baja: Optional[bool] = None

    @computed_field
    @property
    def nombre_completo(self) -> str:
        return f"{self.apellido}, {self.nombre}"

    class Config:
        from_attributes = True


class IdentidadValidadaOut(BaseModel):
    """Validación de identidad hecha en el municipio (agente que vio el documento)."""
    fecha: datetime
    agente_nombre: Optional[str] = None


class IdentidadValidarIn(BaseModel):
    documento_presentado: str = Field(..., min_length=2, max_length=40)
    observacion: Optional[str] = Field(None, max_length=500)


class IdentidadRevocarIn(BaseModel):
    motivo: str = Field(..., min_length=5, max_length=500)


class CiudadanoConNacionalidad(CiudadanoOut):
    """Ciudadano con datos de nacionalidad incluidos."""
    nacionalidad: Optional[NacionalidadOut] = None
    identidad_validada: Optional[IdentidadValidadaOut] = None


# ── Cuentas del ciudadano (mig 110, planes/PLAN_CUENTAS_FUNCIONARIO.md) ────────────────
# (`CuentaZarisIn` está definido antes de CiudadanoBase porque viaja dentro de la ficha.)

class CuentaZarisOut(BaseModel):
    id_usuario: int
    username: str
    email: str
    nivel_acceso: int
    mail_enviado: bool
    cuenta_vecino_creada: bool


class CuentaVecinoEstado(BaseModel):
    estado: str  # 'sin_cuenta' | 'pendiente' | 'activa' | 'baja' (mig 152)
    email: Optional[str] = None
    ficha_demo: bool = False  # DNI de prueba (mig 118): no se le crea cuenta de App Vecinos
    # Baja de la cuenta del portal (mig 152): cuándo, quién la dio y, si fue el municipio, el nombre del usuario.
    baja_en: Optional[datetime] = None
    baja_origen: Optional[str] = None  # 'vecino' | 'municipio'
    baja_por: Optional[str] = None


class BajaCuentaVecinoIn(BaseModel):
    motivo: str = Field(..., min_length=5, max_length=500)

    @field_validator("motivo", mode="before")
    @classmethod
    def _sin_espacios_de_relleno(cls, v):
        return v.strip() if isinstance(v, str) else v


class CuentaZarisEstado(BaseModel):
    id_usuario: int
    username: str
    nivel_acceso: int
    activo: bool
    debe_cambiar_password: bool = False


class CuentasCiudadanoOut(BaseModel):
    """Estado de las dos cuentas de una persona de la BUC (chips de la ficha)."""
    vecino: CuentaVecinoEstado
    zaris: Optional[CuentaZarisEstado] = None
    identidad_validada: Optional[IdentidadValidadaOut] = None


# ═══════════════════════════════════════════════════════════════
# EMPRESA
# ═══════════════════════════════════════════════════════════════

class EmpresaBase(BaseModel):
    cuit: str = Field(..., max_length=13)
    nombre: str = Field(..., max_length=100)
    id_actividad: int
    calle: Optional[str] = Field(None, max_length=200)
    altura: Optional[str] = Field(None, max_length=20)
    localidad: Optional[str] = Field(None, max_length=100)
    provincia: Optional[str] = Field(None, max_length=100)
    latitud: Optional[float] = Field(None, ge=-90, le=90)
    longitud: Optional[float] = Field(None, ge=-180, le=180)
    telefono: str = Field(..., max_length=15)
    email: str = Field(..., max_length=150)
    observaciones: Optional[str] = Field(None, max_length=500)

    @field_validator("cuit")
    @classmethod
    def validar_cuit(cls, v):
        return _validar_modulo11(v)

    @field_validator("telefono")
    @classmethod
    def validar_telefono(cls, v):
        return _validar_telefono_arg(v)

    @field_validator("email")
    @classmethod
    def validar_email(cls, v):
        return _validar_email_fmt(v)


class EmpresaCreate(EmpresaBase):
    # Regla de negocio: toda empresa DEBE nacer con un vecino (persona física)
    # como representante/contacto. El alta crea empresa + vínculo ciudadano_empresa
    # en una sola transacción. Sin representante no hay alta (422).
    id_ciudadano: int = Field(..., description="Vecino representante/contacto (obligatorio)")
    id_tipo_representacion: Optional[int] = Field(
        None, description="Tipo de representación; sin dato, el del municipio (Representante Legal)")


class EmpresaUpdate(BaseModel):
    cuit: Optional[str] = Field(None, max_length=13)
    nombre: Optional[str] = Field(None, max_length=100)
    id_actividad: Optional[int] = None
    calle: Optional[str] = Field(None, max_length=200)
    altura: Optional[str] = Field(None, max_length=20)
    localidad: Optional[str] = Field(None, max_length=100)
    provincia: Optional[str] = Field(None, max_length=100)
    latitud: Optional[float] = Field(None, ge=-90, le=90)
    longitud: Optional[float] = Field(None, ge=-180, le=180)
    telefono: Optional[str] = Field(None, max_length=15)
    email: Optional[str] = Field(None, max_length=150)
    observaciones: Optional[str] = Field(None, max_length=500)
    modificado_por: Optional[int] = None

    @field_validator("cuit")
    @classmethod
    def validar_cuit(cls, v):
        if v is None:
            return v
        return _validar_modulo11(v)

    @field_validator("telefono")
    @classmethod
    def validar_telefono(cls, v):
        if v is None:
            return v
        return _validar_telefono_arg(v)

    @field_validator("email")
    @classmethod
    def validar_email(cls, v):
        if v is None:
            return v
        return _validar_email_fmt(v)


class EmpresaOut(BaseModel):
    id_empresa: int
    fecha_alta: datetime
    cuit: str
    nombre: str
    id_actividad: int
    calle: Optional[str]
    altura: Optional[str]
    localidad: Optional[str]
    provincia: Optional[str]
    latitud: Optional[float]
    longitud: Optional[float]
    telefono: str
    email: str
    email_chk: bool
    observaciones: Optional[str]
    fecha_modif: Optional[datetime]
    activo: bool
    modificado_por: Optional[int]

    class Config:
        from_attributes = True


class EmpresaConActividad(EmpresaOut):
    actividad: Optional[ActividadOut] = None


# ═══════════════════════════════════════════════════════════════
# CIUDADANO-EMPRESA
# ═══════════════════════════════════════════════════════════════

class CiudadanoEmpresaCreate(BaseModel):
    id_ciudadano: int
    id_empresa: int
    id_tipo_representacion: int


class CiudadanoEmpresaTipoIn(BaseModel):
    id_tipo_representacion: int = Field(..., ge=1, le=2_147_483_647)


class RepresentacionValidacionOut(BaseModel):
    fecha: datetime
    agente_nombre: Optional[str] = None
    documento_presentado: str


class RepresentanteEmpresaOut(BaseModel):
    """Una vinculación activa persona–empresa, como la ve la ficha de la empresa (mig 150)."""
    id: int
    id_ciudadano: int
    apellido: Optional[str] = None
    nombre: Optional[str] = None
    doc_nro: Optional[str] = None
    id_tipo_representacion: int
    tipo_representacion: str
    puede_actuar: bool
    tiene_cuenta: bool
    validacion: Optional[RepresentacionValidacionOut] = None


class CiudadanoEmpresaOut(BaseModel):
    id: int
    id_ciudadano: int
    id_empresa: int
    id_tipo_representacion: int
    fecha_alta: datetime
    activo: bool

    class Config:
        from_attributes = True
