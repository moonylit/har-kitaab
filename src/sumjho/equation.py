"""Parse LaTeX equations into a tree. Anything not understood raises ParseError."""

import re
from dataclasses import dataclass
from functools import partial

from sumjho import signs
from sumjho.tokens import FUNCTIONS, ParseError, tokens

__all__ = ["FUNCTIONS", "ParseError", "parse"]


@dataclass(frozen=True)
class Num:
    text: str


@dataclass(frozen=True)
class Recurring:
    """0.1666... is written with "0.1" as the start and "6" under the bar."""

    start: str
    digits: str


@dataclass(frozen=True)
class Sym:
    name: str


@dataclass(frozen=True)
class Func:
    name: str


@dataclass(frozen=True)
class Text:
    text: str


@dataclass(frozen=True)
class Op:
    name: str


@dataclass(frozen=True)
class Row:
    items: tuple["Node", ...]


@dataclass(frozen=True)
class Group:
    """closing is only given if it does not match, as in the interval (a, b]."""

    opening: str
    body: "Node"
    closing: str = ""


@dataclass(frozen=True)
class Bars:
    body: "Node"


@dataclass(frozen=True)
class Frac:
    top: "Node"
    bottom: "Node"


@dataclass(frozen=True)
class Mixed:
    whole: Num
    part: Frac


@dataclass(frozen=True)
class Derivative:
    """dy/dx, or d/dx if of is None. order is the 2 in a second derivative."""

    of: "Node | None"
    by: "Node"
    order: "Node | None" = None


@dataclass(frozen=True)
class Root:
    body: "Node"
    index: "Node | None" = None


@dataclass(frozen=True)
class Script:
    base: "Node"
    sub: "Node | None" = None
    sup: "Node | None" = None


@dataclass(frozen=True)
class Suffix:
    """Something said after the body, such as ! or % or a prime."""

    body: "Node"
    mark: str


@dataclass(frozen=True)
class Above:
    """A bar, vector arrow, hat or arc drawn over the body."""

    mark: str
    body: "Node"


@dataclass(frozen=True)
class Choose:
    """kind is C for combinations and P for permutations."""

    kind: str
    top: "Node"
    bottom: "Node"


@dataclass(frozen=True)
class Big:
    """A sum, product, integral or limit; what follows stays in the row."""

    name: str
    low: "Node | None" = None
    high: "Node | None" = None


@dataclass(frozen=True)
class Matrix:
    """kind is matrix, determinant or lines (the rows after one curly bracket)."""

    kind: str
    rows: tuple[tuple["Node", ...], ...]


def is_value_and_condition(cells: tuple["Node", ...]) -> bool:
    """x, & x ≥ 0 in a function given in lines: the value, then when it holds."""
    if len(cells) != 2 or isinstance(cells[0], Relation):
        return False
    condition = cells[1].sides[0] if isinstance(cells[1], Relation) else None
    start = condition.items[0] if isinstance(condition, Row) else condition
    return start is not None and not isinstance(start, Text)


@dataclass(frozen=True)
class Listing:
    """items[0] signs[0] items[1] ... with commas or semicolons."""

    items: tuple["Node", ...]
    signs: tuple[str, ...]


@dataclass(frozen=True)
class Relation:
    """sides[0] signs[0] sides[1] signs[1] ... such as a = b = c."""

    sides: tuple["Node", ...]
    signs: tuple[str, ...]


@dataclass(frozen=True)
class LongDivision:
    """23 ) 69 ( 3 as it is worked out on paper; quotient is None if it is not there."""

    dividend: "Node"
    divisor: "Node"
    quotient: "Node | None" = None


Node = (
    Num
    | Recurring
    | Sym
    | Func
    | Text
    | Op
    | Row
    | Group
    | Bars
    | Frac
    | Mixed
    | Derivative
    | Root
    | Script
    | Suffix
    | Above
    | Choose
    | Big
    | Matrix
    | LongDivision
    | Listing
    | Relation
)

