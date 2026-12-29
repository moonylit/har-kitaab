"""Turn a PDF or page pictures into one reader page in output/.

Without files it uses the scans of the reading test, which are already paid for.
With --translate the words of the book also change with the style, and with --voice
Sarvam's voice says the whole page. Both show the cost and ask first.
"""

import argparse
import sys
from dataclasses import replace
from pathlib import Path

from sumjho import audio, book, reader, translation
from sumjho.document import Block, read_document
from sumjho.languages import LANGUAGES, STYLE_CODES, WORDINGS
from sumjho.languages.base import Language
from sumjho.reader_page import (
    reader_page,
    reading_texts,
    spoken_texts,
    words_to_translate,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUTPUT = ROOT / "output"
AUDIO = OUTPUT / "audio"
TRANSLATIONS = OUTPUT / "translations"
RUPEES_PER_PAGE = 0.5


def read_files(
    files: list[Path], dark_ok: bool, language: Language
) -> list[list[Block]]:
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
        book.read_book(client, pictures, RESULTS, language.sarvam_code)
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


def texts_of(
    name: str, pages: list[list[Block]], style: str, language: Language
) -> list[str]:
    blocks = [block for page in pages for block in page]
    return [
        *spoken_texts(blocks, style, language),
        *reading_texts(name, pages, style, language),
    ]


def add_voice(
    books: dict[str, list[list[Block]]], style: str, language: Language
) -> None:
    texts = [t for book in books.items() for t in texts_of(*book, style, language)]
    needed = audio.missing_texts(texts, AUDIO, language.sarvam_code)
    if not needed:
        print("All the audio is already saved. Nothing to pay.")
        return
    client = reader.sarvam_client(ROOT / ".env")
    cost = audio.cost_in_rupees(needed)
    reader.ask_to_pay(
        f"Make {len(needed)} lines of audio for about {cost:.2f} rupees + GST?"
    )
    made = audio.make_audio(client, needed, AUDIO, language.sarvam_code)
    print(f"Made {made} audio files.")


def translate(books: dict[str, list[list[Block]]], language: Language) -> None:
    words = [
        w for name, pages in books.items() for w in words_to_translate(name, pages)
    ]
    file = TRANSLATIONS / f"{language.code}.json"
    styles = translation.styles_from(language.code)
    cost = translation.cost_in_rupees(words, translation.load(file), styles)
    if not cost:
        print("All the words are already translated. Nothing to pay.")
        return
    client = reader.sarvam_client(ROOT / ".env")
    reader.ask_to_pay(f"Translate the words for about {cost:.2f} rupees + GST?")
    lost = translation.translate(client, words, language.sarvam_code, styles, file)
    print(f"{len(lost)} sentences lost an equation and stay as printed.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, help="a PDF, or PNG/JPEG pages")
    parser.add_argument(
        "--language",
        # An English book needs two voices and other translations; the site has both.
        choices=[code for code in LANGUAGES if code != "en"],
        default="hi",
        help="of the book; hi if not given",
    )
    parser.add_argument(
        "--voice",
        nargs="?",
        choices=[style for style in WORDINGS if style != "english"],
        const="",
        help="add Sarvam's voice in this style, or in the first one of the language",
    )
    parser.add_argument(
        "--translate", action="store_true", help="translate the words of the book"
    )
    parser.add_argument(
        "--dark-ok", action="store_true", help="send pages that look too dark"
    )
    options = parser.parse_args()
    files, language = options.files, LANGUAGES[options.language]
    style = next(iter(language.styles)) if options.voice == "" else options.voice
    if style and STYLE_CODES[style] != language.code:
        parser.error(f"--voice {style} is not a style of --language {language.code}")
    if not files and language.code != "hi":
        parser.error("--language needs files; the scans of the reading test are Hindi")
    try:
        books = (
            {files[0].stem: read_files(files, options.dark_ok, language)}
            if files
            else reading_test_scans()
        )
        if options.translate:
            translate(books, language)
        saved = translation.load(TRANSLATIONS / f"{language.code}.json")
        language = replace(language, translations=saved)
        if style:
            add_voice(books, style, language)
    except reader.ReadingError as error:
        sys.exit(str(error))
    OUTPUT.mkdir(exist_ok=True)
    for name, pages in books.items():
        path = OUTPUT / f"reader_{name}.html"
        texts = [t for s in language.styles for t in texts_of(name, pages, s, language)]
        sounds = audio.saved_audio(texts, AUDIO, language.sarvam_code)
        page = reader_page(name, pages, sounds, language=language)
        path.write_text(page, encoding="utf-8")
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
