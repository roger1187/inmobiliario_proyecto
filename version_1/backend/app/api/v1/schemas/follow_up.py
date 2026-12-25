"""Entrada y salida de las rutas del seguimiento de clientes (claves en español, como el panel)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.domain.follow_up import (
    ClientStats,
    ContactEntry,
    FollowUp,
    NoteEntry,
    Overview,
    RoomVisitEntry,
    StageEntry,
    TaskEntry,
)

MAX_TEXT = 2000


class NoteIn(BaseModel):
    """Nota del asesor."""

    model_config = ConfigDict(extra="forbid")

    texto: str = Field(max_length=MAX_TEXT)


class ContactIn(BaseModel):
    """Contacto del asesor con el cliente."""

    model_config = ConfigDict(extra="forbid")

    canal: str = Field(max_length=30)
    direccion: str = Field(default="saliente", max_length=30)
    resultado: str | None = Field(default=None, max_length=30)
    resumen: str | None = Field(default=None, max_length=MAX_TEXT)


class StageIn(BaseModel):
    """Cambio de etapa."""

    model_config = ConfigDict(extra="forbid")

    etapa: str = Field(max_length=30)
    motivo: str | None = Field(default=None, max_length=MAX_TEXT)


class TaskIn(BaseModel):
    """Tarea pendiente."""

    model_config = ConfigDict(extra="forbid")

    titulo: str = Field(max_length=MAX_TEXT)
    vence: datetime


class VisitIn(BaseModel):
    """Visita agendada a la sala de ventas."""

    model_config = ConfigDict(extra="forbid")

    fecha: datetime


class VisitStatusIn(BaseModel):
    """Estado de una visita a la sala."""

    model_config = ConfigDict(extra="forbid")

    estado: str = Field(max_length=30)


class TaskOut(BaseModel):
    """Tarea guardada."""

    id: int
    clienteId: int  # noqa: N815
    titulo: str
    vence: datetime
    hecha: datetime | None
    origen: str

    @classmethod
    def from_domain(cls, entry: TaskEntry) -> "TaskOut":
        """Convierte la tarea del dominio."""
        return cls(
            id=entry.id,
            clienteId=entry.client_id,
            titulo=entry.title,
            vence=entry.due_at,
            hecha=entry.done_at,
            origen=entry.origin,
        )


class RoomVisitOut(BaseModel):
    """Visita a la sala guardada."""

    id: int
    clienteId: int  # noqa: N815
    fecha: datetime
    estado: str
    autor: str

    @classmethod
    def from_domain(cls, entry: RoomVisitEntry) -> "RoomVisitOut":
        """Convierte la visita del dominio."""
        return cls(
            id=entry.id,
            clienteId=entry.client_id,
            fecha=entry.scheduled_at,
            estado=entry.status,
            autor=entry.author,
        )


class StatsOut(BaseModel):
    """Seguimiento acumulado de un cliente."""

    clienteId: int  # noqa: N815
    contactos: int
    notas: int
    ultimoContacto: datetime | None  # noqa: N815

    @classmethod
    def from_domain(cls, entry: ClientStats) -> "StatsOut":
        """Convierte los datos del dominio."""
        return cls(
            clienteId=entry.client_id,
            contactos=entry.contacts,
            notas=entry.notes,
            ultimoContacto=entry.last_contact_at,
        )


class OverviewOut(BaseModel):
    """Seguimiento de todos los clientes del proyecto."""

    clientes: list[StatsOut]
    tareas: list[TaskOut]
    visitas: list[RoomVisitOut]

    @classmethod
    def from_domain(cls, overview: Overview) -> "OverviewOut":
        """Convierte el resumen del dominio."""
        return cls(
            clientes=[StatsOut.from_domain(s) for s in overview.stats],
            tareas=[TaskOut.from_domain(t) for t in overview.tasks],
            visitas=[RoomVisitOut.from_domain(v) for v in overview.visits],
        )


class NoteOut(BaseModel):
    """Nota guardada."""

    id: int
    t: datetime
    texto: str
    autor: str

    @classmethod
    def from_domain(cls, entry: NoteEntry) -> "NoteOut":
        """Convierte la nota del dominio."""
        return cls(id=entry.id, t=entry.at, texto=entry.body, autor=entry.author)


class ContactOut(BaseModel):
    """Contacto guardado."""

    id: int
    t: datetime
    canal: str
    direccion: str
    resultado: str | None
    resumen: str | None
    autor: str

    @classmethod
    def from_domain(cls, entry: ContactEntry) -> "ContactOut":
        """Convierte el contacto del dominio."""
        return cls(
            id=entry.id,
            t=entry.at,
            canal=entry.channel,
            direccion=entry.direction,
            resultado=entry.outcome,
            resumen=entry.summary,
            autor=entry.author,
        )


class StageOut(BaseModel):
    """Cambio de etapa guardado."""

    id: int
    t: datetime
    desde: str | None
    hasta: str
    motivo: str | None
    autor: str | None

    @classmethod
    def from_domain(cls, entry: StageEntry) -> "StageOut":
        """Convierte el cambio de etapa del dominio."""
        return cls(
            id=entry.id,
            t=entry.at,
            desde=entry.from_stage,
            hasta=entry.to_stage,
            motivo=entry.reason,
            autor=entry.author,
        )


class FollowUpOut(BaseModel):
    """Seguimiento completo de un cliente."""

    contactos: list[ContactOut]
    notas: list[NoteOut]
    etapas: list[StageOut]
    tareas: list[TaskOut]
    visitas: list[RoomVisitOut]

    @classmethod
    def from_domain(cls, follow_up: FollowUp) -> "FollowUpOut":
        """Convierte el seguimiento del dominio."""
        return cls(
            contactos=[ContactOut.from_domain(c) for c in follow_up.contacts],
            notas=[NoteOut.from_domain(n) for n in follow_up.notes],
            etapas=[StageOut.from_domain(s) for s in follow_up.stages],
            tareas=[TaskOut.from_domain(t) for t in follow_up.tasks],
            visitas=[RoomVisitOut.from_domain(v) for v in follow_up.visits],
        )
