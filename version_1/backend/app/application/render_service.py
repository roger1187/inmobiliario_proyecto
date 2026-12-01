"""Servicio que genera la imagen realista de cada ambiente con un generador de imágenes.

El prompt vive en ``prompts/room_render.txt`` y se relee en cada generación, así que se puede
afinar sin tocar código. Marcadores disponibles: ``{typology_name}``, ``{room_name}``,
``{width}``, ``{length}`` y ``{area}``.
"""

import logging
from pathlib import Path

from app.application.image_budget import BUDGET_MESSAGE, ImageBudget
from app.domain.enums import RenderStatus
from app.domain.errors import DomainError
from app.domain.renders import RenderJob
from app.domain.repositories import ImageGenerator, RenderFiles, RenderRepository

PROMPT_FILE = Path(__file__).parent / "prompts" / "room_render.txt"
DEFAULT_RENDER_NAME = "Referencial"
FILE_ERROR_MESSAGE = "No se pudo leer el plano o guardar la imagen. Revisa los logs del servidor."
UNEXPECTED_ERROR_MESSAGE = "Error inesperado al generar la imagen. Revisa los logs del servidor."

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
        """Deja pendiente el render referencial de cada ambiente visualizable que no lo tiene.

        Args:
            typology_code: tipología a revisar; ``None`` revisa todas.

        Returns:
            Los identificadores de los renders que quedaron pendientes.
        """
        return self._renders.queue_missing(typology_code, DEFAULT_RENDER_NAME)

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
        if self._budget.reached():
            self._renders.mark_failed(render_id, BUDGET_MESSAGE)
            return
        try:
            prompt = _build_prompt(job)
            image = self._generator.generate(prompt, self._files.read_plan(job.plan))
            path = self._files.save_render(
                f"{job.typology_code}-{job.room_code}-{render_id}", image
            )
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


def _build_prompt(job: RenderJob) -> str:
    return PROMPT_FILE.read_text(encoding="utf-8").format(
        typology_name=job.typology_name,
        room_name=job.room_name,
        width=_meters(job.width),
        length=_meters(job.length),
        area=_meters(job.area),
    )


def _meters(value: float) -> str:
    """Formatea una medida con coma decimal (``3.4`` → ``3,4``)."""
    return f"{value:g}".replace(".", ",")
