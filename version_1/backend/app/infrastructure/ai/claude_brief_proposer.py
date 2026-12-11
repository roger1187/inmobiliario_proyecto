"""Claude propone la ficha de un ambiente mirando su planta marcada.

Se usa salida estructurada (la respuesta llega validada contra :class:`BriefOutput`) y, si el
modelo principal declina el pedido, la API lo reintenta en un modelo de respaldo.
"""

import base64
import logging
from collections.abc import Sequence
from typing import Final

import anthropic
from anthropic.types.beta import BetaContentBlockParam, BetaImageBlockParam
from pydantic import BaseModel, Field, ValidationError

from app.domain.errors import BriefProposalFailed
from app.domain.scenes import RoomBrief

REQUEST_TIMEOUT_S = 180.0
MAX_RETRIES = 1
MAX_TOKENS = 16000
EFFORT: Final = "high"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODE: Final = "default"
REFUSAL_STOP_REASON = "refusal"
PNG_MEDIA_TYPE: Final = "image/png"

logger = logging.getLogger(__name__)


class BriefOutput(BaseModel):
    """Forma de la respuesta que se le exige a Claude: una ficha con sus seis partes."""

    camera: str = Field(description="Desde dónde se toma la foto y hacia qué mira.")
    foreground: str = Field(description="Lo que queda cerca de la cámara; vacío si nada.")
    left_wall: str = Field(description="Lo que se ve en el lado izquierdo de la foto.")
    right_wall: str = Field(description="Lo que se ve en el lado derecho de la foto.")
    background: str = Field(description="Lo que se ve al fondo, frente a la cámara.")
    forbidden: str = Field(description="Lo que el plano no tiene y no debe aparecer.")


class ClaudeBriefProposer:
    """Le pide a Claude la ficha del ambiente a partir de las imágenes de la planta."""

    def __init__(self, api_key: str, model_name: str) -> None:
        """Crea el proponente.

        Args:
            api_key: clave de Anthropic.
            model_name: modelo de Claude (verifícalo en la documentación vigente).
        """
        self._client = anthropic.Anthropic(
            api_key=api_key, timeout=REQUEST_TIMEOUT_S, max_retries=MAX_RETRIES
        )
        self._model = model_name

    def propose(self, prompt: str, images: Sequence[bytes]) -> RoomBrief:
        """Pide la ficha del ambiente.

        Args:
            prompt: instrucciones con los datos del ambiente y la dirección de la cámara.
            images: imágenes PNG de la planta marcada, en el orden que describe el prompt.

        Returns:
            La ficha propuesta.

        Raises:
            BriefProposalFailed: si Claude falla, declina el pedido o no devuelve una ficha.
        """
        content: list[BetaContentBlockParam] = [_image_block(png) for png in images]
        content.append({"type": "text", "text": prompt})
        try:
            response = self._client.beta.messages.parse(
                model=self._model,
                max_tokens=MAX_TOKENS,
                betas=[FALLBACK_BETA],
                fallbacks=FALLBACK_MODE,
                thinking={"type": "adaptive"},
                output_config={"effort": EFFORT},
                output_format=BriefOutput,
                messages=[{"role": "user", "content": content}],
            )
        except (anthropic.AnthropicError, ValidationError) as error:
            logger.warning("Claude no pudo proponer la ficha (%s).", type(error).__name__)
            raise BriefProposalFailed from error
        output = response.parsed_output
        if response.stop_reason == REFUSAL_STOP_REASON or output is None:
            logger.warning("Claude no devolvió una ficha (stop_reason=%s).", response.stop_reason)
            raise BriefProposalFailed
        return RoomBrief(**output.model_dump())


def _image_block(png: bytes) -> BetaImageBlockParam:
    """Bloque de imagen PNG para el mensaje de Claude."""
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": PNG_MEDIA_TYPE,
            "data": base64.standard_b64encode(png).decode("ascii"),
        },
    }
