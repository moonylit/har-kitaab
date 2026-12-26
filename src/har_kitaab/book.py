"""Read a whole PDF or a set of photos, one Sarvam job per page."""

import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pypdfium2
from PIL import Image
from sarvamai import SarvamAI

from har_kitaab import reader
from har_kitaab.pages import DPI
from har_kitaab.photos import paper_light

PAGES_AT_ONCE = 3
# Our photo in low light measures 85 and was misread; 198 and 214 were read well.
DARKEST_PAPER = 140


def _pdf_pictures(path: Path, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    try:
        pdf = pypdfium2.PdfDocument(path)
    except pypdfium2.PdfiumError as error:
        raise reader.ReadingError(f"{path.name} can't be opened: {error}") from None
    pictures = []
    try:
        for number, page in enumerate(pdf, 1):
            picture = folder / f"{number:03}.png"
            page.render(scale=DPI / 72).to_pil().convert("RGB").save(picture)
            pictures.append(picture)
    finally:
        pdf.close()
    return pictures


def page_pictures(files: list[Path], folder: Path) -> list[Path]:
    """One picture per page, in order; pictures of PDF pages are made in folder."""
    pictures: list[Path] = []
    for file in files:
        suffix = file.suffix.lower()
        if not file.is_file() or suffix not in {".pdf", *reader.MIME_TYPES}:
            raise reader.ReadingError(f"{file} is not a PDF, PNG or JPEG file.")
        is_pdf = suffix == ".pdf"
        pictures += _pdf_pictures(file, folder / file.stem) if is_pdf else [file]
    return pictures


def too_dark(pictures: list[Path]) -> list[Path]:
    dark = []
    for picture in pictures:
        with Image.open(picture) as photo:
            if paper_light(photo) < DARKEST_PAPER:
                dark.append(picture)
    return dark


def refuse_dark(pictures: list[Path]) -> None:
    """In the dark Sarvam drops signs and powers, and a listener can't notice that."""
    if dark := too_dark(pictures):
        names = ", ".join(picture.name for picture in dark)
        raise reader.ReadingError(
            f"Too dark to read safely: {names}. Take the photo again in more light, "
            "or add --dark-ok if the page itself is dark. Nothing was sent."
        )


def raw_folder(picture: Path, results: Path) -> Path:
    """Named after what is in the picture, so the same page is never paid for twice."""
    return results / f"raw-{hashlib.sha256(picture.read_bytes()).hexdigest()[:16]}"


def unread(pictures: list[Path], results: Path) -> dict[Path, Path]:
    """The raw folder and picture of each page without a saved answer, each once."""
    folders: dict[Path, Path] = {}
    for picture in pictures:
        folders.setdefault(raw_folder(picture, results), picture)
    return {f: p for f, p in folders.items() if not reader.is_complete(f)}


def read_book(
    client: SarvamAI, pictures: list[Path], results: Path, language: str = "hi-IN"
) -> None:
    """Read the pages that are left. If one fails, the others are still saved."""
    with ThreadPoolExecutor(PAGES_AT_ONCE) as pool:
        jobs = [
            pool.submit(reader.read_pages, client, [picture], folder, language)
            for folder, picture in unread(pictures, results).items()
        ]
    for job in jobs:
        job.result()


def book_blocks(pictures: list[Path], results: Path) -> list[list[dict]]:
    """Sarvam's blocks for each page, in the order of the book."""
    return [
        [b for blocks in reader.page_blocks(folder).values() for b in blocks]
        for folder in (raw_folder(picture, results) for picture in pictures)
    ]
