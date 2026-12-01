"""Generador que avisa que falta la clave de Gemini (en lugar de fallar al arrancar)."""

from app.domain.errors import ImageGenerationError
from app.domain.renders import GeneratedImage

MISSING_KEY_MESSAGE = (
    "Falta GEMINI_API_KEY en el archivo .env. Agrégala y reinicia el servidor; "
    "luego ejecuta: python -m scripts.generate_renders"
)


class UnconfiguredImageGenerator:
    """Marca como fallido cada render hasta que se configure la clave."""

    model_name = "sin-configurar"

    def generate(self, prompt: str, reference_png: bytes) -> GeneratedImage:
        """Siempre falla con un mensaje que explica qué hacer.

        Args:
            prompt: se ignora.
            reference_png: se ignora.

        Raises:
            ImageGenerationError: siempre.
        """
        raise ImageGenerationError(MISSING_KEY_MESSAGE)
