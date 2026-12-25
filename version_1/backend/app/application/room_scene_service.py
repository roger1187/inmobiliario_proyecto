"""Servicio con el que un administrador prepara la escena de un ambiente.

La escena es el contorno del ambiente y la posición de la cámara sobre su planta, más la ficha
que describe lo que se ve. Claude puede proponer la ficha a partir de la planta marcada. Al
validar la escena se pide la imagen referencial del ambiente (o se regenera, si ya tenía una).
Junto a cada escena se puede consultar la revisión de Claude de esa imagen.
"""

from dataclasses import asdict
from typing import Protocol

from app.application.audit_log_service import AuditLogService
from app.application.brief_proposal import proposal_prompt
from app.domain.catalog import Plan
from app.domain.enums import AuditAction, SceneStatus
from app.domain.errors import InvalidSceneInput, NotAuthorized, RoomNotFound
from app.domain.renders import PlanReferences, ReviewSummary
from app.domain.repositories import BriefProposer, RoomSceneRepository
from app.domain.scenes import Camera, Point, RoomBrief, RoomScene, SceneRoom
from app.domain.users import User

MIN_OUTLINE_POINTS = 3
MAX_OUTLINE_POINTS = 24
MIN_OUTLINE_AREA = 0.0005  # fracción del plano; evita contornos sin superficie
FULL_TURN_DEG = 360.0
MAX_BRIEF_FIELD_LENGTH = 600
REQUIRED_BRIEF_FIELDS = {
    "camera": "cámara",
    "left_wall": "pared izquierda",
    "right_wall": "pared derecha",
    "background": "fondo",
}
AUDIT_ENTITY = "room"
EMPTY_BRIEF = RoomBrief("", "", "", "", "", "")


def rooms_without_scene(scenes: RoomSceneRepository, typology_code: str) -> list[str]:
    """Códigos de los ambientes que se visualizan y todavía no tienen escena, en orden.

    Args:
        scenes: almacenamiento de las escenas.
        typology_code: código de la tipología.

    Returns:
        Los ambientes con tipo que aún no tienen escena (ni armada a mano ni automática).
    """
    existing = scenes.list_for_typology(typology_code)
    return [code for code in scenes.list_rooms(typology_code) if code not in existing]


class BaseRenders(Protocol):
    """Imagen referencial de los ambientes: se deja pendiente y se consulta su revisión."""

    def queue_base(self, room_id: int) -> int:
        """Deja pendiente la referencial para crearla o regenerarla.

        Args:
            room_id: identificador del ambiente.

        Returns:
            El identificador del render pendiente.
        """
        ...

    def base_reviews(self, typology_code: str) -> dict[str, ReviewSummary]:
        """Devuelve la revisión de la referencial de cada ambiente de una tipología.

        Args:
            typology_code: código de la tipología.

        Returns:
            La revisión por código de ambiente; los ambientes sin revisión no aparecen.
        """
        ...


class PlanMarker(Protocol):
    """Dibuja el ambiente y la cámara sobre la planta."""

    def plan_references(self, plan: Plan, scene: RoomScene) -> PlanReferences:
        """Marca el contorno y la cámara de la escena sobre la planta.

        Args:
            plan: planta con su imagen y su recorte.
            scene: escena con el contorno y la cámara.

        Returns:
            La planta marcada y la ampliación con la cámara, en PNG.
        """
        ...


