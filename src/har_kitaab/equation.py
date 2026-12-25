"""Parse LaTeX equations into a tree. Anything not understood raises ParseError."""

import re
from dataclasses import dataclass


class ParseError(ValueError):
    """The equation could not be read safely."""


@dataclass(frozen=True)
class Num:
    text: str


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
    opening: str
    body: "Node"


@dataclass(frozen=True)
class Frac:
    top: "Node"
    bottom: "Node"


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
class Relation:
    """sides[0] signs[0] sides[1] signs[1] ... such as a = b = c."""

    sides: tuple["Node", ...]
    signs: tuple[str, ...]


Node = Num | Sym | Func | Text | Op | Row | Group | Frac | Root | Script | Relation

RELATIONS = {"=", "<", ">", "ne", "le", "ge", "sim", "cong", "parallel", "perp"}
# Only read as the very first thing in an equation.
CONCLUSIONS = {"therefore", "because"}
OPERATORS = {"+", "-", ".", "times", "div", "cdot", "pm"}
SIGNS_THAT_CAN_LEAD = {"+", "-", "pm"} | CONCLUSIONS
FUNCTIONS = {"sin", "cos", "tan", "cosec", "sec", "cot"}
GREEK = {"alpha", "beta", "gamma", "delta", "theta", "phi", "lambda", "pi"}
PREFIX_SYMBOLS = {"triangle", "angle"}
SYMBOLS = GREEK | PREFIX_SYMBOLS | {"circ"}
ALIASES = {"dfrac": "frac", "tfrac": "frac", "neq": "ne", "leq": "le", "geq": "ge"}
CLOSING = {"(": ")", "[": "]"}

TOKEN = re.compile(
    r"\\text\{[^{}]*\}|\\[A-Za-z]+|\\[,;:! ]|\d+(?:\.\d+)?"
    r"|cosec|sin|cos|tan|sec|cot|[A-Za-z]|\S"
)
SPACING = re.compile(r"\\(?:[,;:! ]|quad|qquad|left|right)")


def _tokens(latex: str) -> list[str]:
    if re.search(r"\\(?:left|right)\s*\.", latex):
        raise ParseError("an invisible bracket (\\left. or \\right.) is not supported")
    return [t for t in TOKEN.findall(latex) if not SPACING.fullmatch(t)]


def _is_prefix(node: Node) -> bool:
    base = node.base if isinstance(node, Script) else node
    return isinstance(base, Func) or (
        isinstance(base, Sym) and base.name in PREFIX_SYMBOLS
    )


def _is_value(node: Node) -> bool:
    return not isinstance(node, Op)


def _unwrap(node: Node) -> Node:
    """(x+1) written beside a slash or root sign is only there to group."""
    return node.body if isinstance(node, Group) and node.opening == "(" else node


def _row(items: list[Node]) -> Node:
    if not items:
        raise ParseError("a part of the equation is empty")
    if isinstance(items[-1], Op):
        raise ParseError(f"nothing follows '{items[-1].name}'")
    for before, item in zip([None, *items], items, strict=False):
        leads = before is None or isinstance(before, Op)
        if isinstance(item, Op) and leads and item.name not in SIGNS_THAT_CAN_LEAD:
            raise ParseError(f"nothing comes before '{item.name}'")
    return items[0] if len(items) == 1 else Row(tuple(items))


class _Parser:
    def __init__(self, tokens: list[str]):
        self.tokens = tokens
        self.position = 0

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

    def items_until(self, end: str | None) -> list[Node]:
        items: list[Node] = []
        while (token := self.peek()) != end:
            if token is None:
                raise ParseError(f"'{end}' is missing")
            if token == "/":
                self.take()
                items = self.slash(items)
            else:
                items.append(self.scripted())
        if end is not None:
            self.take()
        return items

    def slash(self, items: list[Node]) -> list[Node]:
        """5x/6 has 5x on top; only the next single item goes below, as in 25/4 x^2."""
        start = len(items)
        while start and not isinstance(items[start - 1], Op):
            start -= 1
        if start > 1 and items[start - 1] == Op("pm") and _is_value(items[start - 2]):
            raise ParseError("what sits over '/' is not clear")
        bottom = self.scripted()
        if isinstance(bottom, Op) or _is_prefix(bottom):
            raise ParseError("what sits under '/' is not clear")
        return [*items[:start], Frac(_unwrap(_row(items[start:])), _unwrap(bottom))]

    def scripted(self) -> Node:
        base = self.primary()
        parts: dict[str, Node] = {}
        while (mark := self.peek()) in ("^", "_"):
            self.take()
            name = "sup" if mark == "^" else "sub"
            if name in parts or isinstance(base, Op):
                raise ParseError(f"'{mark}' is in an unexpected place")
            parts[name] = self.script_argument()
        return Script(base, **parts) if parts else base

    def script_argument(self) -> Node:
        if self.peek() == "{":
            return self.braces()
        argument = self.primary()
        if isinstance(argument, Op) or (
            isinstance(argument, Num) and len(argument.text) > 1
        ):
            raise ParseError("a long power or subscript needs braces")
        return _unwrap(argument)

    def braces(self) -> Node:
        if self.take() != "{":
            raise ParseError("'{' is missing")
        return _row(self.items_until("}"))

    def root(self) -> Node:
        index = None
        if self.peek() == "[":
            self.take()
            index = _row(self.items_until("]"))
        body = self.braces() if self.peek() == "{" else _unwrap(self.primary())
        if isinstance(body, Op) or _is_prefix(body):
            raise ParseError("what sits under the root is not clear")
        return Root(body, index)

    def primary(self) -> Node:
        token = self.take()
        if token == "{":
            self.position -= 1
            return self.braces()
        if token in CLOSING:
            return Group(token, _row(self.items_until(CLOSING[token])))
        if token.startswith("\\text{"):
            return Text(token[len("\\text{") : -1].strip())
        if token[0].isdecimal() and token.isascii():
            return Num(token)
        name = token.removeprefix("\\")
        name = ALIASES.get(name, name)
        if name in FUNCTIONS:
            return Func(name)
        if token.startswith("\\"):
            if name == "frac":
                return Frac(self.braces(), self.braces())
            if name == "sqrt":
                return self.root()
            if name in SYMBOLS:
                return Sym(name)
            if name in CONCLUSIONS and self.position == 1:
                return Op(name)
        elif len(token) == 1 and token.isascii() and token.isalpha():
            return Sym(token)
        if name in OPERATORS | RELATIONS and (token.startswith("\\") == name.isalpha()):
            return Op(name)
        raise ParseError(f"cannot read '{token}'")


def parse(latex: str) -> Node:
    items = _Parser(_tokens(latex)).items_until(None)
    sides: list[list[Node]] = [[]]
    signs: list[str] = []
    for item in items:
        if isinstance(item, Op) and item.name in RELATIONS:
            signs.append(item.name)
            sides.append([])
        else:
            sides[-1].append(item)
    if not signs:
        return _row(sides[0])
    return Relation(tuple(_row(side) for side in sides), tuple(signs))
