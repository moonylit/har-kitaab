"""The parts inside an equation, and what each place is called."""

from sumjho.equation import (
    Above,
    Bars,
    Big,
    Choose,
    Frac,
    Group,
    Listing,
    LongDivision,
    Matrix,
    Mixed,
    Node,
    Num,
    Op,
    Relation,
    Root,
    Row,
    Script,
    Suffix,
    Sym,
    is_value_and_condition,
)
from sumjho.languages import WORDINGS
from sumjho.speech import speak


def terms_of(items: tuple[Node, ...]) -> list[tuple[Node, ...]]:
    """Cut b² - 4ac into b² and -4ac: each sign stays with what follows it."""
    terms: list[tuple[Node, ...]] = []
    for item in items:
        starts_term = isinstance(item, Op) and not (
            terms and isinstance(terms[-1][-1], Op)
        )
        if starts_term or not terms:
            terms.append((item,))
        else:
            terms[-1] = (*terms[-1], item)
    return terms


def _row_parts(row: Row) -> list[tuple[str, Node]]:
    terms = terms_of(row.items)
    if len(terms) > 1:
        return [("", t[0] if len(t) == 1 else Row(t)) for t in terms]
    things = [item for item in row.items if not isinstance(item, Op)]
    return parts(things[0]) if len(things) == 1 else [("", item) for item in things]


def _cells(row: tuple[Node, ...], kind: str) -> Node:
    if len(row) == 1:
        return row[0]
    if kind == "lines" and is_value_and_condition(row):
        return Listing(row, ("when",))
    return Row(row) if kind == "lines" else Listing(row, (",",) * (len(row) - 1))


def parts(node: Node) -> list[tuple[str, Node]]:
    """The parts one step inside a node, each with its place, a key of Wording.places."""
    match node:
        case Row():
            return _row_parts(node)
        case Relation((left, right), _):
            return [("left", left), ("right", right)]
        case Relation(sides, _):
            return [(f"side {n}", side) for n, side in enumerate(sides, 1)]
        case Frac(top, bottom):
            return [("top", top), ("bottom", bottom)]
        case Root(body, None):
            return [("in root", body)]
        case Root(body, index):
            return [("index", index), ("in root", body)]
        case Group(_, body):
            return [("in bracket", body)]
        case Bars(body) | Above(_, body) | Suffix(body, _):
            is_letter = isinstance(body, Num | Sym)
            return [] if is_letter else [("inside", body)]
        case Listing(items, _):
            return [("", item) for item in items]
        case Mixed(whole, Frac(top, bottom)):
            return [("", whole), ("top", top), ("bottom", bottom)]
        case Choose(_, top, bottom):
            return [("upper number", top), ("lower number", bottom)]
        case Big(_, low, high):
            named = [("lower", low), ("upper", high)]
            return [(name, part) for name, part in named if part is not None]
        case Matrix(kind, rows):
            place = "line" if kind == "lines" else "row"
            return [
                (f"{place} {n}", _cells(row, kind)) for n, row in enumerate(rows, 1)
            ]
        case LongDivision(dividend, divisor, quotient):
            named = [dividend, divisor, quotient]
            return [("", part) for part in named if part is not None]
        case Script(sup=Sym("circ"), sub=None):
            return []
        case Script(Group(opening="[") as body, sub, sup) if sub and sup:
            return [("inside", body), ("lower", sub), ("upper", sup)]
        case Script(base, sub, sup):
            named = [("base", base), ("sub", sub), ("power", sup)]
            return [(name, part) for name, part in named if part is not None]
    return []


def place_name(place: str, style: str) -> str:
    """Sides are numbered when there are more than two, as in side 3."""
    name, _, number = place.partition(" ")
    places = WORDINGS[style].places
    if number.isdecimal():
        return f"{places[name]} {speak(Num(number), style)}"
    return places[place]
