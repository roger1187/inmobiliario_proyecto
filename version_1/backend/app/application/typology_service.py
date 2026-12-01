"""Servicio que crea una tipología a partir de un título, el PDF del plano y el CSV de ambientes."""

import re
import unicodedata
from dataclasses import replace
from typing import Protocol

from app.application.audit_log_service import AuditLogService
from app.application.typology_csv import parse_rooms_csv
from app.domain.catalog import Plan, Room, Typology
from app.domain.enums import AuditAction, RoomKind
from app.domain.errors import CatalogNotSeeded, InvalidTypologyInput, TypologyAlreadyExists
from app.domain.repositories import CatalogRepository, PlanStore, TypologyRepository

MIN_TITLE_LENGTH = 3
MAX_TITLE_LENGTH = 120
MAX_CODE_LENGTH = 40
BYTES_PER_KB = 1024
MAX_PDF_BYTES = 10 * BYTES_PER_KB * BYTES_PER_KB
MAX_CSV_BYTES = 256 * 1024
AREA_DECIMALS = 2
SINGLE_LEVEL = 1
BEDROOM_KINDS = frozenset({RoomKind.PRINCIPAL, RoomKind.SECUNDARIO})
AUDIT_ENTITY = "typology"


class RenderQueue(Protocol):
    """Deja pendientes las imágenes realistas de los ambientes de una tipología."""

    def queue_missing(self, typology_code: str | None = None) -> list[int]:
        """Deja pendiente el render referencial de cada ambiente visualizable.

        Args:
            typology_code: tipología a revisar; ``None`` revisa todas.

        Returns:
            Los identificadores de los renders que quedaron pendientes.
        """
        ...


class TypologyService:
    """Valida los datos de una tipología nueva y la guarda en el catálogo del proyecto."""

    def __init__(
        self,
        catalog: CatalogRepository,
        typologies: TypologyRepository,
        plans: PlanStore,
        audit: AuditLogService,
        renders: RenderQueue,
    ) -> None:
        """Crea el servicio.

        Args:
            catalog: lectura del catálogo (tipologías y usos existentes).
            typologies: escritura de tipologías.
            plans: conversión del PDF en imágenes de planta.
            audit: bitácora de cambios.
            renders: cola de imágenes realistas, que se piden al guardar la tipología.
        """
        self._catalog = catalog
        self._typologies = typologies
        self._plans = plans
        self._audit = audit
        self._renders = renders

    def create(
        self, title: str, plan_pdf: bytes, rooms_csv: bytes, *, user_id: int, session_id: int
    ) -> Typology:
        """Crea una tipología y la deja disponible en el catálogo.

        El área total es la suma de las áreas de los ambientes; los dormitorios son los
        ambientes de tipo ``principal`` o ``secundario``, y los baños, los de tipo ``bano``.

        Args:
            title: nombre de la tipología (por ejemplo, «Flat 1 dormitorio tipo B»).
            plan_pdf: contenido del PDF; cada página es la planta de un nivel.
            rooms_csv: contenido del CSV de ambientes.
            user_id: agente que la crea.
            session_id: sesión del agente.

        Returns:
            La tipología guardada; sus imágenes realistas quedan pendientes de generar.

        Raises:
            CatalogNotSeeded: si el proyecto todavía no está cargado.
            InvalidTypologyInput: si el título, el PDF o el CSV no son válidos, o si los
                niveles del CSV no coinciden con las páginas del PDF.
            TypologyAlreadyExists: si ya hay una tipología con ese título.
        """
        name = title.strip()
        code = _slugify(name)
        catalog = self._catalog.get_catalog()
        if catalog is None:
            raise CatalogNotSeeded
        _check_title(name, code)
        if any(t.code == code or t.name.casefold() == name.casefold() for t in catalog.typologies):
            raise TypologyAlreadyExists
        _check_sizes(plan_pdf, rooms_csv)
        uses = {kind: frozenset(use.code for use in items) for kind, items in catalog.uses.items()}
        rooms = parse_rooms_csv(rooms_csv, uses)
        plans = self._plans.save_pdf(code, plan_pdf)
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
            self._renders.queue_missing(code)
        except Exception:
            self._plans.discard(plans)
            raise
        return typology


def _build_typology(
    code: str, name: str, rooms: tuple[Room, ...], plans: tuple[Plan, ...]
) -> Typology:
    levels = sorted({room.level for room in rooms if room.level is not None})
    if levels != list(range(1, len(plans) + 1)):
        raise InvalidTypologyInput(
            f"Los niveles del CSV ({', '.join(str(n) for n in levels)}) no coinciden con las "
            f"{len(plans)} página(s) del PDF: cada página es un nivel, del 1 al {len(plans)}."
        )
    single_level = len(plans) == SINGLE_LEVEL
    return Typology(
        code=code,
        name=name,
        area=round(sum(room.area for room in rooms), AREA_DECIMALS),
        bedrooms=sum(1 for room in rooms if room.kind in BEDROOM_KINDS),
        bathrooms=sum(1 for room in rooms if room.kind is RoomKind.BANO),
        area_note=None,
        plans=plans,
        rooms=tuple(replace(room, level=None) if single_level else room for room in rooms),
    )


def _check_title(name: str, code: str) -> None:
    if not MIN_TITLE_LENGTH <= len(name) <= MAX_TITLE_LENGTH or not code:
        raise InvalidTypologyInput(
            f"El título debe tener entre {MIN_TITLE_LENGTH} y {MAX_TITLE_LENGTH} caracteres "
            "y al menos una letra o un número."
        )


def _check_sizes(plan_pdf: bytes, rooms_csv: bytes) -> None:
    max_pdf_mb = MAX_PDF_BYTES // BYTES_PER_KB // BYTES_PER_KB
    max_csv_kb = MAX_CSV_BYTES // BYTES_PER_KB
    if not plan_pdf or len(plan_pdf) > MAX_PDF_BYTES:
        raise InvalidTypologyInput(
            f"El PDF del plano es obligatorio y no debe pasar de {max_pdf_mb} MB."
        )
    if not rooms_csv or len(rooms_csv) > MAX_CSV_BYTES:
        raise InvalidTypologyInput(
            f"El CSV de ambientes es obligatorio y no debe pasar de {max_csv_kb} KB."
        )


def _slugify(title: str) -> str:
    """Convierte un título en un código estable (``Flat B`` → ``flat-b``)."""
    decomposed = unicodedata.normalize("NFKD", title.lower())
    ascii_text = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")[:MAX_CODE_LENGTH].strip("-")
