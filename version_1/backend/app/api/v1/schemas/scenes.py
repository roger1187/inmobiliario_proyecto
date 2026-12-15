"""Entrada y salida de las rutas de la escena de los ambientes."""

from dataclasses import asdict
from datetime import datetime

from pydantic import BaseModel, Field

from app.application.room_scene_service import MAX_BRIEF_FIELD_LENGTH, MAX_OUTLINE_POINTS
from app.domain.renders import ReviewSummary
from app.domain.scenes import Camera, Point, RoomBrief, RoomScene

BODY_SLACK = 4  # tope de tamaño del cuerpo; los mensajes claros los da el servicio


class PointSchema(BaseModel):
    """Punto del plano, normalizado entre 0 y 1 sobre el recorte de la planta."""

    x: float
    y: float


class CameraSchema(PointSchema):
    """Posición de la cámara y dirección de la mirada (grados, 0 = hacia arriba del plano)."""

    angle: float


class BriefSchema(BaseModel):
    """Ficha del ambiente."""

    camera: str = Field(default="", max_length=MAX_BRIEF_FIELD_LENGTH * BODY_SLACK)
    foreground: str = Field(default="", max_length=MAX_BRIEF_FIELD_LENGTH * BODY_SLACK)
    left_wall: str = Field(default="", max_length=MAX_BRIEF_FIELD_LENGTH * BODY_SLACK)
    right_wall: str = Field(default="", max_length=MAX_BRIEF_FIELD_LENGTH * BODY_SLACK)
    background: str = Field(default="", max_length=MAX_BRIEF_FIELD_LENGTH * BODY_SLACK)
    forbidden: str = Field(default="", max_length=MAX_BRIEF_FIELD_LENGTH * BODY_SLACK)


class SceneGeometrySchema(BaseModel):
    """Contorno y cámara marcados sobre la planta (con ellos Claude propone la ficha)."""

    outline: list[PointSchema] = Field(max_length=MAX_OUTLINE_POINTS * BODY_SLACK)
    camera: CameraSchema

    def geometry(self) -> tuple[tuple[Point, ...], Camera]:
        """Convierte la entrada en el contorno y la cámara del dominio.

        Returns:
            El contorno y la cámara.
        """
        outline = tuple(Point(p.x, p.y) for p in self.outline)
        return outline, Camera(Point(self.camera.x, self.camera.y), self.camera.angle)


class SceneInputSchema(SceneGeometrySchema):
    """Escena que guarda un administrador.

    ``generate`` en ``True`` valida la escena y pide la imagen referencial (o la regenera);
    en ``False`` la deja como borrador.
    """

    brief: BriefSchema
    generate: bool = False

    def to_domain(self) -> tuple[tuple[Point, ...], Camera, RoomBrief]:
        """Convierte la entrada en el contorno, la cámara y la ficha del dominio.

        Returns:
            El contorno, la cámara y la ficha.
        """
        outline, camera = self.geometry()
        return outline, camera, RoomBrief(**self.brief.model_dump())


class BriefProposalSchema(BaseModel):
    """Ficha que propone Claude; todavía no está guardada."""

    brief: BriefSchema

    @classmethod
    def from_domain(cls, brief: RoomBrief) -> "BriefProposalSchema":
        """Convierte la ficha del dominio a su forma de salida.

        Args:
            brief: ficha propuesta.

        Returns:
            La propuesta lista para serializarse.
        """
        return cls(brief=BriefSchema(**asdict(brief)))


class ReviewSchema(BaseModel):
    """Revisión de Claude de la imagen referencial del ambiente."""

    score: int
    issues: list[str]
    attempts: int


class SceneSchema(BaseModel):
    """Escena guardada de un ambiente."""

    outline: list[PointSchema]
    camera: CameraSchema
    brief: BriefSchema
    status: str
    validated_at: datetime | None = None
    review: ReviewSchema | None = None  # solo si la imagen referencial lista fue revisada

    @classmethod
    def from_domain(cls, scene: RoomScene, review: ReviewSummary | None = None) -> "SceneSchema":
        """Convierte una escena del dominio a su forma de salida.

        Args:
            scene: escena del ambiente.
            review: revisión de su imagen referencial; ``None`` si no tiene.

        Returns:
            La escena lista para serializarse.
        """
        position = scene.camera.position
        return cls(
            outline=[PointSchema(x=p.x, y=p.y) for p in scene.outline],
            camera=CameraSchema(x=position.x, y=position.y, angle=scene.camera.angle),
            brief=BriefSchema(**asdict(scene.brief)),
            status=scene.status.value,
            validated_at=scene.validated_at,
            review=ReviewSchema(
                score=review.score, issues=list(review.issues), attempts=review.attempts
            )
            if review
            else None,
        )


class ScenesSchema(BaseModel):
    """Escenas de los ambientes de una tipología, por código de ambiente."""

    scenes: dict[str, SceneSchema]


class SavedSceneSchema(BaseModel):
    """Resultado de guardar una escena: la escena y, si se validó, el render pendiente."""

    scene: SceneSchema
    render_id: int | None = None
