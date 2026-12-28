"""Find what a school book sets out on the page: options, working in columns, short forms."""

import re
from dataclasses import dataclass

# A Hindi letter with its vowel signs.
HINDI = "\u0900-\u096f\u0971-\u097f"
SHORT_SIGN = "\u0970"
# The small ring of म०स० comes back as a zero, a degree sign or an o.
RING = r"(?:\^?\s*\{?\s*\\circ\b\s*\}?|\^\s*\{?\s*[0oO]\s*\}?|[0०°∘oO](?![\d.]\d|\d|[A-Za-z]))"
SPACED = re.compile(rf"(?<![{HINDI}])([मल])\s?{RING}\s?स\s?(?:{RING})?")
SHORTENED = re.compile(rf"(?<=[{HINDI}])(?<![०-९।]){RING}")
IN_TEXT = re.compile(
    rf"\\text\{{([^{{}}]*[{HINDI}])\s*\}}\s*\^?\s*\{{?\s*\\circ\b\s*\}}?"
)

ARRAY = re.compile(
    r"\\begin\{(array|tabular)\}\s*(?:\[\w\])?\s*\{(?:[^{}]|\{[^{}]*\})*\}"
    r"((?:(?!\\begin\{(?:array|tabular)\}).)*?)\\end\{\1\}",
    re.DOTALL,
)
# Inside these an array is a matrix or a function given in lines.
BRACKET_BEFORE = re.compile(r"(?:\\left\s*)?(?:[(\[|.]|\\\{|\\[lv][vV]?ert|\\\|)\s*$")
MARKED = re.compile(
    r"\$\$(.+?)\$\$|\\\[(.+?)\\\]|\$(.+?)\$|\\\((.+?)\\\)"
    r"|(\\begin\{(?:array|tabular)\}.+?\\end\{(?:array|tabular)\})",
    re.DOTALL,
)
ROW_END = re.compile(r"\\\\(?:\s*\[[^\]]*\])?")
RULE = re.compile(r"\\(?:hline|toprule|midrule|bottomrule)|\\cline\s*\{[^{}]*\}")
WIDE = re.compile(r"\\multi(?:column|row)\s*\{[^{}]*\}\s*\{[^{}]*\}\s*\{([^{}]*)\}")

# (a) or (1) before one of the answers to choose from.
OPTION = re.compile(
    r"\(\s*(?:\\(?:text|mathrm|mathit)\s*\{\s*)?([a-e]|[1-5])\s*\}?\s*\)"
)
NOT_AN_ANSWER = re.compile(
    r"\s*(?:[=+*/^)_]|\\(?:times|div|cdot)\b|[×÷]|" + OPTION.pattern + ")"
)

# Sarvam may lose the marks of an array: "arrayc|l 3 & 12, 15 2 & 4, 5 array".
LOST_ARRAY = re.compile(
    r"(?<![\\{A-Za-z])(array|tabular)\s*\{?\s*((?:[|\s]*[lcr])+[|\s]*)\}?"
    r"(?=[\s\d\\&])([^$]*?&[^$]*?)(?<![\\{A-Za-z])\1(?![A-Za-z])"
)
LOST_MATRIX = re.compile(
    r"(?<![\\{A-Za-z])([pbvBV]?matrix)\s([^$]*?&[^$]*?)(?<![\\{A-Za-z])\1(?![A-Za-z])"
)
# Between two cells, but not after a comma or beside a sign, as in "12, 15" or "a + b".
CELL_GAP = re.compile(r"(?<![,+*/=×÷(\s−-])\s+(?![,+*/=×÷)\s]|[−-]\s)")
COMMAND_GAP = re.compile(r"(\\[A-Za-z]+)\s+")
# 3 | 12, 15, 18 on lines of their own.
PIPED = re.compile(r"[ \t]*(\d*)[ \t]*\|[ \t]*(\d+(?:[ \t]*,[ \t]*\d+)*)[ \t]*")


@dataclass(frozen=True)
class Columns:
    """Working in columns, such as finding the LCM; each cell is text or LaTeX."""

    rows: tuple[tuple[str, ...], ...]


def with_short_forms(text: str) -> str:
    """म0स0 = 23 is the HCF, not "0 = 23"."""
    text = IN_TEXT.sub(rf"\\text{{\1{SHORT_SIGN}}}", text)
    text = SPACED.sub(rf"\1{SHORT_SIGN}स{SHORT_SIGN}", text)
    return SHORTENED.sub(SHORT_SIGN, text)


def with_lost_marks(text: str) -> str:
    """Tables whose LaTeX marks were lost, or that are drawn with |, as arrays again."""
    text = LOST_ARRAY.sub(_array_again, text)
    text = LOST_MATRIX.sub(_matrix_again, text)
    return _piped_as_arrays(text)


def _array_again(match: re.Match) -> str:
    shape = "".join(match[2].split())
    width = sum(letter in "lcr" for letter in shape)
    rows = _rows_again(match[3], width)
    return rf"\begin{{array}}{{{shape}}} {rows} \end{{array}}"


