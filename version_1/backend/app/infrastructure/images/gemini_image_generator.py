"""Generador de imágenes realistas con Google Gemini (los modelos «Nano Banana»)."""

from collections.abc import Sequence

import httpx2
from google import genai
from google.genai import errors, types

from app.domain.errors import ImageGenerationError
from app.domain.renders import GeneratedImage

PNG_MIME = "image/png"
ASPECT_RATIO = "16:9"
IMAGE_SIZE = "1K"
REQUEST_TIMEOUT_MS = 120_000
MAX_DETAIL_LENGTH = 160


class GeminiImageGenerator:
    """Envía el prompt y las imágenes de referencia a Gemini y devuelve la imagen que genera."""

    def __init__(self, api_key: str, model_name: str) -> None:
        """Crea el generador.

        Args:
            api_key: clave de Google AI Studio.
            model_name: nombre del modelo de imagen (verifícalo en la documentación vigente).
        """
        self.model_name = model_name
        self._client = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS)
        )

    def generate(self, prompt: str, references: Sequence[bytes]) -> GeneratedImage:
        """Genera la imagen.

        Args:
            prompt: descripción de lo que se quiere ver.
            references: imágenes de referencia en PNG, en el orden en que las nombra el prompt.

        Returns:
            La imagen generada.

        Raises:
            ImageGenerationError: si Gemini falla, no responde o no devuelve una imagen.
        """
        contents: list[types.PartUnionDict] = [
            prompt,
            *(types.Part.from_bytes(data=png, mime_type=PNG_MIME) for png in references),
        ]
        try:
            response = self._client.models.generate_content(
                model=self.model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_modalities=["TEXT", "IMAGE"],
                    image_config=types.ImageConfig(
                        aspect_ratio=ASPECT_RATIO, image_size=IMAGE_SIZE
                    ),
                ),
            )
        except errors.APIError as error:
            detail = (error.message or "").strip()[:MAX_DETAIL_LENGTH]
            raise ImageGenerationError(
                f"Gemini respondió con error {error.code}: {detail}"
            ) from None
        except httpx2.HTTPError:
            raise ImageGenerationError(
                "No se pudo conectar con Gemini. Inténtalo de nuevo."
            ) from None
        return _first_image(response)


def _first_image(response: types.GenerateContentResponse) -> GeneratedImage:
    for part in response.parts or []:
        blob = part.inline_data
        if blob is not None and blob.data:
            return GeneratedImage(data=blob.data, mime_type=blob.mime_type or PNG_MIME)
    raise ImageGenerationError(
        "Gemini no devolvió ninguna imagen (puede haberla bloqueado). Ajusta el prompt."
    )
