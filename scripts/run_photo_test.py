"""Read the three test photos with Sarvam once, then count the exact equations."""

import sys
from pathlib import Path

from har_kitaab import book, reader, scoring
from har_kitaab.pages import load_key
from har_kitaab.photos import PHOTOS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"
RUPEES_PER_PAGE = 0.5


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    pictures = {page: DATA / "photos" / f"{page}_photo.jpg" for page in PHOTOS}
    try:
        if left := book.unread(list(pictures.values()), RESULTS):
            client = reader.sarvam_client(ROOT / ".env")
            cost = len(left) * RUPEES_PER_PAGE
            reader.ask_to_pay(f"Send {len(left)} photos for about {cost:.2f} rupees?")
            book.read_book(client, list(pictures.values()), RESULTS)
    except reader.ReadingError as error:
        sys.exit(str(error))
    texts = {
        f"{page}_photo": "\n".join(
            reader.page_texts(book.raw_folder(picture, RESULTS)).values()
        )
        for page, picture in pictures.items()
    }
    key = [row for row in load_key(DATA / "key.json") if row["page"] in PHOTOS]
    rows = scoring.score(key, texts, {}, kinds=("photo",))
    for page, look in PHOTOS.items():
        mine = [row for row in rows if row["page"] == page]
        right = sum(row["status"] == "right" for row in mine)
        print(f"{page}, {look.name}: {right} of {len(mine)} exact")
        for row in (row for row in mine if row["status"] != "right"):
            print(f"  key:    {row['latex']}\n  Sarvam: {row['seen']}")


if __name__ == "__main__":
    main()
