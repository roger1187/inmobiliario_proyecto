"""Rutas del seguimiento de un cliente: contactos, notas y cambios de etapa (solo asesores)."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.v1.schemas.follow_up import (
    ContactIn,
    ContactOut,
    FollowUpOut,
    NoteIn,
    NoteOut,
    OverviewOut,
    RoomVisitOut,
    StageIn,
    StageOut,
    TaskIn,
    TaskOut,
    VisitIn,
    VisitStatusIn,
)
from app.application.follow_up_service import FollowUpService
from app.core.dependencies import get_current_session, get_follow_up_service
from app.domain.users import ActiveSession

router = APIRouter(prefix="/projects/{slug}", tags=["seguimiento de clientes"])

Service = Annotated[FollowUpService, Depends(get_follow_up_service)]
CurrentSession = Annotated[ActiveSession, Depends(get_current_session)]


@router.get("/clients/{client_id}/follow-up", response_model=FollowUpOut)
def get_follow_up(
    slug: str, client_id: int, service: Service, session: CurrentSession
) -> FollowUpOut:
    """Devuelve los contactos, notas y cambios de etapa de un cliente.

    Args:
        slug: identificador del proyecto.
        client_id: identificador del cliente.
        service: servicio de seguimiento.
        session: sesión vigente de un asesor.

    Returns:
        El seguimiento, del más reciente al más antiguo; ``404`` si el cliente no existe.
    """
    return FollowUpOut.from_domain(service.get(session.user, slug, client_id))


@router.post(
    "/clients/{client_id}/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED
)
def add_note(
    body: NoteIn, slug: str, client_id: int, service: Service, session: CurrentSession
) -> NoteOut:
    """Agrega una nota del asesor.

    Args:
        body: texto de la nota.
        slug: identificador del proyecto.
        client_id: identificador del cliente.
        service: servicio de seguimiento.
        session: sesión vigente de un asesor.

    Returns:
        La nota guardada.
    """
    return NoteOut.from_domain(service.add_note(session.user, slug, client_id, body.texto))


@router.post(
    "/clients/{client_id}/contacts", response_model=ContactOut, status_code=status.HTTP_201_CREATED
)
def add_contact(
    body: ContactIn, slug: str, client_id: int, service: Service, session: CurrentSession
) -> ContactOut:
    """Registra un contacto con el cliente.

    Args:
        body: canal, dirección, resultado y resumen.
        slug: identificador del proyecto.
        client_id: identificador del cliente.
        service: servicio de seguimiento.
        session: sesión vigente de un asesor.

    Returns:
        El contacto guardado.
    """
    return ContactOut.from_domain(
        service.add_contact(
            session.user,
            slug,
            client_id,
            body.canal,
            body.direccion,
            body.resultado,
            body.resumen,
        )
    )


@router.put("/clients/{client_id}/stage", response_model=StageOut)
def change_stage(
    body: StageIn, slug: str, client_id: int, service: Service, session: CurrentSession
) -> StageOut:
    """Mueve al cliente a otra etapa.

    Args:
        body: etapa nueva y motivo.
        slug: identificador del proyecto.
        client_id: identificador del cliente.
        service: servicio de seguimiento.
        session: sesión vigente de un asesor.

    Returns:
        El cambio de etapa guardado.
    """
    return StageOut.from_domain(
        service.change_stage(session.user, slug, client_id, body.etapa, body.motivo)
    )


@router.get("/follow-up", response_model=OverviewOut)
def get_overview(slug: str, service: Service, session: CurrentSession) -> OverviewOut:
    """Resume el seguimiento de todos los clientes (para el tablero).

    Args:
        slug: identificador del proyecto.
        service: servicio de seguimiento.
        session: sesión vigente de un asesor.

    Returns:
        Contactos y notas por cliente, tareas pendientes y visitas a la sala.
    """
    return OverviewOut.from_domain(service.overview(session.user, slug))


@router.post(
    "/clients/{client_id}/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED
)
def add_task(
    body: TaskIn, slug: str, client_id: int, service: Service, session: CurrentSession
) -> TaskOut:
    """Crea una tarea pendiente sobre un cliente.

    Args:
        body: título y fecha límite.
        slug: identificador del proyecto.
        client_id: identificador del cliente.
        service: servicio de seguimiento.
        session: sesión vigente de un asesor.

    Returns:
        La tarea guardada.
    """
    return TaskOut.from_domain(
        service.add_task(session.user, slug, client_id, body.titulo, body.vence)
    )


@router.put("/tasks/{task_id}/done", response_model=TaskOut)
def complete_task(slug: str, task_id: int, service: Service, session: CurrentSession) -> TaskOut:
    """Marca una tarea como hecha.

    Args:
        slug: identificador del proyecto.
        task_id: identificador de la tarea.
        service: servicio de seguimiento.
        session: sesión vigente de un asesor.

    Returns:
        La tarea hecha.
    """
    return TaskOut.from_domain(service.complete_task(session.user, slug, task_id))


@router.post(
    "/clients/{client_id}/room-visits",
    response_model=RoomVisitOut,
    status_code=status.HTTP_201_CREATED,
)
def schedule_visit(
    body: VisitIn, slug: str, client_id: int, service: Service, session: CurrentSession
) -> RoomVisitOut:
    """Agenda una visita del cliente a la sala de ventas.

    Args:
        body: fecha y hora.
        slug: identificador del proyecto.
        client_id: identificador del cliente.
        service: servicio de seguimiento.
        session: sesión vigente de un asesor.

    Returns:
        La visita guardada.
    """
    return RoomVisitOut.from_domain(
        service.schedule_visit(session.user, slug, client_id, body.fecha)
    )


@router.put("/room-visits/{visit_id}", response_model=RoomVisitOut)
def set_visit_status(
    body: VisitStatusIn, slug: str, visit_id: int, service: Service, session: CurrentSession
) -> RoomVisitOut:
    """Cambia el estado de una visita a la sala (asistió, no asistió, cancelada…).

    Args:
        body: estado nuevo.
        slug: identificador del proyecto.
        visit_id: identificador de la visita.
        service: servicio de seguimiento.
        session: sesión vigente de un asesor.

    Returns:
        La visita actualizada.
    """
    return RoomVisitOut.from_domain(
        service.set_visit_status(session.user, slug, visit_id, body.estado)
    )
