"""Dominio de los clientes: sus datos, lo que hacen en el portal y el código del enlace único."""

import secrets
import string
from dataclasses import dataclass, field
from datetime import datetime

ACCESS_TOKEN_LENGTH = 24
ACCESS_TOKEN_ALPHABET = string.ascii_lowercase + string.digits


def new_access_token() -> str:
    """Genera el código largo y aleatorio del enlace único de un cliente.

    No se deduce del DNI ni de ningún otro dato, y no se puede adivinar.

    Returns:
        Un código de ``ACCESS_TOKEN_LENGTH`` letras minúsculas y dígitos.
    """
    return "".join(secrets.choice(ACCESS_TOKEN_ALPHABET) for _ in range(ACCESS_TOKEN_LENGTH))


@dataclass(frozen=True, slots=True)
class ClientProfile:
    """Datos opcionales del cliente; ayudan a entender al público y no se usan para priorizar."""

    district: str | None = None
    age_range: str | None = None
    gender: str | None = None
    has_family: bool | None = None
    acquisition_medium: str | None = None


@dataclass(frozen=True, slots=True)
class ClientData:
    """Lo que se pide al registrar o corregir a un cliente."""

    dni: str
    first_name: str
    last_name: str | None
    email: str
    phone: str
    consent_accepted: bool
    profile: ClientProfile = ClientProfile()


@dataclass(frozen=True, slots=True)
class ActivityEvent:
    """Algo que hizo el cliente en el portal (se muestra en su ficha)."""

    at: datetime
    kind: str
    typology: str | None = None
    room: str | None = None
    option: str | None = None


@dataclass(frozen=True, slots=True)
class ClientRecord:
    """Un cliente con lo que guardó y lo que hizo en el portal."""

    id: int
    data: ClientData
    access_token: str
    registration_channel: str
    stage: str
    created_at: datetime
    updated_at: datetime
    last_activity_at: datetime
    favorites: dict[str, dict[str, str]] = field(default_factory=dict)
    interests: tuple[str, ...] = ()
    activity: tuple[ActivityEvent, ...] = ()
