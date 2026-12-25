"""Compare Sarvam's text with the answer key. Only exact equations count as right."""

import difflib
import hashlib
import html
import json
import re
from pathlib import Path

from latex2mathml.converter import convert

from har_kitaab.equation import Node, ParseError, parse

KINDS = ("clean", "scan")
OUR_PAGES = ("p4", "p5")
GO_MINIMUM = 40
OUR_PAGES_MINIMUM = 17

CHARACTERS = str.maketrans(
    {
        "−": "-",
        "–": "-",
        "×": r"\times ",
        "÷": r"\div ",
        "±": r"\pm ",
        "≠": r"\ne ",
        "≤": r"\le ",
        "≥": r"\ge ",
        "∼": r"\sim ",
        "~": r"\sim ",
        "√": r"\sqrt ",
        "△": r"\triangle ",
        "∠": r"\angle ",
        "°": r"^{\circ}",
        "α": r"\alpha ",
        "β": r"\beta ",
        "θ": r"\theta ",
        "π": r"\pi ",
    }
)
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹ⁿ", "0123456789n")
SUBSCRIPTS = str.maketrans("₀₁₂₃₄₅₆₇₈₉ₙ", "0123456789n")
SEPARATORS = re.compile(
    r"(\\text\{[^{}]*\})"  # Hindi inside an equation stays with it
    r"|<[^<>]*>|\$+|\\[()\[\]]|\\\\|[\n|*#,;:]|[\u0900-\u097f]+"
)


def plain_form(text: str) -> str:
    """Write HTML and Unicode maths the way the key writes it."""
    text = re.sub(r"<sup>(.*?)</sup>", r"^{\1}", text, flags=re.DOTALL)
    text = re.sub(r"<sub>(.*?)</sub>", r"_{\1}", text, flags=re.DOTALL)
    text = re.sub(
        "[⁰¹²³⁴⁵⁶⁷⁸⁹ⁿ]+", lambda m: f"^{{{m[0].translate(SUPERSCRIPTS)}}}", text
    )
    text = re.sub(
        "[₀₁₂₃₄₅₆₇₈₉ₙ]+", lambda m: f"_{{{m[0].translate(SUBSCRIPTS)}}}", text
    )
    # Books print 14 514 for 14514, and Sarvam writes that gap as "\\ ".
    text = re.sub(r"(?<=\d)\\? (?=\d{3}(?!\d))", "", text)
    return text.translate(CHARACTERS)


def pieces(text: str) -> list[str]:
    """Cut a page into the parts between Hindi words, tags and line breaks."""
    cut = SEPARATORS.sub(lambda m: m[1] or "\n", plain_form(text))
    parts = (
        html.unescape(part).strip().rstrip(".").strip() for part in cut.split("\n")
    )
    return [part for part in parts if part]


def _closest(latex: str, lines: list[str]) -> str:
    """The line most like the key, compared by its letters, digits and signs only."""

    def bare(text: str) -> str:
        return re.sub(r"\\(?:frac|text)|[\s{}$\\/]", "", plain_form(text))

    def likeness(line: str) -> float:
        return difflib.SequenceMatcher(None, bare(latex), bare(line)).ratio()

    return max(lines, key=likeness, default="")


def _tree(latex: str) -> Node | None:
    try:
        return parse(latex)
    except ParseError:
        return None


def score(key: list[dict], texts: dict[str, str], marks: dict[str, str]) -> list[dict]:
    """texts maps names such as p1_scan to that page's text."""
    rows = []
    for kind in KINDS:
        for page in dict.fromkeys(row["page"] for row in key):
            text = texts.get(f"{page}_{kind}", "")
            found = pieces(text)
            # Whole lines too, since Hindi words can belong to the equation.
            lines = [*found, *(line.strip() for line in text.split("\n"))]
            trees = {part: _tree(part) for part in found}
            for row in (row for row in key if row["page"] == page):
                target = parse(row["latex"])
                match = next((p for p, tree in trees.items() if tree == target), None)
                row_id = f"{page}_{kind}_{row['number']}"
                rows.append(
                    {
                        **row,
                        "id": row_id,
                        "kind": kind,
                        "seen": match or _closest(row["latex"], lines),
                        "status": "right" if match else marks.get(row_id, "unsure"),
                    }
                )
    return rows


def verdict(rows: list[dict], key_confirmed: bool) -> list[str]:
    unsure = sum(row["status"] == "unsure" for row in rows)
    if not key_confirmed or unsure:
        reasons = [] if key_confirmed else ["the answer key is not confirmed"]
        if unsure:
            reasons.append(f"{unsure} rows are unsure")
        return ["not finished: " + " and ".join(reasons)]
    scans = [row for row in rows if row["kind"] == "scan"]
    right = [row for row in scans if row["status"] == "right"]
    ours = sum(row["page"] in OUR_PAGES for row in right)
    result = "GO" if len(right) >= GO_MINIMUM else "STOP"
    lines = [f"{result}: {len(right)} of {len(scans)} scan rows right"]
    if ours < OUR_PAGES_MINIMUM:
        lines.append(f"WARNING: only {ours} of 24 right on p4 and p5")
    return lines


def key_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def key_is_confirmed(key_path: Path, lock_path: Path) -> bool:
    """False before confirmation; an error if the key changed after it."""
    if not lock_path.exists():
        return False
    if lock_path.read_text(encoding="utf-8").strip() != key_hash(key_path):
        raise ValueError("key.json changed after it was confirmed, so scoring stopped")
    return True


def load_marks(path: Path, job_id: str) -> dict[str, str]:
    """Marks belong to one run; a new run starts with none."""
    if not path.exists():
        return {}
    saved = json.loads(path.read_text(encoding="utf-8"))
    return saved["marks"] if saved["job_id"] == job_id else {}


def save_marks(path: Path, job_id: str, marks: dict[str, str]) -> None:
    content = json.dumps({"job_id": job_id, "marks": marks}, indent=2)
    path.write_text(content + "\n", encoding="utf-8")


def review_html(rows: list[dict], lines: list[str]) -> str:
    body = "".join(
        f"<tr class='{row['status']}'><td>{row['page']} {row['kind']}</td>"
        f"<td>{row['number']}</td><td>{convert(row['latex'])}<br>"
        f"<code>{html.escape(row['latex'])}</code></td>"
        f"<td><code>{html.escape(row['seen']) or 'nothing found'}</code></td>"
        f"<td>{row['status']}</td></tr>"
        for row in rows
    )
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        "<title>Reading test</title><style>"
        'body{font-family:"Nirmala UI",sans-serif;margin:2rem;color:#111;background:#fff}'
        "table{border-collapse:collapse}th,td{border:1px solid #777;padding:.5rem;"
        "text-align:left}.wrong{background:#fdd}.unsure{background:#ffc}"
        "</style></head><body><h1>Reading test</h1>"
        f"<p><strong>{html.escape(' '.join(lines))}</strong></p>"
        "<p>For rows that are not right, Sarvam's text is the closest piece found.</p>"
        "<table><thead><tr><th scope='col'>Page</th><th scope='col'>Number</th>"
        "<th scope='col'>Key</th><th scope='col'>Sarvam's text</th>"
        f"<th scope='col'>Result</th></tr></thead><tbody>{body}</tbody></table>"
        "</body></html>\n"
    )
