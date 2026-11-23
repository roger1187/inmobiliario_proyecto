"""Errores propios del dominio.

Se traducen a respuestas HTTP en un único lugar (``app/api/errors.py``).
"""


class DomainError(Exception):
    """Base de los errores de negocio.

    Attributes:
        code: identificador estable del error, apto para que el frontend lo interprete.
        message: explicación en español para mostrar al usuario.
    """

    code = "domain_error"

    def __init__(self, message: str) -> None:
        """Crea el error.

        Args:
            message: explicación en español.
        """
        super().__init__(message)
        self.message = message


class CatalogNotSeeded(DomainError):
    """La base de datos no tiene el catálogo del proyecto cargado."""

    code = "catalog_not_seeded"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("El catálogo aún no está cargado. Ejecuta: python -m scripts.seed")


class InvalidUsername(DomainError):
    """El nombre de usuario no cumple el formato permitido."""

    code = "invalid_username"


class InvalidDisplayName(DomainError):
    """El nombre para mostrar está vacío."""

    code = "invalid_display_name"


class WeakPassword(DomainError):
    """La clave es demasiado corta."""

    code = "weak_password"


class UsernameAlreadyTaken(DomainError):
    """Ya existe un usuario con ese nombre."""

    code = "username_already_taken"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("Ya existe un usuario con ese nombre.")


class RoleNotFound(DomainError):
    """El rol pedido no existe en la base de datos."""

    code = "role_not_found"


class AgencyNotFound(DomainError):
    """La inmobiliaria pedida no existe en la base de datos."""

    code = "agency_not_found"


class InvalidContact(DomainError):
    """El correo o el celular no tienen un formato válido."""

    code = "invalid_contact"


class NotAuthenticated(DomainError):
    """No hay una sesión vigente."""

    code = "not_authenticated"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("Debes iniciar sesión.")


class SensitiveAuditDetail(DomainError):
    """El detalle de una entrada de bitácora contiene datos personales o secretos."""

    code = "sensitive_audit_detail"
