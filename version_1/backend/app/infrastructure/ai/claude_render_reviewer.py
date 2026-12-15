"""Claude revisa una imagen generada comparándola con la planta marcada y la ficha."""

from pydantic import BaseModel, Field

from app.domain.errors import RenderReviewFailed
from app.domain.renders import GeneratedImage, PlanReferences, RenderReview
from app.infrastructure.ai.claude_vision import PNG_MEDIA_TYPE, ClaudeVision

MIN_SCORE = 0
MAX_SCORE = 100


class ReviewOutput(BaseModel):
    """Forma de la respuesta que se le exige a Claude: puntaje, contradicciones y corrección."""

    score: int = Field(description="Fidelidad de la foto al plano y a la ficha, de 0 a 100.")
    issues: list[str] = Field(
        description="Una frase por contradicción con el plano o la ficha; vacía si no hay."
    )
    correction: str = Field(
        description="Instrucciones para el generador que corrigen las contradicciones."
    )


class ClaudeRenderReviewer:
    """Le pide a Claude que compare la imagen generada con la planta y la ficha."""

    def __init__(self, api_key: str, model_name: str) -> None:
        """Crea el revisor.

        Args:
            api_key: clave de Anthropic.
            model_name: modelo de Claude (verifícalo en la documentación vigente).
        """
        self._vision = ClaudeVision(api_key, model_name)

    def review(
        self, prompt: str, references: PlanReferences, image: GeneratedImage
    ) -> RenderReview:
        """Revisa la imagen.

        Args:
            prompt: instrucciones con los datos del ambiente, su ficha y su orientación.
            references: planta marcada y ampliación con la cámara.
            image: imagen generada que se revisa.

        Returns:
            La revisión; el puntaje se acota entre 0 y 100 y se quitan las frases vacías.

        Raises:
            RenderReviewFailed: si Claude falla, declina el pedido o no devuelve una revisión.
        """
        images = [
            (references.marked_plan, PNG_MEDIA_TYPE),
            (references.camera_view, PNG_MEDIA_TYPE),
            (image.data, image.mime_type),
        ]
        output = self._vision.ask(prompt, images, ReviewOutput)
        if output is None:
            raise RenderReviewFailed
        issues = tuple(issue.strip() for issue in output.issues if issue.strip())
        return RenderReview(
            score=min(max(output.score, MIN_SCORE), MAX_SCORE),
            issues=issues,
            correction=output.correction.strip() if issues else "",
        )
