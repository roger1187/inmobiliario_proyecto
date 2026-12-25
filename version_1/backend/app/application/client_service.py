"""Servicio de clientes: registro, enlace único y lo que hacen en el portal.

Las acciones de un asesor «como el cliente» (cuando abre su enlace estando con sesión iniciada)
se guardan con su identificador para que no cuenten en los indicadores. Sus tipologías recorridas
no se registran: solo describen el comportamiento del propio cliente.
"""

import re

from app.domain.clients import ClientData, ClientProfile, ClientRecord, new_access_token
from app.domain.enums import (
    AcquisitionMedium,
    AgeRange,
    DeviceType,
    Gender,
    RegistrationChannel,
)
from app.domain.errors import (
    ClientAlreadyRegistered,
    ClientNotFound,
    InvalidClientInput,
    ProjectNotFound,
)
from app.domain.repositories import ClientRepository, ProjectRepository
from app.domain.users import User

DNI_PATTERN = re.compile(r"^\d{8}$")
PHONE_PATTERN = re.compile(r"^9\d{8}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_NAME_LENGTH = 80
MAX_EMAIL_LENGTH = 200
MAX_DISTRICT_LENGTH = 60


class ClientService:
    """Registra clientes, los busca por DNI o por enlace y guarda su actividad."""

    def __init__(self, projects: ProjectRepository, clients: ClientRepository) -> None:
        """Crea el servicio.

        Args:
            projects: lectura de proyectos (valida que el proyecto sea de la inmobiliaria).
            clients: lectura y escritura de clientes.
        """
        self._projects = projects
        self._clients = clients

    def list_clients(self, user: User, slug: str) -> list[ClientRecord]:
        """Lista los clientes del proyecto para el panel del asesor.

        Args:
            user: asesor con sesión.
            slug: identificador del proyecto.

        Returns:
            Los clientes con su actividad.

        Raises:
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
        """
        self._project(user, slug)
        return self._clients.list_for_project(slug)

    def find_by_dni(self, user: User, slug: str, dni: str) -> ClientRecord:
        """Busca un cliente por DNI (autocompletar el formulario del asesor).

        Args:
            user: asesor con sesión; el autocompletado es solo para asesores.
            slug: identificador del proyecto.
            dni: DNI de 8 dígitos.

        Returns:
            El cliente registrado.

        Raises:
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
            ClientNotFound: si el DNI no está registrado.
        """
        self._project(user, slug)
        record = self._clients.find_by_dni(slug, dni)
        if record is None:
            raise ClientNotFound
        return record

    def register_by_agent(
        self, user: User, slug: str, data: ClientData
    ) -> tuple[ClientRecord, bool]:
        """Registra a un cliente desde la sala de ventas, o corrige sus datos si ya existe.

        Args:
            user: asesor con sesión; queda como asesor asignado de un cliente nuevo.
            slug: identificador del proyecto.
            data: datos del cliente.

        Returns:
            El cliente y si se creó (``True``) o se corrigió (``False``).

        Raises:
            ProjectNotFound: si el proyecto no es de la inmobiliaria del usuario.
            InvalidClientInput: si algún dato no es válido.
        """
        self._project(user, slug)
        clean = _validated(data)
        existing = self._clients.find_by_dni(slug, clean.dni)
        if existing is not None:
            return self._clients.update(existing.id, clean), False
        created = self._clients.create(
            slug, clean, new_access_token(), RegistrationChannel.AGENT.value, user.id
        )
        return created, True

    def register_public(self, slug: str, data: ClientData) -> ClientRecord:
        """Registra a un cliente desde el formulario público.

        Args:
            slug: identificador del proyecto.
            data: datos del cliente; debe aceptar el tratamiento de sus datos.

        Returns:
            El cliente, con su código de enlace.

        Raises:
            ProjectNotFound: si el proyecto no existe.
            InvalidClientInput: si algún dato no es válido o no aceptó el tratamiento de datos.
            ClientAlreadyRegistered: si el DNI ya está registrado (no se da acceso a sus datos).
        """
        clean = _validated(data)
        if not clean.consent_accepted:
            raise InvalidClientInput("Debes autorizar el tratamiento de tus datos personales.")
        if self._clients.find_by_dni(slug, clean.dni) is not None:
            raise ClientAlreadyRegistered
        return self._clients.create(
            slug, clean, new_access_token(), RegistrationChannel.WEB.value, None
        )

    def by_token(self, slug: str, token: str) -> ClientRecord:
        """Devuelve al cliente dueño de un enlace único.

        Args:
            slug: identificador del proyecto.
            token: código del enlace.

        Returns:
            El cliente.

        Raises:
            ProjectNotFound: si el proyecto no existe.
            ClientNotFound: si el código no corresponde a ningún cliente.
        """
        record = self._clients.find_by_token(slug, token)
        if record is None:
            raise ClientNotFound
        return record

    def track_visit(
        self, slug: str, token: str, device: str | None, agent: User | None
    ) -> ClientRecord:
        """Registra un ingreso con el enlace del cliente.

        Args:
            slug: identificador del proyecto.
            token: código del enlace.
            device: ``mobile``, ``desktop`` o ``tablet``, si se conoce.
            agent: asesor con sesión que abrió el enlace, o ``None`` si fue el cliente.

        Returns:
            El cliente con su actividad al día.

        Raises:
            ClientNotFound: si el código no corresponde a ningún cliente.
            InvalidClientInput: si el dispositivo no es válido.
        """
        record = self.by_token(slug, token)
        if device is not None and device not in {item.value for item in DeviceType}:
            raise InvalidClientInput("El tipo de dispositivo no es válido.")
        self._clients.add_visit(record.id, device, agent.id if agent else None)
        return self.by_token(slug, token)

    def track_typology_view(self, slug: str, token: str, typology: str, agent: User | None) -> None:
        """Registra que el cliente recorrió una tipología (no se registra si es un asesor).

        Args:
            slug: identificador del proyecto.
            token: código del enlace.
            typology: código de la tipología.
            agent: asesor con sesión, o ``None``.

        Raises:
            ClientNotFound: si el código no corresponde a ningún cliente.
            InvalidClientInput: si la tipología no existe en el proyecto.
        """
        record = self.by_token(slug, token)
        if agent is None:
            self._clients.add_typology_view(record.id, typology)

    def set_interest(
        self, slug: str, token: str, typology: str, marked: bool, agent: User | None
    ) -> None:
        """Marca o quita el interés en una tipología.

        Args:
            slug: identificador del proyecto.
            token: código del enlace.
            typology: código de la tipología.
            marked: ``True`` para marcar, ``False`` para quitar.
            agent: asesor con sesión que lo hace «como el cliente», o ``None``.

        Raises:
            ClientNotFound: si el código no corresponde a ningún cliente.
            InvalidClientInput: si la tipología no existe en el proyecto.
        """
        record = self.by_token(slug, token)
        self._clients.set_interest(record.id, typology, marked, agent.id if agent else None)

    def set_favorite(
        self,
        slug: str,
        token: str,
        typology: str,
        room: str,
        option: str | None,
        agent: User | None,
    ) -> None:
        """Guarda o quita la favorita de un ambiente.

        Args:
            slug: identificador del proyecto.
            token: código del enlace.
            typology: código de la tipología.
            room: código del ambiente.
            option: opción elegida (``r:<id>`` o ``p:<paleta>``); ``None`` la quita.
            agent: asesor con sesión que lo hace «como el cliente», o ``None``.

        Raises:
            ClientNotFound: si el código no corresponde a ningún cliente.
            InvalidClientInput: si el ambiente o la opción no existen.
        """
        record = self.by_token(slug, token)
        self._clients.set_favorite(record.id, typology, room, option, agent.id if agent else None)

    def _project(self, user: User, slug: str) -> None:
        """Falla si el proyecto no es de la inmobiliaria del usuario."""
        if self._projects.get(user.agency_slug, slug) is None:
            raise ProjectNotFound


def _validated(data: ClientData) -> ClientData:
    """Limpia y valida los datos del cliente; el perfil es opcional."""
    first_name = data.first_name.strip()
    last_name = (data.last_name or "").strip() or None
    email = data.email.strip().lower()
    phone = re.sub(r"\D", "", data.phone)
    problems: list[str] = []
    if not DNI_PATTERN.match(data.dni):
        problems.append("El DNI debe tener 8 dígitos.")
    if not first_name or len(first_name) > MAX_NAME_LENGTH:
        problems.append("Escribe el nombre.")
    if last_name and len(last_name) > MAX_NAME_LENGTH:
        problems.append("El apellido es demasiado largo.")
    if not EMAIL_PATTERN.match(email) or len(email) > MAX_EMAIL_LENGTH:
        problems.append("Escribe un correo válido.")
    if not PHONE_PATTERN.match(phone):
        problems.append("El celular debe tener 9 dígitos y empezar con 9.")
    profile = _clean_profile(data.profile, problems)
    if problems:
        raise InvalidClientInput(" ".join(problems))
    return ClientData(
        dni=data.dni,
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone,
        consent_accepted=data.consent_accepted,
        profile=profile,
    )


def _clean_profile(profile: ClientProfile, problems: list[str]) -> ClientProfile:
    """Valida los datos opcionales; lo vacío queda sin dato."""
    for value, allowed, label in (
        (profile.age_range, AgeRange, "El rango de edad"),
        (profile.gender, Gender, "El género"),
        (profile.acquisition_medium, AcquisitionMedium, "El medio por el que se enteró"),
    ):
        if value and value not in {item.value for item in allowed}:
            problems.append(f"{label} no es válido.")
    district = (profile.district or "").strip() or None
    if district and len(district) > MAX_DISTRICT_LENGTH:
        problems.append("El distrito es demasiado largo.")
    return ClientProfile(
        district=district,
        age_range=profile.age_range or None,
        gender=profile.gender or None,
        has_family=profile.has_family,
        acquisition_medium=profile.acquisition_medium or None,
    )
