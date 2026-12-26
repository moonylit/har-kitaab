"""Write the equations in all three styles, to read aloud and correct."""

import json
from itertools import groupby
from pathlib import Path

from sumjho.document import to_latex
from sumjho.equation import parse
from sumjho.languages import LANGUAGES
from sumjho.pages import load_key
from sumjho.speech import speak

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
HOW_TO_CORRECT = [
    "",
    "Not checked by a person yet. Read each line aloud and note what sounds wrong.",
    "The words are in `src/sumjho/wording.py`. Fix them there, then run",
    "`python scripts/write_spoken_equations.py`, which writes this file again.",
]


def spoken(number: int, latex: str) -> list[str]:
    equation = parse(to_latex(latex))
    lines = [
        f"   - {style}: {speak(equation, style)}" for style in LANGUAGES["hi"].styles
    ]
    return [f"{number}. `{latex}`", *lines]


def key_equations() -> list[str]:
    lines = ["# The 50 key equations in three styles", *HOW_TO_CORRECT]
    rows = load_key(ROOT / "data" / "key.json")
    for page, on_page in groupby(rows, key=lambda row: row["page"]):
        lines += ["", f"## {page}", ""]
        for row in on_page:
            lines += spoken(row["number"], row["latex"])
    return lines


def school_maths() -> list[str]:
    chapters = json.loads(
        (ROOT / "data" / "school_maths.json").read_text(encoding="utf-8")
    )
    lines = [
        "# School maths from class 6 to 12 in three styles",
        "",
        "Our own equations, written for each chapter; none is copied from a book. They show",
        "which kinds of equation have words, not how well a real chapter reads.",
        *HOW_TO_CORRECT,
    ]
    for entry in chapters:
        lines += ["", f"## Class {entry['class']}: {entry['chapter']}", ""]
        if entry["not_read"]:
            lines += [f"Not read: {entry['not_read']}.", ""]
        for number, latex in enumerate(entry["equations"], 1):
            lines += spoken(number, latex)
    return lines


def main() -> None:
    for name, lines in (
        ("spoken_equations.md", key_equations()),
        ("school_maths.md", school_maths()),
    ):
        output = RESULTS / name
        output.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        print(f"Wrote {output.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
