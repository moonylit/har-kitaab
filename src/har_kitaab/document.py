"""Turn the blocks Sarvam reads from a page into prose and equations, in order."""

import re
from dataclasses import dataclass
from html.parser import HTMLParser

from har_kitaab.equation import FUNCTIONS, Node, Num, ParseError, Sym, parse
from har_kitaab.notation import plain_form


@dataclass(frozen=True)
class Prose:
    text: str


@dataclass(frozen=True)
class Equation:
    """latex is what the parser gets; it may still turn out to be unreadable."""

    latex: str


Part = Prose | Equation
Line = tuple[Part, ...]


@dataclass(frozen=True)
class Block:
    """kind is heading, text, list, formula, table or image; a table has rows of cells."""

    kind: str
    lines: tuple[Line, ...] = ()
    rows: tuple[tuple[Line, ...], ...] = ()


INLINE = re.compile(
    r"\$\$(.+?)\$\$|\$(.+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]"
    r"|([^\u0900-\u097f,;:?!'\"‘’“”|•$]+)",
    re.DOTALL,
)
MATHS_SIGN = re.compile(r"[=+<>/^√×÷±≠≤≥∠△²³¹⁰⁴-⁹ⁿ₀-₉∼−–-]|<su[pb]>|\\[a-z]")
# Ranges such as 10-12 and dates such as 25/12/2026 are not equations.
NOT_MATHS = re.compile(
    r"\d+\s?[-–]\s?\d+|\d+([-/.]\d+){2,}|.*(www\.|https?:|@).*", re.DOTALL
)
WORD = re.compile(r"(?<!\\)(?<![a-z])[a-z]{4,}")
ITEM_NUMBER = re.compile(r"(\d{1,2}[.)]|\([a-z0-9]{1,4}\))\s+(?=[\w(\\√])")
HINDI = re.compile(r"[\u0900-\u097f]+(?:\s+[\u0900-\u097f]+)*")
SPLIT_DECIMAL = re.compile(r"([-+=(/×−–]\s*\d+)\.\s+(?=\d)")
BARE_FUNCTION = re.compile(
    rf"(?<![\\a-z])({'|'.join(sorted(FUNCTIONS, reverse=True))})"
)
DISPLAY = re.compile(
    r"\$\$(.+?)\$\$|\\\[(.+?)\\\]|(\\begin\{(\w+\*?)\}.+?\\end\{\4\})", re.DOTALL
)
STEPS = re.compile(
    r"\\begin\{(aligned|align\*?|gathered|split)\}(.+)\\end\{\1\}", re.DOTALL
)
NEW_ROW = re.compile(r"\\\\(?:\[[\d.]+\s*[a-z]+\])?")
STARTS_WITH_RELATION = re.compile(
    r"[$\s]*(?:[=>≤≥≠]|<(?![a-z/])|\\(?:leq?|geq?|neq?|sim)\b)"
)
JOINING_WORD = re.compile(
    r"\s*(?:\\q?quad)?\s*\\text\{\s*(या|और|अथवा|तथा|एवं)\s*\}\s*(?:\\q?quad)?\s*"
)
# √(6)x and √10: what the root covers, with at most one bracket inside another.
ROOT = re.compile(r"√\s*(?:\(((?:[^()]|\([^()]*\))+)\)|(\d+(?:\.\d+)?))")


def to_latex(text: str) -> str:
    # A number cut by a line break, as in "- 0." and "3", is one number again.
    whole = SPLIT_DECIMAL.sub(r"\1.", text.strip())
    rooted = ROOT.sub(lambda m: rf"\sqrt{{{m[1] or m[2]}}}", whole)
    return BARE_FUNCTION.sub(r"\\\1 ", plain_form(rooted)).strip()


def _tree(latex: str) -> Node | None:
    try:
        return parse(latex)
    except ParseError:
        return None


def _marked(source: str) -> list[Part]:
    """Maths that Sarvam marked itself, such as x = 2 or two equations joined by या."""
    latex = to_latex(source)
    pieces = JOINING_WORD.split(latex)
    if len(pieces) == 1 or any(_tree(piece) is None for piece in pieces[::2]):
        return [_equation(latex)]
    return [
        Prose(f" {piece} ") if n % 2 else _equation(piece)
        for n, piece in enumerate(pieces)
    ]


def _equation(latex: str) -> Part:
    """A lone x or 5 reads fine as prose."""
    tree = _tree(latex)
    if isinstance(tree, Num) or (isinstance(tree, Sym) and len(tree.name) == 1):
        return Prose(latex)
    return Equation(latex)


def _trim(run: str) -> str:
    """The part of a run that can be maths, without item numbers and loose brackets."""
    core = run.strip()
    if number := ITEM_NUMBER.match(core):
        core = core[number.end() :]
    core = core.rstrip(" .\n")
    if core.startswith("(") and core.count("(") > core.count(")"):
        core = core[1:]
    if core.endswith(")") and core.count(")") > core.count("("):
        core = core[:-1]
    return core.strip()


