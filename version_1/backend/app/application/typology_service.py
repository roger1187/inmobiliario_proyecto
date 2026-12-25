"""Servicio que crea una tipología a partir de un título, el plano (PDF o imagen) y el DXF."""

from app.application.audit_log_service import AuditLogService
from app.application.typology_dxf import parse_rooms_dxf
from app.domain.catalog import Plan, Room, Typology
from app.domain.enums import AuditAction, RoomKind
from app.domain.errors import CatalogNotSeeded, InvalidTypologyInput, TypologyAlreadyExists
from app.domain.repositories import CatalogRepository, PlanStore, TypologyRepository
from app.domain.slug import slugify

MIN_TITLE_LENGTH = 3
MAX_TITLE_LENGTH = 120
BYTES_PER_KB = 1024
MAX_PLAN_BYTES = 10 * BYTES_PER_KB * BYTES_PER_KB
MAX_DXF_BYTES = 10 * BYTES_PER_KB * BYTES_PER_KB
AREA_DECIMALS = 2
BEDROOM_KINDS = frozenset({RoomKind.PRINCIPAL, RoomKind.SECUNDARIO})
AUDIT_ENTITY = "typology"


class TypologyService:
    """Valida los datos de una tipología nueva y la guarda en el catálogo del proyecto."""

    def __init__(
        self,
        catalog: CatalogRepository,
        typologies: TypologyRepository,
        plans: PlanStore,
        audit: AuditLogService,
    ) -> None:
        """Crea el servicio.

        Args:
            catalog: lectura del catálogo (tipologías y usos existentes).
            typologies: escritura de tipologías.
            plans: conversión del PDF en imágenes de planta.
            audit: bitácora de cambios.
        """
        self._catalog = catalog
        self._typologies = typologies
        self._plans = plans
        self._audit = audit

    def create(
        self, title: str, plan_file: bytes, plan_dxf: bytes, *, user_id: int, session_id: int
    ) -> Typology:
        """Crea una tipología y la deja disponible en el catálogo.

        El área total es la suma de las áreas de los ambientes; los dormitorios son los
        ambientes de tipo ``principal`` o ``secundario``, y los baños, los de tipo ``bano``.

        Args:
            title: nombre de la tipología (por ejemplo, «Flat 1 dormitorio tipo B»).
            plan_file: contenido del plano: un PDF de una página o una imagen JPG o PNG.
            plan_dxf: contenido del DXF, de donde salen los ambientes y sus medidas.
            user_id: agente que la crea.
            session_id: sesión del agente.

        Returns:
            La tipología guardada; sus imágenes se generan al preparar cada ambiente.

        Raises:
            CatalogNotSeeded: si el proyecto todavía no está cargado.
            InvalidTypologyInput: si el título, el plano o el DXF no son válidos, o si el plano
                trae más de un nivel (por ahora una tipología tiene una sola planta).
            TypologyAlreadyExists: si ya hay una tipología con ese título.
        """
        name = title.strip()
        code = slugify(name)
        catalog = self._catalog.get_catalog()
        if catalog is None:
            raise CatalogNotSeeded
        _check_title(name, code)
        if any(t.code == code or t.name.casefold() == name.casefold() for t in catalog.typologies):
            raise TypologyAlreadyExists
        _check_sizes(plan_file, plan_dxf)
        rooms = parse_rooms_dxf(plan_dxf)
        plans = self._plans.save_plan(code, plan_file)
        try:
            typology = _build_typology(code, name, rooms, plans)
            self._typologies.add(typology)
            self._audit.record(
                AuditAction.TYPOLOGY_CREATED,
                user_id=user_id,
                session_id=session_id,
                entity=AUDIT_ENTITY,
                entity_id=code,
                detail={"rooms": len(rooms), "levels": len(plans)},
            )
        except Exception:
            self._plans.discard(plans)
            raise
        return typology


def _build_typology(
    code: str, name: str, rooms: tuple[Room, ...], plans: tuple[Plan, ...]
) -> Typology:
    if len(plans) != 1:
        raise InvalidTypologyInput(
            f"El plano trae {len(plans)} páginas: por ahora una tipología tiene una sola planta."
        )
    return Typology(
        code=code,
        name=name,
        area=round(sum(room.area for room in rooms), AREA_DECIMALS),
        bedrooms=sum(1 for room in rooms if room.kind in BEDROOM_KINDS),
        bathrooms=sum(1 for room in rooms if room.kind is RoomKind.BANO),
        area_note=None,
        plans=plans,
        rooms=rooms,
    )


def _check_title(name: str, code: str) -> None:
    if not MIN_TITLE_LENGTH <= len(name) <= MAX_TITLE_LENGTH or not code:
        raise InvalidTypologyInput(
            f"El título debe tener entre {MIN_TITLE_LENGTH} y {MAX_TITLE_LENGTH} caracteres "
            "y al menos una letra o un número."
        )


def _check_sizes(plan_file: bytes, plan_dxf: bytes) -> None:
    max_plan_mb = MAX_PLAN_BYTES // BYTES_PER_KB // BYTES_PER_KB
    max_dxf_mb = MAX_DXF_BYTES // BYTES_PER_KB // BYTES_PER_KB
    if not plan_file or len(plan_file) > MAX_PLAN_BYTES:
        raise InvalidTypologyInput(
            f"El plano (PDF o imagen) es obligatorio y no debe pasar de {max_plan_mb} MB."
        )
    if not plan_dxf or len(plan_dxf) > MAX_DXF_BYTES:
        raise InvalidTypologyInput(f"El DXF es obligatorio y no debe pasar de {max_dxf_mb} MB.")