class RoomSceneService:
    """Valida y guarda la escena de cada ambiente, y pide a Claude que proponga su ficha."""

    def __init__(
        self,
        scenes: RoomSceneRepository,
        renders: BaseRenders,
        audit: AuditLogService,
        plans: PlanMarker,
        proposer: BriefProposer,
    ) -> None:
        """Crea el servicio.

        Args:
            scenes: almacenamiento de las escenas.
            renders: imagen referencial de los ambientes (cola y revisiones).
            audit: bitácora de cambios.
            plans: dibuja la escena sobre la planta.
            proposer: propone la ficha a partir de la planta marcada.
        """
        self._scenes = scenes
        self._renders = renders
        self._audit = audit
        self._plans = plans
        self._proposer = proposer

    def list_for_typology(self, typology_code: str) -> dict[str, RoomScene]:
        """Devuelve las escenas de los ambientes de una tipología.

        Args:
            typology_code: código de la tipología.

        Returns:
            La escena de cada ambiente que la tiene, por código de ambiente.
        """
        return self._scenes.list_for_typology(typology_code)

    def reviews_for_typology(self, typology_code: str) -> dict[str, ReviewSummary]:
        """Devuelve la revisión de Claude de la imagen referencial de cada ambiente.

        Args:
            typology_code: código de la tipología.

        Returns:
            La revisión por código de ambiente; los ambientes sin revisión no aparecen.
        """
        return self._renders.base_reviews(typology_code)

    def save(
        self,
        user: User,
        session_id: int,
        location: tuple[str, str],
        draft: tuple[tuple[Point, ...], Camera, RoomBrief],
        *,
        validate: bool,
    ) -> int | None:
        """Guarda la escena de un ambiente; si se valida, pide su imagen referencial.

        Args:
            user: usuario con sesión; debe ser administrador.
            session_id: sesión del usuario, para la bitácora.
            location: código de la tipología y código del ambiente.
            draft: contorno, cámara y ficha.
            validate: ``True`` para validarla y generar la imagen; ``False`` para dejarla como
                borrador.

        Returns:
            El identificador del render que quedó pendiente, o ``None`` si es un borrador.

        Raises:
            NotAuthorized: si el usuario no es administrador.
            RoomNotFound: si el ambiente no existe o no se visualiza.
            InvalidSceneInput: si el contorno, la cámara o la ficha no son válidos.
            RenderRequestInProgress: si la imagen referencial ya se está generando.
        """
        room = self._admin_room(user, location)
        outline, camera, brief = draft
        status = SceneStatus.VALIDATED if validate else SceneStatus.DRAFT
        scene = RoomScene(outline, camera, brief, status)
        check_scene(scene)
        self._scenes.save(room.room_id, scene, user.id if validate else None)
        render_id = self._renders.queue_base(room.room_id) if validate else None
        self._audit.record(
            AuditAction.ROOM_SCENE_SAVED,
            user_id=user.id,
            session_id=session_id,
            entity=AUDIT_ENTITY,
            entity_id="/".join(location),
            detail={"validated": validate, "render_id": render_id},
        )
        return render_id

    def propose_brief(
        self, user: User, location: tuple[str, str], outline: tuple[Point, ...], camera: Camera
    ) -> RoomBrief:
        """Pide a Claude la ficha del ambiente a partir del contorno y la cámara marcados.

        No guarda nada: el administrador revisa la propuesta antes de guardar la escena.

        Args:
            user: usuario con sesión; debe ser administrador.
            location: código de la tipología y código del ambiente.
            outline: esquinas del contorno del ambiente.
            camera: posición y dirección de la cámara.

        Returns:
            La ficha propuesta, con cada parte recortada al largo máximo.

        Raises:
            NotAuthorized: si el usuario no es administrador.
            RoomNotFound: si el ambiente no existe o no se visualiza.
            InvalidSceneInput: si el contorno o la cámara no son válidos.
            BriefProposalUnavailable: si Claude no está configurado.
            BriefProposalFailed: si Claude no devuelve una ficha utilizable.
        """
        room = self._admin_room(user, location)
        scene = RoomScene(outline, camera, EMPTY_BRIEF, SceneStatus.DRAFT)
        _check_outline(outline)
        _check_camera(camera, outline)
        references = self._plans.plan_references(room.plan, scene)
        prompt = proposal_prompt(room, camera, MAX_BRIEF_FIELD_LENGTH)
        brief = self._proposer.propose(prompt, [references.marked_plan, references.camera_view])
        return RoomBrief(
            **{key: value.strip()[:MAX_BRIEF_FIELD_LENGTH] for key, value in asdict(brief).items()}
        )

    def _admin_room(self, user: User, location: tuple[str, str]) -> SceneRoom:
        """Comprueba que el usuario sea administrador y busca el ambiente.

        Raises:
            NotAuthorized: si el usuario no es administrador.
            RoomNotFound: si el ambiente no existe o no se visualiza.
        """
        if not user.is_admin:
            raise NotAuthorized
        room = self._scenes.find_room(*location)
        if room is None:
            raise RoomNotFound
        return room