CONCLUSIONS = {"therefore", "because", "implies", "iff"}
RELATIONS = {"=", "<", ">", "ne", "le", "ge", "sim", "cong", "parallel", "nparallel"}
RELATIONS |= {"perp", "approx", "equiv", "propto", "in", "notin", "subset", "subseteq"}
RELATIONS |= {"nsubset", "supset", "supseteq", "to", "tends", "mid", "nmid"}
RELATIONS |= signs.RELATIONS.keys()
# From the loosest to the tightest; + and x are tighter than all of these.
COMMAS = {",", ";"}
LEVELS = (
    {"such that"},
    COMMAS,
    CONCLUSIONS,
    {"map"},
    {"given"},
    {"::"},
    RELATIONS,
    {":"},
)
JOINERS = set().union(*LEVELS) - COMMAS
OPERATORS = {"+", "-", ".", "times", "div", "cdot", "pm", "mp", "*"}
OPERATORS |= {"cup", "cap", "setminus", "compose"}
OPERATORS |= signs.OPERATORS.keys()
# The first thing on a line of working may be one of these.
LEADERS = CONCLUSIONS | {"="}
SIGNS_THAT_CAN_LEAD = {"+", "-", "pm", "mp"}
GREEK = {"alpha", "beta", "gamma", "delta", "theta", "phi", "lambda", "pi"}
GREEK |= {"epsilon", "eta", "mu", "rho", "sigma", "tau", "psi", "chi", "omega", "Delta"}
PREFIX_SYMBOLS = {"triangle", "angle", "forall", "exists", "rupee"}
PREFIX_SYMBOLS |= signs.PREFIXES.keys()
SYMBOLS = GREEK | PREFIX_SYMBOLS | {"circ", "infty", "emptyset", "dots", "blank"}
SYMBOLS |= signs.SYMBOLS.keys()
BIG = {"sum", "prod", "int", "lim"} | signs.BIG.keys()
ABOVE = {"overline": "bar", "bar": "bar", "vec": "vector", "hat": "hat"}
ABOVE |= {"widehat": "hat", "overrightarrow": "arrow", "overleftrightarrow": "line"}
ABOVE |= {"overparen": "arc", "wideparen": "arc"}
ABOVE |= {name: name for name in signs.ABOVE}
ALIASES = signs.ALIASES | {
    "dfrac": "frac",
    "tfrac": "frac",
    "cfrac": "frac",
    "dbinom": "binom",
    "tbinom": "binom",
    "neq": "ne",
    "leq": "le",
    "leqslant": "le",
    "geq": "ge",
    "geqslant": "ge",
    "lt": "<",
    "gt": ">",
    "csc": "cosec",
    "rightarrow": "to",
    "longrightarrow": "to",
    "Rightarrow": "implies",
    "Longrightarrow": "implies",
    "Leftrightarrow": "iff",
    "Longleftrightarrow": "iff",
    "colon": ":",
    "ast": "*",
    "Sigma": "sum",
    "varepsilon": "epsilon",
    "varphi": "phi",
    "vartheta": "theta",
    "varnothing": "emptyset",
    "ldots": "dots",
    "cdots": "dots",
    "...": "dots",
    "square": "blank",
    "Box": "blank",
    "₹": "rupee",
    "Rs": "rupee",
    "Rs.": "rupee",
}
CLOSING = {"(": ")", "[": "]", r"\{": r"\}"}
CLOSING |= {r"\lfloor": r"\rfloor", r"\lceil": r"\rceil", r"\langle": r"\rangle"}
CLOSING |= {r"\|": r"\|"}
NEW_ROW = r"\\"
DEGREE = Sym("circ")


def _is_prefix(node: Node) -> bool:
    base = node.base if isinstance(node, Script) else node
    return isinstance(base, Func | Big) or (
        isinstance(base, Sym) and base.name in PREFIX_SYMBOLS
    )


def _is_value(node: Node | None) -> bool:
    return node is not None and not isinstance(node, Op)


def _is_whole(node: Node) -> bool:
    return isinstance(node, Num) and node.text.isdecimal()


def _unwrap(node: Node) -> Node:
    """(x+1) written beside a slash or root sign is only there to group."""
    is_plain = isinstance(node, Group) and node.opening == "(" and not node.closing
    return node.body if is_plain else node


def _is_proper(top: Node, bottom: Node) -> bool:
    return _is_whole(top) and _is_whole(bottom) and int(top.text) < int(bottom.text)


def _mixed(items: list[Node]) -> list[Node]:
    """2 followed by 1/3 is the mixed number, since no sign stands between them."""
    joined: list[Node] = []
    for item in items:
        whole = joined[-1] if joined else None
        # The percent or degree sign after 12 1/2 belongs to the whole number.
        match item:
            case Suffix(Frac() as part, "%" | "minute" | "second" as mark):
                close = partial(Suffix, mark=mark)
            case Script(Frac() as part, None, Sym("circ") as mark):
                close = partial(Script, sup=mark)
            case _:
                part, close = item, None
        is_mixed = (
            isinstance(part, Frac)
            and _is_proper(part.top, part.bottom)
            and whole is not None
            and _is_whole(whole)
            and not (len(joined) > 1 and isinstance(joined[-2], Num))
        )
        if is_mixed:
            number = Mixed(whole, part)
            joined[-1] = close(number) if close else number
        else:
            joined.append(item)
    return joined


