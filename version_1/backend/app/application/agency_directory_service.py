"""Servicio que entrega los datos públicos de una inmobiliaria a partir de su enlace."""

from app.domain.catalog import Agency
from app.domain.errors import AgencyNotFound
from app.domain.repositories import AgencyRepository


class AgencyDirectoryService:
    """Busca una inmobiliaria por su identificador, sin exigir sesión."""

    def __init__(self, agencies: AgencyRepository) -> None:
        """Crea el servicio.

        Args:
            agencies: repositorio de inmobiliarias.
        """
        self._agencies = agencies

    def get_by_slug(self, slug: str) -> Agency:
        """Devuelve una inmobiliaria.

        Args:
            slug: identificador de la inmobiliaria, tal como aparece en su enlace.

        Returns:
            La inmobiliaria.

        Raises:
            AgencyNotFound: si no existe ninguna con ese identificador.
        """
        agency = self._agencies.get(slug)
        if agency is None:
            raise AgencyNotFound(f"La inmobiliaria «{slug}» no existe.")
        return agency
