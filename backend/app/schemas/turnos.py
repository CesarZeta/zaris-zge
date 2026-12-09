"""
Schemas Pydantic v2 para el modulo Turnos (mig 45, replanteado en mig 71).

Una PRESTACION (tipo_prestacion) define el recurso fijo (un agente O un lugar
de atencion), su duracion y su clase (atencion de personas vs. reserva de un
espacio). Un turno reserva un bloque de la disponibilidad efectiva de ese
recurso para que un ciudadano realice la prestacion. Estados: reservado,
cumplido, cancelado. El backend mantiene una fila espejo en `ocupaciones`
(tipo='turno') para que el turno aparezca en la grilla del modulo Agenda.
"""
from __future__ import annotations

from datetime import date, time, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


ClasePrestacion = Literal["atencion", "reserva_espacio"]
TipoRecurso = Literal["agente", "espacio"]
CausaCancelacion = Literal["vecino", "municipio", "sin_confirmar"]


# =============================================================================
# tipo_prestacion (catalogo) — ABM en el modulo Turnos (tab Prestaciones)
# =============================================================================
class TipoPrestacionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_tipo_prestacion: int
    nombre: str
    descripcion: Optional[str] = None
    clase: ClasePrestacion
    duracion_min: int
    tipo_recurso: Optional[TipoRecurso] = None
    id_agente: Optional[int] = None
    id_espacio: Optional[int] = None
    recurso_nombre: Optional[str] = None
    id_espacio_ubicacion: Optional[int] = None   # donde se atiende (mig 103)
    ubicacion_nombre: Optional[str] = None
    id_subarea: Optional[int] = None
    subarea_nombre: Optional[str] = None
    id_area: Optional[int] = None
    area_nombre: Optional[str] = None
    registra_atencion: bool = False
    activo: bool


class _PrestacionRecursoMixin(BaseModel):
    """Valida que el recurso sea coherente con la clase y que se indique
    exactamente uno de agente/espacio segun tipo_recurso."""

    @model_validator(mode="after")
    def _validar_recurso(self):  # type: ignore[override]
        tr = getattr(self, "tipo_recurso", None)
        ia = getattr(self, "id_agente", None)
        ie = getattr(self, "id_espacio", None)
        clase = getattr(self, "clase", None)
        if tr == "agente" and (ia is None or ie is not None):
            raise ValueError("tipo_recurso='agente' requiere id_agente y no id_espacio")
        if tr == "espacio" and (ie is None or ia is not None):
            raise ValueError("tipo_recurso='espacio' requiere id_espacio y no id_agente")
        if tr is None:
            raise ValueError("Indicar tipo_recurso ('agente' o 'espacio')")
        if clase == "reserva_espacio" and tr != "espacio":
            raise ValueError("La clase 'reserva_espacio' requiere tipo_recurso='espacio'")
        return self


class TipoPrestacionCreate(_PrestacionRecursoMixin):
    nombre: str = Field(..., min_length=1, max_length=150)
    descripcion: Optional[str] = None
    clase: ClasePrestacion = "atencion"
    duracion_min: int = Field(30, gt=0)
    tipo_recurso: TipoRecurso
    id_agente: Optional[int] = None
    id_espacio: Optional[int] = None
    id_espacio_ubicacion: Optional[int] = Field(
        None,
        description="Ubicación donde se atiende (mig 103). Si el recurso es un "
                    "espacio y se omite, el backend usa ese mismo espacio.",
    )
    id_subarea: Optional[int] = None
    registra_atencion: bool = False


class TipoPrestacionUpdate(_PrestacionRecursoMixin):
    nombre: str = Field(..., min_length=1, max_length=150)
    descripcion: Optional[str] = None
    clase: ClasePrestacion = "atencion"
    duracion_min: int = Field(30, gt=0)
    tipo_recurso: TipoRecurso
    id_agente: Optional[int] = None
    id_espacio: Optional[int] = None
    id_espacio_ubicacion: Optional[int] = None   # ver TipoPrestacionCreate
    id_subarea: Optional[int] = None
    registra_atencion: bool = False


