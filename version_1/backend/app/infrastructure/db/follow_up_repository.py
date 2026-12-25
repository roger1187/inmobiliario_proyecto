"""Repositorio SQL del seguimiento de un cliente: contactos, notas y cambios de etapa."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.enums import SalesRoomVisitStatus
from app.domain.errors import ClientNotFound, ProjectNotFound, TaskNotFound
from app.domain.follow_up import (
    ClientStats,
    ContactEntry,
    FollowUp,
    NewContact,
    NoteEntry,
    Overview,
    RoomVisitEntry,
    StageEntry,
    TaskEntry,
)
from app.infrastructure.db.models import (
    ClientContactModel,
    ClientModel,
    ClientNoteModel,
    ClientStageChangeModel,
    ClientTaskModel,
    ProjectModel,
    SalesRoomVisitModel,
    UserModel,
)


class SqlFollowUpRepository:
    """Guarda y lee los contactos, notas y cambios de etapa de un cliente."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def get(self, project_slug: str, client_id: int) -> FollowUp:
        """Devuelve el seguimiento de un cliente, del más reciente al más antiguo.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.

        Returns:
            Contactos, notas y cambios de etapa.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        client = self._client(project_slug, client_id)
        contacts = self._session.execute(
            select(ClientContactModel, UserModel.display_name)
            .join(UserModel, UserModel.id == ClientContactModel.user_id)
            .where(ClientContactModel.client_id == client.id)
            .order_by(ClientContactModel.contacted_at.desc(), ClientContactModel.id.desc())
        ).all()
        notes = self._session.execute(
            select(ClientNoteModel, UserModel.display_name)
            .join(UserModel, UserModel.id == ClientNoteModel.user_id)
            .where(ClientNoteModel.client_id == client.id)
            .order_by(ClientNoteModel.created_at.desc(), ClientNoteModel.id.desc())
        ).all()
        stages = self._session.execute(
            select(ClientStageChangeModel, UserModel.display_name)
            .join(UserModel, UserModel.id == ClientStageChangeModel.user_id, isouter=True)
            .where(ClientStageChangeModel.client_id == client.id)
            .order_by(ClientStageChangeModel.changed_at.desc(), ClientStageChangeModel.id.desc())
        ).all()
        return FollowUp(
            contacts=tuple(_contact(m, author) for m, author in contacts),
            notes=tuple(_note(m, author) for m, author in notes),
            stages=tuple(_stage(m, author) for m, author in stages),
            tasks=tuple(
                _task(m)
                for m in self._session.scalars(
                    select(ClientTaskModel)
                    .where(ClientTaskModel.client_id == client.id)
                    .order_by(ClientTaskModel.due_at)
                )
            ),
            visits=tuple(
                _visit(m, author)
                for m, author in self._session.execute(
                    select(SalesRoomVisitModel, UserModel.display_name)
                    .join(UserModel, UserModel.id == SalesRoomVisitModel.user_id)
                    .where(SalesRoomVisitModel.client_id == client.id)
                    .order_by(SalesRoomVisitModel.scheduled_at.desc())
                )
            ),
        )

    def overview(self, project_slug: str) -> Overview:
        """Resume el seguimiento de todos los clientes del proyecto.

        Args:
            project_slug: identificador del proyecto.

        Returns:
            Contactos y notas por cliente, tareas pendientes y visitas a la sala.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        project = self._session.scalar(
            select(ProjectModel).where(ProjectModel.slug == project_slug)
        )
        if project is None:
            raise ProjectNotFound
        ids = select(ClientModel.id).where(ClientModel.project_id == project.id)
        contacts = {
            cid: (n, last)
            for cid, n, last in self._session.execute(
                select(
                    ClientContactModel.client_id,
                    func.count(),
                    func.max(ClientContactModel.contacted_at),
                )
                .where(ClientContactModel.client_id.in_(ids))
                .group_by(ClientContactModel.client_id)
            )
        }
        notes = {
            cid: n
            for cid, n in self._session.execute(
                select(ClientNoteModel.client_id, func.count())
                .where(ClientNoteModel.client_id.in_(ids))
                .group_by(ClientNoteModel.client_id)
            )
        }
        stats = tuple(
            ClientStats(
                cid,
                contacts.get(cid, (0, None))[0],
                notes.get(cid, 0),
                contacts.get(cid, (0, None))[1],
            )
            for cid in self._session.scalars(ids)
        )
        tasks = self._session.scalars(
            select(ClientTaskModel)
            .where(ClientTaskModel.client_id.in_(ids), ClientTaskModel.done_at.is_(None))
            .order_by(ClientTaskModel.due_at)
        )
        visits = self._session.execute(
            select(SalesRoomVisitModel, UserModel.display_name)
            .join(UserModel, UserModel.id == SalesRoomVisitModel.user_id)
            .where(SalesRoomVisitModel.client_id.in_(ids))
            .order_by(SalesRoomVisitModel.scheduled_at.desc())
        )
        return Overview(
            stats=stats,
            tasks=tuple(_task(m) for m in tasks),
            visits=tuple(_visit(m, author) for m, author in visits),
        )

    def add_task(
        self, project_slug: str, client_id: int, user_id: int, title: str, due_at: datetime
    ) -> TaskEntry:
        """Crea una tarea pendiente.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.
            user_id: asesor responsable.
            title: qué hay que hacer.
            due_at: para cuándo.

        Returns:
            La tarea guardada.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        client = self._client(project_slug, client_id)
        model = ClientTaskModel(
            client_id=client.id, assigned_user_id=user_id, title=title, due_at=due_at
        )
        self._session.add(model)
        self._session.flush()
        return _task(model)

    def complete_task(self, project_slug: str, task_id: int) -> TaskEntry:
        """Marca una tarea como hecha.

        Args:
            project_slug: identificador del proyecto.
            task_id: identificador de la tarea.

        Returns:
            La tarea hecha.

        Raises:
            TaskNotFound: si la tarea no existe en el proyecto.
        """
        model = self._session.scalar(
            select(ClientTaskModel)
            .join(ClientModel, ClientModel.id == ClientTaskModel.client_id)
            .join(ProjectModel, ProjectModel.id == ClientModel.project_id)
            .where(ProjectModel.slug == project_slug, ClientTaskModel.id == task_id)
        )
        if model is None:
            raise TaskNotFound
        model.done_at = model.done_at or datetime.now(UTC)
        self._session.flush()
        return _task(model)

    def add_room_visit(
        self, project_slug: str, client_id: int, user_id: int, scheduled_at: datetime
    ) -> RoomVisitEntry:
        """Agenda una visita a la sala de ventas.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.
            user_id: asesor que atiende.
            scheduled_at: fecha y hora de la visita.

        Returns:
            La visita guardada.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        client = self._client(project_slug, client_id)
        model = SalesRoomVisitModel(
            client_id=client.id,
            user_id=user_id,
            scheduled_at=scheduled_at,
            status=SalesRoomVisitStatus.SCHEDULED.value,
        )
        self._session.add(model)
        self._session.flush()
        return _visit(model, self._author(user_id))

    def set_room_visit_status(
        self, project_slug: str, visit_id: int, status: str
    ) -> RoomVisitEntry:
        """Cambia el estado de una visita a la sala.

        Args:
            project_slug: identificador del proyecto.
            visit_id: identificador de la visita.
            status: estado nuevo.

        Returns:
            La visita actualizada.

        Raises:
            TaskNotFound: si la visita no existe en el proyecto.
        """
        model = self._session.scalar(
            select(SalesRoomVisitModel)
            .join(ClientModel, ClientModel.id == SalesRoomVisitModel.client_id)
            .join(ProjectModel, ProjectModel.id == ClientModel.project_id)
            .where(ProjectModel.slug == project_slug, SalesRoomVisitModel.id == visit_id)
        )
        if model is None:
            raise TaskNotFound
        model.status = status
        self._session.flush()
        return _visit(model, self._author(model.user_id))

    def add_note(self, project_slug: str, client_id: int, user_id: int, body: str) -> NoteEntry:
        """Agrega una nota del asesor.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.
            user_id: asesor que escribe la nota.
            body: texto de la nota.

        Returns:
            La nota guardada.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        client = self._client(project_slug, client_id)
        model = ClientNoteModel(
            client_id=client.id, user_id=user_id, body=body, created_at=datetime.now(UTC)
        )
        self._session.add(model)
        self._session.flush()
        return _note(model, self._author(user_id))

    def add_contact(
        self, project_slug: str, client_id: int, user_id: int, contact: NewContact
    ) -> ContactEntry:
        """Registra un contacto del asesor con el cliente y actualiza su último contacto.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.
            user_id: asesor que contactó al cliente.
            contact: canal, dirección, resultado y resumen.

        Returns:
            El contacto guardado.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        client = self._client(project_slug, client_id)
        now = datetime.now(UTC)
        model = ClientContactModel(
            client_id=client.id,
            user_id=user_id,
            channel=contact.channel,
            direction=contact.direction,
            outcome=contact.outcome,
            summary=contact.summary,
            contacted_at=now,
        )
        client.last_contacted_at = now
        self._session.add(model)
        self._session.flush()
        return _contact(model, self._author(user_id))

    def change_stage(
        self, project_slug: str, client_id: int, user_id: int, stage: str, reason: str | None
    ) -> StageEntry:
        """Cambia la etapa del cliente y deja el registro del cambio.

        Args:
            project_slug: identificador del proyecto.
            client_id: identificador del cliente.
            user_id: asesor que mueve al cliente.
            stage: etapa nueva.
            reason: motivo, si lo hay.

        Returns:
            El cambio guardado.

        Raises:
            ClientNotFound: si el cliente no existe en el proyecto.
        """
        client = self._client(project_slug, client_id)
        model = ClientStageChangeModel(
            client_id=client.id,
            user_id=user_id,
            from_stage=client.stage,
            to_stage=stage,
            reason=reason,
            changed_at=datetime.now(UTC),
        )
        client.stage = stage
        self._session.add(model)
        self._session.flush()
        return _stage(model, self._author(user_id))

    def _client(self, project_slug: str, client_id: int) -> ClientModel:
        model = self._session.scalar(
            select(ClientModel)
            .join(ProjectModel, ProjectModel.id == ClientModel.project_id)
            .where(ProjectModel.slug == project_slug, ClientModel.id == client_id)
        )
        if model is None:
            raise ClientNotFound
        return model

    def _author(self, user_id: int) -> str:
        return (
            self._session.scalar(select(UserModel.display_name).where(UserModel.id == user_id))
            or ""
        )


def _contact(model: ClientContactModel, author: str) -> ContactEntry:
    return ContactEntry(
        id=model.id,
        at=model.contacted_at,
        channel=model.channel,
        direction=model.direction,
        outcome=model.outcome,
        summary=model.summary,
        author=author,
    )


def _note(model: ClientNoteModel, author: str) -> NoteEntry:
    return NoteEntry(id=model.id, at=model.created_at, body=model.body, author=author)


def _stage(model: ClientStageChangeModel, author: str | None) -> StageEntry:
    return StageEntry(
        id=model.id,
        at=model.changed_at,
        from_stage=model.from_stage,
        to_stage=model.to_stage,
        reason=model.reason,
        author=author,
    )


def _task(model: ClientTaskModel) -> TaskEntry:
    return TaskEntry(
        id=model.id,
        client_id=model.client_id,
        title=model.title,
        due_at=model.due_at,
        done_at=model.done_at,
        origin=model.origin,
    )


def _visit(model: SalesRoomVisitModel, author: str) -> RoomVisitEntry:
    return RoomVisitEntry(
        id=model.id,
        client_id=model.client_id,
        scheduled_at=model.scheduled_at,
        status=model.status,
        author=author,
    )
