"""Preparación automática de las escenas de una tipología recién cargada.

Hasta ahora un administrador marcaba a mano, en cada ambiente, el contorno y la cámara. Aquí lo
hace Claude: ve la planta con una cuadrícula de coordenadas, propone el contorno y la cámara de
cada ambiente y luego su ficha (con las mismas instrucciones que el botón «Proponer ficha»). La
escena queda validada y se pide la imagen referencial. Si algo falla en un ambiente, ese ambiente
queda sin escena para prepararlo a mano; los demás siguen.
"""

import logging
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import asdict, replace
from pathlib import Path
from typing import Protocol

from app.application.audit_log_service import AuditLogService
from app.application.brief_proposal import proposal_prompt
from app.application.room_scene_service import (
    AUDIT_ENTITY,
    EMPTY_BRIEF,
    MAX_BRIEF_FIELD_LENGTH,
    BaseRenders,
    PlanMarker,
    check_scene,
    inside_polygon,
    rooms_without_scene,
)
from app.domain.catalog import Plan
from app.domain.enums import AuditAction, SceneStatus
from app.domain.errors import InvalidSceneInput, LayoutProposalFailed
from app.domain.repositories import BriefProposer, LayoutProposer, RoomSceneRepository
from app.domain.scenes import Camera, Point, RoomLayout, RoomScene, SceneRoom

PROMPT_FILE = Path(__file__).resolve().parent / "prompts" / "room_layout_proposal.txt"
CAMERA_PULL_STEPS = 20
LOGGER = logging.getLogger(__name__)


class GridPlans(PlanMarker, Protocol):
    """Planta marcada y, además, planta con cuadrícula de coordenadas."""

    def plan_grid(self, plan: Plan) -> bytes:
        """Devuelve la planta recortada con una cuadrícula de coordenadas de 0 a 1.

        Args:
            plan: planta con su imagen y su recorte.

        Returns:
            La planta con la cuadrícula, en PNG.
        """
        ...


