"""Repositorios SQL de proyectos e inmobiliarias (lectura y edición)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.administration import AgencyUpdate, ProjectUpdate
from app.domain.catalog import Agency, Project
from app.domain.errors import AgencyNotFound, ProjectNotFound
from app.infrastructure.db.catalog_repository import to_agency, to_project
from app.infrastructure.db.models import ProjectModel, RealEstateAgencyModel


class SqlProjectRepository:
    """Lee y edita los proyectos de una inmobiliaria."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def list_for_agency(self, agency_slug: str) -> list[Project]:
        """Devuelve los proyectos de una inmobiliaria.

        Args:
            agency_slug: identificador de la inmobiliaria.

        Returns:
            Los proyectos, en orden de creación.
        """
        models = self._session.scalars(
            select(ProjectModel)
            .join(RealEstateAgencyModel)
            .where(RealEstateAgencyModel.slug == agency_slug)
            .order_by(ProjectModel.id)
        )
        return [to_project(model) for model in models]

    def get(self, agency_slug: str, slug: str) -> Project | None:
        """Busca un proyecto de una inmobiliaria.

        Args:
            agency_slug: identificador de la inmobiliaria.
            slug: identificador del proyecto.

        Returns:
            El proyecto, o ``None`` si no existe en esa inmobiliaria.
        """
        model = self._find(agency_slug, slug)
        return None if model is None else to_project(model)

    def update(self, agency_slug: str, slug: str, update: ProjectUpdate) -> Project:
        """Reemplaza los datos editables de un proyecto.

        Args:
            agency_slug: identificador de la inmobiliaria.
            slug: identificador del proyecto.
            update: datos nuevos, ya validados.

        Returns:
            El proyecto actualizado.

        Raises:
            ProjectNotFound: si el proyecto no existe en esa inmobiliaria.
        """
        model = self._find(agency_slug, slug)
        if model is None:
            raise ProjectNotFound
        model.name = update.name
        model.address = update.address
        model.status = update.status
        model.floors = update.floors
        model.bedrooms_label = update.bedrooms_label
        model.from_area = update.from_area
        model.from_price_pen = update.from_price_pen
        model.sales_hours = update.sales_hours
        model.financing = update.financing
        model.amenities_json = list(update.amenities)
        model.public_url = update.public_url
        model.registration_required = update.registration_required
        model.sales_phone = update.sales_phone
        model.sales_whatsapp = update.sales_whatsapp
        self._session.flush()
        return to_project(model)

    def _find(self, agency_slug: str, slug: str) -> ProjectModel | None:
        """Busca el modelo del proyecto dentro de la inmobiliaria."""
        return self._session.scalar(
            select(ProjectModel)
            .join(RealEstateAgencyModel)
            .where(RealEstateAgencyModel.slug == agency_slug, ProjectModel.slug == slug)
        )


class SqlAgencyRepository:
    """Lee y edita una inmobiliaria y su marca."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def get(self, slug: str) -> Agency | None:
        """Busca una inmobiliaria.

        Args:
            slug: identificador de la inmobiliaria.

        Returns:
            La inmobiliaria, o ``None`` si no existe.
        """
        model = self._find(slug)
        return None if model is None else to_agency(model)

    def update(self, slug: str, update: AgencyUpdate) -> Agency:
        """Reemplaza los datos editables de la inmobiliaria.

        Args:
            slug: identificador de la inmobiliaria.
            update: datos nuevos, ya validados.

        Returns:
            La inmobiliaria actualizada.

        Raises:
            AgencyNotFound: si la inmobiliaria no existe.
        """
        model = self._require(slug)
        model.name = update.name
        model.legal_name = update.legal_name
        model.tax_id = update.tax_id
        model.website_url = update.website_url
        model.contact_email = update.contact_email
        model.contact_phone = update.contact_phone
        model.address = update.address
        model.brand_primary_color = update.brand_primary_color
        model.brand_secondary_color = update.brand_secondary_color
        model.brand_accent_color = update.brand_accent_color
        model.brand_font = update.brand_font
        self._session.flush()
        return to_agency(model)

    def set_logo(self, slug: str, logo_path: str | None) -> Agency:
        """Guarda la ruta pública del logo (o la borra con ``None``).

        Args:
            slug: identificador de la inmobiliaria.
            logo_path: ruta pública del logo, o ``None`` para quitarlo.

        Returns:
            La inmobiliaria actualizada.

        Raises:
            AgencyNotFound: si la inmobiliaria no existe.
        """
        model = self._require(slug)
        model.logo_path = logo_path
        self._session.flush()
        return to_agency(model)

    def _find(self, slug: str) -> RealEstateAgencyModel | None:
        """Busca el modelo de la inmobiliaria."""
        return self._session.scalar(
            select(RealEstateAgencyModel).where(RealEstateAgencyModel.slug == slug)
        )

    def _require(self, slug: str) -> RealEstateAgencyModel:
        """Busca el modelo de la inmobiliaria o falla si no existe."""
        model = self._find(slug)
        if model is None:
            raise AgencyNotFound(f"La inmobiliaria «{slug}» no existe.")
        return model
