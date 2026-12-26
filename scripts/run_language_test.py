"""Read our page in each other language with Sarvam once and count the equations."""

import sys
from pathlib import Path

from har_kitaab import book, reader, scoring
from har_kitaab.languages import LANGUAGES
from har_kitaab.pages import load_key

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"
RUPEES_PER_PAGE = 0.5


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    pictures = {
        code: DATA / "language_pages" / f"{code}.png"
        for code in LANGUAGES
        if code != "hi"
    }
    try:
        if left := book.unread(list(pictures.values()), RESULTS):
            client = reader.sarvam_client(ROOT / ".env")
            cost = len(left) * RUPEES_PER_PAGE
            reader.ask_to_pay(f"Send {len(left)} pages for about {cost:.2f} rupees?")
            for code, picture in pictures.items():
                sarvam_code = LANGUAGES[code].sarvam_code
                book.read_book(client, [picture], RESULTS, sarvam_code)
    except reader.ReadingError as error:
        sys.exit(str(error))
    rows = load_key(DATA / "languages.json")
    key = [row | {"page": code} for code in pictures for row in rows]
    texts = {
        f"{code}_page": "\n".join(
            reader.page_texts(book.raw_folder(picture, RESULTS)).values()
        )
        for code, picture in pictures.items()
    }
    scored = scoring.score(key, texts, {}, kinds=("page",))
    for code in pictures:
        mine = [row for row in scored if row["page"] == code]
        right = sum(row["status"] == "right" for row in mine)
        print(f"{code}: {right} of {len(mine)} exact")
        for row in (row for row in mine if row["status"] != "right"):
            print(f"  page:   {row['latex']}\n  Sarvam: {row['seen']}")


if __name__ == "__main__":
    main()
