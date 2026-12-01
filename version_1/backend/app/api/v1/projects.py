"""Rutas de proyectos y de marca: los agentes las leen y solo un administrador las edita."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.api.v1.schemas.projects import (
    AgencyFields,
    AgencySchema,
    ProjectFields,
    ProjectOptionsSchema,
    ProjectSchema,
)
from app.application.project_admin_service import ProjectAdminService
from app.application.project_validation import MAX_LOGO_BYTES
from app.core.dependencies import get_current_session, get_project_admin_service
from app.domain.users import ActiveSession

router = APIRouter(tags=["proyectos y marca"])

AdminService = Annotated[ProjectAdminService, Depends(get_project_admin_service)]
CurrentSession = Annotated[ActiveSession, Depends(get_current_session)]


@router.get("/projects", response_model=list[ProjectSchema])
def list_projects(service: AdminService, session: CurrentSession) -> list[ProjectSchema]:
    """Lista los proyectos de la inmobiliaria del agente.

    Args:
        service: servicio de administración.
        session: sesión vigente del agente.

    Returns:
        Los proyectos de su inmobiliaria.
    """
    return [ProjectSchema.from_domain(p) for p in service.list_projects(session.user)]


@router.get("/projects/options", response_model=ProjectOptionsSchema)
def project_options(_session: CurrentSession) -> ProjectOptionsSchema:
    """Devuelve las opciones que se pueden elegir al editar un proyecto.

    Args:
        _session: sesión vigente del agente.

    Returns:
        Estados, dormitorios, horarios, financiamientos y áreas comunes disponibles.
    """
    return ProjectOptionsSchema()


@router.put("/projects/{slug}", response_model=ProjectSchema)
def update_project(
    slug: str, body: ProjectFields, service: AdminService, session: CurrentSession
) -> ProjectSchema:
    """Guarda los datos nuevos de un proyecto (solo administradores).

    Args:
        slug: identificador del proyecto.
        body: datos del formulario.
        service: servicio de administración.
        session: sesión vigente del agente.

    Returns:
        El proyecto actualizado.
    """
    project = service.update_project(session.user, session.id, slug, body.to_update())
    return ProjectSchema.from_domain(project)


@router.get("/agency", response_model=AgencySchema)
def get_agency(service: AdminService, session: CurrentSession) -> AgencySchema:
    """Devuelve la inmobiliaria del agente con su marca.

    Args:
        service: servicio de administración.
        session: sesión vigente del agente.

    Returns:
        Los datos de la inmobiliaria, su marca y las tipografías disponibles.
    """
    return AgencySchema.from_domain(service.get_agency(session.user))


@router.put("/agency", response_model=AgencySchema)
def update_agency(
    body: AgencyFields, service: AdminService, session: CurrentSession
) -> AgencySchema:
    """Guarda los datos nuevos de la inmobiliaria y de su marca (solo administradores).

    Args:
        body: datos del formulario.
        service: servicio de administración.
        session: sesión vigente del agente.

    Returns:
        La inmobiliaria actualizada.
    """
    agency = service.update_agency(session.user, session.id, body.to_update())
    return AgencySchema.from_domain(agency)


@router.put("/agency/logo", response_model=AgencySchema)
def replace_logo(
    logo: Annotated[UploadFile, File()], service: AdminService, session: CurrentSession
) -> AgencySchema:
    """Sube el logo de la inmobiliaria (solo administradores).

    Args:
        logo: imagen PNG, JPG o WebP de hasta 1 MB.
        service: servicio de administración.
        session: sesión vigente del agente.

    Returns:
        La inmobiliaria con su logo nuevo.
    """
    content = logo.file.read(MAX_LOGO_BYTES + 1)
    return AgencySchema.from_domain(service.replace_logo(session.user, session.id, content))


@router.delete("/agency/logo", response_model=AgencySchema)
def remove_logo(service: AdminService, session: CurrentSession) -> AgencySchema:
    """Quita el logo de la inmobiliaria (solo administradores).

    Args:
        service: servicio de administración.
        session: sesión vigente del agente.

    Returns:
        La inmobiliaria sin logo.
    """
    return AgencySchema.from_domain(service.remove_logo(session.user, session.id))
