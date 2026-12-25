"""Repositorio SQL de los clientes de un proyecto y de lo que hacen en el portal."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.domain.clients import ActivityEvent, ClientData, ClientProfile, ClientRecord
from app.domain.enums import ClientStage
from app.domain.errors import ClientNotFound, InvalidClientInput, ProjectNotFound
from app.infrastructure.db.models import (
    ClientFavoriteModel,
    ClientModel,
    ClientTypologyInterestModel,
    ClientTypologyViewModel,
    ClientVisitModel,
    PaletteModel,
    ProjectModel,
    RenderModel,
    RoomModel,
    TypologyModel,
)

RENDER_OPTION_PREFIX = "r:"
PALETTE_OPTION_PREFIX = "p:"
EVENT_REGISTRATION = "registro"
EVENT_VISIT = "visita"
EVENT_TYPOLOGY_VIEW = "tipologia-vista"
EVENT_INTEREST = "tipologia-interes"
EVENT_FAVORITE = "favorita"


class SqlClientRepository:
    """Guarda y lee clientes, sus ingresos, tipologías vistas, interés y favoritas."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def list_for_project(self, project_slug: str) -> list[ClientRecord]:
        """Lista los clientes de un proyecto, del más reciente al más antiguo.

        Args:
            project_slug: identificador del proyecto.

        Returns:
            Los clientes con su actividad.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        project = self._project(project_slug)
        models = self._session.scalars(
            select(ClientModel)
            .where(ClientModel.project_id == project.id)
            .order_by(ClientModel.last_activity_at.desc(), ClientModel.id.desc())
        ).all()
        return self._records(models)

    def find_by_dni(self, project_slug: str, dni: str) -> ClientRecord | None:
        """Busca un cliente por su DNI dentro de un proyecto.

        Args:
            project_slug: identificador del proyecto.
            dni: DNI de 8 dígitos.

        Returns:
            El cliente, o ``None`` si no está registrado.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        project = self._project(project_slug)
        model = self._session.scalar(
            select(ClientModel).where(ClientModel.project_id == project.id, ClientModel.dni == dni)
        )
        return self._records([model])[0] if model else None

    def find_by_token(self, project_slug: str, token: str) -> ClientRecord | None:
        """Busca un cliente por el código de su enlace único.

        Args:
            project_slug: identificador del proyecto.
            token: código del enlace.

        Returns:
            El cliente, o ``None`` si el código no corresponde a ninguno.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        project = self._project(project_slug)
        model = self._session.scalar(
            select(ClientModel).where(
                ClientModel.project_id == project.id, ClientModel.access_token == token
            )
        )
        return self._records([model])[0] if model else None

    def create(
        self,
        project_slug: str,
        data: ClientData,
        token: str,
        channel: str,
        assigned_user_id: int | None,
    ) -> ClientRecord:
        """Guarda un cliente nuevo.

        Args:
            project_slug: identificador del proyecto.
            data: datos del cliente.
            token: código de su enlace único.
            channel: ``web`` si se registró solo o ``agent`` si lo registró un asesor.
            assigned_user_id: asesor que lo atiende, si lo registró uno.

        Returns:
            El cliente guardado.

        Raises:
            ProjectNotFound: si el proyecto no existe.
        """
        project = self._project(project_slug)
        now = datetime.now(UTC)
        model = ClientModel(
            project_id=project.id,
            assigned_user_id=assigned_user_id,
            access_token=token,
            registration_channel=channel,
            stage=ClientStage.NEW.value,
            last_activity_at=now,
            consent_at=now if data.consent_accepted else None,
        )
        _apply(model, data)
        self._session.add(model)
        self._session.flush()
        return self._records([model])[0]

    def update(self, client_id: int, data: ClientData) -> ClientRecord:
        """Corrige los datos de un cliente.

        Args:
            client_id: identificador del cliente.
            data: datos corregidos.

        Returns:
            El cliente actualizado.

        Raises:
            ClientNotFound: si el cliente no existe.
        """
        model = self._client(client_id)
        if data.consent_accepted and not model.consent_accepted:
            model.consent_at = datetime.now(UTC)
        _apply(model, data)
        self._session.flush()
        return self._records([model])[0]

    def add_visit(self, client_id: int, device: str | None, agent_user_id: int | None) -> None:
        """Registra un ingreso al portal con el enlace del cliente.

        Args:
            client_id: identificador del cliente.
            device: ``mobile``, ``desktop`` o ``tablet``, si se conoce.
            agent_user_id: asesor que entró «como el cliente»; ``None`` si fue el cliente.

        Raises:
            ClientNotFound: si el cliente no existe.
        """
        model = self._client(client_id)
        now = datetime.now(UTC)
        is_first = agent_user_id is None and model.first_visit_at is None
        self._session.add(
            ClientVisitModel(
                client_id=model.id,
                started_at=now,
                device_type=device,
                is_first=is_first,
                agent_user_id=agent_user_id,
            )
        )
        if agent_user_id is None:
            model.first_visit_at = model.first_visit_at or now
            model.last_activity_at = now

    def add_typology_view(self, client_id: int, typology_code: str) -> None:
        """Registra que el cliente recorrió una tipología.

        Args:
            client_id: identificador del cliente.
            typology_code: código de la tipología.

        Raises:
            ClientNotFound: si el cliente no existe.
            InvalidClientInput: si la tipología no es del proyecto del cliente.
        """
        model = self._client(client_id)
        typology = self._typology(model, typology_code)
        last_visit = self._session.scalar(
            select(ClientVisitModel.id)
            .where(ClientVisitModel.client_id == model.id, ClientVisitModel.agent_user_id.is_(None))
            .order_by(ClientVisitModel.started_at.desc())
        )
        now = datetime.now(UTC)
        self._session.add(
            ClientTypologyViewModel(
                client_id=model.id, visit_id=last_visit, typology_id=typology.id, viewed_at=now
            )
        )
        model.last_activity_at = now

    def set_interest(
        self, client_id: int, typology_code: str, marked: bool, agent_user_id: int | None
    ) -> None:
        """Marca o quita el interés del cliente en una tipología.

        Args:
            client_id: identificador del cliente.
            typology_code: código de la tipología.
            marked: ``True`` para marcar, ``False`` para quitar.
            agent_user_id: asesor que lo hizo «como el cliente», o ``None``.

        Raises:
            ClientNotFound: si el cliente no existe.
            InvalidClientInput: si la tipología no es del proyecto del cliente.
        """
        model = self._client(client_id)
        typology = self._typology(model, typology_code)
        same = (
            ClientTypologyInterestModel.client_id == model.id,
            ClientTypologyInterestModel.typology_id == typology.id,
        )
        self._session.execute(delete(ClientTypologyInterestModel).where(*same))
        now = datetime.now(UTC)
        if marked:
            self._session.add(
                ClientTypologyInterestModel(
                    client_id=model.id,
                    typology_id=typology.id,
                    marked_at=now,
                    agent_user_id=agent_user_id,
                )
            )
        if agent_user_id is None:
            model.last_activity_at = now

    def set_favorite(
        self,
        client_id: int,
        typology_code: str,
        room_code: str,
        option: str | None,
        agent_user_id: int | None,
    ) -> None:
        """Guarda o quita la favorita del cliente para un ambiente.

        Args:
            client_id: identificador del cliente.
            typology_code: código de la tipología.
            room_code: código del ambiente.
            option: ``r:<id de la imagen>`` o ``p:<código de la paleta>``; ``None`` la quita.
            agent_user_id: asesor que lo hizo «como el cliente», o ``None``.

        Raises:
            ClientNotFound: si el cliente no existe.
            InvalidClientInput: si el ambiente o la opción no existen.
        """
        model = self._client(client_id)
        typology = self._typology(model, typology_code)
        room = self._session.scalar(
            select(RoomModel).where(
                RoomModel.typology_id == typology.id, RoomModel.code == room_code
            )
        )
        if room is None:
            raise InvalidClientInput("El ambiente no existe en esa tipología.")
        self._session.execute(
            delete(ClientFavoriteModel).where(
                ClientFavoriteModel.client_id == model.id, ClientFavoriteModel.room_id == room.id
            )
        )
        now = datetime.now(UTC)
        if option is not None:
            render_id, palette_id = self._option_ids(option, room.id)
            self._session.add(
                ClientFavoriteModel(
                    client_id=model.id,
                    typology_id=typology.id,
                    room_id=room.id,
                    render_id=render_id,
                    palette_id=palette_id,
                    created_at=now,
                    agent_user_id=agent_user_id,
                )
            )
        if agent_user_id is None:
            model.last_activity_at = now

    def _option_ids(self, option: str, room_id: int) -> tuple[int | None, int | None]:
        """Convierte la clave de una opción en el id de la imagen o de la paleta."""
        if option.startswith(RENDER_OPTION_PREFIX):
            raw = option.removeprefix(RENDER_OPTION_PREFIX)
            if raw.isdigit() and self._render_belongs_to(int(raw), room_id):
                return int(raw), None
        elif option.startswith(PALETTE_OPTION_PREFIX):
            palette_id = self._session.scalar(
                select(PaletteModel.id).where(
                    PaletteModel.code == option.removeprefix(PALETTE_OPTION_PREFIX)
                )
            )
            if palette_id is not None:
                return None, palette_id
        raise InvalidClientInput("La opción elegida no existe para ese ambiente.")

    def _render_belongs_to(self, render_id: int, room_id: int) -> bool:
        return (
            self._session.scalar(
                select(RenderModel.id).where(
                    RenderModel.id == render_id, RenderModel.room_id == room_id
                )
            )
            is not None
        )

    def _project(self, slug: str) -> ProjectModel:
        project = self._session.scalar(select(ProjectModel).where(ProjectModel.slug == slug))
        if project is None:
            raise ProjectNotFound
        return project

    def _client(self, client_id: int) -> ClientModel:
        model = self._session.get(ClientModel, client_id)
        if model is None:
            raise ClientNotFound
        return model

    def _typology(self, client: ClientModel, code: str) -> TypologyModel:
        typology = self._session.scalar(
            select(TypologyModel).where(
                TypologyModel.project_id == client.project_id, TypologyModel.code == code
            )
        )
        if typology is None:
            raise InvalidClientInput("La tipología no existe en este proyecto.")
        return typology

    def _records(self, models: Sequence[ClientModel]) -> list[ClientRecord]:
        """Arma los registros con su actividad, usando una consulta por tipo de dato."""
        ids = [m.id for m in models]
        if not ids:
            return []
        events: dict[int, list[ActivityEvent]] = defaultdict(list)
        favorites: dict[int, dict[str, dict[str, str]]] = defaultdict(lambda: defaultdict(dict))
        interests: dict[int, list[str]] = defaultdict(list)
        for model in models:
            events[model.id].append(ActivityEvent(model.created_at, EVENT_REGISTRATION))
        for client_id, started in self._session.execute(
            select(ClientVisitModel.client_id, ClientVisitModel.started_at).where(
                ClientVisitModel.client_id.in_(ids), ClientVisitModel.agent_user_id.is_(None)
            )
        ):
            events[client_id].append(ActivityEvent(started, EVENT_VISIT))
        for client_id, viewed, code in self._session.execute(
            select(
                ClientTypologyViewModel.client_id,
                ClientTypologyViewModel.viewed_at,
                TypologyModel.code,
            )
            .join(TypologyModel, TypologyModel.id == ClientTypologyViewModel.typology_id)
            .where(ClientTypologyViewModel.client_id.in_(ids))
        ):
            events[client_id].append(ActivityEvent(viewed, EVENT_TYPOLOGY_VIEW, typology=code))
        for client_id, marked, code, agent_id in self._session.execute(
            select(
                ClientTypologyInterestModel.client_id,
                ClientTypologyInterestModel.marked_at,
                TypologyModel.code,
                ClientTypologyInterestModel.agent_user_id,
            )
            .join(TypologyModel, TypologyModel.id == ClientTypologyInterestModel.typology_id)
            .where(ClientTypologyInterestModel.client_id.in_(ids))
        ):
            interests[client_id].append(code)
            if agent_id is None:
                events[client_id].append(ActivityEvent(marked, EVENT_INTEREST, typology=code))
        for fav in self._session.execute(
            select(
                ClientFavoriteModel.client_id,
                ClientFavoriteModel.created_at,
                ClientFavoriteModel.render_id,
                ClientFavoriteModel.agent_user_id,
                TypologyModel.code,
                RoomModel.code,
                PaletteModel.code,
            )
            .join(TypologyModel, TypologyModel.id == ClientFavoriteModel.typology_id)
            .join(RoomModel, RoomModel.id == ClientFavoriteModel.room_id)
            .join(PaletteModel, PaletteModel.id == ClientFavoriteModel.palette_id, isouter=True)
            .where(ClientFavoriteModel.client_id.in_(ids))
        ):
            client_id, created, render_id, agent_id, typology, room, palette = fav
            option = (
                f"{RENDER_OPTION_PREFIX}{render_id}"
                if render_id
                else f"{PALETTE_OPTION_PREFIX}{palette}"
            )
            favorites[client_id][typology][room] = option
            if agent_id is None:
                events[client_id].append(
                    ActivityEvent(
                        created, EVENT_FAVORITE, typology=typology, room=room, option=option
                    )
                )
        return [
            _record(
                model,
                favorites=dict(favorites[model.id]),
                interests=tuple(interests[model.id]),
                activity=tuple(sorted(events[model.id], key=lambda e: e.at)),
            )
            for model in models
        ]


def _apply(model: ClientModel, data: ClientData) -> None:
    """Copia los datos de un cliente al modelo."""
    model.dni = data.dni
    model.first_name = data.first_name
    model.last_name = data.last_name
    model.email = data.email
    model.phone = data.phone
    model.consent_accepted = data.consent_accepted
    profile = data.profile
    model.district = profile.district
    model.age_range = profile.age_range
    model.gender = profile.gender
    model.has_family = profile.has_family
    model.acquisition_medium = profile.acquisition_medium


def _record(
    model: ClientModel,
    favorites: dict[str, dict[str, str]],
    interests: tuple[str, ...],
    activity: tuple[ActivityEvent, ...],
) -> ClientRecord:
    """Convierte un modelo en el registro de dominio."""
    data = ClientData(
        dni=model.dni,
        first_name=model.first_name,
        last_name=model.last_name,
        email=model.email,
        phone=model.phone,
        consent_accepted=model.consent_accepted,
        profile=ClientProfile(
            district=model.district,
            age_range=model.age_range,
            gender=model.gender,
            has_family=model.has_family,
            acquisition_medium=model.acquisition_medium,
        ),
    )
    return ClientRecord(
        id=model.id,
        data=data,
        access_token=model.access_token,
        registration_channel=model.registration_channel,
        stage=model.stage,
        created_at=model.created_at,
        updated_at=model.updated_at,
        last_activity_at=model.last_activity_at,
        favorites=favorites,
        interests=interests,
        activity=activity,
    )