def check_scene(scene: RoomScene) -> None:
    """Valida el contorno, la cámara y la ficha.

    Args:
        scene: escena a validar; si está validada, la ficha debe estar completa.

    Raises:
        InvalidSceneInput: con el primer problema encontrado.
    """
    _check_outline(scene.outline)
    _check_camera(scene.camera, scene.outline)
    _check_brief(scene.brief, required=scene.is_validated)


def _check_outline(outline: tuple[Point, ...]) -> None:
    if not MIN_OUTLINE_POINTS <= len(outline) <= MAX_OUTLINE_POINTS:
        raise InvalidSceneInput(
            f"El contorno debe tener entre {MIN_OUTLINE_POINTS} y {MAX_OUTLINE_POINTS} esquinas."
        )
    if not all(_inside_plan(point) for point in outline):
        raise InvalidSceneInput("Todas las esquinas del contorno deben estar dentro del plano.")
    if _area(outline) < MIN_OUTLINE_AREA:
        raise InvalidSceneInput("El contorno es demasiado pequeño. Marca el ambiente completo.")


def _check_camera(camera: Camera, outline: tuple[Point, ...]) -> None:
    if not 0 <= camera.angle < FULL_TURN_DEG:
        raise InvalidSceneInput("La dirección de la cámara debe estar entre 0 y 360 grados.")
    if not inside_polygon(camera.position, outline):
        raise InvalidSceneInput("La cámara debe estar dentro del contorno del ambiente.")


def _check_brief(brief: RoomBrief, *, required: bool) -> None:
    parts = asdict(brief)
    if any(len(value) > MAX_BRIEF_FIELD_LENGTH for value in parts.values()):
        raise InvalidSceneInput(
            f"Cada parte de la ficha puede tener hasta {MAX_BRIEF_FIELD_LENGTH} caracteres."
        )
    if not required:
        return
    missing = [label for field, label in REQUIRED_BRIEF_FIELDS.items() if not parts[field].strip()]
    if missing:
        raise InvalidSceneInput(f"Para validar, completa en la ficha: {', '.join(missing)}.")


def _inside_plan(point: Point) -> bool:
    return 0 <= point.x <= 1 and 0 <= point.y <= 1


def _area(outline: tuple[Point, ...]) -> float:
    """Área del polígono (fórmula del área de Gauss), en fracción del plano."""
    pairs = zip(outline, outline[1:] + outline[:1], strict=True)
    return abs(sum(a.x * b.y - b.x * a.y for a, b in pairs)) / 2


def inside_polygon(point: Point, outline: tuple[Point, ...]) -> bool:
    """Indica si el punto cae dentro del polígono (se cuenta cuántos lados cruza un rayo).

    Args:
        point: punto a ubicar.
        outline: esquinas del polígono, en orden.

    Returns:
        ``True`` si el punto está dentro.
    """
    inside = False
    for a, b in zip(outline, outline[1:] + outline[:1], strict=True):
        if (a.y > point.y) != (b.y > point.y):
            crossing_x = a.x + (point.y - a.y) * (b.x - a.x) / (b.y - a.y)
            if point.x < crossing_x:
                inside = not inside
    return inside
