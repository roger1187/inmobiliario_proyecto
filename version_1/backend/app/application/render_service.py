"""Servicio que genera la imagen referencial de cada ambiente con un generador de imágenes.

Solo se generan los ambientes con la escena validada: al generador se le envían la planta con
el ambiente marcado, la ampliación con la cámara y la ficha del ambiente.

Si hay revisor (``CLAUDE_REVIEW_ENABLED``), Claude compara cada imagen con el plano y la ficha.
Si encuentra contradicciones, la imagen se vuelve a generar con sus correcciones, hasta
``CLAUDE_REVIEW_MAX_ATTEMPTS`` imágenes o hasta el tope diario, y se guarda la mejor.

El prompt vive en ``prompts/room_render.txt`` y se relee en cada generación, así que se puede
afinar sin tocar código. Marcadores disponibles: ``{typology_name}``, ``{room_name}``,
``{width}``, ``{length}``, ``{area}``, ``{brief}`` y ``{forbidden}``.
"""

import logging
import secrets
from dataclasses import dataclass
from pathlib import Path

from app.application.image_budget import BUDGET_MESSAGE, ImageBudget
from app.application.render_review import corrected_prompt, review_prompt
from app.application.room_brief import brief_text, forbidden_text, meters
from app.domain.enums import RenderStatus
from app.domain.errors import DomainError, RenderReviewFailed
from app.domain.renders import (
    GeneratedImage,
    PlanReferences,
    RenderJob,
    RenderReview,
    ReviewSummary,
)
from app.domain.repositories import ImageGenerator, RenderFiles, RenderRepository, RenderReviewer
from app.domain.scenes import RoomScene

