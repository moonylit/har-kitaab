"""Make a reader page for each test page from the answer key, in output/."""

from pathlib import Path

from har_kitaab.audio import saved_audio
from har_kitaab.pages import load_key
from har_kitaab.reader_page import reader_page, spoken_texts

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output"


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    key = load_key(ROOT / "data" / "key.json")
    for page in dict.fromkeys(row["page"] for row in key):
        equations = [row["latex"] for row in key if row["page"] == page]
        audio = saved_audio(spoken_texts(equations), OUTPUT / "audio")
        path = OUTPUT / f"reader_{page}.html"
        path.write_text(
            reader_page(f"पृष्ठ {page[1:]} के समीकरण", equations, audio), encoding="utf-8"
        )
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
