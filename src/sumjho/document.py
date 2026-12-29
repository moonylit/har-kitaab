"""Turn the blocks Sarvam reads from a page into prose and equations, in order."""

import re
from dataclasses import dataclass, replace
from html.parser import HTMLParser

from sumjho.equation import Node, Num, ParseError, Sym, Text, parse
from sumjho.layout import (
    Columns,
    cut_columns,
    cut_options,
    with_lost_marks,
    with_short_forms,
)
from sumjho.notation import plain_form
from sumjho.tokens import BARE_FUNCTIONS
from sumjho.working import (
    Steps,
    column_steps,
    cut_division,
    division_steps,
    is_division,
    ladder_steps,
    ladders_beside,
    plain,
)

# Books may print the digits of their own script: Hindi, Bengali, Telugu and Tamil.
DIGITS = str.maketrans(
    {chr(zero + n): str(n) for zero in (0x966, 0x9E6, 0xC66, 0xBE6) for n in range(10)}
)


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
class Cell:
    """head is "col" or "row" if the cell names a column or a row."""

    line: Line
    columns: int = 1
    rows: int = 1
    head: str = ""


@dataclass(frozen=True)
class Block:
    """kind is heading, text, list, formula, table, image or footer.

    Only a table has rows of cells.
    """

    kind: str
    lines: tuple[Line, ...] = ()
    rows: tuple[tuple[Cell, ...], ...] = ()
    # Left, top, right and bottom on the picture of the page, each from 0 to 1.
    place: tuple[float, ...] = ()
    # What is said for each line or row of a sum worked out on paper, if it is one.
    steps: tuple[Steps, ...] = ()


