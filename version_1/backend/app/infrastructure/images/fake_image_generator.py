"""Generador de relleno: dibuja una imagen simple, sin red ni costo (``IMAGE_PROVIDER=fake``)."""

import io
from collections.abc import Sequence

from PIL import Image, ImageDraw

from app.domain.renders import GeneratedImage

SIZE = (1024, 576)
BACKGROUND = (226, 222, 214)
TEXT_COLOR = (70, 70, 70)
LABEL = "Imagen de prueba (sin Gemini)"
FIRST_LINE_LENGTH = 70
PNG_FORMAT = "PNG"
PNG_MIME = "image/png"


class FakeImageGenerator:
    """Devuelve siempre una imagen de relleno con el comienzo del prompt escrito."""

    model_name = "fake"

    def generate(self, prompt: str, references: Sequence[bytes]) -> GeneratedImage:
        """Dibuja la imagen de relleno.

        Args:
            prompt: se escribe su primera línea en la imagen.
            references: se ignoran.

        Returns:
            Un PNG de relleno.
        """
        image = Image.new("RGB", SIZE, BACKGROUND)
        draw = ImageDraw.Draw(image)
        draw.text((32, 32), LABEL, fill=TEXT_COLOR)
        draw.text((32, 64), prompt.strip().splitlines()[0][:FIRST_LINE_LENGTH], fill=TEXT_COLOR)
        buffer = io.BytesIO()
        image.save(buffer, format=PNG_FORMAT)
        return GeneratedImage(data=buffer.getvalue(), mime_type=PNG_MIME)