# =============================================================================
# turnos — el cliente ya NO manda recurso; sale de la prestacion
# =============================================================================
class TurnoCreate(BaseModel):
    id_ciudadano: int
    id_tipo_prestacion: int
    fecha: date
    hora_inicio: time
    hora_fin: Optional[time] = Field(
        None,
        description="Opcional: si se omite se calcula con duracion_min de la prestación",
    )
    observaciones: Optional[str] = None
    id_subarea: Optional[int] = None

    @model_validator(mode="after")
    def _validar(self) -> "TurnoCreate":
        if self.hora_fin is not None and self.hora_fin <= self.hora_inicio:
            raise ValueError("hora_fin debe ser mayor que hora_inicio")
        return self


class TurnoUpdate(BaseModel):
    """Edicion de un turno en estado 'reservado' (reprogramar). El recurso no
    cambia (es el de la prestacion); si cambia la prestacion se re-resuelve."""
    id_tipo_prestacion: Optional[int] = None
    fecha: Optional[date] = None
    hora_inicio: Optional[time] = None
    hora_fin: Optional[time] = None
    observaciones: Optional[str] = None


class TurnoCumplir(BaseModel):
    """Body opcional al cumplir un turno: observacion de la atencion.

    Si la prestacion del turno tiene registra_atencion=TRUE (mig 86), la
    intervencion es OBLIGATORIA (el backend rechaza con 422 si falta) y se
    registra una fila en turno_atencion (historia de atenciones del ciudadano).
    """
    observaciones: Optional[str] = None
    intervencion: Optional[str] = None
    recomendaciones: Optional[str] = None


class TurnoAtencionOut(BaseModel):
    """Una atencion registrada al cumplir un turno (historia del ciudadano)."""
    id_turno_atencion: int
    id_turno: int
    id_ciudadano: int
    fecha: date                      # fecha del turno atendido
    prestacion_nombre: Optional[str] = None
    recurso_nombre: Optional[str] = None
    # Contenido clinico: viaja NULL con reservado=True a quien no pasa el guard de
    # historia clinica (gestion Salud + nivel 1, services/historia_clinica.py).
    intervencion: Optional[str] = None
    recomendaciones: Optional[str] = None
    reservado: bool = False
    atendido_por: Optional[str] = None   # nombre del usuario que registro la atencion
    fecha_alta: datetime


class TurnoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_turno: int
    id_ciudadano: int
    ciudadano_nombre: Optional[str] = None
    ciudadano_dni: Optional[str] = None
    id_agente: Optional[int] = None
    agente_nombre: Optional[str] = None
    id_espacio: Optional[int] = None
    espacio_nombre: Optional[str] = None
    recurso_tipo: Optional[str] = None  # 'agente' | 'espacio'
    recurso_nombre: Optional[str] = None
    id_espacio_ubicacion: Optional[int] = None   # donde se atiende (mig 103)
    ubicacion_nombre: Optional[str] = None
    id_tipo_prestacion: int
    prestacion_nombre: Optional[str] = None
    prestacion_clase: Optional[str] = None
    registra_atencion: Optional[bool] = None
    prestacion_id_area: Optional[int] = None       # area de servicio (via subarea de la prestacion)
    prestacion_area_nombre: Optional[str] = None
    id_ocupacion: Optional[int] = None
    fecha: date
    hora_inicio: time
    hora_fin: time
    estado: Literal["reservado", "llamado", "cumplido", "ausente", "cancelado"]
    observaciones: Optional[str] = None
    # Colero (mig 105): numero visible + rastro del ultimo llamado.
    numero_diario: Optional[str] = None
    ultimo_llamado_en: Optional[datetime] = None
    ultimo_llamado_puesto: Optional[str] = None
    cant_llamados: int = 0
    # Confirmación (mig 149, spec §5): vence_confirmacion = inicio − 24 h si se pidió y no confirmó.
    # causa_cancelacion 'sin_confirmar' = «Desistido». El motivo es interno: solo en el backoffice.
    confirmacion_pedida_en: Optional[datetime] = None
    confirmado_en: Optional[datetime] = None
    vence_confirmacion: Optional[datetime] = None
    causa_cancelacion: Optional[CausaCancelacion] = None
    motivo_cancelacion: Optional[str] = None
    # Cuenta del vecino activada: se le pide confirmación. False = «No requiere» (spec §4.2, §8.3).
    pide_confirmacion: Optional[bool] = None
    activo: bool
    id_municipio: int
    id_subarea: Optional[int] = None
    fecha_alta: datetime
    fecha_modificacion: datetime