def _bare(run: str) -> list[Part]:
    """Maths written in a sentence without any mark, only if it can be read."""
    core = _trim(run)
    is_maths = (
        MATHS_SIGN.search(core)
        and re.search(r"[A-Za-z0-9]", core)
        and not NOT_MATHS.fullmatch(core)
        and not WORD.search(BARE_FUNCTION.sub("", core))
    )
    latex = to_latex(core)
    if not is_maths or _tree(latex) is None:
        return [Prose(run)]
    start = run.index(core)
    return [Prose(run[:start]), Equation(latex), Prose(run[start + len(core) :])]


def split_line(text: str) -> Line:
    parts: list[Part] = []
    position = 0
    for match in INLINE.finditer(text):
        parts.append(Prose(text[position : match.start()]))
        marked = next((group for group in match.groups()[:4] if group), None)
        parts += _marked(marked) if marked else _bare(match[5])
        position = match.end()
    return _joined([*parts, Prose(text[position:])])


def _joined(parts: list[Part]) -> Line:
    joined: list[Part] = []
    for part in parts:
        if isinstance(part, Prose) and joined and isinstance(joined[-1], Prose):
            joined[-1] = Prose(joined[-1].text + part.text)
        else:
            joined.append(part)
    return tuple(p for p in joined if isinstance(p, Equation) or p.text.strip())


def _formula_line(text: str) -> Line:
    """A line Sarvam calls a formula, where Hindi words belong to the equation."""
    if "$" in text or r"\(" in text or r"\[" in text or not MATHS_SIGN.search(text):
        return split_line(text)
    core = _trim(text)
    start = text.index(core)
    named = HINDI.sub(lambda m: rf"\text{{{m[0]}}}", core)
    rest = Prose(text[start + len(core) :].strip(" ."))
    return _joined([Prose(text[:start]), *_marked(named), rest])


def _join_steps(lines: list[str]) -> list[str]:
    """A line that starts with = goes on with the equation of the line before it."""
    joined: list[str] = []
    for line in lines:
        if joined and STARTS_WITH_RELATION.match(line):
            start = joined[-1].rstrip()
            mark = start[len(start.rstrip("$")) :]
            joined[-1] = f"{start.rstrip('$')} {line.strip(' $')}{mark}"
        else:
            joined.append(line)
    return joined


def _one_line_each(match: re.Match) -> str:
    """Marked maths written over several lines, as one marked line per equation."""
    source = next(group for group in match.groups() if group).strip()
    steps = STEPS.fullmatch(source)
    rows = NEW_ROW.split(steps[2].replace("&", " ")) if steps else [source]
    lines = [" ".join(row.split()) for row in rows if row.strip()]
    return "\n".join(f"$${line}$$" for line in _join_steps(lines))


class _TableReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            if not self.rows:
                self.rows.append([])
            self.rows[-1].append("")
        elif tag in ("sup", "sub"):
            self._add(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag in ("sup", "sub"):
            self._add(f"</{tag}>")

    def handle_data(self, data):
        self._add(data)

    def _add(self, text: str) -> None:
        if self.rows and self.rows[-1]:
            self.rows[-1][-1] += text


def _table(text: str) -> Block | None:
    reader = _TableReader()
    reader.feed(text)
    rows = tuple(tuple(split_line(cell) for cell in row) for row in reader.rows if row)
    return Block("table", rows=rows) if rows else None


def _paragraphs(text: str) -> list[str]:
    """Blank lines and bullets start a new paragraph; other line breaks do not."""
    parts = re.split(r"\n\s*\n|\n?(?=•)", text)
    return [" ".join(part.split()) for part in parts if part.strip()]


def _text_blocks(text: str) -> list[Block]:
    blocks: list[Block] = []
    for paragraph in _paragraphs(text):
        is_item = paragraph.startswith("•")
        line = split_line(paragraph.lstrip("• "))
        if is_item and blocks and blocks[-1].kind == "list":
            blocks[-1] = Block("list", (*blocks[-1].lines, line))
        elif line:
            blocks.append(Block("list" if is_item else "text", (line,)))
    return blocks


def read_block(tag: str, text: str) -> list[Block]:
    if tag == "table" and (table := _table(text)):
        return [table]
    if not text.strip():
        return [Block("image")] if tag == "image" else []
    text = DISPLAY.sub(_one_line_each, text)
    text = "\n".join(_join_steps(text.split("\n")))
    if tag == "section-title":
        lines = [split_line(line) for line in text.split("\n") if line.strip()]
        return [Block("heading", (line,)) for line in lines]
    if tag == "formula" and "•" not in text:
        lines = [_formula_line(line) for line in text.split("\n") if line.strip()]
        return [Block("formula", tuple(lines))]
    return _text_blocks(text)


def read_document(blocks: list[dict]) -> list[Block]:
    """Sarvam's blocks in reading order. Nothing it read is left out."""
    ordered = sorted(blocks, key=lambda block: block.get("reading_order") or 0)
    return [
        block
        for raw in ordered
        for block in read_block(raw.get("layout_tag") or "", raw.get("text") or "")
    ]


def _all_lines(blocks: list[Block]) -> list[Line]:
    cells = [cell for block in blocks for row in block.rows for cell in row]
    return [line for block in blocks for line in block.lines] + cells


def equations_in(blocks: list[Block]) -> list[str]:
    parts = [part for line in _all_lines(blocks) for part in line]
    return [part.latex for part in parts if isinstance(part, Equation)]
