"""Work out the graph of an equation such as y = x² − 4x + 3 with fixed rules, no AI.

Only a straight line, a parabola, a cubic curve, a modulus, one number over a straight line,
and a sine or cosine wave are known. Anything else has no graph, so nothing is guessed.
A value that is not exact is written with ≈, and is then also said as approximate.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from itertools import pairwise

from sumjho.equation import (
    Bars,
    Frac,
    Func,
    Group,
    Node,
    Num,
    Op,
    ParseError,
    Relation,
    Row,
    Script,
    Sym,
    parse,
)
from sumjho.languages import WORDINGS
from sumjho.speech import speak

X = Sym("x")
Y = Sym("y")
# p(x) = ..., but not P(x), which is mostly a probability.
NAMES = set("fghpqrs")
TIMES = {"times", "cdot"}
MOST_POWER = 3
# Larger numbers are more likely misread than meant, and nobody wants to hear them.
LARGEST = 10**6
# How exactly a value is worked out before it is rounded to be said.
FINE = 10**30
LARGEST_BELOW = 100
SAMPLES = 97
FULL = 1000

# The numbers before 1, x, x² and x³.
Polynomial = tuple[Fraction, ...]


@dataclass(frozen=True)
class Value:
    number: Fraction
    is_exact: bool = True


@dataclass(frozen=True)
class Line:
    """One sentence by its name in Wording.graph, and the equations it is filled with."""

    name: str
    parts: tuple[str, ...] = ()


@dataclass(frozen=True)
class Graph:
    lines: tuple[Line, ...]
    # The curve from left to right, from 0 for its lowest place to 1000. None is a gap.
    heights: tuple[int | None, ...]
    # Where the x axis and the y axis lie on it, or None if they are outside.
    x_axis: int | None
    y_axis: int | None


def _terms(items: tuple[Node, ...]) -> list[tuple[int, list[Node]]] | None:
    """2x - 3 as [(1, [2, x]), (-1, [3])]. None if it is not clear what belongs together."""
    terms: list[tuple[int, list[Node]]] = [(1, [])]
    is_joined = True
    for n, item in enumerate(items):
        if not isinstance(item, Op):
            # In x 2 the 2 may be a power that was misread, and in x² (2) a number beside
            # the equation.
            if not is_joined and _is_number(item):
                return None
            terms[-1][1].append(item)
            # In sin 2x the number belongs to the angle.
            is_joined = isinstance(item, Func)
        elif item.name in ("+", "-") and (n == 0 or not is_joined):
            sign = -1 if item.name == "-" else 1
            terms = [*(terms if n else []), (sign, [])]
            is_joined = True
        elif item.name in TIMES and not is_joined:
            # In sin 2x · 3 the 3 may belong to the angle or not.
            if any(isinstance(factor, Func) for factor in terms[-1][1]):
                return None
            is_joined = True
        else:
            return None
    return terms


def _is_number(node: Node) -> bool:
    polynomial = _polynomial(node.body if isinstance(node, Group) else node)
    return polynomial is not None and len(polynomial) == 1


def _tidy(numbers: list[Fraction]) -> Polynomial | None:
    while len(numbers) > 1 and not numbers[-1]:
        numbers = numbers[:-1]
    is_small = all(
        abs(n.numerator) <= LARGEST and n.denominator <= LARGEST for n in numbers
    )
    return tuple(numbers) if is_small and len(numbers) <= MOST_POWER + 1 else None


def _product(one: Polynomial, two: Polynomial) -> Polynomial | None:
    numbers = [Fraction(0)] * (len(one) + len(two) - 1)
    for i, a in enumerate(one):
        for j, b in enumerate(two):
            numbers[i + j] += a * b
    return _tidy(numbers)


def _polynomial(node: Node) -> Polynomial | None:
    """The numbers before 1, x, x² and x³, or None if there is anything else in it."""
    match node:
        case Num(text):
            return _tidy([Fraction(text)])
        case Sym("x"):
            return (Fraction(0), Fraction(1))
        case Group("(" | "[" | r"\{", body, ""):
            return None if isinstance(body, Num) else _polynomial(body)
        case Frac(top, bottom):
            above, below = _polynomial(top), _polynomial(bottom)
            if above is None or below is None or len(below) > 1 or not below[0]:
                return None
            return _product(above, (1 / below[0],))
        case Script(base, None, Num("1" | "2" | "3" as power)):
            value = _polynomial(base)
            found: Polynomial | None = (Fraction(1),)
            for _ in range(int(power)):
                found = None if None in (found, value) else _product(found, value)
            return found
        case Row(items):
            return _sum(_terms(items))
    return None


def _sum(terms: list[tuple[int, list[Node]]] | None) -> Polynomial | None:
    if terms is None:
        return None
    total = [Fraction(0)] * (MOST_POWER + 1)
    for sign, factors in terms:
        found: Polynomial | None = (Fraction(sign),)
        for factor in factors:
            value = _polynomial(factor)
            found = None if None in (found, value) else _product(found, value)
        if found is None:
            return None
        for n, number in enumerate(found):
            total[n] += number
    return _tidy(total)


def _at(polynomial: Polynomial, x: Fraction) -> Fraction:
    value = Fraction(0)
    for number in reversed(polynomial):
        value = value * x + number
    return value


def _slope(polynomial: Polynomial) -> Polynomial:
    return tuple(n * number for n, number in enumerate(polynomial))[1:]


def _zeros(polynomial: Polynomial) -> list[Value]:
    """Where it is 0, from left to right, each place once."""
    if len(polynomial) == 1:
        return []
    if len(polynomial) == 2:
        return [Value(-polynomial[0] / polynomial[1])]
    # Between two turning points the curve only rises or only falls, so it is 0 there at
    # most once. At a turning point it can only be 0 if that place is an exact number.
    turns = _zeros(_slope(polynomial))
    edge = 1 + max(abs(n / polynomial[-1]) for n in polynomial)
    found = [t for t in turns if t.is_exact and not _at(polynomial, t.number)]
    for left, right in pairwise([-edge, *(turn.number for turn in turns), edge]):
        if _at(polynomial, left) * _at(polynomial, right) < 0:
            found.append(_zero_between(polynomial, left, right))
    return sorted(found, key=lambda value: value.number)


def _zero_between(polynomial: Polynomial, left: Fraction, right: Fraction) -> Value:
    is_below = _at(polynomial, left) < 0
    while right - left > Fraction(1, FINE):
        # Rounded, or the fractions would grow with every step.
        middle = Fraction(round((left + right) / 2 * FINE * 10), FINE * 10)
        if (_at(polynomial, middle) < 0) == is_below:
            left = middle
        else:
            right = middle
    # Below an exact zero stands a divisor of the first number, once all are whole.
    below = math.lcm(*(number.denominator for number in polynomial))
    whole = abs(int(polynomial[-1] * below))
    exact = Fraction(round(left * whole), whole)
    is_exact = not _at(polynomial, exact) and abs(exact - left) < Fraction(2, FINE)
    return Value(exact) if is_exact else Value(left, False)


def _decimal(number: Fraction, digits: int) -> str:
    whole, rest = divmod(abs(round(number * 10**digits)), 10**digits)
    text = f"{whole}.{rest:0{digits}}".rstrip("0").rstrip(".") if rest else f"{whole}"
    return f"-{text}" if number < 0 and text != "0" else text


def _exact(number: Fraction, with_point: bool) -> str | None:
    """As a whole number, a fraction or a decimal, or None if all of them are too long."""
    if number.denominator == 1:
        return str(number.numerator)
    ends = next((d for d in (1, 2, 3) if not number * 10**d % 1), None)
    if ends and (with_point or number.denominator > LARGEST_BELOW):
        return _decimal(number, ends)
    if number.denominator > LARGEST_BELOW:
        return None
    sign = "-" if number < 0 else ""
    return rf"{sign}\frac{{{abs(number.numerator)}}}{{{number.denominator}}}"


def _written(name: str, values: list[Value], with_point: bool) -> tuple[str, ...]:
    """x=2 or x\\approx 1.41, with enough digits that no two of them sound the same."""
    for digits in range(2, 12):
        texts = []
        for value in values:
            exact = _exact(value.number, with_point) if value.is_exact else None
            rounded = _decimal(value.number, digits)
            texts.append(f"{name}={exact}" if exact else rf"{name}\approx {rounded}")
        is_lost = rf"{name}\approx 0" in texts
        if len(set(texts)) == len(texts) and not is_lost:
            break
    return tuple(texts)


def _step(width: Fraction, steps: int = 6) -> Fraction:
    """1, 2 or 5 with zeros, so that about this many steps make the width."""
    size = Fraction(10) ** math.floor(math.log10(width / steps))
    return next(size * n for n in (1, 2, 5, 10) if size * n * steps >= width)


def _window(
    places: list[Fraction], share: Fraction = Fraction(1, 2), steps: int = 6
) -> tuple[Fraction, Fraction]:
    """From where to where the curve is heard: around 0 and every place that is named."""
    low, high = min(0, *places), max(0, *places)
    room = (high - low) * share or Fraction(3)
    step = _step(high - low + 2 * room, steps)
    return (
        math.floor((low - room) / step) * step,
        math.ceil((high + room) / step) * step,
    )


def _graph(
    lines: list[Line],
    window: tuple[Fraction, Fraction],
    curve: Callable[[Fraction], Fraction | float | None],
) -> Graph:
    start, end = window
    values = [curve(start + (end - start) * n / (SAMPLES - 1)) for n in range(SAMPLES)]
    known = [value for value in values if value is not None]
    low, high = min(known), max(known)
    # The x axis is drawn too, unless it is so far away that the curve would look flat.
    size = high - low
    if 0 < low < size:
        low = 0
    elif -size < high < 0:
        high = 0

    def height(value: Fraction | float) -> int:
        return round((value - low) / (high - low) * FULL)

    return Graph(
        lines=tuple(lines),
        heights=tuple(None if value is None else height(value) for value in values),
        x_axis=height(0) if low <= 0 <= high else None,
        y_axis=round((0 - start) / (end - start) * FULL) if start <= 0 <= end else None,
    )


def _heard(window: tuple[Fraction, Fraction]) -> Line:
    return Line("heard", tuple(_exact(end, with_point=True) for end in window))


def _meets(name: str, values: list[Value], with_point: bool) -> Line:
    if not values:
        return Line(f"never {name}")
    return Line(f"meets {name}", _written(name, values, with_point))


def _polynomial_graph(side: Node, with_point: bool) -> Graph | None:
    polynomial = _polynomial(side)
    if polynomial is None or len(polynomial) == 1:
        return None
    zeros, turns = _zeros(polynomial), _zeros(_slope(polynomial))
    is_up = polynomial[-1] > 0
    kind = ("line", "parabola", "cubic")[len(polynomial) - 2]
    # x³ is level at one place, but it does not turn there.
    if len(polynomial) == 4 and len(turns) < 2:
        turns = []
    match len(turns):
        case 0:
            lines = [Line(kind), Line("rises" if is_up else "falls")]
        case 1:
            lines = [Line("parabola up" if is_up else "parabola down")]
        case _:
            lines = [Line(kind), Line("two turns up" if is_up else "two turns down")]
    xs = _written("x", turns, with_point)
    heights = [Value(_at(polynomial, t.number), t.is_exact) for t in turns]
    ys = _written("y", heights, with_point)
    if len(turns) == 1:
        lines.append(Line("lowest" if is_up else "highest", (xs[0], ys[0])))
    elif turns:
        names = ("upper turn", "lower turn") if is_up else ("lower turn", "upper turn")
        lines += [
            Line(*turn) for turn in zip(names, zip(xs, ys, strict=True), strict=True)
        ]
    places = [value.number for value in (*zeros, *turns)]
    if len(turns) == 2:
        # Further out the curve is so steep that its two turns could not be heard.
        window = _window(places, Fraction(1, 8), 12)
    else:
        # As much of a parabola is heard after its turning point as before it.
        window = _window([*places, *(2 * turn.number for turn in turns)])
    lines += [
        _meets("x", zeros, with_point),
        _meets("y", [Value(polynomial[0])], with_point),
        _heard(window),
    ]
    return _graph(lines, window, lambda x: _at(polynomial, x))


def _modulus_graph(side: Node, with_point: bool) -> Graph | None:
    """Such as y = 2|x - 1| + 3."""
    terms = _terms(side.items if isinstance(side, Row) else (side,)) or []
    with_bars = [t for t in terms if any(isinstance(factor, Bars) for factor in t[1])]
    if len(with_bars) != 1:
        return None
    [(sign, [*before, last])] = with_bars
    if not isinstance(last, Bars) or any(isinstance(factor, Bars) for factor in before):
        return None
    inside = _polynomial(last.body)
    times = _sum([(sign, before)])
    others = [term for term in terms if term is not with_bars[0]]
    more = _sum(others) if others else (Fraction(0),)
    if None in (inside, times, more) or len(inside) != 2 or len(times) + len(more) > 2:
        return None
    if not times[0]:
        return None
    corner = -inside[0] / inside[1]
    steep = times[0] * abs(inside[1])
    away = -more[0] / steep
    zeros = [corner] if not away else [corner - away, corner + away] if away > 0 else []
    is_up = steep > 0

    def curve(x: Fraction) -> Fraction:
        return steep * abs(x - corner) + more[0]

    point = (
        *_written("x", [Value(corner)], with_point),
        *_written("y", [Value(more[0])], with_point),
    )
    window = _window([corner, 2 * corner, *zeros])
    lines = [
        Line("modulus up" if is_up else "modulus down"),
        Line("lowest" if is_up else "highest", point),
        _meets("x", [Value(zero) for zero in zeros], with_point),
        _meets("y", [Value(curve(Fraction(0)))], with_point),
        _heard(window),
    ]
    return _graph(lines, window, curve)


def _one_term(side: Node) -> tuple[int, list[Node]] | None:
    terms = _terms(side.items if isinstance(side, Row) else (side,)) or []
    return terms[0] if len(terms) == 1 else None


def _reciprocal_graph(side: Node, with_point: bool) -> Graph | None:
    """One number over a straight line, such as y = 1/x, which has a gap."""
    term = _one_term(side)
    if term is None or len(term[1]) != 1 or not isinstance(term[1][0], Frac):
        return None
    top, below = _polynomial(term[1][0].top), _polynomial(term[1][0].bottom)
    if None in (top, below) or len(top) != 1 or len(below) != 2 or not top[0]:
        return None
    gap = -below[0] / below[1]
    size = term[0] * top[0] / below[1]
    room = max(abs(gap) * Fraction(3, 2), Fraction(3))
    step = _step(2 * room)
    window = (
        math.floor((gap - room) / step) * step,
        math.ceil((gap + room) / step) * step,
    )

    def curve(x: Fraction) -> Fraction | None:
        # Nothing is heard right beside the gap, where the curve goes up or down for ever.
        return size / (x - gap) if abs(x - gap) > room / 10 else None

    at_zero = [Value(-size / gap)] if gap else []
    lines = [
        Line("two parts fall" if size > 0 else "two parts rise"),
        Line("gap", _written("x", [Value(gap)], with_point)),
        _meets("x", [], with_point),
        _meets("y", at_zero, with_point),
        _heard(window),
    ]
    return _graph(lines, window, curve)


def _part_of_pi(name: str, times: Fraction) -> str:
    if not times:
        return f"{name}0"
    above = r"\pi" if times.numerator == 1 else rf"{times.numerator}\pi"
    if times.denominator == 1:
        return f"{name}{above}"
    return rf"{name}\frac{{{above}}}{{{times.denominator}}}"


def _wave_graph(side: Node, with_point: bool) -> Graph | None:
    """One whole wave of a sin kx or a cos kx, with x in radians."""
    sign, factors = _one_term(side) or (1, [])
    places = [n for n, factor in enumerate(factors) if isinstance(factor, Func)]
    if len(places) != 1 or factors[places[0]].name not in ("sin", "cos"):
        return None
    is_sine = factors[places[0]].name == "sin"
    times = _sum([(sign, factors[: places[0]])])
    inside = factors[places[0] + 1 :]
    angle = _sum([(1, inside)]) if inside else None
    if None in (times, angle) or len(times) != 1 or not times[0]:
        return None
    if len(angle) != 2 or angle[0]:
        return None
    high = times[0] * (-1 if is_sine and angle[1] < 0 else 1)
    turn = 2 / abs(angle[1])
    quarter = turn / 4
    if max(turn.numerator, turn.denominator, abs(high.numerator)) > LARGEST_BELOW:
        return None
    # At which quarters of the wave it is 0, at its first turn and at its second.
    zeros, first, second = (
        ((0, 2, 4), (1,), (3,)) if is_sine else ((1, 3), (0, 4), (2,))
    )
    names = ("highest", "lowest") if high > 0 else ("lowest", "highest")

    def places_at(quarters: tuple[int, ...]) -> tuple[str, ...]:
        return tuple(_part_of_pi("x=", quarter * n) for n in quarters)

    def y(value: Fraction) -> str:
        return _written("y", [Value(value)], with_point)[0]

    lines = [
        Line("wave", ("0", _part_of_pi("", turn))),
        *(Line(names[0], (x, y(high))) for x in places_at(first)),
        *(Line(names[1], (x, y(-high))) for x in places_at(second)),
        Line("meets x", places_at(zeros)),
        Line("meets y", (y(Fraction(0) if is_sine else high),)),
    ]
    wave = math.sin if is_sine else math.cos

    def curve(part: Fraction) -> float:
        return float(high) * wave(2 * math.pi * float(part))

    return _graph(lines, (Fraction(0), Fraction(1)), curve)


def _right_side(whole: Node) -> Node | None:
    """What y or f(x) is equal to."""
    match whole:
        case Relation((left, right), ("=",)):
            pass
        case _:
            return None
    if isinstance(left, Row) and left.items[0] == Op("therefore"):
        left = left.items[1] if len(left.items) == 2 else Row(left.items[1:])
    match left:
        case Sym("y") | Row((Sym("y"),)):
            return right
        case Row((Sym(name), Group("(", Sym("x"), ""))) if name in NAMES:
            return right
    return None


@lru_cache(maxsize=4096)
def read_graph(latex: str) -> Graph | None:
    """None if this is no equation of a curve, or one that the rules do not fully know."""
    # In 1/2x it is not clear what stands below the line.
    if "/" in latex:
        return None
    try:
        side = _right_side(parse(latex))
    except ParseError:
        return None
    if side is None:
        return None
    rules = (_polynomial_graph, _modulus_graph, _reciprocal_graph, _wave_graph)
    found = (rule(side, "." in latex) for rule in rules)
    return next((graph for graph in found if graph is not None), None)


def say_graph(graph: Graph, style: str) -> str:
    """What kind of curve it is, how it goes, and then its points."""
    sentences = WORDINGS[style].graph
    return " ".join(
        sentences[line.name].format(
            *(speak(parse(part), style) for part in line.parts),
            points=", ".join(speak(parse(part), style) for part in line.parts),
        )
        for line in graph.lines
    )
