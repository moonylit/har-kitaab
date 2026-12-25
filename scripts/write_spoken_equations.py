"""Write the 50 key equations in all three styles, to read aloud and correct."""

from pathlib import Path

from har_kitaab.equation import parse
from har_kitaab.pages import load_key
from har_kitaab.speech import speak
from har_kitaab.wording import WORDINGS

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "results" / "spoken_equations.md"


def main() -> None:
    lines = [
        "# The 50 key equations in three styles",
        "",
        "Not checked by a person yet. Read each line aloud and note what sounds wrong.",
        "The words are in `src/har_kitaab/wording.py`. Fix them there, then run",
        "`python scripts/write_spoken_equations.py`, which writes this file again.",
    ]
    page = None
    for row in load_key(ROOT / "data" / "key.json"):
        if row["page"] != page:
            page = row["page"]
            lines += ["", f"## {page}", ""]
        lines.append(f"{row['number']}. `{row['latex']}`")
        equation = parse(row["latex"])
        lines += [f"   - {style}: {speak(equation, style)}" for style in WORDINGS]
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
