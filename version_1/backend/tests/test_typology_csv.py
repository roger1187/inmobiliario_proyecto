import pytest

from app.application.typology_csv import parse_rooms_csv
from app.domain.catalog import Room
from app.domain.enums import RoomKind
from app.domain.errors import InvalidTypologyInput

HEADER = "codigo,nombre,nivel,ancho_m,largo_m,area_m2,tipo,uso_inicial"
USES = {RoomKind.SECUNDARIO: frozenset({"escritorio"}), RoomKind.SOCIAL: frozenset({"sala"})}


def parse(text: str, encoding: str = "utf-8") -> tuple[Room, ...]:
    return parse_rooms_csv(text.encode(encoding), USES)


def test_a_valid_csv_becomes_rooms_in_file_order() -> None:
    rooms = parse(
        f"{HEADER}\nsocial,Sala-comedor,1,3.4,4.2,14.28,social,\ndorm1,Dormitorio,,3,3,,principal,"
    )

    assert [r.code for r in rooms] == ["social", "dorm1"]
    assert rooms[0].width == 3.4 and rooms[0].length == 4.2 and rooms[0].area == 14.28
    assert rooms[0].kind is RoomKind.SOCIAL
    assert rooms[1].level == 1  # nivel vacío = 1
    assert rooms[1].area == 9.0  # sin area_m2 se calcula ancho × largo


def test_it_accepts_semicolons_decimal_commas_accents_and_a_bom() -> None:
    text = "codigo;nombre;ancho_m;largo_m;tipo\nbano1;Baño;1,8;2,0;Baño"

    rooms = parse(text, encoding="utf-8-sig")

    assert rooms[0].kind is RoomKind.BANO
    assert (rooms[0].width, rooms[0].length) == (1.8, 2.0)


def test_it_reads_a_windows_1252_file() -> None:
    rooms = parse("codigo,nombre,ancho_m,largo_m\nbano1,Baño,1.8,2.0", encoding="cp1252")

    assert rooms[0].name == "Baño"


def test_optional_columns_may_be_missing() -> None:
    rooms = parse("codigo,nombre,ancho_m,largo_m\nclo,Closet,1.2,2")

    assert rooms[0].kind is None and rooms[0].default_use is None


def test_a_valid_initial_use_is_kept() -> None:
    rooms = parse(f"{HEADER}\nestudio,Estudio,1,2,2,,secundario,escritorio")

    assert rooms[0].default_use == "escritorio"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("", "vacío"),
        (HEADER, "no tiene ambientes"),
        ("codigo,nombre,ancho_m\nx,Y,1", "largo_m"),
        (f"{HEADER}\nA B,Sala,1,1,1,,,", "código"),
        (f"{HEADER}\nsala,,1,1,1,,,", "nombre"),
        (f"{HEADER}\nsala,Sala,1,abc,1,,,", "ancho_m"),
        (f"{HEADER}\nsala,Sala,1,0,1,,,", "ancho_m"),
        (f"{HEADER}\nsala,Sala,1,1,1,-4,,", "area_m2"),
        (f"{HEADER}\nsala,Sala,9,1,1,,,", "nivel"),
        (f"{HEADER}\nsala,Sala,1,1,1,,patio,", "tipo"),
        (f"{HEADER}\nsala,Sala,1,1,1,,social,jacuzzi", "uso_inicial"),
        (f"{HEADER}\nsala,Sala,1,1,1,,,escritorio", "uso_inicial"),
        (f"{HEADER}\nsala,Sala,1,1,1,,,\nsala,Otra,1,1,1,,,", "repetido"),
    ],
)
def test_an_invalid_csv_is_rejected_with_a_clear_message(text: str, expected: str) -> None:
    with pytest.raises(InvalidTypologyInput) as error:
        parse(text)

    assert expected in error.value.message


def test_all_row_errors_are_reported_with_their_line_numbers() -> None:
    with pytest.raises(InvalidTypologyInput) as error:
        parse(f"{HEADER}\nsala,Sala,1,x,1,,,\ncocina,Cocina,1,1,y,,,")

    assert "Fila 2" in error.value.message and "Fila 3" in error.value.message


def test_a_file_that_is_not_text_is_rejected() -> None:
    with pytest.raises(InvalidTypologyInput):
        parse_rooms_csv(b"\x81\x8d\x8f\x90", USES)
