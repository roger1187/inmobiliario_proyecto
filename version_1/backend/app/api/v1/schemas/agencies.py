"""Esquema público de una inmobiliaria (sin datos de contacto ni legales)."""

from pydantic import BaseModel

from app.domain.catalog import Agency


class PublicAgencySchema(BaseModel):
    """Lo que se puede mostrar sin sesión: nombre y marca."""

    slug: str
    name: str
    brand_primary_color: str | None = None
    brand_secondary_color: str | None = None
    brand_accent_color: str | None = None
    brand_font: str | None = None
    logo_path: str | None = None

    @classmethod
    def from_domain(cls, agency: Agency) -> "PublicAgencySchema":
        """Convierte una inmobiliaria del dominio a su forma pública.

        Args:
            agency: inmobiliaria del dominio.

        Returns:
            Solo el nombre y la marca, listos para serializarse.
        """
        return cls(
            slug=agency.slug,
            name=agency.name,
            brand_primary_color=agency.brand_primary_color,
            brand_secondary_color=agency.brand_secondary_color,
            brand_accent_color=agency.brand_accent_color,
            brand_font=agency.brand_font,
            logo_path=agency.logo_path,
        )
