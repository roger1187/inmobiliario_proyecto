"""Pedidos a Claude con imágenes y respuesta estructurada (lo comparten la ficha y la revisión).

La respuesta llega validada contra un modelo de Pydantic y, si el modelo principal declina el
pedido, la API lo reintenta en un modelo de respaldo.
"""

import base64
import logging
from collections.abc import Sequence
from typing import Final, Literal

import anthropic
from anthropic.types.beta import BetaContentBlockParam, BetaImageBlockParam
from pydantic import BaseModel, ValidationError

REQUEST_TIMEOUT_S = 180.0
MAX_RETRIES = 1
MAX_TOKENS = 16000
EFFORT: Final = "high"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODE: Final = "default"
REFUSAL_STOP_REASON = "refusal"
MAX_REASON_LENGTH = 300

type MediaType = Literal["image/jpeg", "image/png", "image/gif", "image/webp"]
SUPPORTED_MEDIA_TYPES: Final[dict[str, MediaType]] = {
    "image/jpeg": "image/jpeg",
    "image/png": "image/png",
    "image/gif": "image/gif",
    "image/webp": "image/webp",
}
PNG_MEDIA_TYPE = "image/png"

logger = logging.getLogger(__name__)


class ClaudeVision:
    """Cliente de Claude para preguntas sobre imágenes con respuesta estructurada."""

    def __init__(self, api_key: str, model_name: str) -> None:
        """Crea el cliente.

        Args:
            api_key: clave de Anthropic.
            model_name: modelo de Claude (verifícalo en la documentación vigente).
        """
        self._client = anthropic.Anthropic(
            api_key=api_key, timeout=REQUEST_TIMEOUT_S, max_retries=MAX_RETRIES
        )
        self._model = model_name

    def ask[T: BaseModel](
        self, prompt: str, images: Sequence[tuple[bytes, str]], output_format: type[T]
    ) -> T | None:
        """Envía las imágenes y luego el prompt, y devuelve la respuesta validada.

        Args:
            prompt: instrucciones; nombran las imágenes en el orden en que se envían.
            images: pares (contenido, tipo MIME) de cada imagen.
            output_format: forma que debe tener la respuesta.

        Returns:
            La respuesta, o ``None`` si Claude falló, declinó el pedido, no terminó la
            respuesta o alguna imagen tiene un tipo que Claude no acepta (queda en el log).
        """
        blocks = [_image_block(data, mime) for data, mime in images]
        if not all(blocks):
            logger.warning("Claude no acepta el tipo de imagen: %s.", [m for _, m in images])
            return None
        content: list[BetaContentBlockParam] = [block for block in blocks if block]
        content.append({"type": "text", "text": prompt})
        try:
            response = self._client.beta.messages.parse(
                model=self._model,
                max_tokens=MAX_TOKENS,
                betas=[FALLBACK_BETA],
                fallbacks=FALLBACK_MODE,
                thinking={"type": "adaptive"},
                output_config={"effort": EFFORT},
                output_format=output_format,
                messages=[{"role": "user", "content": content}],
            )
        except (anthropic.AnthropicError, ValidationError) as error:
            logger.warning(
                "Falló el pedido a Claude (%s): %s", type(error).__name__, _reason(error)
            )
            return None
        output = response.parsed_output
        if response.stop_reason == REFUSAL_STOP_REASON or output is None:
            logger.warning(
                "Claude no devolvió la respuesta (stop_reason=%s).", response.stop_reason
            )
            return None
        return output


def _reason(error: Exception) -> str:
    """Motivo del fallo que devolvió la API (por ejemplo, saldo insuficiente), acortado."""
    return str(getattr(error, "message", error))[:MAX_REASON_LENGTH]


def _image_block(data: bytes, mime_type: str) -> BetaImageBlockParam | None:
    """Bloque de imagen para el mensaje de Claude; ``None`` si el tipo no se acepta."""
    media_type = SUPPORTED_MEDIA_TYPES.get(mime_type)
    if media_type is None:
        return None
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": media_type,
            "data": base64.standard_b64encode(data).decode("ascii"),
        },
    }