def _triangles(items: list[Node]) -> list[Node]:
    """A Greek delta before exactly three capitals is the sign for a triangle."""

    def capitals_after(start: int) -> int:
        count = 0
        for item in items[start:]:
            if not (isinstance(item, Sym) and len(item.name) == 1):
                break
            count += item.name.isupper()
        return count

    return [
        Sym("triangle") if item == Sym("Delta") and capitals_after(n + 1) == 3 else item
        for n, item in enumerate(items)
    ]


def _row(items: list[Node]) -> Node:
    if not items:
        raise ParseError("a part of the equation is empty")
    if isinstance(items[-1], Op | Big):
        raise ParseError(f"nothing follows '{items[-1].name}'")
    for n, (before, item) in enumerate(zip([None, *items], items, strict=False)):
        if not isinstance(item, Op) or (n == 0 and item.name in LEADERS):
            continue
        leads = before is None or isinstance(before, Op | Big)
        if leads and item.name not in SIGNS_THAT_CAN_LEAD:
            raise ParseError(f"nothing comes before '{item.name}'")
    items = _triangles(_mixed(items))
    return items[0] if len(items) == 1 else Row(tuple(items))


def _names(items: list[Node]) -> list[str]:
    return [item.name if isinstance(item, Op) else "" for item in items]


def _with_map(items: list[Node]) -> list[Node]:
    """The colon in f: A → B is not a ratio."""
    names = _names(items)
    is_map = names.count(":") == names.count("to") == 1 and names[1] == ":"
    return [items[0], Op("map"), *items[2:]] if is_map else items


def _is_limit(before: Node, after: Node) -> bool:
    """x → 0 and x → ∞, but not A → B or 27 → 82."""
    last = after.items[-1] if isinstance(after, Row) else after
    return not isinstance(before, Num) and (
        isinstance(last, Num) or last == Sym("infty")
    )


def _build(items: list[Node], level: int = 0) -> Node:
    """Split at the loosest sign first, down to a row of values, + and -."""
    if level == len(LEVELS):
        return _row(items)
    sides: list[list[Node]] = [[]]
    signs: list[str] = []
    for n, item in enumerate(items):
        splits = isinstance(item, Op) and item.name in LEVELS[level]
        if splits and not (n == 0 and item.name in LEADERS):
            signs.append(item.name)
            sides.append([])
        else:
            sides[-1].append(item)
    if not signs:
        return _build(items, level + 1)
    built = tuple(_build(side, level + 1) for side in sides)
    if LEVELS[level] is COMMAS:
        return Listing(built, tuple(signs))
    named = (
        "tends" if sign == "to" and _is_limit(before, after) else sign
        for before, sign, after in zip(built, signs, built[1:], strict=False)
    )
    return Relation(built, tuple(named))


def _fraction(top: Node, bottom: Node) -> Node:
    """dy/dx and d/dx are derivatives; d²y/dx² has the same order twice."""

    def after_d(node: Node) -> tuple[Node | None, tuple[Node, ...]] | None:
        first, *rest = node.items if isinstance(node, Row) else (node,)
        if first == Sym("d"):
            return None, tuple(rest)
        if isinstance(first, Script) and first.base == Sym("d") and first.sub is None:
            return first.sup, tuple(rest)
        return None

    above, below = after_d(top), after_d(bottom)
    if above is None or below is None or len(below[1]) != 1 or below[0] is not None:
        return Frac(top, bottom)
    (order, of), [by] = above, below[1]
    if order is not None:
        if not (isinstance(by, Script) and by.sup == order and by.sub is None):
            return Frac(top, bottom)
        by = by.base
    if not isinstance(by, Sym):
        return Frac(top, bottom)
    return Derivative(_row(list(of)) if of else None, by, order)


