"""Instrucciones con las que Claude propone la ficha de un ambiente.

La parte espacial difícil (qué lado del plano queda a la izquierda o a la derecha de la foto)
se calcula aquí a partir del ángulo de la cámara, para que el modelo no tenga que deducirla.
"""

from pathlib import Path

from app.domain.scenes import Camera, SceneRoom

PROMPT_FILE = Path(__file__).resolve().parent / "prompts" / "room_brief_proposal.txt"
FULL_TURN_DEG = 360.0
QUARTER_TURN_DEG = 90.0
HALF_TURN_DEG = 180.0
SECTOR_DEG = 45.0
# Direcciones del plano en sentido horario, empezando por "arriba" (ángulo 0).
PLAN_DIRECTIONS = (
    "hacia arriba del plano",
    "hacia arriba a la derecha del plano",
    "hacia la derecha del plano",
    "hacia abajo a la derecha del plano",
    "hacia abajo del plano",
    "hacia abajo a la izquierda del plano",
    "hacia la izquierda del plano",
    "hacia arriba a la izquierda del plano",
)


def proposal_prompt(room: SceneRoom, camera: Camera, max_length: int) -> str:
    """Arma las instrucciones para que Claude proponga la ficha del ambiente.

    Args:
        room: ambiente, con su nombre y medidas.
        camera: cámara marcada sobre la planta.
        max_length: largo máximo de cada parte de la ficha.

    Returns:
        El texto del prompt.

    Raises:
        OSError: si no se puede leer la plantilla del prompt.
    """
    return PROMPT_FILE.read_text(encoding="utf-8").format(
        typology_name=room.typology_name,
        room_name=room.room_name,
        width=room.width,
        length=room.length,
        area=room.area,
        max_length=max_length,
        **camera_orientation(camera),
    )


def camera_orientation(camera: Camera) -> dict[str, str]:
    """Nombra qué dirección del plano queda al frente, a cada lado y detrás de la cámara.

    Args:
        camera: cámara marcada sobre la planta.

    Returns:
        Los marcadores ``front``, ``left``, ``right`` y ``behind`` de los prompts; ``left`` y
        ``right`` son los lados izquierdo y derecho de la foto.
    """
    angle = camera.angle
    return {
        "front": plan_direction(angle),
        "left": plan_direction(angle - QUARTER_TURN_DEG),
        "right": plan_direction(angle + QUARTER_TURN_DEG),
        "behind": plan_direction(angle + HALF_TURN_DEG),
    }


def plan_direction(angle: float) -> str:
    """Nombra la dirección del plano más cercana a un ángulo.

    Args:
        angle: grados en sentido horario; 0 es hacia arriba del plano. Admite valores fuera
            de 0–360.

    Returns:
        La dirección, por ejemplo «hacia la derecha del plano».
    """
    sector = round((angle % FULL_TURN_DEG) / SECTOR_DEG) % len(PLAN_DIRECTIONS)
    return PLAN_DIRECTIONS[sector]
