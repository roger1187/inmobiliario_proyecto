import io

import pytest
from ezdxf.filemanagement import new

from app.application.typology_dxf import LABEL_LAYER, parse_rooms_dxf
from app.config import VERSION_DIR
from app.domain.enums import RoomKind
from app.domain.errors import InvalidTypologyInput

SAMPLE_DXF = VERSION_DIR / "frontend" / "assets" / "muestras" / "flat-1d-tipo-b-ambientes.dxf"


def dxf_text(labels: list[str], *, layer: str = LABEL_LAYER) -> str:
    """DXF mínimo con un texto por rótulo, en la capa indicada."""
    document = new("R2018")
    for index, label in enumerate(labels):
        document.modelspace().add_text(label, dxfattribs={"layer": layer, "insert": (0, -index)})
    buffer = io.StringIO()
    document.write(buffer)
    return buffer.getvalue()


def room_labels(name: str, size: str = "3.5 x 2 m", area: str = "7 m2") -> list[str]:
    return [name, size, area]


def test_the_sample_dxf_becomes_rooms_in_file_order() -> None:
    rooms = parse_rooms_dxf(SAMPLE_DXF.read_bytes())

    assert [room.code for room in rooms] == [
        "sala-comedor",
        "cocina",
        "lavanderia",
        "dormitorio-principal",
        "closet",
        "bano",
    ]
    assert [room.kind for room in rooms] == [
        RoomKind.SOCIAL,
        RoomKind.COCINA,
        None,
        RoomKind.PRINCIPAL,
        None,
        RoomKind.BANO,
    ]
    first = rooms[0]
    assert (first.name, first.width, first.length, first.area) == ("Sala-comedor", 5.39, 2.56, 13.8)
    assert all(room.level is None and room.layout is None for room in rooms)


def test_accents_survive_a_windows_1252_file_with_crlf_line_breaks() -> None:
    text = dxf_text(room_labels("Baño"), layer=LABEL_LAYER).replace("\n", "\r\n")

    (room,) = parse_rooms_dxf(text.encode("cp1252"))

    assert (room.name, room.code, room.kind) == ("Baño", "bano", RoomKind.BANO)


def test_it_accepts_decimal_commas_and_a_multiplication_sign() -> None:
    labels = room_labels("Cocina", "1,5 × 2,25 m", "3,38 m²")

    (room,) = parse_rooms_dxf(dxf_text(labels).encode())

    assert (room.width, room.length, room.area) == (1.5, 2.25, 3.38)


def test_repeated_names_get_distinct_codes() -> None:
    labels = room_labels("Baño") + room_labels("Baño") + room_labels("Baño")

    rooms = parse_rooms_dxf(dxf_text(labels).encode())

    assert [room.code for room in rooms] == ["bano", "bano-2", "bano-3"]


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("Dormitorio principal", RoomKind.PRINCIPAL),
        ("Dormitorio 2", RoomKind.SECUNDARIO),
        ("Baño de visitas", RoomKind.BANO),
        ("Terraza", RoomKind.TERRAZA),
        ("Sala de estar", RoomKind.SOCIAL),
        ("Hall", None),
    ],
)
def test_the_room_kind_comes_from_its_name(name: str, kind: RoomKind | None) -> None:
    (room,) = parse_rooms_dxf(dxf_text(room_labels(name)).encode())

    assert room.kind is kind


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (b"esto no es un dxf", "No se pudo leer el DXF"),
        (b"\x81\x8d\x8f\x90", "UTF-8"),
        (dxf_text(room_labels("Sala"), layer="OTRA").encode(), "no trae ambientes"),
        (dxf_text(room_labels("Sala")[:2]).encode(), "tres rótulos"),
        (dxf_text(room_labels("Sala", "3.5 por 2", "7 m2")).encode(), "no siguen el formato"),
        (dxf_text(room_labels("Sala", "0 x 2 m")).encode(), "mayor que 0"),
        (dxf_text(room_labels("Sala", "300 x 2 m")).encode(), "mayor que 0"),
        (dxf_text(room_labels("x" * 121)).encode(), "pasa de"),
        (dxf_text(room_labels("Sala") * 41).encode(), "más de 40"),
    ],
)
def test_an_invalid_dxf_is_rejected_with_a_clear_message(content: bytes, expected: str) -> None:
    with pytest.raises(InvalidTypologyInput, match=expected):
        parse_rooms_dxf(content)