INLINE = re.compile(
    r"\$\$(.+?)\$\$|\$(.+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]"
    # A comma, colon or ' inside 45,678 or 2:3 or f'(x) does not end the maths.
    r"|((?:[^\u0900-\u0d7f,;:?!'\"‘’“”|•$]|(?<=\d),(?=\d\d)|(?<=[A-Za-z])'(?=\s?[(=])"
    r"|(?<=\d)::?(?=\d)|(?<=[A-Z]):(?=[A-Z])|(?<=\d\s)::?(?=\s\d+\s*(?:[=:\u0900-\u0d7f]|$)))+)",
    re.DOTALL,
)
MATHS_SIGN = re.compile(
    r"[=+<>/^√×÷±∓≠≤≥≈≡≅∝∠△∥∦⊥²³¹⁰⁴-⁹ⁿ⁻₀-₉∼−–-]|[∴∵→⇒⇔∈∉⊂⊆⊄⊃⊇∪∩∀∃∘∞∑∏∫½¼¾⅓⅔]"
    r"|[∆➔⟶⟹⟺←↔↦⇌∧∨¬⊕⊖⊗⊙∂∇≪≫≃≍≜≮≯≢≇≁≲≳≦≧⩽⩾⊊⊋⊈⊅∋∄∖⋂⋃⟨⟩⌊⌋⌈⌉‖∣∤∬∭∮∐∡⊤⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞∛∜\u2200-\u22ff\u2a00-\u2aff]"
    r"|<su[pb]>|\\[a-z]"
)
# Units, ranges such as 10-12 and dates such as 25/12/2026 are not equations.
NOT_MATHS = re.compile(
    r"[\d.]+\s*(km/h|[ck]?m/s[²³]?|[ckm]?m[²³]?)|\d+\s?[-–]\s?\d+|\d+([-/.]\d+){2,}|.*(www\.|https?:|@).*",
    re.DOTALL,
)
WORD = re.compile(r"(?<!\\)(?<![a-z])[a-z]{4,}")
# English words around maths, as in "If x = 2 or y = 3". Three letters or fewer may also be
# a product such as xyz, so of these only the common words count.
FUNCTION = rf"(?:{'|'.join(BARE_FUNCTIONS)})[a-z]?(?![A-Za-z])"
ENGLISH_WORD = (
    r"(?<![\\A-Za-z])(?:(?:e\.g|i\.e|viz|etc|[Ff]ig|Ex|No|Eq|Rs)\."
    rf"|(?!{FUNCTION})(?:[A-Za-z][a-z]{{3,}}"
    r"|[Aa](?:re|nd|ny|ll|dd|s|t|n)|[Bb](?:ut|e|y)|[Cc]an|[Dd]o|[Ee]ach|[Ff](?:or|ind|ig)"
    r"|[Gg]et|[Hh](?:as|ow|ad)|[Ii](?:f|s|n|t|ts)|[Ll]et|[Mm]ay|[Nn]o[tw]?|[Oo](?:f|n|r|ne|ur|ut)"
    r"|[Pp](?:er|ut)|[Ss](?:o|um|ee|ay|ix|et)|[Tt](?:he|o|wo|en|ry|hus|h)|[Uu](?:s|se|p)"
    r"|[Ww](?:e|as|hy|ho)|[Yy](?:ou|es)))(?![A-Za-z])"
)
ENGLISH_WORDS = re.compile(rf"({ENGLISH_WORD}(?:[\s-]+{ENGLISH_WORD})*)")
# Two words side by side, or one of the short words that join a sentence.
IN_SENTENCE = re.compile(
    rf"{ENGLISH_WORD}[\s-]+{ENGLISH_WORD}|(?<![\\A-Za-z])[A-Za-z]?[a-z]{{1,2}}(?![A-Za-z])"
)
ENGLISH_LABEL = re.compile(rf"\s*{ENGLISH_WORDS.pattern}\s*:\s")
ITEM_NUMBER = re.compile(r"(\d{1,2}[.)]|\([a-z0-9]{1,4}\))\s+(?=[\w(\\√])")
# (ii) numbers a part of an exercise; (x) alone is more often part of f (x).
PART = r"\((?:i{1,3}|iv|vi{0,3}|ix)\)"
PART_INSIDE = re.compile(rf"(?:(?<=\s)|^)({PART})(?=\s)")
STARTS_ITEM = rf"(?:{PART}|\([a-h\u0900-\u0d7f]\)|[1-9]\d?\.)\s"
NEXT_PART = re.compile(rf"\s+(?={PART}\s+[^\s\u0900-\u0d7f])")
REMARK = re.compile(r"\s*\(\s*[\u0900-\u0d7f][\u0900-\u0d7f\s?!,]*\)\s*$")
# "हल :" before an equation is no ratio.
LABEL = re.compile(r"\s*[\u0900-\u0d7f][\u0900-\u0d7f\s]*:\s")
INDIAN_WORDS = re.compile(r"[\u0900-\u0d7f]+(?:\s+[\u0900-\u0d7f]+)*")
WORDS_IN_FONT = re.compile(
    r"\\(?:math(?:rm|bf|it|sf)|text(?:bf|it|rm|sf)|[mhf]box|operatorname)"
    r"\s*\{([^{}]*[\u0900-\u0d7f][^{}]*)\}"
)
TEXT_COMMAND = re.compile(r"(\\text\s*\{[^{}]*\})")
SPLIT_DECIMAL = re.compile(r"([-+=(/×−–]\s*\d+)\.\s+(?=\d)")
# b/2a means b over 2a, but 25/4x² means 25/4 times x².
LETTER_OVER = re.compile(r"(?<=[A-Za-z)²³])\s*/\s*(\d+[a-z][²³]?)(?![A-Za-z(^])")
BARE_FUNCTION = re.compile(
    # "log" may also start a word, such as logic.
    rf"(?<![\\a-z])({'|'.join(BARE_FUNCTIONS)}(?![a-z][a-z]))"
)
DISPLAY = re.compile(
    r"\$\$(.+?)\$\$|\\\[(.+?)\\\]|(\\begin\{(\w+\*?)\}.+?\\end\{\4\})|\$([^$]+)\$",
    re.DOTALL,
)
STEPS = re.compile(
    r"\\begin\{(aligned|align\*?|gathered|split)\}(.+)\\end\{\1\}", re.DOTALL
)
NEW_ROW = re.compile(r"\\\\(?:\[[\d.]+\s*[a-z]+\])?")
STARTS_WITH_RELATION = re.compile(
    r"[$\s]*(?:[=>≤≥≠≈]|<(?![a-z/])|\\(?:leq?|geq?|neq?|sim|approx)\b)"
)
JOINING_WORD = re.compile(
    r"\s*(?:\\q?quad)?\s*\\text\{\s*(या|और|अथवा|तथा|एवं|किंवा|आणि|व|বা|অথবা|এবং|ও"
    r"|లేదా|మరియు|அல்லது|மற்றும்)\s*\}\s*(?:\\q?quad)?\s*"
)
# √(6)x and √10: what the root covers, with at most one bracket inside another.
ROOT = re.compile(r"√\s*(?:\(((?:[^()]|\([^()]*\))+)\)|(\d+(?:\.\d+)?))")

