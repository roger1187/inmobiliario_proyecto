import io
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from app.domain.errors import InvalidTypologyInput
from app.infrastructure.plans.plan_file_store import CROP_PADDING_PX, PlanFileStore

PAGE = (1000, 700)
PLAN_BOX = (200, 160, 800, 560)
TOLERANCE_PX = 6


def page_png(*, header: bool = False, footnote: bool = False, plan: bool = True) -> bytes:
    """Página blanca con un plano (bloque con detalle) y, si se pide, un título y una nota."""
    image = Image.new("RGB", PAGE, "white")
    draw = ImageDraw.Draw(image)
    if plan:
        draw.rectangle(PLAN_BOX, fill=(190, 160, 120))
        draw.rectangle((300, 260, 700, 460), outline="black", width=8)
    if header:
        draw.rectangle((0, 0, PAGE[0], 100), fill=(193, 2, 48))
    if footnote:
        draw.rectangle((40, 620, 500, 632), fill=(90, 90, 90))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def crop_of(tmp_path: Path, content: bytes) -> tuple[int, int, int, int]:
    (plan,) = PlanFileStore(tmp_path).save_plan("prueba", content)
    return plan.crop


def expected_crop() -> tuple[int, int, int, int]:
    left, top, right, bottom = PLAN_BOX
    pad = CROP_PADDING_PX
    return left - pad, top - pad, right - left + 2 * pad, bottom - top + 2 * pad


def assert_close(actual: tuple[int, int, int, int], expected: tuple[int, int, int, int]) -> None:
    assert all(abs(a - e) <= TOLERANCE_PX for a, e in zip(actual, expected, strict=True)), actual


def test_a_clean_plan_is_cropped_to_its_drawing(tmp_path: Path) -> None:
    assert_close(crop_of(tmp_path, page_png()), expected_crop())


def test_a_title_band_and_a_footnote_are_left_out_of_the_crop(tmp_path: Path) -> None:
    assert_close(crop_of(tmp_path, page_png(header=True, footnote=True)), expected_crop())


def test_a_blank_page_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(InvalidTypologyInput, match="en blanco"):
        crop_of(tmp_path, page_png(plan=False))


def test_each_upload_gets_a_new_file_name_so_the_browser_never_shows_an_old_plan(
    tmp_path: Path,
) -> None:
    store = PlanFileStore(tmp_path)

    (first,) = store.save_plan("flat", page_png())
    (again,) = store.save_plan("flat", page_png())
    (other,) = store.save_plan("flat", page_png(header=True))

    assert first.image_path == again.image_path  # mismo contenido, mismo archivo
    assert other.image_path != first.image_path  # otro plano, otro nombre
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(
        Path(plan.image_path).name for plan in (first, other)
    )
