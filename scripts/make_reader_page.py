"""Turn page pictures into reader pages in output/.

Without pictures it uses the scans of the reading test, which are already paid for.
With --voice it also makes Sarvam's voice for the equations. It asks before paying.
"""

import argparse
import hashlib
import sys
from pathlib import Path

from har_kitaab import reader
from har_kitaab.audio import cost_in_rupees, make_audio, missing_texts, saved_audio
from har_kitaab.document import Block, read_document
from har_kitaab.reader_page import reader_page, spoken_texts

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUTPUT = ROOT / "output"
AUDIO = OUTPUT / "audio"
RUPEES_PER_PAGE = 0.5


def ask_to_pay(question: str) -> None:
    print(question)
    if input("Type yes: ").strip().lower() != "yes":
        raise reader.ReadingError("Nothing was sent.")


def read_pictures(pictures: list[Path]) -> Path:
    """Read new pictures with Sarvam; the same pictures are never paid for twice."""
    for picture in pictures:
        if picture.suffix.lower() not in reader.MIME_TYPES or not picture.is_file():
            raise reader.ReadingError(f"{picture} is not a PNG or JPEG file.")
    if len({picture.stem for picture in pictures}) != len(pictures):
        raise reader.ReadingError("Two pictures have the same name.")
    content = hashlib.sha256()
    for picture in pictures:
        content.update(picture.name.encode("utf-8") + b"\0" + picture.read_bytes())
    raw = RESULTS / f"raw-{content.hexdigest()[:16]}"
    if reader.is_complete(raw):
        return raw
    client = reader.sarvam_client(ROOT / ".env")
    if "job_id" not in reader.load_job(raw):
        cost = len(pictures) * RUPEES_PER_PAGE
        ask_to_pay(
            f"Send {len(pictures)} page(s) to Sarvam for about {cost:.2f} rupees?"
        )
    reader.read_pages(client, pictures, raw)
    return raw


def reading_test_scans() -> dict[str, list[dict]]:
    raw = RESULTS / "raw"
    if not reader.is_complete(raw):
        raise reader.ReadingError("Give a picture, or run the reading test first.")
    pages = reader.page_blocks(raw)
    return {k.removesuffix("_scan"): v for k, v in pages.items() if k.endswith("_scan")}


def add_voice(documents: dict[str, list[Block]]) -> None:
    texts = [text for blocks in documents.values() for text in spoken_texts(blocks)]
    needed = missing_texts(texts, AUDIO)
    if not needed:
        print("All the audio is already saved. Nothing to pay.")
        return
    client = reader.sarvam_client(ROOT / ".env")
    cost = cost_in_rupees(needed)
    ask_to_pay(f"Make {len(needed)} lines of audio for about {cost:.2f} rupees + GST?")
    print(f"Made {make_audio(client, needed, AUDIO)} audio files.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pictures", nargs="*", type=Path, help="PNG or JPEG pages")
    parser.add_argument("--voice", action="store_true", help="add Sarvam's voice")
    options = parser.parse_args()
    pictures = options.pictures
    try:
        if pictures:
            pages = reader.page_blocks(read_pictures(pictures))
        else:
            pages = reading_test_scans()
        documents = {name: read_document(blocks) for name, blocks in pages.items()}
        if options.voice:
            add_voice(documents)
    except reader.ReadingError as error:
        sys.exit(str(error))
    OUTPUT.mkdir(exist_ok=True)
    for name, blocks in documents.items():
        audio = saved_audio(spoken_texts(blocks), AUDIO)
        path = OUTPUT / f"reader_{name}.html"
        page = reader_page(f"पन्ना {name}", blocks, audio)
        path.write_text(page, encoding="utf-8")
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