# A page number, a web address or both. Sarvam may also call a last question a footer.
FOOT_WORD = r"(?:\d+|(?:https?://|www\.)\S+)"
FOOT = re.compile(rf"\s*{FOOT_WORD}(?:\s+{FOOT_WORD})*\s*")

# The longest working on one page, in lines.
MOST_LINES = 60
# More than any table on a page has, in case a size was read wrongly.
MOST_CELLS = 50


def _named_words(latex: str) -> str:
    """Indian words inside LaTeX as \\text, so an equation with words can be read."""
    latex = WORDS_IN_FONT.sub(r"\\text{\1}", latex)
    pieces = TEXT_COMMAND.split(latex)
    return "".join(
        piece if n % 2 else INDIAN_WORDS.sub(lambda m: rf"\text{{{m[0]}}}", piece)
        for n, piece in enumerate(pieces)
    )


def _english_named(text: str) -> str:
    return ENGLISH_WORDS.sub(lambda words: rf"\text{{{words[0]}}}", text)


def to_latex(text: str) -> str:
    # A number cut by a line break, as in "- 0." and "3", is one number again.
    whole = SPLIT_DECIMAL.sub(r"\1.", text.strip())
    fractions = LETTER_OVER.sub(r"/(\1)", whole)
    rooted = ROOT.sub(lambda m: rf"\sqrt{{{m[1] or m[2]}}}", fractions)
    return BARE_FUNCTION.sub(r"\\\1 ", plain_form(rooted)).strip()


def _tree(latex: str) -> Node | None:
    try:
        return parse(latex)
    except ParseError:
        return None


def _marked(source: str) -> list[Part]:
    """Maths that Sarvam marked itself, such as x = 2 or two equations joined by या."""
    options = cut_options(source)
    if len(options) > 1:
        return [
            part
            for n, piece in enumerate(options)
            for part in ([Prose(f" {piece} ")] if n % 2 else _marked(piece))
            if piece.strip()
        ]
    latex = to_latex(_named_words(source))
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
        lone = tree.text if isinstance(tree, Num) else tree.name
        return Prose(lone if "\\" in latex else latex)
    if isinstance(tree, Text):
        return Prose(f" {tree.text} ")
    return Equation(latex)


def _trim(run: str) -> str:
    """The part of a run that can be maths, without item numbers and loose brackets."""
    core = run.strip()
    if number := ITEM_NUMBER.match(core):
        core = core[number.end() :]
    # What is left of "संख्या = 45 - x (" beside the Hindi words is only 45 - x.
    core = core.lstrip(" \n=)]").rstrip(" .\n=([")
    if core.startswith("(") and core.count("(") > core.count(")"):
        core = core[1:]
    for opening, closing in ("()", "[]"):
        if core.endswith(closing) and core.count(closing) > core.count(opening):
            core = core[:-1]
    return core.strip()


def _bare(run: str) -> list[Part]:
    pieces = PART_INSIDE.split(run)
    return [
        part
        for n, piece in enumerate(pieces)
        for part in ([Prose(piece)] if n % 2 else _bare_piece(piece))
    ]


