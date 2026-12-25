"""Make Sarvam's voice for the reader pages. Asks before it spends anything."""

import argparse
import sys
from pathlib import Path

from har_kitaab.audio import cost_in_rupees, make_audio, missing_texts
from har_kitaab.pages import load_key
from har_kitaab.reader import ReadingError, sarvam_client
from har_kitaab.reader_page import spoken_texts

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "output" / "audio"
PAGES = ("p1", "p2", "p3", "p4", "p5")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages", nargs="+", choices=PAGES, help="pages to make")
    pages = parser.parse_args().pages
    key = load_key(ROOT / "data" / "key.json")
    texts = spoken_texts([row["latex"] for row in key if row["page"] in pages])
    needed = missing_texts(texts, AUDIO)
    if not needed:
        print("All the audio is already saved. Nothing to pay.")
        return
    print(f"{len(needed)} lines, about {cost_in_rupees(needed):.2f} rupees before GST.")
    try:
        client = sarvam_client(ROOT / ".env")
        if input("Make them with Sarvam? Type yes: ").strip().lower() != "yes":
            sys.exit("Nothing was sent.")
        print(f"Made {make_audio(client, needed, AUDIO)} audio files.")
        print("Now run python scripts/make_reader_page.py")
    except ReadingError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