PROMPT_FILE = Path(__file__).parent / "prompts" / "room_render.txt"
DEFAULT_RENDER_NAME = "Referencial"
FILE_ERROR_MESSAGE = "No se pudo leer el plano o guardar la imagen. Revisa los logs del servidor."
UNEXPECTED_ERROR_MESSAGE = "Error inesperado al generar la imagen. Revisa los logs del servidor."
STEM_TOKEN_BYTES = 4  # sufijo aleatorio: al regenerar, la URL cambia y no se ve la imagen en caché
SCENE_MISSING_MESSAGE = (
    "Prepara el ambiente (contorno, cámara y ficha) y valídalo antes de generar su imagen."
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class _Attempt:
    """Una imagen generada, el prompt con que se pidió y su revisión (``None`` si no hubo)."""

    image: GeneratedImage
    prompt: str
    review: RenderReview | None


class RenderService:
    """Crea los renders pendientes de los ambientes y los completa uno por uno."""

    def __init__(
        self,
        renders: RenderRepository,
        generator: ImageGenerator,
        files: RenderFiles,
        budget: ImageBudget,
        reviewer: RenderReviewer | None = None,
        max_attempts: int = 1,
    ) -> None:
        """Crea el servicio.

        Args:
            renders: almacenamiento de los renders.
            generator: quien genera las imágenes (Gemini o el de relleno).
            files: lectura de las plantas y escritura de las imágenes.
            budget: tope diario de gasto; al alcanzarlo, los renders fallan con aviso.
            reviewer: quien revisa cada imagen contra el plano; ``None`` para no revisar.
            max_attempts: cuántas imágenes se pueden generar por render cuando la revisión
                encuentra contradicciones (1 = solo se revisa, no se repite).
        """
        self._renders = renders
        self._generator = generator
        self._files = files
        self._budget = budget
        self._reviewer = reviewer
        self._max_attempts = max_attempts

    def queue_missing(self, typology_code: str | None = None) -> list[int]:
        """Deja pendiente el render referencial de cada ambiente preparado que no lo tiene.

        Args:
            typology_code: tipología a revisar; ``None`` revisa todas.

        Returns:
            Los identificadores de los renders que quedaron pendientes.
        """
        return self._renders.queue_missing(typology_code, DEFAULT_RENDER_NAME)

    def queue_base(self, room_id: int) -> int:
        """Deja pendiente la imagen referencial de un ambiente, para crearla o regenerarla.

        Args:
            room_id: identificador del ambiente.

        Returns:
            El identificador del render pendiente; se genera con :meth:`generate`.

        Raises:
            RenderRequestInProgress: si la referencial ya se está generando.
        """
        return self._renders.queue_base(room_id, DEFAULT_RENDER_NAME)

    def pending_ids(self, typology_code: str | None = None) -> list[int]:
        """Devuelve los renders pendientes.

        Args:
            typology_code: tipología a revisar; ``None`` revisa todas.

        Returns:
            Los identificadores de los renders pendientes.
        """
        return self._renders.pending_ids(typology_code)

    def base_reviews(self, typology_code: str) -> dict[str, ReviewSummary]:
        """Devuelve la revisión de la imagen referencial de cada ambiente de una tipología.

        Args:
            typology_code: código de la tipología.

        Returns:
            La revisión por código de ambiente; los ambientes sin revisión no aparecen.
        """
        return self._renders.base_reviews(typology_code)

    def generate(self, render_id: int) -> None:
        """Genera y guarda la imagen de un render pendiente; si falla, lo marca como fallido.

        Args:
            render_id: identificador del render. Si no existe o no está pendiente, no hace nada.
        """
        job = self._renders.get_job(render_id)
        if job is None or job.status is not RenderStatus.PENDING:
            return
        scene = job.scene
        if scene is None or not scene.is_validated:
            self._renders.mark_failed(render_id, SCENE_MISSING_MESSAGE)
            return
        if self._budget.reached():
            self._renders.mark_failed(render_id, BUDGET_MESSAGE)
            return
        try:
            references = self._files.plan_references(job.plan, scene)
            best, attempts = self._best_attempt(job, scene, references)
            stem = f"{job.typology_code}-{job.room_code}-{render_id}"
            token = secrets.token_hex(STEM_TOKEN_BYTES)
            path = self._files.save_render(f"{stem}-{token}", best.image)
        except DomainError as error:
            self._renders.mark_failed(render_id, error.message)
        except OSError:
            logger.exception("No se pudo leer el plano o guardar el render %s", render_id)
            self._renders.mark_failed(render_id, FILE_ERROR_MESSAGE)
        else:
            self._renders.mark_ready(
                render_id,
                path,
                best.prompt,
                self._generator.model_name,
                review=best.review,
                attempts=attempts,
            )

    def fail_unexpected(self, render_id: int) -> None:
        """Marca un render como fallido por un error que no se esperaba.

        Args:
            render_id: identificador del render.
        """
        self._renders.mark_failed(render_id, UNEXPECTED_ERROR_MESSAGE)

    def _best_attempt(
        self, job: RenderJob, scene: RoomScene, references: PlanReferences
    ) -> tuple[_Attempt, int]:
        """Genera y revisa imágenes; devuelve la mejor y cuántas se generaron.

        Se detiene cuando una no tiene contradicciones o cuando se agotan los intentos.
        """
        prompt = _build_prompt(job, scene)
        last = self._attempt(prompt, job, scene, references)
        best, made = last, 1
        while last.review is not None and self._may_retry(last.review, made):
            try:
                last = self._attempt(corrected_prompt(prompt, last.review), job, scene, references)
            except DomainError as error:  # p. ej., Gemini sin cuota: se queda la mejor que hay
                logger.warning("Reintento del render %s fallido: %s", job.render_id, error.code)
                break
            made += 1
            if _is_better(last, best):
                best = last
        return best, made

    def _may_retry(self, review: RenderReview, made: int) -> bool:
        """Indica si conviene otro intento.

        Sí, si la revisión encontró contradicciones, quedan intentos y el tope diario lo permite.
        """
        if review.approved or made >= self._max_attempts:
            return False
        return not self._budget.reached(unsaved_images=made)

    def _attempt(
        self, prompt: str, job: RenderJob, scene: RoomScene, references: PlanReferences
    ) -> _Attempt:
        """Genera una imagen y la revisa (si hay revisor)."""
        image = self._generator.generate(prompt, [references.marked_plan, references.camera_view])
        return _Attempt(image, prompt, self._review(job, scene, references, image))

    def _review(
        self, job: RenderJob, scene: RoomScene, references: PlanReferences, image: GeneratedImage
    ) -> RenderReview | None:
        """Revisión de la imagen; ``None`` si no hay revisor o si la revisión falló."""
        if self._reviewer is None:
            return None
        try:
            return self._reviewer.review(review_prompt(job, scene), references, image)
        except RenderReviewFailed:
            logger.warning("La imagen del render %s se guarda sin revisión.", job.render_id)
            return None


def _is_better(candidate: _Attempt, best: _Attempt) -> bool:
    """Indica si una imagen revisada es mejor que la mejor hasta ahora.

    Gana la que tiene menos contradicciones; con las mismas, la de más puntaje. Una sin
    revisión no reemplaza a otra.
    """
    if candidate.review is None or best.review is None:
        return False
    ranking = (-len(candidate.review.issues), candidate.review.score)
    return ranking > (-len(best.review.issues), best.review.score)


def _build_prompt(job: RenderJob, scene: RoomScene) -> str:
    return PROMPT_FILE.read_text(encoding="utf-8").format(
        typology_name=job.typology_name,
        room_name=job.room_name,
        width=meters(job.width),
        length=meters(job.length),
        area=meters(job.area),
        brief=brief_text(scene.brief),
        forbidden=forbidden_text(scene.brief),
    )