def _bare_piece(run: str) -> list[Part]:
    """Maths written in a sentence without any mark, only if it can be read."""
    core = _trim(run)
    if ENGLISH_WORDS.search(run) and not NOT_MATHS.fullmatch(core):
        return [
            part
            for n, piece in enumerate(ENGLISH_WORDS.split(run))
            if piece
            for part in ([Prose(piece)] if n % 2 else _bare_piece(piece))
        ]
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
    options = cut_options(text)
    if len(options) > 1:
        return _joined(
            [
                part
                for n, piece in enumerate(options)
                for part in ([Prose(piece)] if n % 2 else split_line(piece))
            ]
        )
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
    """A line Sarvam calls a formula, where Indian words belong to the equation."""
    is_marked = "$" in text or r"\(" in text or r"\[" in text
    has_parts = PART_INSIDE.search(_trim(text)) or len(cut_options(text)) > 1
    if is_marked or not MATHS_SIGN.search(text) or has_parts:
        return split_line(text)
    if label := LABEL.match(text) or ENGLISH_LABEL.match(text):
        return _joined([Prose(label[0]), *_formula_line(text[label.end() :])])
    if remark := REMARK.search(text):
        return _joined([*_formula_line(text[: remark.start()]), Prose(remark[0])])
    core = _trim(text)
    start = text.index(core)
    if ENGLISH_WORDS.search(core):
        # Area = length × breadth is one equation, but "If x = 2" is a sentence.
        named = _english_named(core)
        if IN_SENTENCE.search(core) or _tree(to_latex(named)) is None:
            return split_line(text)
        return _joined([Prose(text[:start]), *_marked(named)])
    named = INDIAN_WORDS.sub(lambda m: rf"\text{{{m[0]}}}", core)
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
    if is_division(source.split(r"\\")[0]):
        lines = [line.strip() for line in NEW_ROW.split(source) if line.strip()]
        return "\n".join(f"$${line}$$" for line in lines)
    steps = STEPS.fullmatch(source)
    if match[5] and not steps:
        return match[0]
    rows = NEW_ROW.split(steps[2].replace("&", " ")) if steps else [source]
    lines = [" ".join(row.split()) for row in rows if row.strip()]
    return "\n".join(f"$${line}$$" for line in _join_steps(lines))


def _span(attributes: dict[str, str | None], name: str) -> int:
    value = attributes.get(name) or ""
    return min(max(int(value), 1), MOST_CELLS) if value.isdecimal() else 1


def _is_name(line: Line) -> bool:
    """x, θ or a word names something, but 29 or 3/5 is data. Empty is the corner."""
    text = "".join(p.latex if isinstance(p, Equation) else p.text for p in line)
    return not text.strip() or bool(re.search(r"[^\W\d_]", text.replace(r"\frac", "")))


def _with_heads(rows: list[list[Cell]]) -> tuple[tuple[Cell, ...], ...]:
    """The first row and column name the others, unless the corner is a number."""
    corner = rows[0][0]
    width = sum(cell.columns for cell in rows[0])
    has_heads = (
        len(rows) > corner.rows and width > corner.columns and _is_name(corner.line)
    )
    if not has_heads:
        return tuple(map(tuple, rows))
    named = []
    # How many more rows each column is still filled by a tall cell from above.
    filled = [0] * (width + MOST_CELLS)
    for n, row in enumerate(rows):
        cells, column = [], 0
        left = [max(count - 1, 0) for count in filled]
        for cell in row:
            while column < len(filled) - 1 and filled[column]:
                column += 1
            is_row_name = column < corner.columns
            head = "col" if n < corner.rows else "row" if is_row_name else ""
            cells.append(replace(cell, head=head))
            for taken in range(column, min(column + cell.columns, len(left))):
                left[taken] = cell.rows - 1
            column += cell.columns
        filled = left
        named.append(tuple(cells))
    return tuple(named)


