"""Dominio del seguimiento de un cliente: contactos, notas y cambios de etapa del asesor."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ContactEntry:
    """Un contacto del equipo con el cliente (llamada, WhatsApp, correo o presencial)."""

    id: int
    at: datetime
    channel: str
    direction: str
    outcome: str | None
    summary: str | None
    author: str


@dataclass(frozen=True, slots=True)
class NewContact:
    """Lo que el asesor anota al contactar al cliente."""

    channel: str
    direction: str
    outcome: str | None = None
    summary: str | None = None


@dataclass(frozen=True, slots=True)
class NoteEntry:
    """Una nota del asesor sobre el cliente."""

    id: int
    at: datetime
    body: str
    author: str


@dataclass(frozen=True, slots=True)
class StageEntry:
    """Un cambio de etapa del cliente (``author`` vacío: lo sugirió el sistema)."""

    id: int
    at: datetime
    from_stage: str | None
    to_stage: str
    reason: str | None
    author: str | None


@dataclass(frozen=True, slots=True)
class TaskEntry:
    """Una tarea pendiente (o hecha) del asesor sobre un cliente."""

    id: int
    client_id: int
    title: str
    due_at: datetime
    done_at: datetime | None
    origin: str


@dataclass(frozen=True, slots=True)
class RoomVisitEntry:
    """Una visita del cliente a la sala de ventas."""

    id: int
    client_id: int
    scheduled_at: datetime
    status: str
    author: str


@dataclass(frozen=True, slots=True)
class FollowUp:
    """Todo el seguimiento de un cliente, del más reciente al más antiguo."""

    contacts: tuple[ContactEntry, ...] = field(default_factory=tuple)
    notes: tuple[NoteEntry, ...] = field(default_factory=tuple)
    stages: tuple[StageEntry, ...] = field(default_factory=tuple)
    tasks: tuple[TaskEntry, ...] = field(default_factory=tuple)
    visits: tuple[RoomVisitEntry, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class ClientStats:
    """Cuánto seguimiento tiene un cliente (para el tablero)."""

    client_id: int
    contacts: int
    notes: int
    last_contact_at: datetime | None


@dataclass(frozen=True, slots=True)
class Overview:
    """El seguimiento de todos los clientes de un proyecto."""

    stats: tuple[ClientStats, ...]
    tasks: tuple[TaskEntry, ...]
    visits: tuple[RoomVisitEntry, ...]
