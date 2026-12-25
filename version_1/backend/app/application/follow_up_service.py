"""Servicio del seguimiento de un cliente: contactos, notas y cambios de etapa del asesor."""

from datetime import datetime
from enum import StrEnum

from app.domain.enums import (
    ClientStage,
    ContactChannel,
    ContactDirection,
    ContactOutcome,
    SalesRoomVisitStatus,
)
from app.domain.errors import ClientNotFound, InvalidClientInput, ProjectNotFound
from app.domain.follow_up import (
    ContactEntry,
    FollowUp,
    NewContact,
    NoteEntry,
    Overview,
    RoomVisitEntry,
    StageEntry,
    TaskEntry,
)
from app.domain.repositories import ClientRepository, FollowUpRepository, ProjectRepository
from app.domain.users import User

MAX_NOTE_LENGTH = 2000
MAX_SUMMARY_LENGTH = 500
MAX_REASON_LENGTH = 300
MAX_TASK_LENGTH = 200


class FollowUpService:
    """Guarda lo que el asesor hace con un cliente y lo muestra en su ficha."""

    def __init__(
        self,
        projects: ProjectRepository,
        clients: ClientRepository,
        follow_up: FollowUpRepository,
    ) -> None:
        """Crea el servicio.

        Args:
            projects: lectura de proyectos (valida que el proyecto sea de la inmobiliaria).
            clients: lectura de clientes (para conocer la etapa actual).
            follow_up: contactos, notas y etapas.
        """
        self._projects = projects
        self._clients = clients
        self._follow_up = follow_up

    def get(self, user: User, slug: str, client_id: int) -> FollowUp:
        """Devuelve el seguimiento de un cliente.

        Args:
            user: asesor con sesión.
            slug: identificador del proyecto.
            client_id: identificador del cliente.

        Returns:
            Contactos, notas y cambios de etapa.

        Raises:
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        self._project(user, slug)
        return self._follow_up.get(slug, client_id)

    def add_note(self, user: User, slug: str, client_id: int, body: str) -> NoteEntry:
        """Agrega una nota.

        Args:
            user: asesor con sesión.
            slug: identificador del proyecto.
            client_id: identificador del cliente.
            body: texto de la nota.

        Returns:
            La nota guardada.

        Raises:
            InvalidClientInput: si la nota está vacía o es demasiado larga.
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        self._project(user, slug)
        text = body.strip()
        if not text or len(text) > MAX_NOTE_LENGTH:
            raise InvalidClientInput(f"La nota debe tener entre 1 y {MAX_NOTE_LENGTH} caracteres.")
        return self._follow_up.add_note(slug, client_id, user.id, text)

    def add_contact(
        self,
        user: User,
        slug: str,
        client_id: int,
        channel: str,
        direction: str,
        outcome: str | None,
        summary: str | None,
    ) -> ContactEntry:
        """Registra un contacto con el cliente.

        Args:
            user: asesor con sesión.
            slug: identificador del proyecto.
            client_id: identificador del cliente.
            channel: ``whatsapp``, ``llamada``, ``correo`` o ``presencial``.
            direction: ``saliente`` o ``entrante``.
            outcome: resultado, si se conoce.
            summary: qué se habló, si se quiere anotar.

        Returns:
            El contacto guardado.

        Raises:
            InvalidClientInput: si algún dato no es válido.
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        self._project(user, slug)
        text = (summary or "").strip()
        if len(text) > MAX_SUMMARY_LENGTH:
            raise InvalidClientInput(f"El resumen admite hasta {MAX_SUMMARY_LENGTH} caracteres.")
        contact = NewContact(
            channel=_choice(ContactChannel, channel, "canal"),
            direction=_choice(ContactDirection, direction, "dirección"),
            outcome=_choice(ContactOutcome, outcome, "resultado") if outcome else None,
            summary=text or None,
        )
        return self._follow_up.add_contact(slug, client_id, user.id, contact)

    def change_stage(
        self, user: User, slug: str, client_id: int, stage: str, reason: str | None
    ) -> StageEntry:
        """Mueve al cliente a otra etapa.

        Args:
            user: asesor con sesión.
            slug: identificador del proyecto.
            client_id: identificador del cliente.
            stage: etapa nueva.
            reason: motivo, si se quiere anotar.

        Returns:
            El cambio guardado.

        Raises:
            InvalidClientInput: si la etapa no existe, es la actual o el motivo es muy largo.
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        self._project(user, slug)
        new_stage = _choice(ClientStage, stage, "etapa")
        text = (reason or "").strip()
        if len(text) > MAX_REASON_LENGTH:
            raise InvalidClientInput(f"El motivo admite hasta {MAX_REASON_LENGTH} caracteres.")
        current = next((r for r in self._clients.list_for_project(slug) if r.id == client_id), None)
        if current is None:
            raise ClientNotFound
        if current.stage == new_stage:
            raise InvalidClientInput("El cliente ya está en esa etapa.")
        return self._follow_up.change_stage(slug, client_id, user.id, new_stage, text or None)

    def overview(self, user: User, slug: str) -> Overview:
        """Resume el seguimiento de todos los clientes del proyecto (para el tablero).

        Args:
            user: asesor con sesión.
            slug: identificador del proyecto.

        Returns:
            Contactos y notas por cliente, tareas pendientes y visitas a la sala.

        Raises:
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
        """
        self._project(user, slug)
        return self._follow_up.overview(slug)

    def add_task(
        self, user: User, slug: str, client_id: int, title: str, due_at: datetime
    ) -> TaskEntry:
        """Crea una tarea pendiente para el asesor.

        Args:
            user: asesor con sesión; queda como responsable.
            slug: identificador del proyecto.
            client_id: identificador del cliente.
            title: qué hay que hacer.
            due_at: para cuándo.

        Returns:
            La tarea guardada.

        Raises:
            InvalidClientInput: si el título está vacío o es muy largo.
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        self._project(user, slug)
        text = title.strip()
        if not text or len(text) > MAX_TASK_LENGTH:
            raise InvalidClientInput(f"La tarea debe tener entre 1 y {MAX_TASK_LENGTH} caracteres.")
        return self._follow_up.add_task(slug, client_id, user.id, text, due_at)

    def complete_task(self, user: User, slug: str, task_id: int) -> TaskEntry:
        """Marca una tarea como hecha.

        Args:
            user: asesor con sesión.
            slug: identificador del proyecto.
            task_id: identificador de la tarea.

        Returns:
            La tarea hecha.

        Raises:
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
            TaskNotFound: si la tarea no existe en el proyecto.
        """
        self._project(user, slug)
        return self._follow_up.complete_task(slug, task_id)

    def schedule_visit(
        self, user: User, slug: str, client_id: int, scheduled_at: datetime
    ) -> RoomVisitEntry:
        """Agenda una visita del cliente a la sala de ventas.

        Args:
            user: asesor con sesión; atiende la visita.
            slug: identificador del proyecto.
            client_id: identificador del cliente.
            scheduled_at: fecha y hora.

        Returns:
            La visita guardada.

        Raises:
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        self._project(user, slug)
        return self._follow_up.add_room_visit(slug, client_id, user.id, scheduled_at)

    def set_visit_status(self, user: User, slug: str, visit_id: int, status: str) -> RoomVisitEntry:
        """Cambia el estado de una visita a la sala.

        Args:
            user: asesor con sesión.
            slug: identificador del proyecto.
            visit_id: identificador de la visita.
            status: ``agendada``, ``asistio``, ``no_asistio``, ``cancelada`` o ``reprogramada``.

        Returns:
            La visita actualizada.

        Raises:
            InvalidClientInput: si el estado no existe.
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
            TaskNotFound: si la visita no existe en el proyecto.
        """
        self._project(user, slug)
        valid = _choice(SalesRoomVisitStatus, status, "estado")
        return self._follow_up.set_room_visit_status(slug, visit_id, valid)

    def _project(self, user: User, slug: str) -> None:
        if self._projects.get(user.agency_slug, slug) is None:
            raise ProjectNotFound


def _choice(options: type[StrEnum], value: str | None, label: str) -> str:
    """Valida que ``value`` sea uno de los valores de la enumeración."""
    if value not in {o.value for o in options}:
        raise InvalidClientInput(f"El dato «{label}» no es válido.")
    return str(value)
