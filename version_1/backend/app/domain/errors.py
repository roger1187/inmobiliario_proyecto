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


class InvalidTypologyInput(DomainError):
    """El título, el PDF del plano o el CSV de ambientes de una tipología no son válidos."""

    code = "invalid_typology_input"


class TypologyAlreadyExists(DomainError):
    """Ya existe una tipología con ese título en el proyecto."""

    code = "typology_already_exists"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("Ya existe una tipología con ese título. Usa otro título.")


class ImageGenerationError(DomainError):
    """No se pudo generar o guardar la imagen realista de un ambiente."""

    code = "image_generation_failed"


class InvalidSceneInput(DomainError):
    """El contorno, la cámara o la ficha de un ambiente no son válidos."""

    code = "invalid_scene_input"


class BriefProposalUnavailable(DomainError):
    """No hay clave de Anthropic configurada, así que Claude no puede proponer la ficha."""

    code = "brief_proposal_unavailable"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__(
            "Claude no está configurado: falta ANTHROPIC_API_KEY en el archivo .env. "
            "Puedes escribir la ficha a mano."
        )


class BriefProposalFailed(DomainError):
    """Claude no respondió o no devolvió una ficha utilizable."""

    code = "brief_proposal_failed"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__(
            "Claude no pudo proponer la ficha en este momento. "
            "Inténtalo de nuevo o escríbela a mano."
        )


class RenderReviewFailed(DomainError):
    """Claude no pudo revisar una imagen generada (la imagen se conserva sin revisión)."""

    code = "render_review_failed"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("Claude no pudo revisar la imagen generada.")


class RoomNotFound(DomainError):
    """El ambiente no existe o no se puede visualizar (no tiene tipo)."""

    code = "room_not_found"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("No se encontró ese ambiente.")


class InvalidChatMessage(DomainError):
    """El pedido escrito en el chat no tiene un largo válido."""

    code = "invalid_chat_message"


class BaseRenderMissing(DomainError):
    """El ambiente todavía no tiene una imagen original lista para usar como referencia."""

    code = "base_render_missing"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("Este ambiente aún no tiene su imagen original lista.")


class RenderRequestInProgress(DomainError):
    """Ya hay una imagen del chat generándose en el ambiente."""

    code = "render_request_in_progress"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("Espera a que termine la imagen anterior antes de pedir otra.")


class RenderNotFound(DomainError):
    """La imagen pedida no existe."""

    code = "render_not_found"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("No se encontró esa imagen.")


class RenderNotAddable(DomainError):
    """La imagen del chat ya está agregada o todavía no está lista."""

    code = "render_not_addable"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("Esta imagen ya fue agregada o aún no está lista.")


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


class UserNotFound(DomainError):
    """El usuario pedido no existe en la base de datos."""

    code = "user_not_found"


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


class NotAuthorized(DomainError):
    """El usuario tiene sesión, pero su rol no le permite hacer esta acción."""

    code = "not_authorized"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("Solo un administrador puede hacer este cambio.")


class ProjectNotFound(DomainError):
    """El proyecto no existe o no pertenece a la inmobiliaria del usuario."""

    code = "project_not_found"

    def __init__(self) -> None:
        """Crea el error con su mensaje estándar."""
        super().__init__("El proyecto no existe.")


class InvalidProjectInput(DomainError):
    """Algún dato del proyecto, de la inmobiliaria, de la marca o del logo no es válido."""

    code = "invalid_project_input"
