"""Servicio que genera la imagen referencial de cada ambiente con un generador de imágenes.

Solo se generan los ambientes con la escena validada: al generador se le envían la planta con
el ambiente marcado, la ampliación con la cámara y la ficha del ambiente.

El prompt vive en ``prompts/room_render.txt`` y se relee en cada generación, así que se puede
afinar sin tocar código. Marcadores disponibles: ``{typology_name}``, ``{room_name}``,
``{width}``, ``{length}``, ``{area}``, ``{brief}`` y ``{forbidden}``.
"""

import logging
import secrets
from pathlib import Path

from app.application.image_budget import BUDGET_MESSAGE, ImageBudget
from app.application.room_brief import brief_text, forbidden_text
from app.domain.enums import RenderStatus
from app.domain.errors import DomainError
from app.domain.renders import RenderJob
from app.domain.repositories import ImageGenerator, RenderFiles, RenderRepository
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


class RenderService:
    """Crea los renders pendientes de los ambientes y los completa uno por uno."""

    def __init__(
        self,
        renders: RenderRepository,
        generator: ImageGenerator,
        files: RenderFiles,
        budget: ImageBudget,
    ) -> None:
        """Crea el servicio.

        Args:
            renders: almacenamiento de los renders.
            generator: quien genera las imágenes (Gemini o el de relleno).
            files: lectura de las plantas y escritura de las imágenes.
            budget: tope diario de gasto; al alcanzarlo, los renders fallan con aviso.
        """
        self._renders = renders
        self._generator = generator
        self._files = files
        self._budget = budget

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
            prompt = _build_prompt(job, scene)
            references = self._files.plan_references(job.plan, scene)
            image = self._generator.generate(
                prompt, [references.marked_plan, references.camera_view]
            )
            stem = f"{job.typology_code}-{job.room_code}-{render_id}"
            path = self._files.save_render(f"{stem}-{secrets.token_hex(STEM_TOKEN_BYTES)}", image)
        except DomainError as error:
            self._renders.mark_failed(render_id, error.message)
        except OSError:
            logger.exception("No se pudo leer el plano o guardar el render %s", render_id)
            self._renders.mark_failed(render_id, FILE_ERROR_MESSAGE)
        else:
            self._renders.mark_ready(render_id, path, prompt, self._generator.model_name)

    def fail_unexpected(self, render_id: int) -> None:
        """Marca un render como fallido por un error que no se esperaba.

        Args:
            render_id: identificador del render.
        """
        self._renders.mark_failed(render_id, UNEXPECTED_ERROR_MESSAGE)


def _build_prompt(job: RenderJob, scene: RoomScene) -> str:
    return PROMPT_FILE.read_text(encoding="utf-8").format(
        typology_name=job.typology_name,
        room_name=job.room_name,
        width=_meters(job.width),
        length=_meters(job.length),
        area=_meters(job.area),
        brief=brief_text(scene.brief),
        forbidden=forbidden_text(scene.brief),
    )


def _meters(value: float) -> str:
    """Formatea una medida con coma decimal (``3.4`` → ``3,4``)."""
    return f"{value:g}".replace(".", ",")
