"""Entrada y salida de las rutas con las que un administrador edita proyecto y marca."""

from pydantic import BaseModel

from app.domain.administration import (
    AMENITY_OPTIONS,
    BEDROOM_OPTIONS,
    BRAND_FONTS,
    FINANCING_OPTIONS,
    PROJECT_STATUSES,
    SALES_HOURS_OPTIONS,
    AgencyUpdate,
    ProjectUpdate,
)
from app.domain.catalog import Agency, Project


class ProjectFields(BaseModel):
    """Datos del proyecto que se editan en el formulario."""

    name: str
    address: str
    status: str
    floors: int
    bedrooms_label: str
    from_area: float
    from_price_pen: int
    sales_hours: str
    financing: str
    amenities: list[str]
    public_url: str
    registration_required: bool
    sales_phone: str | None = None
    sales_whatsapp: str | None = None

    def to_update(self) -> ProjectUpdate:
        """Convierte lo recibido al dato del dominio (la validación la hace el servicio)."""
        return ProjectUpdate(
            name=self.name,
            address=self.address,
            status=self.status,
            floors=self.floors,
            bedrooms_label=self.bedrooms_label,
            from_area=self.from_area,
            from_price_pen=self.from_price_pen,
            sales_hours=self.sales_hours,
            financing=self.financing,
            amenities=tuple(self.amenities),
            public_url=self.public_url,
            registration_required=self.registration_required,
            sales_phone=self.sales_phone,
            sales_whatsapp=self.sales_whatsapp,
        )


class ProjectOptionsSchema(BaseModel):
    """Opciones que se pueden elegir en el formulario del proyecto."""

    statuses: list[str] = list(PROJECT_STATUSES)
    bedrooms: list[str] = list(BEDROOM_OPTIONS)
    sales_hours: list[str] = list(SALES_HOURS_OPTIONS)
    financing: list[str] = list(FINANCING_OPTIONS)
    amenities: list[str] = list(AMENITY_OPTIONS)


class ProjectSchema(ProjectFields):
    """Proyecto tal como lo muestra la pantalla de proyectos."""

    slug: str

    @classmethod
    def from_domain(cls, project: Project) -> "ProjectSchema":
        """Convierte un proyecto del dominio a su forma pública.

        Args:
            project: proyecto del dominio.

        Returns:
            El proyecto listo para serializarse.
        """
        return cls(
            slug=project.slug,
            name=project.name,
            address=project.address,
            status=project.status,
            floors=project.floors,
            bedrooms_label=project.bedrooms_label,
            from_area=project.from_area,
            from_price_pen=project.from_price_pen,
            sales_hours=project.sales_hours,
            financing=project.financing,
            amenities=list(project.amenities),
            public_url=project.public_url,
            registration_required=project.registration_required,
            sales_phone=project.sales_phone,
            sales_whatsapp=project.sales_whatsapp,
        )


class AgencyFields(BaseModel):
    """Datos de la inmobiliaria y de su marca que se editan en el formulario."""

    name: str
    legal_name: str | None = None
    tax_id: str | None = None
    website_url: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    address: str | None = None
    brand_primary_color: str | None = None
    brand_secondary_color: str | None = None
    brand_accent_color: str | None = None
    brand_font: str | None = None

    def to_update(self) -> AgencyUpdate:
        """Convierte lo recibido al dato del dominio (la validación la hace el servicio)."""
        return AgencyUpdate(**self.model_dump())


class AgencySchema(AgencyFields):
    """Inmobiliaria con su marca, más las tipografías que se pueden elegir."""

    slug: str
    logo_path: str | None = None
    available_fonts: list[str]

    @classmethod
    def from_domain(cls, agency: Agency) -> "AgencySchema":
        """Convierte una inmobiliaria del dominio a su forma pública.

        Args:
            agency: inmobiliaria del dominio.

        Returns:
            La inmobiliaria lista para serializarse.
        """
        return cls(
            slug=agency.slug,
            name=agency.name,
            legal_name=agency.legal_name,
            tax_id=agency.tax_id,
            website_url=agency.website_url,
            contact_email=agency.contact_email,
            contact_phone=agency.contact_phone,
            address=agency.address,
            brand_primary_color=agency.brand_primary_color,
            brand_secondary_color=agency.brand_secondary_color,
            brand_accent_color=agency.brand_accent_color,
            brand_font=agency.brand_font,
            logo_path=agency.logo_path,
            available_fonts=list(BRAND_FONTS),
        )