def _matrix_again(match: re.Match) -> str:
    """The width that gives every place of the matrix exactly one number."""
    name, body = match[1], match[2]
    for width in range(2, body.count("&") + 2):
        rows = _rows_again(body, width).split(r" \\ ")
        cells = [cell.strip() for row in rows for cell in row.split("&")]
        is_full = all(row.count("&") == width - 1 for row in rows)
        if is_full and all(cell and not CELL_GAP.search(cell) for cell in cells):
            return rf"\begin{{{name}}} {r' \\ '.join(rows)} \end{{{name}}}"
    return match[0]


def _rows_again(body: str, width: int) -> str:
    """Without the ends of the rows, every last cell also holds the first of the next."""
    if r"\\" in body or width < 2:
        return body
    lines = [line for line in body.split("\n") if line.strip()]
    if len(lines) > 1 and all(line.count("&") == width - 1 for line in lines):
        return r" \\ ".join(lines)
    cells = COMMAND_GAP.sub("\\1\0", body).split("&")
    pieces = []
    for n, cell in enumerate(cells):
        pieces.append(cell.strip())
        if n and n % (width - 1) == 0 and n + 1 < len(cells):
            gaps = list(CELL_GAP.finditer(pieces[-1]))
            whole = pieces.pop()
            # Nothing stands before the last row of an LCM table.
            end = gaps[-1] if gaps else None
            before = whole[: end.start()] if end else whole
            pieces.append(rf"{before} \\ {whole[end.end() :] if end else ''}")
    return " & ".join(pieces).replace("\0", " ")


def _piped_as_arrays(text: str) -> str:
    done: list[str] = []
    rows: list[re.Match] = []
    for line in [*text.split("\n"), None]:
        row = None if line is None else PIPED.fullmatch(line)
        if row:
            rows.append(row)
            continue
        if len(rows) > 1:
            body = r" \\ ".join(f"{row[1]} & {row[2]}" for row in rows)
            done.append(rf"\begin{{array}}{{c|l}} {body} \end{{array}}")
        else:
            done += [row[0] for row in rows]
        rows = []
        done += [] if line is None else [line]
    return "\n".join(done)


def _columns(body: str) -> Columns:
    rows = []
    for row in ROW_END.split(WIDE.sub(r"\1", RULE.sub(" ", body))):
        cells = tuple(cell.strip() for cell in re.split(r"(?<!\\)&", row))
        if any(cells):
            rows.append(cells)
    return Columns(tuple(rows))


def cut_columns(text: str) -> list[str | Columns]:
    """The text with every array that is no matrix taken out, in the same order."""
    pieces: list[str | Columns] = []
    position = 0
    for marked in MARKED.finditer(text):
        inside = next(group for group in marked.groups() if group)
        found = [
            array
            for array in ARRAY.finditer(inside)
            if not BRACKET_BEFORE.search(inside[: array.start()])
        ]
        if not found:
            continue
        pieces.append(text[position : marked.start()])
        done = 0
        for array in found:
            pieces += [_marked_again(inside[done : array.start()]), _columns(array[2])]
            done = array.end()
        pieces.append(_marked_again(inside[done:]))
        position = marked.end()
    pieces.append(text[position:])
    return [p for p in pieces if isinstance(p, Columns) or p.strip()]


def _marked_again(latex: str) -> str:
    """What stands beside the columns, unless it only made a gap."""
    said = re.sub(r"\\(?:q?quad|hspace\{[^}]*\}|[,;:! ])|[\s,.~]", "", latex)
    return f"$${latex.strip()}$$" if said else ""


def cut_options(text: str) -> list[str]:
    """[before, "(a)", answer, "(b)", answer ...], or only the text without options.

    (a) 15/17 (b) 16/17 must not become one long fraction, but f(a) - f(b) stays whole.
    """
    found: list[re.Match] = []
    for mark in OPTION.finditer(text):
        before = text[: mark.start()].rstrip()[-1:]
        touches = mark.start() and not text[mark.start() - 1].isspace()
        is_input = touches and (before.isalpha() or before in "\\^_{(")
        if (
            is_input
            or before in tuple("=+-*/×÷")
            or NOT_AN_ANSWER.match(text, mark.end())
        ):
            continue
        wanted = chr(ord(found[-1][1]) + 1) if found else None
        if wanted is None:
            if mark[1] in "ab12":
                found = [mark]
        elif mark[1] == wanted:
            found.append(mark)
    starts_late = found and found[0][1] in "b2" and found[0].start() == 0
    if len(found) < 2 or starts_late:
        return [text]
    pieces, position = [], 0
    for mark in found:
        pieces += [text[position : mark.start()], f"({mark[1]})"]
        position = mark.end()
    pieces.append(text[position:])
    # A mark inside $...$ is cut later, when that equation is read.
    return [text] if any(piece.count("$") % 2 for piece in pieces) else pieces
