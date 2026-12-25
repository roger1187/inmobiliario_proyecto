"""Repositorio SQL de las escenas de los ambientes (``room_scenes``)."""

from dataclasses import asdict
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.catalog import Plan
from app.domain.enums import SceneStatus
from app.domain.scenes import Camera, Point, RoomBrief, RoomScene, SceneRoom
from app.infrastructure.db.models import RoomModel, RoomSceneModel, TypologyModel

FIRST_LEVEL = 1


def to_room_scene(model: RoomSceneModel) -> RoomScene:
    """Convierte la fila de una escena en la entidad del dominio.

    Args:
        model: fila de ``room_scenes``.

    Returns:
        La escena del ambiente.
    """
    return RoomScene(
        outline=tuple(Point(p["x"], p["y"]) for p in model.outline_json),
        camera=Camera(Point(model.camera_x, model.camera_y), model.camera_angle),
        brief=RoomBrief(**model.brief_json),
        status=SceneStatus(model.status),
        validated_at=model.validated_at,
    )


def plan_of(room: RoomModel) -> Plan:
    """Elige la planta del nivel del ambiente (la primera, si el nivel no tiene planta).

    Args:
        room: fila del ambiente, con su tipología cargada.

    Returns:
        La planta en la que se ubica el ambiente.
    """
    plans = room.typology.plans
    plan = next((p for p in plans if p.level == (room.level or FIRST_LEVEL)), plans[0])
    return Plan(plan.label, plan.image_path, (plan.crop_x, plan.crop_y, plan.crop_w, plan.crop_h))


def _to_scene_room(room: RoomModel) -> SceneRoom:
    return SceneRoom(
        room_id=room.id,
        typology_name=room.typology.name,
        room_name=room.name,
        width=room.width,
        length=room.length,
        area=room.area,
        plan=plan_of(room),
    )


class SqlRoomSceneRepository:
    """Lee y guarda la escena de cada ambiente."""

    def __init__(self, session: Session) -> None:
        """Crea el repositorio.

        Args:
            session: sesión de SQLAlchemy; quien la llama confirma la transacción.
        """
        self._session = session

    def find_room(self, typology_code: str, room_code: str) -> SceneRoom | None:
        """Busca un ambiente visualizable.

        Args:
            typology_code: código de la tipología.
            room_code: código del ambiente.

        Returns:
            El ambiente con su planta, o ``None`` si no existe o no tiene tipo.
        """
        room = self._session.scalar(
            select(RoomModel)
            .join(TypologyModel)
            .where(TypologyModel.code == typology_code)
            .where(RoomModel.code == room_code)
            .where(RoomModel.kind.is_not(None))
        )
        return None if room is None else _to_scene_room(room)

    def list_rooms(self, typology_code: str) -> dict[str, SceneRoom]:
        """Devuelve los ambientes visualizables de una tipología.

        Args:
            typology_code: código de la tipología.

        Returns:
            Los ambientes con tipo, por código de ambiente y en el orden del CSV.
        """
        rooms = self._session.scalars(
            select(RoomModel)
            .join(TypologyModel)
            .where(TypologyModel.code == typology_code)
            .where(RoomModel.kind.is_not(None))
            .order_by(RoomModel.sort_order)
        )
        return {room.code: _to_scene_room(room) for room in rooms}

    def list_for_typology(self, typology_code: str) -> dict[str, RoomScene]:
        """Devuelve las escenas de los ambientes de una tipología.

        Args:
            typology_code: código de la tipología.

        Returns:
            La escena de cada ambiente que la tiene, por código de ambiente.
        """
        rows = self._session.execute(
            select(RoomModel.code, RoomSceneModel)
            .join(RoomSceneModel.room)
            .join(TypologyModel)
            .where(TypologyModel.code == typology_code)
        )
        return {code: to_room_scene(model) for code, model in rows}

    def save(self, room_id: int, scene: RoomScene, validated_by: int | None) -> None:
        """Crea o reemplaza la escena de un ambiente.

        Args:
            room_id: identificador del ambiente.
            scene: escena nueva.
            validated_by: usuario que la validó; ``None`` si queda como borrador.
        """
        model = self._session.scalar(
            select(RoomSceneModel).where(RoomSceneModel.room_id == room_id)
        )
        if model is None:
            model = RoomSceneModel(room_id=room_id)
            self._session.add(model)
        model.outline_json = [asdict(point) for point in scene.outline]
        model.camera_x = scene.camera.position.x
        model.camera_y = scene.camera.position.y
        model.camera_angle = scene.camera.angle
        model.brief_json = asdict(scene.brief)
        model.status = scene.status.value
        model.validated_by = validated_by
        model.validated_at = datetime.now(UTC) if scene.is_validated else None
        self._session.flush()
