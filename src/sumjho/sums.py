"""Work out both sides of an equation in numbers, to notice a sign that was misread."""

from dataclasses import fields, is_dataclass, replace
from fractions import Fraction
from itertools import pairwise

from sumjho.equation import (
    CONCLUSIONS,
    Frac,
    Group,
    Listing,
    Mixed,
    Node,
    Num,
    Op,
    Relation,
    Row,
    Script,
)

TIMES = {"times", "cdot", ".", "*"}
# 7/20 = 0.35 is exact, but 2/3 = 0.67 is rounded.
ROUNDED = Fraction(1, 50)
LARGEST_POWER = 20
# On a blurred page the dots of ÷ touch its line. The sign that was read, then the printed.
LOOK_ALIKE = (("+", "div"), ("-", "div"), ("+", "times"), ("times", "+"), ("div", "+"))


def _value(node: Node) -> Fraction | None:
    """None if it holds a letter, or anything else that is not plain arithmetic."""
    match node:
        case Num(text):
            return Fraction(text)
        case Group("(" | "[" | r"\{", body, ""):
            return _value(body)
        case Mixed(whole, part):
            values = _value(whole), _value(part)
            return None if None in values else sum(values)
        case Frac(top, bottom):
            above, below = _value(top), _value(bottom)
            return None if above is None or not below else above / below
        case Script(base, None, Num(power)) if power.isdecimal():
            value = _value(base)
            is_small = value is not None and int(power) <= LARGEST_POWER
            return value ** int(power) if is_small else None
        case Row(items):
            return _row_value(items)
    return None


def _row_value(items: tuple[Node, ...]) -> Fraction | None:
    if isinstance(items[0], Op) and items[0].name in CONCLUSIONS:
        items = items[1:]
    total, term, sign = Fraction(0), None, "+"
    for item in items:
        if isinstance(item, Op):
            if item.name in ("+", "-"):
                if term is None and sign != "+":
                    return None
                total, term, sign = total + (term or 0), None, item.name
            elif item.name in TIMES | {"div"} and term is not None:
                sign = item.name
            else:
                return None
            continue
        value = _value(item)
        if value is None or (sign == "div" and not value):
            return None
        if sign in ("+", "-") and term is None:
            term = -value if sign == "-" else value
        elif sign == "div":
            term /= value
        elif sign in TIMES or isinstance(item, Group):
            term *= value
        else:
            return None
        sign = "" if sign in TIMES | {"div"} else sign
    return None if term is None else total + term


def _has_point(node: Node) -> bool:
    if isinstance(node, Num):
        return "." in node.text
    inner = getattr(node, "items", None) or (
        [part for part in vars(node).values() if not isinstance(part, str)]
    )
    return any(_has_point(part) for part in inner if hasattr(part, "__dict__"))


def is_wrong(node: Node) -> bool:
    """True only if two sides in plain numbers come out different."""
    if isinstance(node, Listing):
        return any(map(is_wrong, node.items))
    if not isinstance(node, Relation):
        return False
    if any(map(is_wrong, node.sides)):
        return True
    for (left, right), sign in zip(pairwise(node.sides), node.signs, strict=True):
        if sign != "=":
            continue
        one, two = _value(left), _value(right)
        if one is None or two is None or one == two:
            continue
        is_rounded = _has_point(left) or _has_point(right)
        if not is_rounded or abs(one - two) > ROUNDED * max(abs(one), abs(two)):
            return True
    return False


def _with_sign(node, old: str, new: str):
    if node == Op(old):
        return Op(new)
    if isinstance(node, tuple):
        return tuple(_with_sign(part, old, new) for part in node)
    if not is_dataclass(node):
        return node
    inner = {f.name: getattr(node, f.name) for f in fields(node)}
    return replace(node, **{n: _with_sign(v, old, new) for n, v in inner.items()})


def likely_print(node: Node) -> Node | None:
    """What the book may say if one look-alike sign of one side was misread.

    LOOK_ALIKE starts with the likeliest. If changes in two places would do, nobody can
    tell which one is printed, and then there is no answer.
    """
    if not isinstance(node, Relation) or None in map(_value, node.sides):
        return None
    found: dict[tuple[int, str], Node] = {}
    for n, side in enumerate(node.sides):
        for old, new in LOOK_ALIKE:
            sides = (*node.sides[:n], _with_sign(side, old, new), *node.sides[n + 1 :])
            changed = replace(node, sides=sides)
            has_values = changed != node and None not in map(_value, sides)
            if has_values and not is_wrong(changed):
                found.setdefault((n, old), changed)
    return next(iter(found.values())) if len(found) == 1 else None