class SceneAutoPreparer:
    """Ubica los ambientes, propone sus fichas y deja las escenas validadas."""

    def __init__(
        self,
        scenes: RoomSceneRepository,
        renders: BaseRenders,
        audit: AuditLogService,
        plans: GridPlans,
        layouts: LayoutProposer,
        briefs: BriefProposer,
    ) -> None:
        """Crea el servicio.

        Args:
            scenes: almacenamiento de las escenas.
            renders: imagen referencial de los ambientes (cola de generación).
            audit: bitácora de cambios.
            plans: dibuja la cuadrícula y la escena sobre la planta.
            layouts: ubica los ambientes y elige las cámaras.
            briefs: propone la ficha de cada ambiente.
        """
        self._scenes = scenes
        self._renders = renders
        self._audit = audit
        self._plans = plans
        self._layouts = layouts
        self._briefs = briefs

    def room_codes(self, typology_code: str) -> list[str]:
        """Devuelve los códigos de los ambientes que se visualizan y aún no tienen escena.

        Los que ya tienen escena (por ejemplo, armada a mano) no se tocan ni se vuelven a pagar.

        Args:
            typology_code: código de la tipología.

        Returns:
            Los códigos de los ambientes con tipo y sin escena, en orden.
        """
        return rooms_without_scene(self._scenes, typology_code)

    def propose_layouts(
        self, typology_code: str, known: Mapping[str, RoomLayout]
    ) -> dict[str, RoomLayout]:
        """Completa con Claude el contorno y la cámara de los ambientes que no los traen.

        Los ambientes cuya ubicación viene en el CSV se usan tal cual y no se le piden a Claude.
        Se hace un pedido por planta (un dúplex tiene una por nivel); si no falta ningún
        ambiente, no se hace ninguno. Si Claude falla en una planta, sus ambientes quedan sin
        ubicación.

        Args:
            typology_code: código de la tipología.
            known: ubicaciones ya conocidas (las del CSV), por código de ambiente.

        Returns:
            El contorno y la cámara de cada ambiente ubicado, por código de ambiente.
        """
        pending = set(self.room_codes(typology_code))
        rooms = {
            code: room
            for code, room in self._scenes.list_rooms(typology_code).items()
            if code in pending
        }
        found = {code: layout for code, layout in known.items() if code in rooms}
        by_plan: dict[Plan, dict[str, SceneRoom]] = defaultdict(dict)
        for code, room in rooms.items():
            if code not in found:
                by_plan[room.plan][code] = room
        for plan, plan_rooms in by_plan.items():
            try:
                proposed = self._layouts.propose(_prompt(plan_rooms), [self._plans.plan_grid(plan)])
            except LayoutProposalFailed:
                LOGGER.warning(
                    "Claude no ubicó los ambientes de %s (%s).", typology_code, plan.label
                )
                continue
            found |= {code: layout for code, layout in proposed.items() if code in plan_rooms}
        return found

    def prepare_room(
        self,
        location: tuple[str, str],
        layout: RoomLayout,
        *,
        user_id: int,
        session_id: int,
    ) -> int:
        """Propone la ficha, valida la escena de un ambiente y pide su imagen referencial.

        Args:
            location: código de la tipología y código del ambiente.
            layout: contorno y cámara propuestos.
            user_id: usuario que cargó la tipología, para la bitácora.
            session_id: sesión de ese usuario.

        Returns:
            El identificador del render que quedó pendiente.

        Raises:
            InvalidSceneInput: si el contorno o la cámara propuestos no sirven.
            BriefProposalFailed: si Claude no devuelve una ficha utilizable.
            RoomNotFound: si el ambiente no existe o no se visualiza.
        """
        room = self._scenes.list_rooms(location[0])[location[1]]
        camera = _camera_inside(layout)
        marked = RoomScene(layout.outline, camera, EMPTY_BRIEF, SceneStatus.DRAFT)
        references = self._plans.plan_references(room.plan, marked)
        brief = self._briefs.propose(
            proposal_prompt(room, camera, MAX_BRIEF_FIELD_LENGTH),
            [references.marked_plan, references.camera_view],
        )
        brief = replace(
            brief, **{k: v.strip()[:MAX_BRIEF_FIELD_LENGTH] for k, v in asdict(brief).items()}
        )
        scene = RoomScene(layout.outline, camera, brief, SceneStatus.VALIDATED)
        check_scene(scene)
        self._scenes.save(room.room_id, scene, user_id)
        render_id = self._renders.queue_base(room.room_id)
        self._audit.record(
            AuditAction.ROOM_SCENE_SAVED,
            user_id=user_id,
            session_id=session_id,
            entity=AUDIT_ENTITY,
            entity_id="/".join(location),
            detail={"validated": True, "render_id": render_id, "automatic": True},
        )
        return render_id


def _prompt(rooms: dict[str, SceneRoom]) -> str:
    """Arma las instrucciones para ubicar los ambientes de una planta."""
    template = PROMPT_FILE.read_text(encoding="utf-8")
    lines = "\n".join(
        f"- {code}: {room.room_name}, {room.width} m × {room.length} m ({room.area} m²)"
        for code, room in rooms.items()
    )
    first = next(iter(rooms.values()))
    return template.format(typology_name=first.typology_name, rooms=lines)


def _camera_inside(layout: RoomLayout) -> Camera:
    """Devuelve la cámara propuesta; si cae fuera del contorno, la acerca al centro.

    Raises:
        InvalidSceneInput: si ni acercándola al centro queda dentro del contorno.
    """
    camera = layout.camera
    if inside_polygon(camera.position, layout.outline):
        return camera
    count = len(layout.outline)
    center = Point(
        sum(p.x for p in layout.outline) / count, sum(p.y for p in layout.outline) / count
    )
    for step in range(1, CAMERA_PULL_STEPS + 1):
        weight = step / CAMERA_PULL_STEPS
        moved = Point(
            camera.position.x + (center.x - camera.position.x) * weight,
            camera.position.y + (center.y - camera.position.y) * weight,
        )
        if inside_polygon(moved, layout.outline):
            return Camera(moved, camera.angle)
    raise InvalidSceneInput("La cámara propuesta no cae dentro del contorno.")
