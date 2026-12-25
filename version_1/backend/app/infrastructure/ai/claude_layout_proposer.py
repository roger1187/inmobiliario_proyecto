"""Claude ubica los ambientes sobre la planta y elige la cámara de cada uno."""

from collections.abc import Sequence

from pydantic import BaseModel, Field

from app.domain.errors import LayoutProposalFailed
from app.domain.scenes import Camera, Point, RoomLayout
from app.infrastructure.ai.claude_vision import PNG_MEDIA_TYPE, ClaudeVision


class PointOutput(BaseModel):
    """Esquina del contorno, normalizada entre 0 y 1 sobre la planta."""

    x: float = Field(description="Posición horizontal: 0 es el borde izquierdo, 1 el derecho.")
    y: float = Field(description="Posición vertical: 0 es el borde superior, 1 el inferior.")


class RoomLayoutOutput(BaseModel):
    """Contorno y cámara de un ambiente."""

    code: str = Field(description="Código del ambiente tal como figura en la lista.")
    outline: list[PointOutput] = Field(description="Esquinas del contorno, en orden.")
    camera_x: float = Field(description="Posición horizontal de la cámara, entre 0 y 1.")
    camera_y: float = Field(description="Posición vertical de la cámara, entre 0 y 1.")
    camera_angle: float = Field(description="Dirección de la mirada en grados, 0 es hacia arriba.")


class LayoutOutput(BaseModel):
    """Forma de la respuesta que se le exige a Claude: un contorno y una cámara por ambiente."""

    rooms: list[RoomLayoutOutput]


class ClaudeLayoutProposer:
    """Le pide a Claude la ubicación de los ambientes a partir de la planta con cuadrícula."""

    def __init__(self, api_key: str, model_name: str) -> None:
        """Crea el proponente.

        Args:
            api_key: clave de Anthropic.
            model_name: modelo de Claude (verifícalo en la documentación vigente).
        """
        self._vision = ClaudeVision(api_key, model_name)

    def propose(self, prompt: str, images: Sequence[bytes]) -> dict[str, RoomLayout]:
        """Pide el contorno y la cámara de cada ambiente.

        Args:
            prompt: instrucciones con los ambientes y sus medidas.
            images: la planta con su cuadrícula, en PNG.

        Returns:
            El contorno y la cámara de cada ambiente, por código de ambiente.

        Raises:
            LayoutProposalFailed: si Claude falla, declina el pedido o no devuelve ambientes.
        """
        output = self._vision.ask(prompt, [(png, PNG_MEDIA_TYPE) for png in images], LayoutOutput)
        if output is None or not output.rooms:
            raise LayoutProposalFailed
        return {
            room.code: RoomLayout(
                outline=tuple(Point(p.x, p.y) for p in room.outline),
                camera=Camera(Point(room.camera_x, room.camera_y), room.camera_angle % 360.0),
            )
            for room in output.rooms
        }
