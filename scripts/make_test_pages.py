"""Make the test pages, their scans and photos, and data/check_key.html."""

from pathlib import Path

from PIL import Image

from sumjho.languages import LANGUAGES
from sumjho.pages import (
    DPI,
    check_page_html,
    fill_equations,
    load_key,
    render_pdf_page,
    save_scan,
    screenshot_html,
)
from sumjho.photos import PHOTOS, make_photo
from sumjho.scoring import key_is_confirmed

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
PAGES = DATA / "pages"
PHOTO_PAGES = DATA / "photos"
LANGUAGE_PAGES = DATA / "language_pages"
TEXT_LAYER = ROOT / "results" / "text_layer"

# page: (book, page in the PDF, page number printed on it)
BOOK_PAGES = {"p1": ("SM07", 4, 2), "p2": ("SM07", 7, 5), "p3": ("SM01", 13, 9)}
OUR_PAGES = ("p4", "p5")
# English has no page of our own yet.
OTHER_LANGUAGES = tuple(code for code in LANGUAGES if code not in ("hi", "en"))


def main() -> None:
    PAGES.mkdir(parents=True, exist_ok=True)
    TEXT_LAYER.mkdir(parents=True, exist_ok=True)
    key = load_key(DATA / "key.json")

    for page, (book, page_number, printed_number) in BOOK_PAGES.items():
        pdf_path = DATA / "source" / f"{book}.pdf"
        if not pdf_path.exists():
            print(f"{page}: skipped, {pdf_path.relative_to(ROOT)} is missing")
            continue
        picture, text = render_pdf_page(pdf_path, page_number, printed_number)
        picture.save(PAGES / f"{page}_clean.png", dpi=(DPI, DPI))
        (TEXT_LAYER / f"{page}.txt").write_text(text, encoding="utf-8", newline="")
        print(f"{page}: made from {book}, printed page {printed_number}")

    for page in OUR_PAGES:
        template = (DATA / "page_sources" / f"{page}.html").read_text(encoding="utf-8")
        rows = [row for row in key if row["page"] == page]
        screenshot_html(fill_equations(template, rows), PAGES / f"{page}_clean.png")
        print(f"{page}: made from our own page")

    LANGUAGE_PAGES.mkdir(exist_ok=True)
    equations = load_key(DATA / "languages.json")
    for page in OTHER_LANGUAGES:
        template = (DATA / "page_sources" / f"{page}.html").read_text(encoding="utf-8")
        filled = fill_equations(template, equations)
        screenshot_html(filled, LANGUAGE_PAGES / f"{page}.png")
        print(f"{page}: made from our own page")

    for clean in sorted(PAGES.glob("*_clean.png")):
        save_scan(clean, clean.with_name(clean.name.replace("_clean.png", "_scan.jpg")))

    PHOTO_PAGES.mkdir(exist_ok=True)
    for page, look in PHOTOS.items():
        with Image.open(PAGES / f"{page}_clean.png") as clean:
            photo = make_photo(clean, look)
        photo.save(PHOTO_PAGES / f"{page}_photo.jpg", quality=look.quality)

    confirmed = key_is_confirmed(DATA / "key.json", DATA / "key.sha256")
    (DATA / "check_key.html").write_text(
        check_page_html(key, PAGES, confirmed), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