class _TableReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self.spans: list[list[tuple[int, int]]] = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._add_row()
        elif tag in ("td", "th"):
            if not self.rows:
                self._add_row()
            self.rows[-1].append("")
            sizes = dict(attrs)
            self.spans[-1].append((_span(sizes, "colspan"), _span(sizes, "rowspan")))
        elif tag in ("sup", "sub"):
            self._add(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag in ("sup", "sub"):
            self._add(f"</{tag}>")

    def handle_data(self, data):
        self._add(data)

    def _add_row(self) -> None:
        self.rows.append([])
        self.spans.append([])

    def _add(self, text: str) -> None:
        if self.rows and self.rows[-1]:
            self.rows[-1][-1] += text


def _table(text: str) -> Block | None:
    reader = _TableReader()
    reader.feed(text)
    rows = [
        [Cell(split_line(text), *span) for text, span in zip(texts, spans, strict=True)]
        for texts, spans in zip(reader.rows, reader.spans, strict=True)
        if texts
    ]
    return Block("table", rows=_with_heads(rows)) if rows else None


def _cell_line(text: str) -> Line:
    """12, 15, 18 is a list of numbers; everything else may be maths."""
    if not text or re.fullmatch(r"[\d\s,.]+", text):
        return (Prose(text),) if text else ()
    return split_line(text if "$" in text else f"${text}$")


def _columns_block(columns: Columns) -> Block:
    """One column is working line by line, such as a long division."""
    joined = [" ".join(filter(None, row)) for row in columns.rows]
    is_working = any(map(is_division, joined)) or column_steps(joined)
    if is_working or all(sum(map(bool, row)) <= 1 for row in columns.rows):
        return Block("formula", tuple(filter(None, map(_cell_line, joined))))
    width = max(map(len, columns.rows))
    rows = [[*row, *[""] * (width - len(row))] for row in columns.rows]
    return Block(
        "table", rows=_with_heads([[Cell(_cell_line(c)) for c in row] for row in rows])
    )


def _paragraphs(text: str) -> list[str]:
    """Blank lines, bullets and numbered parts start a new paragraph."""
    parts = re.split(rf"\n\s*\n|\n?(?=•)|\n(?=\s*{STARTS_ITEM})", text)
    items = [
        piece
        for part in parts
        for piece in (NEXT_PART.split(part) if re.match(PART, part.strip()) else [part])
    ]
    return [" ".join(item.split()) for item in items if item.strip()]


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
    if tag == "image":
        return [Block("image", ((Prose(" ".join(text.split())),),))]
    pieces = cut_columns(with_lost_marks(text))
    if any(isinstance(piece, Columns) for piece in pieces):
        return [
            block
            for piece in pieces
            for block in (
                [_columns_block(piece)]
                if isinstance(piece, Columns)
                else read_block(tag, piece)
            )
        ]
    text = DISPLAY.sub(_one_line_each, text)
    text = "\n".join(_join_steps(text.split("\n")))
    if tag == "section-title":
        lines = [split_line(line) for line in text.split("\n") if line.strip()]
        return [Block("heading", (line,)) for line in lines]
    if FOOT.fullmatch(text) and tag in ("footer", "page-number"):
        return [Block("footer", (split_line(" ".join(text.split())),))]
    if tag == "formula" and "•" not in text:
        lines = [_formula_line(line) for line in text.split("\n") if line.strip()]
        return [Block("formula", tuple(lines))]
    return _text_blocks(text)


def read_document(blocks: list[dict]) -> list[Block]:
    """Sarvam's blocks in reading order. Nothing it read is left out.

    Only a header that the next block starts with goes, because it is there twice.
    """
    by_order = _side_work_after_answer(
        sorted(blocks, key=lambda block: block.get("reading_order") or 0)
    )
    texts = [(block.get("text") or "").strip() for block in by_order]
    ordered = [
        block
        for block, text, after in zip(by_order, texts, [*texts, ""][1:], strict=True)
        if block.get("layout_tag") != "header" or not after.startswith(text)
    ]
    return _with_steps(
        [
            replace(block, place=tuple(raw.get("bbox_norm") or ()))
            for raw in ordered
            for block in read_block(
                raw.get("layout_tag") or "",
                with_short_forms((raw.get("text") or "").translate(DIGITS)),
            )
        ]
    )


# A question or a solved example, and the working that a book puts beside its answer.
ASKS = re.compile(
    r"[\s*#$]*(?:प्रश्न|प्रश्‍न|उदाहरण|उदा|সমস্যা|উদাহরণ|প্রশ্ন|ఉదాహరణ|ప్రశ్న|எடுத்துக்காட்டு|கேள்வி"
    r"|Question|Example|Ques|Q)[\s.:]*\d"
)
IS_WORKING = re.compile(
    r"overline\s*\{\s*\\?\)|longdiv|\barray|<table|^\s*\d*\s*\|\s*\d", re.MULTILINE
)
# Where the right half of a page starts, and how much two places may differ.
RIGHT_HALF = 0.5
NEARLY = 0.012


def _side_work_after_answer(blocks: list[dict]) -> list[dict]:
    """The working on the right of an answer is heard after it, not in the middle of it.

    Only if the page shows it clearly: a question on the left, and beside it a sum with
    no question of its own. Any other page keeps the order in which Sarvam read it.
    """
    places = [tuple(block.get("bbox_norm") or ()) for block in blocks]
    if any(len(place) != 4 for place in places):
        return blocks
    texts = [block.get("text") or "" for block in blocks]
    is_right = [place[0] >= RIGHT_HALF for place in places]
    asks = [bool(ASKS.match(text)) for text in texts]
    if any(right and ask for right, ask in zip(is_right, asks, strict=True)):
        return blocks
    tops = sorted(place[1] for place, ask in zip(places, asks, strict=True) if ask)

    def question(n: int) -> int:
        """The question beside which a block stands; 0 is above the first one."""
        middle = (places[n][1] + places[n][3]) / 2
        return sum(top - NEARLY <= middle for top in tops)

    moved: dict[int, list[int]] = {}
    for number in range(1, len(tops) + 1):
        side = [
            n for n, right in enumerate(is_right) if right and question(n) == number
        ]
        left = [
            n for n, right in enumerate(is_right) if not right and question(n) == number
        ]
        if left and any(IS_WORKING.search(texts[n]) for n in side):
            moved[left[-1]] = sorted(side, key=lambda n: places[n][1])
    taken = {n for side in moved.values() for n in side}
    order = [
        n
        for block in range(len(blocks))
        if block not in taken
        for n in (block, *moved.get(block, ()))
    ]
    return [blocks[n] for n in order]


def _source(line: Line) -> str:
    return "".join(p.latex if isinstance(p, Equation) else p.text for p in line)


def _with_steps(blocks: list[Block]) -> list[Block]:
    """Tells a sum worked out on paper step by step; Sarvam may cut it anywhere."""
    blocks = [part for block in blocks for part in _cut_working(block)]
    places = [
        (n, number)
        for n, block in enumerate(blocks)
        for number in range(len(block.lines))
    ]
    said: dict[tuple[int, int], Steps] = {}
    position = 0
    while position < len(places):
        run = []
        last = places[position][0]
        for n, number in places[position : position + MOST_LINES]:
            # A table or a picture in between has no lines, but ends the working.
            if blocks[n].kind not in ("formula", "text") or n > last + 1:
                break
            last = n
            run.append(_source(blocks[n].lines[number]))
        steps = division_steps(run) if run and is_division(run[0]) else []
        said |= zip(places[position:], steps, strict=False)
        position += len(steps) or 1
    told = []
    for n, block in enumerate(blocks):
        steps = tuple(said.get((n, number), ()) for number in range(len(block.lines)))
        if block.kind == "table":
            steps = tuple(ladder_steps(_cell_sources(block)))
        elif block.kind == "formula" and not any(steps):
            steps = tuple(column_steps(list(map(_source, block.lines))))
        told.append(replace(block, steps=steps) if any(steps) else block)
    return told


def _cell_sources(block: Block) -> list[tuple[str, ...]]:
    is_plain = all(c.columns == c.rows == 1 for row in block.rows for c in row)
    return (
        [tuple(_source(c.line) for c in row) for row in block.rows] if is_plain else []
    )


def _cut_working(block: Block) -> list[Block]:
    """Tables side by side each on their own, and a division as the lines of the book."""
    if block.kind in ("formula", "text") and len(block.lines) == 1:
        pieces = cut_division(_source(block.lines[0]))
        if len(pieces) > 1:
            return [
                replace(block, kind="formula", lines=tuple(map(_cell_line, pieces)))
            ]
    rows = _cell_sources(block)
    if not rows or len({len(row) for row in rows}) > 1:
        return [block]
    return [
        replace(
            block,
            rows=tuple(
                (row[left], row[right])
                for row in block.rows
                if row[left].line or row[right].line
            ),
        )
        for left, right in ladders_beside([list(map(plain, row)) for row in rows])
    ] or [block]


def _all_lines(blocks: list[Block]) -> list[Line]:
    """In the order of the page."""
    return [
        line
        for block in blocks
        for line in (*block.lines, *(cell.line for row in block.rows for cell in row))
    ]


def equations_in(blocks: list[Block]) -> list[str]:
    parts = [part for line in _all_lines(blocks) for part in line]
    return [part.latex for part in parts if isinstance(part, Equation)]
