"""Write the Hindi for every key equation to one file, to read aloud and correct."""

from pathlib import Path

from har_kitaab.equation import parse
from har_kitaab.pages import load_key
from har_kitaab.speech import speak

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "results" / "spoken_hindi.md"


def main() -> None:
    lines = [
        "# Spoken Hindi for the 50 key equations",
        "",
        "Not checked by a person yet. Read each line aloud and note what sounds wrong.",
        "The words come from the rules in `src/har_kitaab/speech.py`. Fix them there,",
        "then run `python scripts/write_spoken_hindi.py`, which writes this file again.",
    ]
    page = None
    for row in load_key(ROOT / "data" / "key.json"):
        if row["page"] != page:
            page = row["page"]
            lines += ["", f"## {page}", ""]
        lines.append(f"{row['number']}. `{row['latex']}`<br>")
        lines.append(f"   {speak(parse(row['latex']))}")
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
