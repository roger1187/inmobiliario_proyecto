"""Entrada y salida de las rutas de clientes.

La salida conserva la forma del registro de cliente que ya usa el panel del frontend (claves en
español: ``nombre``, ``celular``, ``favoritas``, ``actividad``…), para que las pantallas no cambien.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.clients import ActivityEvent, ClientData, ClientProfile, ClientRecord
from app.domain.enums import RegistrationChannel

FAMILY_YES = "si"
FAMILY_NO = "no"
ORIGIN_AGENT = "agente"
ORIGIN_WEB = "web"
MAX_FIELD_LENGTH = 200
PALETTE_PREFIX = "p:"


class ClientIn(BaseModel):
    """Datos que se piden al registrar o corregir a un cliente."""

    model_config = ConfigDict(extra="forbid")

    dni: str = Field(max_length=MAX_FIELD_LENGTH)
    nombre: str = Field(max_length=MAX_FIELD_LENGTH)
    apellido: str = Field(default="", max_length=MAX_FIELD_LENGTH)
    email: str = Field(max_length=MAX_FIELD_LENGTH)
    celular: str = Field(max_length=MAX_FIELD_LENGTH)
    consentimiento: bool = False
    distrito: str = Field(default="", max_length=MAX_FIELD_LENGTH)
    edad: str = Field(default="", max_length=MAX_FIELD_LENGTH)
    genero: str = Field(default="", max_length=MAX_FIELD_LENGTH)
    familia: Literal["si", "no", ""] = ""
    medio: str = Field(default="", max_length=MAX_FIELD_LENGTH)

    def to_domain(self) -> ClientData:
        """Convierte la entrada en los datos del dominio."""
        return ClientData(
            dni=self.dni.strip(),
            first_name=self.nombre,
            last_name=self.apellido,
            email=self.email,
            phone=self.celular,
            consent_accepted=self.consentimiento,
            profile=ClientProfile(
                district=self.distrito,
                age_range=self.edad,
                gender=self.genero,
                has_family={FAMILY_YES: True, FAMILY_NO: False}.get(self.familia),
                acquisition_medium=self.medio,
            ),
        )


class VisitIn(BaseModel):
    """Ingreso del cliente al portal."""

    model_config = ConfigDict(extra="forbid")

    device: Literal["mobile", "desktop", "tablet"] | None = None


class TypologyIn(BaseModel):
    """Tipología a la que se refiere una acción del cliente."""

    model_config = ConfigDict(extra="forbid")

    typology: str = Field(max_length=MAX_FIELD_LENGTH)


class FavoriteIn(BaseModel):
    """Opción que el cliente guarda como favorita de un ambiente."""

    model_config = ConfigDict(extra="forbid")

    typology: str = Field(max_length=MAX_FIELD_LENGTH)
    room: str = Field(max_length=MAX_FIELD_LENGTH)
    option: str = Field(max_length=MAX_FIELD_LENGTH)


class ActivityOut(BaseModel):
    """Algo que hizo el cliente en el portal."""

    t: datetime
    tipo: str
    typId: str | None = None  # noqa: N815  (nombre que ya usa el frontend)
    roomId: str | None = None  # noqa: N815
    key: str | None = None
    paleta: str | None = None

    @classmethod
    def from_domain(cls, event: ActivityEvent) -> "ActivityOut":
        """Convierte un evento del dominio en su salida."""
        return cls(
            t=event.at, tipo=event.kind, typId=event.typology, roomId=event.room, key=event.option
        )


class ClientOut(BaseModel):
    """Cliente con su actividad, con la forma que usa el panel."""

    id: int
    token: str
    dni: str
    nombre: str
    apellido: str
    email: str
    celular: str
    consentimiento: bool
    origen: str
    distrito: str
    edad: str
    genero: str
    familia: str
    medio: str
    etapa: str
    creado: datetime
    actualizado: datetime
    ultima: datetime
    favoritas: dict[str, dict[str, str]]
    tipologias: dict[str, bool]
    actividad: list[ActivityOut]

    @classmethod
    def from_domain(cls, record: ClientRecord) -> "ClientOut":
        """Convierte un cliente del dominio en su salida."""
        data, profile = record.data, record.data.profile
        family = (
            "" if profile.has_family is None else (FAMILY_YES if profile.has_family else FAMILY_NO)
        )
        origin = (
            ORIGIN_AGENT if record.registration_channel == RegistrationChannel.AGENT else ORIGIN_WEB
        )
        return cls(
            id=record.id,
            token=record.access_token,
            dni=data.dni,
            nombre=data.first_name,
            apellido=data.last_name or "",
            email=data.email,
            celular=data.phone,
            consentimiento=data.consent_accepted,
            origen=origin,
            distrito=profile.district or "",
            edad=profile.age_range or "",
            genero=profile.gender or "",
            familia=family,
            medio=profile.acquisition_medium or "",
            etapa=record.stage,
            creado=record.created_at,
            actualizado=record.updated_at,
            ultima=record.last_activity_at,
            favoritas=record.favorites,
            tipologias={code: True for code in record.interests},
            actividad=[ActivityOut.from_domain(event) for event in record.activity],
        )