class CancelarIn(BaseModel):
    """Body OPCIONAL de PATCH /turnos/{id}/cancelar y /agenda/reservas/{id}/cancelar (spec §4.5). Sin
    body, la causa es `municipio` (compatibilidad con el frontend que manda el PATCH vacío, CLAUDE.md §9).
    `sin_confirmar` no la elige nadie: la pone el proceso automático."""
    causa: Literal["vecino", "municipio"] = "municipio"
    motivo: Optional[str] = Field(None, max_length=500, description="Interno: nunca sale al vecino")


class TurnoLlamarIn(BaseModel):
    """Body opcional de PATCH /turnos/{id}/llamar (mig 105)."""
    puesto: Optional[str] = Field(None, max_length=40,
                                  description="Box/ventanilla al que se llama, ej. 'Box 3'")


class TurnoAusenteIn(BaseModel):
    """Body opcional de PATCH /turnos/{id}/ausente (mig 105)."""
    observaciones: Optional[str] = Field(None, max_length=500)


# =============================================================================
# GUARDIA (mig 106, F4): atenciones derivadas desde el COM, SIN turno.
# =============================================================================
class GuardiaAtencionOut(BaseModel):
    """Una derivacion del COM a la Guardia y su resultado."""
    id_emergencia_atencion: int
    id_emergencia_evento: int
    id_espacio_ubicacion: int
    numero_operativo: str
    direccion_evento: Optional[str] = None
    tipo_nombre: Optional[str] = None
    subtipo_nombre: Optional[str] = None
    prioridad_codigo: Optional[str] = None
    prioridad_color_token: Optional[str] = None
    estado_evento: Optional[str] = None       # codigo del FSM del evento (informativo)
    id_ciudadano: Optional[int] = None
    paciente_nombre: Optional[str] = None     # "Apellido, Nombre" (BUC) o el nombre libre
    ciudadano_dni: Optional[str] = None
    motivo_derivacion: str
    estado: str                               # pendiente | atendida | ausente
    derivado_en: datetime
    derivado_por: Optional[str] = None
    id_agente_atiende: Optional[int] = None
    agente_atiende_nombre: Optional[str] = None
    intervencion: Optional[str] = None
    recomendaciones: Optional[str] = None
    atendido_en: Optional[datetime] = None
    fecha_modificacion: Optional[datetime] = None
    # True si la atencion tiene contenido clinico que no viajo: la lista lo manda solo con
    # contenido=true y el permiso de historia clinica (pasada de arreglos de IT-01 F3).
    reservado: bool = False


class GuardiaAtenderIn(BaseModel):
    """PATCH /turnos/guardia/atenciones/{id}/atender — cierra la derivacion
    como atendida. La intervencion es obligatoria (registro clinico minimo,
    mismo criterio que turno_atencion mig 86)."""
    intervencion: str = Field(..., min_length=1)
    recomendaciones: Optional[str] = None
    id_ciudadano: Optional[int] = Field(None, description="Vincular el paciente a un ciudadano BUC (si la derivación vino sin BUC)")
    paciente_nombre: Optional[str] = Field(None, max_length=150)


class GuardiaAusenteIn(BaseModel):
    """PATCH /turnos/guardia/atenciones/{id}/ausente — el vecino no llego."""
    observaciones: Optional[str] = Field(None, max_length=500)


# =============================================================================
# HISTORIA CLINICA (migs 107 + 107b, F5): union turno_atencion + emergencia_atencion.
# =============================================================================
class HistoriaClinicaPermisoOut(BaseModel):
    """GET /turnos/atenciones/historia/permiso — capacidad del usuario actual."""
    puede: bool
    # admin | admin_sin_config | salud | nivel | sin_agente | sin_subarea | fuera_salud | sin_config
    motivo: str


