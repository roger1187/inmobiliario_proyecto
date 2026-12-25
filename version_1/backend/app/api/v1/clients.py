"""Rutas de clientes: el panel del asesor y lo que el cliente hace con su enlace único.

Las rutas del asesor exigen sesión. Las del cliente (``/portal/...``) son públicas y se
identifican con el código largo y aleatorio del enlace; si quien las usa tiene sesión de asesor, lo
que se guarda queda marcado como hecho por el asesor y no cuenta en los indicadores.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.v1.schemas.clients import ClientIn, ClientOut, FavoriteIn, TypologyIn, VisitIn
from app.application.client_service import ClientService
from app.core.dependencies import get_client_service, get_current_session, get_optional_agent
from app.domain.users import ActiveSession, User

router = APIRouter(prefix="/projects/{slug}/clients", tags=["clientes"])
portal_router = APIRouter(prefix="/portal/{slug}/clients/{token}", tags=["portal del cliente"])

Service = Annotated[ClientService, Depends(get_client_service)]
CurrentSession = Annotated[ActiveSession, Depends(get_current_session)]
OptionalAgent = Annotated[User | None, Depends(get_optional_agent)]


@router.get("", response_model=list[ClientOut])
def list_clients(slug: str, service: Service, session: CurrentSession) -> list[ClientOut]:
    """Lista los clientes del proyecto con su actividad.

    Args:
        slug: identificador del proyecto.
        service: servicio de clientes.
        session: sesión vigente de un asesor.

    Returns:
        Los clientes, del más reciente al más antiguo.
    """
    return [ClientOut.from_domain(r) for r in service.list_clients(session.user, slug)]


@router.get("/by-dni/{dni}", response_model=ClientOut)
def get_client_by_dni(dni: str, slug: str, service: Service, session: CurrentSession) -> ClientOut:
    """Busca un cliente por su DNI (autocompletar el formulario; solo para asesores).

    Args:
        dni: DNI de 8 dígitos.
        slug: identificador del proyecto.
        service: servicio de clientes.
        session: sesión vigente de un asesor.

    Returns:
        El cliente; ``404`` si el DNI no está registrado.
    """
    return ClientOut.from_domain(service.find_by_dni(session.user, slug, dni))


@router.post("", response_model=ClientOut)
def register_by_agent(
    body: ClientIn, slug: str, response: Response, service: Service, session: CurrentSession
) -> ClientOut:
    """Registra a un cliente desde la sala de ventas, o corrige sus datos si ya existe.

    Args:
        body: datos del cliente.
        slug: identificador del proyecto.
        response: respuesta (``201`` si se creó, ``200`` si se corrigió).
        service: servicio de clientes.
        session: sesión vigente de un asesor.

    Returns:
        El cliente con el código de su enlace único.
    """
    record, created = service.register_by_agent(session.user, slug, body.to_domain())
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return ClientOut.from_domain(record)


@router.post("/register", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def register_public(body: ClientIn, slug: str, service: Service) -> ClientOut:
    """Registra a un cliente desde el formulario público.

    Args:
        body: datos del cliente; debe aceptar el tratamiento de sus datos.
        slug: identificador del proyecto.
        service: servicio de clientes.

    Returns:
        El cliente con el código de su enlace; ``409`` si el DNI ya estaba registrado (sin dar
        acceso a ningún dato de esa persona).
    """
    return ClientOut.from_domain(service.register_public(slug, body.to_domain()))


@portal_router.get("", response_model=ClientOut)
def get_own_record(slug: str, token: str, service: Service) -> ClientOut:
    """Devuelve el registro del cliente dueño del enlace.

    Args:
        slug: identificador del proyecto.
        token: código del enlace único.
        service: servicio de clientes.

    Returns:
        El cliente; ``404`` si el código no corresponde a ninguno.
    """
    return ClientOut.from_domain(service.by_token(slug, token))


@portal_router.post("/visits", response_model=ClientOut)
def track_visit(
    body: VisitIn, slug: str, token: str, service: Service, agent: OptionalAgent
) -> ClientOut:
    """Registra un ingreso con el enlace del cliente.

    Args:
        body: dispositivo desde el que entró.
        slug: identificador del proyecto.
        token: código del enlace único.
        service: servicio de clientes.
        agent: asesor con sesión, si quien entra es un asesor.

    Returns:
        El cliente con su actividad al día.
    """
    return ClientOut.from_domain(service.track_visit(slug, token, body.device, agent))


@portal_router.post("/typology-views", status_code=status.HTTP_204_NO_CONTENT)
def track_typology_view(
    body: TypologyIn, slug: str, token: str, service: Service, agent: OptionalAgent
) -> None:
    """Registra que el cliente recorrió una tipología (si es un asesor, no se guarda).

    Args:
        body: tipología.
        slug: identificador del proyecto.
        token: código del enlace único.
        service: servicio de clientes.
        agent: asesor con sesión, si quien entra es un asesor.
    """
    service.track_typology_view(slug, token, body.typology, agent)


@portal_router.put("/interests/{typology}", status_code=status.HTTP_204_NO_CONTENT)
def mark_interest(
    slug: str, token: str, typology: str, service: Service, agent: OptionalAgent
) -> None:
    """Marca interés en una tipología.

    Args:
        slug: identificador del proyecto.
        token: código del enlace único.
        typology: código de la tipología.
        service: servicio de clientes.
        agent: asesor con sesión, si quien entra es un asesor.
    """
    service.set_interest(slug, token, typology, True, agent)


@portal_router.delete("/interests/{typology}", status_code=status.HTTP_204_NO_CONTENT)
def remove_interest(
    slug: str, token: str, typology: str, service: Service, agent: OptionalAgent
) -> None:
    """Quita el interés en una tipología.

    Args:
        slug: identificador del proyecto.
        token: código del enlace único.
        typology: código de la tipología.
        service: servicio de clientes.
        agent: asesor con sesión, si quien entra es un asesor.
    """
    service.set_interest(slug, token, typology, False, agent)


@portal_router.put("/favorites", status_code=status.HTTP_204_NO_CONTENT)
def save_favorite(
    body: FavoriteIn, slug: str, token: str, service: Service, agent: OptionalAgent
) -> None:
    """Guarda la favorita de un ambiente (reemplaza la anterior de ese ambiente).

    Args:
        body: tipología, ambiente y opción (``r:<id>`` o ``p:<paleta>``).
        slug: identificador del proyecto.
        token: código del enlace único.
        service: servicio de clientes.
        agent: asesor con sesión, si quien entra es un asesor.
    """
    service.set_favorite(slug, token, body.typology, body.room, body.option, agent)


@portal_router.delete("/favorites/{typology}/{room}", status_code=status.HTTP_204_NO_CONTENT)
def remove_favorite(
    slug: str, token: str, typology: str, room: str, service: Service, agent: OptionalAgent
) -> None:
    """Quita la favorita de un ambiente.

    Args:
        slug: identificador del proyecto.
        token: código del enlace único.
        typology: código de la tipología.
        room: código del ambiente.
        service: servicio de clientes.
        agent: asesor con sesión, si quien entra es un asesor.
    """
    service.set_favorite(slug, token, typology, room, None, agent)
