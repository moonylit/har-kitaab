"""Turn a PDF or page pictures into one reader page in output/.

Without files it uses the scans of the reading test, which are already paid for.
With --voice it also makes Sarvam's voice for the equations. It asks before paying.
"""

import argparse
import sys
from pathlib import Path

from har_kitaab import book, reader
from har_kitaab.audio import cost_in_rupees, make_audio, missing_texts, saved_audio
from har_kitaab.document import Block, read_document
from har_kitaab.languages import LANGUAGES
from har_kitaab.reader_page import reader_page, spoken_texts

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUTPUT = ROOT / "output"
AUDIO = OUTPUT / "audio"
RUPEES_PER_PAGE = 0.5


def read_files(files: list[Path], dark_ok: bool) -> list[list[Block]]:
    """The pages of the files; only pages without a saved answer are sent."""
    pictures = book.page_pictures(files, OUTPUT / "pages")
    if folders := book.unread(pictures, RESULTS):
        if not dark_ok:
            book.refuse_dark(list(folders.values()))
        client = reader.sarvam_client(ROOT / ".env")
        unpaid = sum("job_id" not in reader.load_job(folder) for folder in folders)
        if unpaid:
            cost = unpaid * RUPEES_PER_PAGE
            reader.ask_to_pay(
                f"Send {unpaid} page(s) to Sarvam for about {cost:.2f} rupees?"
            )
        book.read_book(client, pictures, RESULTS)
    return [read_document(blocks) for blocks in book.book_blocks(pictures, RESULTS)]


def reading_test_scans() -> dict[str, list[list[Block]]]:
    raw = RESULTS / "raw"
    if not reader.is_complete(raw):
        raise reader.ReadingError("Give a file, or run the reading test first.")
    pages = reader.page_blocks(raw)
    return {
        name.removesuffix("_scan"): [read_document(blocks)]
        for name, blocks in pages.items()
        if name.endswith("_scan")
    }


def texts_of(pages: list[list[Block]], style: str) -> list[str]:
    return spoken_texts([block for blocks in pages for block in blocks], style)


def add_voice(books: dict[str, list[list[Block]]], style: str) -> None:
    needed = missing_texts(
        [t for pages in books.values() for t in texts_of(pages, style)], AUDIO
    )
    if not needed:
        print("All the audio is already saved. Nothing to pay.")
        return
    client = reader.sarvam_client(ROOT / ".env")
    cost = cost_in_rupees(needed)
    reader.ask_to_pay(
        f"Make {len(needed)} lines of audio for about {cost:.2f} rupees + GST?"
    )
    print(f"Made {make_audio(client, needed, AUDIO)} audio files.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, help="a PDF, or PNG/JPEG pages")
    parser.add_argument(
        "--voice",
        nargs="?",
        choices=["hinglish", "hindi"],
        const="hinglish",
        help="add Sarvam's voice in this style (hinglish if none is given)",
    )
    parser.add_argument(
        "--dark-ok", action="store_true", help="send pages that look too dark"
    )
    options = parser.parse_args()
    files = options.files
    try:
        books = (
            {files[0].stem: read_files(files, options.dark_ok)}
            if files
            else reading_test_scans()
        )
        if options.voice:
            add_voice(books, options.voice)
    except reader.ReadingError as error:
        sys.exit(str(error))
    OUTPUT.mkdir(exist_ok=True)
    for name, pages in books.items():
        path = OUTPUT / f"reader_{name}.html"
        texts = [
            text for style in LANGUAGES["hi"].styles for text in texts_of(pages, style)
        ]
        page = reader_page(name, pages, saved_audio(texts, AUDIO))
        path.write_text(page, encoding="utf-8")
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