class HistoriaClinicaCiudadanoOut(BaseModel):
    """Encabezado identificatorio MINIMO del paciente (Ley 26.529 art. 15):
    sin domicilio, telefono, email, CUIL ni sexo (minimizacion 25.326 art. 4;
    viven en la BUC). Optional por robustez ante drift de prod (§24)."""
    id_ciudadano: int
    apellido: Optional[str] = None
    nombre: Optional[str] = None
    doc_tipo: Optional[str] = None
    doc_nro: Optional[str] = None
    fecha_nac: Optional[date] = None
    edad: Optional[int] = None
    activo: bool = True          # baja logica en la BUC NO borra hechos clinicos: se muestra con aviso


class HistoriaClinicaItemOut(BaseModel):
    """Un hecho clinico cerrado. origen='turno' (turno_atencion, mig 86) u
    origen='emergencia' (emergencia_atencion atendida|ausente, mig 106)."""
    origen: str                              # 'turno' | 'emergencia'
    id: int                                  # id_turno_atencion | id_emergencia_atencion
    fecha_hora: datetime                     # timestamptz comparable entre origenes (UTC-3 fijo del proyecto)
    estado: str                              # 'atendida' | 'ausente'
    titulo: str                              # prestacion | "tipo · subtipo" del evento
    gestion_nombre: Optional[str] = None     # subarea de la prestacion / de la Guardia
    ubicacion_nombre: Optional[str] = None
    profesional_nombre: Optional[str] = None # agente del turno (o quien registro) | agente que atendio en Guardia
    id_turno: Optional[int] = None           # solo turno
    id_emergencia_evento: Optional[int] = None   # solo emergencia
    numero_operativo: Optional[str] = None       # solo emergencia (EM-2026-000056)
    motivo_derivacion: Optional[str] = None      # solo emergencia
    intervencion: Optional[str] = None           # NULL en 'ausente'
    recomendaciones: Optional[str] = None
    registrado_en: Optional[datetime] = None


class HistoriaClinicaOut(BaseModel):
    ciudadano: HistoriaClinicaCiudadanoOut
    total: int          # total de hechos, independiente de limit/offset
    limit: int
    offset: int
    items: list[HistoriaClinicaItemOut]


# =============================================================================
# Pantalla del colero (mig 105) — publica por token de la ubicacion, sin auth.
# NUNCA expone el nombre completo del ciudadano: solo "Nombre I." (decision de
# Cesar 2026-09-01). Tampoco DNI, prestacion ni id de turno.
# =============================================================================
class PantallaLlamadoOut(BaseModel):
    numero: Optional[str] = None
    nombre_display: str                     # "Maria G." — nunca el apellido completo
    puesto: Optional[str] = None
    llamado_en: datetime


class PantallaColeroOut(BaseModel):
    ubicacion_nombre: str
    fecha: date
    llamando: list[PantallaLlamadoOut] = []   # ultimo(s) llamado(s), lo destacado
    previos: list[PantallaLlamadoOut] = []    # historial reciente


# =============================================================================
# Ubicaciones de atencion (F2 plan ATENCION, 2026-09-01) — el modulo Turnos se
# navega ubicacion-primero: landing de ubicaciones con contadores del dia y
# "mesa" por ubicacion (disponibilidad + ocupacion de sus recursos).
# =============================================================================
class UbicacionTurnosOut(BaseModel):
    """Una ubicacion de atencion: espacio activo que es ubicacion de alguna
    prestacion o tiene agentes vinculados. La 'gestion' es el area (via la
    subarea del espacio)."""
    id_espacio: int
    nombre: str
    direccion: Optional[str] = None
    id_subarea: Optional[int] = None
    subarea_nombre: Optional[str] = None
    id_area: Optional[int] = None
    area_nombre: Optional[str] = None
    prestaciones: int = 0
    agentes: int = 0
    reservados: int = 0
    llamados: int = 0      # colero mig 105: en sala, ya llamados
    cumplidos: int = 0
    ausentes: int = 0      # colero mig 105: llamados y no se presentaron
    cancelados: int = 0
    # Guardia (mig 106, F4): la ubicacion senalada por `id_espacio_guardia` entra
    # a la landing aunque no tenga prestaciones ni agentes; sus "turnos" son las
    # derivaciones pendientes del COM.
    es_guardia: bool = False
    guardia_pendientes: int = 0


class MesaRangoOut(BaseModel):
    hora_inicio: time
    hora_fin: time


