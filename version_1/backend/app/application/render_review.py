"""Instrucciones para revisar una imagen referencial y para corregirla en un nuevo intento.

Las plantillas viven en ``prompts/render_review.txt`` (lo que Claude revisa) y
``prompts/room_render_correction.txt`` (lo que se agrega al prompt de Gemini cuando la
revisión encuentra contradicciones). Se releen en cada uso, así que se pueden afinar sin tocar
código.
"""

from pathlib import Path

from app.application.brief_proposal import camera_orientation
from app.application.room_brief import brief_text, forbidden_text, meters
from app.domain.renders import RenderJob, RenderReview
from app.domain.scenes import RoomScene

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
REVIEW_PROMPT_FILE = PROMPTS_DIR / "render_review.txt"
CORRECTION_PROMPT_FILE = PROMPTS_DIR / "room_render_correction.txt"
NOTHING_FORBIDDEN_TEXT = "- La ficha no indica nada más."


def review_prompt(job: RenderJob, scene: RoomScene) -> str:
    """Arma las instrucciones para que Claude revise la imagen de un ambiente.

    Args:
        job: trabajo del render, con el nombre y las medidas del ambiente.
        scene: escena validada del ambiente (ficha y cámara).

    Returns:
        El texto del prompt.

    Raises:
        OSError: si no se puede leer la plantilla del prompt.
    """
    return REVIEW_PROMPT_FILE.read_text(encoding="utf-8").format(
        typology_name=job.typology_name,
        room_name=job.room_name,
        width=meters(job.width),
        length=meters(job.length),
        area=meters(job.area),
        brief=brief_text(scene.brief),
        forbidden=forbidden_text(scene.brief) or NOTHING_FORBIDDEN_TEXT,
        **camera_orientation(scene.camera),
    )


def corrected_prompt(prompt: str, review: RenderReview) -> str:
    """Agrega al prompt de la imagen las correcciones que pidió la revisión.

    Args:
        prompt: prompt original de la imagen (sin correcciones anteriores).
        review: revisión con contradicciones del intento anterior.

    Returns:
        El prompt para el nuevo intento.

    Raises:
        OSError: si no se puede leer la plantilla de la corrección.
    """
    return CORRECTION_PROMPT_FILE.read_text(encoding="utf-8").format(
        prompt=prompt.rstrip(),
        issues="\n".join(f"- {issue}" for issue in review.issues),
        correction=review.correction,
    )