class _Parser:
    def __init__(self, latex: str):
        self.tokens = tokens(latex)
        self.position = 0
        # What a | between two values means: "P" in P(A|B), "{" in {x | x > 0}.
        self.inside = ""
        self.in_limit = False

    def peek(self) -> str | None:
        if self.position < len(self.tokens):
            return self.tokens[self.position]
        return None

    def take(self) -> str:
        token = self.peek()
        if token is None:
            raise ParseError("the equation stops too early")
        self.position += 1
        return token

    def next_are(self, *wanted: str) -> bool:
        return self.tokens[self.position : self.position + len(wanted)] == [*wanted]

    def items_until(self, *ends: str | None) -> list[Node]:
        """The items before one of the ends, which is not taken."""
        items: list[Node] = []
        while True:
            token = self.peek()
            opens_bars = token == "|" and not _is_value(items[-1] if items else None)
            if token in ends and not opens_bars:
                return items
            if token is None:
                raise ParseError(f"'{ends[0]}' is missing")
            if token == "/":
                self.take()
                items = self.slash(items)
            else:
                before = items[-1] if items else None
                items.append(self.angle_part(before, self.scripted(before)))

    def slash(self, items: list[Node]) -> list[Node]:
        """5x/6 has 5x on top; only the next single item goes below, as in 25/4 x^2."""
        start = len(items)
        while start and not isinstance(items[start - 1], Op | Big):
            start -= 1
        sign = items[start - 1] if start else None
        if isinstance(sign, Big) and sign.name in ("sum", "prod"):
            raise ParseError("what sits over '/' is not clear")
        if start > 1 and sign == Op("pm") and _is_value(items[start - 2]):
            raise ParseError("what sits over '/' is not clear")
        over = items[start:]
        bottom = self.scripted(None)
        if isinstance(bottom, Op) or _is_prefix(bottom):
            raise ParseError("what sits under '/' is not clear")
        if len(over) == 2 and all(map(_is_whole, [*over, bottom])):
            if not _is_proper(over[1], bottom):
                raise ParseError("what sits over '/' is not clear")
            return [*items[:start], Mixed(over[0], Frac(over[1], bottom))]
        first = over[0] if over else None
        first = first.base if isinstance(first, Script) else first
        letter = self.peek() or ""
        if first == bottom == Sym("d") and re.fullmatch("[A-Za-z]", letter):
            bottom = Row((bottom, self.scripted(bottom)))
        return [*items[:start], _fraction(_unwrap(_row(over)), _unwrap(bottom))]

    def angle_part(self, before: Node | None, node: Node) -> Node:
        """15' after 30° is minutes; after anything else its meaning is not clear."""
        if not (isinstance(node, Suffix) and isinstance(node.body, Num)):
            return node
        if not node.mark.startswith("'"):
            return node
        after_degrees = isinstance(before, Script) and before.sup == DEGREE
        after_minutes = isinstance(before, Suffix) and before.mark == "minute"
        if node.mark == "'" and after_degrees:
            return Suffix(node.body, "minute")
        if node.mark == "''" and (after_degrees or after_minutes):
            return Suffix(node.body, "second")
        raise ParseError("a ' after a number is not clear")

    def scripted(self, before: Node | None) -> Node:
        node = self.primary(before)
        parts: dict[str, Node] = {}
        while mark := self.peek():
            if mark in ("^", "_"):
                self.take()
                if mark == "^" and (primes := self.primes()):
                    node, parts = Suffix(self.joined(node, parts), primes), {}
                    continue
                name = "sup" if mark == "^" else "sub"
                if name in parts or isinstance(node, Op | Big):
                    raise ParseError(f"'{mark}' is in an unexpected place")
                parts[name] = self.script_argument()
            elif mark in ("!", "%", r"\%") or mark[0] == "'":
                if isinstance(node, Op | Big):
                    raise ParseError(f"'{mark}' is in an unexpected place")
                self.take()
                node = Suffix(self.joined(node, parts), mark.removeprefix("\\"))
                parts = {}
            else:
                break
        return self.joined(node, parts)

    def joined(self, base: Node, parts: dict[str, Node]) -> Node:
        if not parts:
            return base
        sup = parts.get("sup")
        if isinstance(sup, Op):
            if not self.in_limit or "sub" in parts:
                raise ParseError(f"a lone '{sup.name}' as a power is not clear")
            return Suffix(base, "right" if sup.name == "+" else "left")
        if isinstance(base, Num) and sup == Sym("o"):
            parts = {**parts, "sup": DEGREE}
        return Script(base, **parts)

    def primes(self) -> str:
        """The ' written as a power: ^\\prime or ^{\\prime\\prime}."""
        start = self.position
        in_braces = self.peek() == "{"
        if in_braces:
            self.take()
        count = 0
        while (token := self.peek()) and (token == r"\prime" or token[0] == "'"):
            count += 1 if token == r"\prime" else len(token)
            self.take()
        if count and (not in_braces or self.peek() == "}"):
            if in_braces:
                self.take()
            return "'" * count
        self.position = start
        return ""

    def script_argument(self) -> Node:
        for sign in ("+", "-"):
            if self.next_are("{", sign, "}"):
                self.position += 3
                return Op(sign)
        if self.next_are("{", r"\circ", "}"):
            self.position += 3
            return DEGREE
        if self.next_are(r"\circ"):
            self.take()
            return DEGREE
        if self.peek() == "{":
            return self.braces()
        argument = self.primary(None)
        is_sign = isinstance(argument, Op) and argument.name in ("+", "-")
        if is_sign and self.in_limit:
            return argument
        if isinstance(argument, Op | Big) or (
            isinstance(argument, Num) and len(argument.text) > 1
        ):
            raise ParseError("a long power or subscript needs braces")
        return _unwrap(argument)

    def braces(self) -> Node:
        if self.take() != "{":
            raise ParseError("'{' is missing")
        items = self.items_until("}")
        self.take()
        return _build(items)

    def argument(self) -> Node:
        node = self.braces() if self.peek() == "{" else self.primary(None)
        if isinstance(node, Op) or _is_prefix(node):
            raise ParseError("what belongs to the sign is not clear")
        return node

    def group(self, opening: str, before: Node | None) -> Node:
        start = self.position
        outer, self.inside = self.inside, ""
        if opening == r"\{":
            self.inside = "{"
        elif opening == "(" and before == Sym("P"):
            self.inside = "P"
        ends = (CLOSING[opening], *([")", "]"] if opening in ("(", "[") else []))
        items = self.items_until(*ends)
        closing = self.take()
        self.inside = outer
        if self.position - start == 2 and "," in self.tokens[start]:
            raise ParseError("one long number or two numbers is not clear")
        if opening == r"\{" and any(name in RELATIONS for name in _names(items)):
            items = self.such_that(items)
        body = _build(_with_map(items) if len(items) > 2 else items)
        if self.tokens[start].startswith((r"\begin{array}", r"\begin{matrix}")):
            return body
        if closing == CLOSING[opening]:
            return Group(opening, body)
        if not (isinstance(body, Listing) and len(body.items) == 2):
            raise ParseError(f"'{CLOSING[opening]}' is missing")
        return Group(opening, body, closing)

    def such_that(self, items: list[Node]) -> list[Node]:
        """The first colon in {x : x > 0}."""
        names = _names(items)
        if ":" not in names or "such that" in names:
            return items
        colon = names.index(":")
        return [*items[:colon], Op("such that"), *items[colon + 1 :]]

    def bars(self, end: str) -> Node:
        outer, self.inside = self.inside, ""
        items = self.items_until(end)
        self.take()
        self.inside = outer
        body = _build(items)
        return body if isinstance(body, Matrix) else Bars(body)

    def upright_bar(self, token: str, before: Node | None) -> Node:
        meaning = {"P": "given", "{": "such that"}.get(self.inside)
        if token == r"\mid":
            return Op(meaning or "mid")
        return Op(meaning) if meaning and _is_value(before) else self.bars("|")

    def environment(self, token: str) -> Node:
        name = re.match(r"\\begin\{(\w+)\}", token)[1]
        opening = self.tokens[self.position - 2] if self.position > 1 else ""
        kinds = {"bmatrix": "matrix", "pmatrix": "matrix", "vmatrix": "determinant"}
        kinds |= {"cases": "lines"}
        if name in ("array", "matrix"):
            kinds |= {name: {"[": "matrix", "(": "matrix"}.get(opening)}
            if opening in ("|", r"\lvert"):
                kinds |= {name: "determinant"}
        if not kinds.get(name):
            raise ParseError(f"cannot read '{token}'")
        rows = self.rows(rf"\end{{{name}}}")
        if kinds[name] != "lines" and len({len(row) for row in rows}) != 1:
            raise ParseError("the rows do not have the same length")
        return Matrix(kinds[name], rows)

    def rows(self, end: str) -> tuple[tuple[Node, ...], ...]:
        rows: list[list[Node]] = [[]]
        while True:
            items = self.items_until(end, "&", NEW_ROW)
            mark = self.take()
            if items and isinstance(items[-1], Op) and items[-1].name in COMMAS:
                items = items[:-1]
            # Only after the last \\ may there be nothing.
            if items or rows[-1] or mark != end or len(rows) == 1:
                rows[-1].append(_build(items))
            if mark == NEW_ROW:
                rows.append([])
            if mark == end:
                return tuple(tuple(row) for row in rows if row)

    def root(self) -> Node:
        index = None
        if self.peek() == "[":
            self.take()
            index = _row(self.items_until("]"))
            index = None if index == Num("2") else index
            self.take()
        body = self.braces() if self.peek() == "{" else _unwrap(self.primary(None))
        if isinstance(body, Op) or _is_prefix(body):
            raise ParseError("what sits under the root is not clear")
        return Root(body, index)

    def big(self, name: str) -> Node:
        parts: dict[str, Node] = {}
        outer, self.in_limit = self.in_limit, name == "lim"
        while (mark := self.peek()) in ("^", "_"):
            self.take()
            key = "high" if mark == "^" else "low"
            if key in parts:
                raise ParseError(f"'{mark}' is in an unexpected place")
            parts[key] = self.script_argument()
        self.in_limit = outer
        low = parts.get("low")
        if low is None and "high" in parts:
            raise ParseError(f"the '{name}' has an end but no start")
        if name == "lim":
            is_clear = isinstance(low, Relation) and low.signs in (("to",), ("tends",))
            if not is_clear or "high" in parts:
                raise ParseError("where the limit goes is not clear")
            return Big(name, Relation(low.sides, ("tends",)))
        return Big(name, **parts)

    def choose(self) -> Node:
        """ⁿCᵣ and ⁿPᵣ, after the first ^ or _ is taken."""
        top = self.script_argument()
        kind = self.take()
        if kind not in ("C", "P") or self.take() != "_":
            raise ParseError("a power without anything before it is not clear")
        return Choose(kind, top, self.script_argument())

    def primary(self, before: Node | None) -> Node:
        token = self.take()
        if token == "{":
            if self.peek() == "}" and self.tokens[self.position + 1 :][:1] in (
                ["^"],
                ["_"],
            ):
                self.position += 2
                return self.choose()
            self.position -= 1
            return self.braces()
        if token in ("^", "_"):
            return self.choose()
        if token in CLOSING:
            return self.group(token, before)
        if token in ("|", r"\vert", r"\mid"):
            return self.upright_bar(token, before)
        if token == r"\lvert":
            return self.bars(r"\rvert")
        if token.startswith(r"\begin{"):
            return self.environment(token)
        if token.startswith("\\text{"):
            text = token[len("\\text{") : -1].strip()
            return Sym("rupee") if text in ("₹", "Rs", "Rs.") else Text(text)
        if recurring := re.fullmatch(r"(\d+\.\d*)\\\w+\s*\{\s*(\d+)\s*\}", token):
            return Recurring(recurring[1], recurring[2])
        if token[0].isdecimal() and token.isascii():
            return Num(token.replace(",", ""))
        return self.named(token, before)

    def named(self, token: str, before: Node | None) -> Node:
        name = token.removeprefix("\\")
        name = ALIASES.get(name, name)
        if name in FUNCTIONS or name in signs.FUNCTIONS:
            return Func(name)
        if name == "longdiv":
            dividend, divisor = self.braces(), self.braces()
            has_quotient = self.peek() == "{"
            return LongDivision(
                dividend, divisor, self.braces() if has_quotient else None
            )
        if len(token) == 1 and token.isascii() and token.isalpha():
            return Sym(token)
        if name in ("frac", "binom"):
            top, bottom = self.braces(), self.braces()
            if name == "binom":
                return Choose("C", top, bottom)
            return _fraction(top, bottom)
        if name == "sqrt":
            return self.root()
        if name in BIG:
            return self.big(name)
        if name in ABOVE:
            return Above(ABOVE[name], self.argument())
        if name == "overset" and self.next_are("{", r"\frown", "}"):
            self.position += 3
            return Above("arc", self.argument())
        if name == "underline":
            if self.next_are("{", "}"):
                self.position += 2
                return Sym("blank")
            return self.argument()
        if name == "circ" and not isinstance(before, Num):
            return Op("compose")
        if name in SYMBOLS:
            return Sym(name)
        if name in OPERATORS | JOINERS | COMMAS:
            return Op(name)
        raise ParseError(f"cannot read '{token}'")


def parse(latex: str) -> Node:
    items = _Parser(latex).items_until(None)
    return _build(_with_map(items) if len(items) > 2 else items)