class MesaOcupacionOut(BaseModel):
    """Una ocupacion del dia en la mesa (turno, evento, OT o bloqueo). Si es un
    turno DE ESTA ubicacion trae ademas su estado, ciudadano y prestacion; un
    turno del mismo agente pero en OTRA ubicacion viene enmascarado (solo el
    bloque horario, `de_otra_ubicacion=True`) — muestra que el agente esta
    ocupado sin exponer el detalle de la otra mesa."""
    id_ocupacion: int
    tipo: str
    hora_inicio: time
    hora_fin: time
    motivo: Optional[str] = None
    id_turno: Optional[int] = None
    turno_estado: Optional[str] = None
    ciudadano_nombre: Optional[str] = None
    prestacion_nombre: Optional[str] = None
    de_otra_ubicacion: bool = False
    # Confirmación del turno (mig 149, spec §8.3): solo en un turno de ESTA ubicación; si no, NULL.
    confirmacion_pedida_en: Optional[datetime] = None
    confirmado_en: Optional[datetime] = None
    vence_confirmacion: Optional[datetime] = None
    causa_cancelacion: Optional[CausaCancelacion] = None
    motivo_cancelacion: Optional[str] = None
    pide_confirmacion: Optional[bool] = None


class MesaRecursoOut(BaseModel):
    """Un recurso de la ubicacion (el espacio mismo o un agente que atiende
    ahi) con su disponibilidad efectiva y sus ocupaciones del dia."""
    tipo: str  # 'espacio' | 'agente'
    id_recurso: int
    nombre: str
    disponibilidad: list[MesaRangoOut] = []
    ocupaciones: list[MesaOcupacionOut] = []


class MesaUbicacionOut(BaseModel):
    id_espacio: int
    nombre: str
    direccion: Optional[str] = None
    fecha: date
    # Colero (mig 105): link de la pantalla de sala. Solo viaja a nivel <= 2
    # (es una URL publica: quien la tiene puede proyectarla en cualquier lado).
    token_pantalla: Optional[str] = None
    recursos: list[MesaRecursoOut] = []
    # Guardia (mig 106, F4): la mesa muestra el panel de derivaciones del COM.
    es_guardia: bool = False


# =============================================================================
# Autoservicio publico (sin JWT) — el ciudadano elige prestacion, dia y slot.
# El recurso lo trae la prestacion; el backend cruza disponibilidad con
# ocupaciones para calcular los slots libres.
# =============================================================================
class PrestacionPublicaOut(BaseModel):
    """Prestacion publicable: activa y con recurso que tiene disponibilidad."""
    id_tipo_prestacion: int
    nombre: str
    descripcion: Optional[str] = None
    clase: ClasePrestacion
    duracion_min: int
    recurso_nombre: Optional[str] = None


class SlotLibreOut(BaseModel):
    """Un slot horario libre para reservar un turno (recurso de la prestacion)."""
    tipo_recurso: str = "agente"   # 'agente' | 'espacio'
    id_recurso: int
    recurso_nombre: str
    fecha: date
    hora_inicio: time
    hora_fin: time


class TurnoPublicoOut(BaseModel):
    """Datos de un turno reservado por autoservicio (incluye token para
    consultar/cancelar despues). Sin el motivo de cancelación: es interno (spec §5)."""
    id_turno: int
    token_turno: str
    estado: Literal["reservado", "llamado", "cumplido", "ausente", "cancelado"]
    fecha: date
    hora_inicio: time
    hora_fin: time
    prestacion_nombre: Optional[str] = None
    recurso_nombre: Optional[str] = None
    # Dónde (spec §8.2): si el recurso es un espacio (si no, es quien atiende) y la ubicación de
    # atención (mig 103; la del turno o, sin ella, el propio espacio), con su dirección.
    es_espacio: bool = False
    ubicacion_nombre: Optional[str] = None
    ubicacion_direccion: Optional[str] = None
    ciudadano_apellido: Optional[str] = None
    ciudadano_nombre: Optional[str] = None
    ciudadano_dni: Optional[str] = None
    confirmacion_pedida_en: Optional[datetime] = None
    confirmado_en: Optional[datetime] = None
    vence_confirmacion: Optional[datetime] = None
    causa_cancelacion: Optional[CausaCancelacion] = None
