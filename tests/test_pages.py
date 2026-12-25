from collections import Counter
from pathlib import Path

import pypdfium2
import pytest
from PIL import Image

from har_kitaab.pages import (
    check_page_html,
    fill_equations,
    load_key,
    make_scan,
    render_pdf_page,
)

DATA = Path(__file__).resolve().parents[1] / "data"
KEY = load_key(DATA / "key.json")


def test_key_has_fifty_rows_numbered_in_order():
    assert Counter(row["page"] for row in KEY) == {
        "p1": 10,
        "p2": 10,
        "p3": 6,
        "p4": 12,
        "p5": 12,
    }
    for page in {row["page"] for row in KEY}:
        numbers = [row["number"] for row in KEY if row["page"] == page]
        assert numbers == list(range(1, len(numbers) + 1))


@pytest.mark.parametrize("page", ["p4", "p5"])
def test_our_pages_hold_every_key_equation_once(page):
    template = (DATA / "page_sources" / f"{page}.html").read_text(encoding="utf-8")
    rows = [row for row in KEY if row["page"] == page]

    filled = fill_equations(template, rows)

    assert filled.count("<math") == len(rows)
    assert "{{" not in filled


def test_page_with_a_missing_equation_is_refused():
    with pytest.raises(ValueError, match="slots"):
        fill_equations(
            "{{1}}", [{"number": 1, "latex": "x"}, {"number": 2, "latex": "y"}]
        )


def test_scan_is_grey_changed_and_repeatable():
    clean = Image.new("RGB", (120, 160), "white")

    first, second = make_scan(clean), make_scan(clean)

    assert first.mode == "L"
    assert first.size == clean.size
    assert first.tobytes() == second.tobytes()
    assert first.tobytes() != clean.convert("L").tobytes()


def test_wrong_printed_page_number_is_refused(tmp_path):
    pdf_path = tmp_path / "blank.pdf"
    pdf = pypdfium2.PdfDocument.new()
    pdf.new_page(200, 200)
    pdf.save(pdf_path)
    pdf.close()

    with pytest.raises(ValueError, match="printed number 9"):
        render_pdf_page(pdf_path, 1, 9)


def test_check_page_shows_all_equations_and_says_unconfirmed():
    page = check_page_html(KEY, DATA / "pages", confirmed=False)

    assert page.count("<math") == 50
    assert "Not confirmed yet" in page
