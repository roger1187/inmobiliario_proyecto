"""Claude propone la ficha de un ambiente mirando su planta marcada."""

from collections.abc import Sequence

from pydantic import BaseModel, Field

from app.domain.errors import BriefProposalFailed
from app.domain.scenes import RoomBrief
from app.infrastructure.ai.claude_vision import PNG_MEDIA_TYPE, ClaudeVision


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
        self._vision = ClaudeVision(api_key, model_name)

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
        pngs = [(png, PNG_MEDIA_TYPE) for png in images]
        output = self._vision.ask(prompt, pngs, BriefOutput)
        if output is None:
            raise BriefProposalFailed
        return RoomBrief(**output.model_dump())
