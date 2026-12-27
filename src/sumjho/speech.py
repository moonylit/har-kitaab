"""Speak an equation tree with fixed rules, so it is clear by ear alone.

A short form ("3 बटा 5", "root two") is used only when nothing touches it. Otherwise
the start and end are said. A power or subscript without an end is one item long.
"""

import re
from collections.abc import Callable
from dataclasses import fields, is_dataclass

from sumjho import signs
from sumjho.equation import (
    PREFIX_SYMBOLS,
    Above,
    Bars,
    Big,
    Choose,
    Derivative,
    Frac,
    Func,
    Group,
    Listing,
    LongDivision,
    Matrix,
    Mixed,
    Node,
    Num,
    Op,
    Recurring,
    Relation,
    Root,
    Row,
    Script,
    Suffix,
    Sym,
    Text,
    is_value_and_condition,
)
from sumjho.languages import WORDINGS
from sumjho.wording import Wording

# The sign of an abbreviation in Hindi and Marathi.
SHORTENED = "\u0970"
SHORT_NAMES = {
    "hindi": {"म": "महत्तम समापवर्तक", "ल": "लघुत्तम समापवर्त्य"},
    "hinglish": {"म": "HCF", "ल": "LCM"},
    "english": {"म": "HCF", "ल": "LCM"},
}
FUNCTION_LETTERS = set("fghpqP")
INVERSE = Row((Op("-"), Num("1")))
VECTOR_SIGNS = {"times": "cross", "cdot": "dot", ".": "dot"}


def _symbols(node) -> set[str]:
    if isinstance(node, Sym):
        return {node.name}
    if isinstance(node, tuple):
        return set().union(*map(_symbols, node))
    if is_dataclass(node):
        return set().union(*(_symbols(getattr(node, f.name)) for f in fields(node)))
    return set()


def _is_flat(node: Node) -> bool:
    """A plain product such as 5x, AB or sin θ."""
    items = node.items if isinstance(node, Row) else (node,)
    return all(
        isinstance(item, Num | Sym | Func | Text)
        or (isinstance(item, Script) and _is_single(item.base))
        or _is_marked(item)
        for item in items
    )


def _is_single(node: Node) -> bool:
    return isinstance(node, Num | Sym | Func | Text)


def _is_marked(node: Node) -> bool:
    """A short thing with a sign on it, such as n!, x' or a vector."""
    return isinstance(node, Suffix | Above) and _is_short(node.body)


def _is_short(node: Node) -> bool:
    has_only_sub = isinstance(node, Script) and node.sup is None
    return _is_single(node.base if has_only_sub else node) or _is_marked(node)


def _touches(neighbour: Node | None) -> bool:
    """A sum or limit ends with a pause, so it does not touch what follows."""
    ends_with_pause = isinstance(neighbour, Big) and neighbour.low is not None
    return not (neighbour is None or ends_with_pause or isinstance(neighbour, Op))


def _is_capital(node: Node) -> bool:
    """A, AB or A₁, which may be matrices, sets or points."""
    match node:
        case Sym(name):
            return len(name) == 1 and name.isupper()
        case Row(items):
            return all(map(_is_capital, items))
        case Group(_, body) | Suffix(body, _) | Script(body, _, _):
            return _is_capital(body)
    return False


def _may_be_determinant(node: Node) -> bool:
    """|A| and |kA| may be a determinant or a size, and the signs do not say which."""
    items = node.items if isinstance(node, Row) else (node,)
    return any(map(_is_capital, items)) and all(
        _is_capital(item) or isinstance(item, Num | Sym) for item in items
    )


def _has_vector(node: Node | None) -> bool:
    if isinstance(node, tuple):
        return any(map(_has_vector, node))
    if isinstance(node, Above) and node.mark != "bar":
        return True
    is_node = is_dataclass(node)
    return is_node and any(_has_vector(getattr(node, f.name)) for f in fields(node))


UNITS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SIZES = ((10**7, "crore"), (10**5, "lakh"), (1000, "thousand"), (100, "hundred"))


def _in_words(number: int) -> str:
    if number < len(UNITS):
        return UNITS[number]
    if number < 100:
        tens, rest = divmod(number, 10)
        return TENS[tens - 2] + (f" {UNITS[rest]}" if rest else "")
    size, name = next(pair for pair in SIZES if number >= pair[0])
    count, rest = divmod(number, size)
    return f"{_in_words(count)} {name}" + (f" {_in_words(rest)}" if rest else "")


def _needs_pause(before: Node | None, item: Node) -> bool:
    """Without one, x² √2 sounds like x and a square root, and a₂₀ 1 like a₂₁."""
    if isinstance(item, Mixed) or isinstance(before, Recurring):
        return before is not None and not isinstance(before, Op)
    if isinstance(before, Script):
        return isinstance(item, Num | Root) and not isinstance(before.base, Func)
    return isinstance(before, Num) and isinstance(item, Num | Recurring)


def _is_letter(node: Node | None) -> bool:
    return isinstance(node, Sym) and node.name not in PREFIX_SYMBOLS


def _is_loose_number(before: Node | None, item: Node) -> bool:
    """The 2² in x 2², which sounds like x₂ squared when "sub" is not said."""
    if isinstance(before, Script) and isinstance(before.base, Func):
        return False
    starts = item.base if isinstance(item, Script) else item
    return isinstance(starts, Num) and (
        _is_letter(before) or isinstance(before, Num | Script)
    )


class _Speaker:
    def __init__(self, whole: Node, words: Wording):
        names = _symbols(whole)
        self.words = words
        # Say "capital" only when the same letter is also there in small.
        self.both_cases = {n for n in names if n.isupper() and n.lower() in names}

    def say(self, node: Node, alone: bool = True) -> str:
        match node:
            case Num(text):
                return self.number(text)
            case Sym(name) | Func(name) | Op(name):
                return self.name(name)
            case Text(text):
                return (self.words.texts | self.words.hindi_words).get(text, text)
            case Row(items):
                return self.row(items)
            case Group(opening, body, closing):
                return self.group(opening, body, closing)
            case Frac(top, bottom):
                return self.fraction(top, bottom, alone)
            case Root(body, index):
                return self.root(body, index, alone)
            case Script(base, sub, sup):
                return self.script(base, sub, sup)
            case Relation(sides, signs):
                return self.relation(sides, signs)
            case Listing(parts, signs):
                return self.listing(parts, signs)
            case Recurring(start, digits):
                return self.recurring(start, digits)
            case Mixed(whole, Frac(top, bottom)):
                return self.form(
                    "mixed",
                    whole=self.say(whole),
                    top=self.say(top),
                    bottom=self.say(bottom),
                )
            case Derivative():
                return self.derivative(node, alone)
            case Suffix(body, mark):
                return self.suffix(body, mark)
            case Above(mark, body):
                return self.above(mark, body)
            case Bars(body):
                kind = "lines" if _may_be_determinant(body) else "bars"
                short = "short " if _is_short(body) else ""
                return self.form(f"{short}{kind}", body=self.say(body))
            case Choose(kind, top, bottom):
                return self.choose(kind, top, bottom)
            case Big(name, low, high):
                return self.big(name, low, high)
            case Matrix(kind, rows):
                return self.matrix(kind, rows)
            case LongDivision():
                return self.long_division(node)
        raise TypeError(f"no rule for {type(node).__name__}")

    def form(self, kind: str, /, **parts: str) -> str:
        return self.words.forms[kind].format(**parts)

    def group(self, opening: str, body: Node, closing: str) -> str:
        opens = {")": "(", "]": "["}
        brackets = signs.BRACKETS | self.words.brackets
        return self.words.bracket.format(
            opening=brackets[opening],
            body=self.say(body),
            closing=brackets[opens.get(closing, opening)],
        )

    def listing(self, parts: tuple[Node, ...], signs: tuple[str, ...]) -> str:
        said = self.say(parts[0])
        for sign, part in zip(signs, parts[1:], strict=True):
            said += self.words.forms[sign] + self.say(part)
        return said

    def recurring(self, start: str, digits: str) -> str:
        repeated = " ".join(self.number(digit) for digit in digits)
        whole, _, decimals = start.partition(".")
        said = self.number(start) if decimals else self.number(whole)
        said += "" if decimals else f" {self.words.point}"
        return self.form("recurring", start=said, digits=repeated)

    def derivative(self, node: Derivative, alone: bool) -> str:
        top = self.say(Script(Sym("d"), sup=node.order) if node.order else Sym("d"))
        by = Script(node.by, sup=node.order) if node.order else node.by
        bottom = f"{self.say(Sym('d'))} {self.say(by)}"
        if node.of is None:
            return self.form("derivative of", top=top, bottom=bottom)
        said = self.form("derivative", top=f"{top} {self.say(node.of)}", bottom=bottom)
        return said if alone else f", {said},"

    def suffix(self, body: Node, mark: str) -> str:
        is_part_of_number = mark in ("%", "minute", "second", "right", "left")
        whole = "" if is_part_of_number or _is_short(body) else self.words.whole_mark
        return " ".join(filter(None, [self.say(body), whole, self.words.after[mark]]))

    def long_division(self, node: LongDivision) -> str:
        said = {"dividend": self.say(node.dividend), "divisor": self.say(node.divisor)}
        if node.quotient is None:
            return self.form("long division", **said)
        said["quotient"] = self.say(node.quotient)
        return self.form("long division with quotient", **said)

    def above(self, mark: str, body: Node) -> str:
        said = self.say(body)
        if mark in signs.ABOVE:
            pause = "" if _is_single(body) else ","
            return f"{said}{pause} {signs.ABOVE[mark]}{pause}"
        if _is_single(body):
            return self.words.above[f"short {mark}"].format(body=said)
        name = self.words.above[mark]
        return self.words.root.format(name=name, body=said)

    def choose(self, kind: str, top: Node, bottom: Node) -> str:
        short = "short " if _is_single(top) and _is_single(bottom) else ""
        return self.form(
            f"{short}choose",
            name=self.words.forms[kind],
            top=self.say(top),
            letter=self.say(Sym(kind)),
            bottom=self.say(bottom),
        )

    def big(self, name: str, low: Node | None, high: Node | None) -> str:
        said = self.words.forms.get(name) or signs.BIG[name]
        if low is None:
            return said
        if high is None:
            kind = "limit" if name == "lim" else "from low"
            return self.form(kind, name=said, low=self.say(low))
        parts = {"low": self.say(low), "high": self.say(high)}
        return self.form("from low to high", name=said, **parts)

    def matrix(self, kind: str, rows: tuple[tuple[Node, ...], ...]) -> str:
        commas = ", " if kind == "lines" else self.words.forms[","]
        body = "".join(
            self.form(
                "line" if kind == "lines" else "row",
                number=self.number(str(n)),
                body=(
                    self.words.forms["when"]
                    if kind == "lines" and is_value_and_condition(row)
                    else commas
                ).join(map(self.say, row)),
            )
            for n, row in enumerate(rows, 1)
        )
        if kind == "lines":
            return self.form("system", body=body)
        return self.form(
            "table",
            rows=self.number(str(len(rows))),
            columns=self.number(str(len(rows[0]))),
            name=self.words.forms[kind],
            body=body,
        )

    def number(self, text: str) -> str:
        whole, point, decimals = text.partition(".")
        if not self.words.numbers_in_words:
            digits = list(decimals)
        else:
            digits = [UNITS[int(digit)] for digit in decimals]
            if whole.startswith("0"):
                whole = " ".join(UNITS[int(digit)] for digit in whole)
            else:
                whole = _in_words(int(whole))
        return " ".join([whole, self.words.point, *digits]) if point else whole

    def name(self, name: str) -> str:
        if name.lower() not in self.words.letters:
            return self.words.names.get(name) or signs.NAMES[name]
        letters = self.words.letters
        letter = letters.get(name) or letters[name.lower()]
        return f"{self.words.capital} {letter}" if name in self.both_cases else letter

    def pause(self, before: Node | None, item: Node) -> bool:
        if isinstance(before, Op) and isinstance(item, Op):
            # "plus minus" is ±, so + followed by - needs a pause in that style.
            together = f"{self.name(before.name)} {self.name(item.name)}"
            return together in self.words.names.values()
        return _needs_pause(before, item) or (
            self.words.bare_sub_numbers and _is_loose_number(before, item)
        )

    def row(self, items: tuple[Node, ...]) -> str:
        said = ""
        for before, item, after in zip(
            (None, *items), items, (*items[1:], None), strict=False
        ):
            said += ", " if self.pause(before, item) else " "
            if self.is_function_input(before, item):
                said += self.words.function_of.format(body=self.say(item.body))
            elif self.is_vector_sign(before, item, after):
                said += self.words.forms[VECTOR_SIGNS[item.name]]
            else:
                said += self.say(item, not (_touches(before) or _touches(after)))
        return said.strip()

    def is_vector_sign(self, before: Node, item: Node, after: Node) -> bool:
        is_sign = isinstance(item, Op) and item.name in VECTOR_SIGNS
        return is_sign and _has_vector(before) and _has_vector(after)

    def is_function_input(self, before: Node | None, item: Node) -> bool:
        if isinstance(before, Suffix):
            before = before.body
        elif isinstance(before, Script) and before.sup == INVERSE:
            before = before.base
        return (
            isinstance(before, Sym)
            and before.name in FUNCTION_LETTERS
            and isinstance(item, Group)
            and _is_short(item.body)
        )

    def fraction(self, top: Node, bottom: Node, alone: bool) -> str:
        short = alone and _is_flat(top) and _is_flat(bottom)
        form = self.words.short_fraction if short else self.words.fraction
        return form.format(top=self.say(top), bottom=self.say(bottom))

    def root(self, body: Node, index: Node | None, alone: bool) -> str:
        known = "2" if index is None else getattr(index, "text", None)
        name = self.words.roots.get(known) or self.words.other_root.format(
            index=self.say(index)
        )
        form = self.words.short_root if alone and _is_single(body) else self.words.root
        return form.format(name=name, body=self.say(body))

    def script(self, base: Node, sub: Node | None, sup: Node | None) -> str:
        words = self.words
        said = self.say(base)
        if isinstance(base, Group) and base.opening == "[" and None not in (sub, sup):
            low, high = self.say(sub), self.say(sup)
            return self.form("limits", body=said, low=low, high=high)
        if base == Func("log") and sub is not None:
            said, sub = self.form("base", log=said, sub=self.say(sub)), None
        if sub is not None:
            end = "" if _is_single(sub) else words.sub_end
            is_bare = words.bare_sub_numbers and isinstance(sub, Num)
            form = "{sub}" if is_bare and _is_letter(base) else words.sub
            said += f" {form.format(sub=self.say(sub))}{end}"
        if sup is None:
            return said
        if sup == Sym("circ"):
            return f"{said} {words.names['circ']}"
        if isinstance(base, Func) and sup == Num("2"):
            return f"{said} {words.function_square}"
        if isinstance(sup, Num) and sup.text in words.powers:
            whole = "" if _is_single(base) else f"{words.whole_square} "
            return f"{said} {whole}{words.powers[sup.text]}"
        if name := self.named_power(base, sup):
            whole = "" if _is_short(base) else f"{words.whole_mark} "
            return f"{said} {whole}{words.forms[name]}"
        whole = "" if _is_single(base) else f"{words.whole} "
        end = "" if _is_single(sup) else words.power_end
        return f"{said} {whole}{words.power.format(power=self.say(sup))}{end}"

    def named_power(self, base: Node, sup: Node) -> str | None:
        """sin⁻¹, f⁻¹ and A⁻¹ are inverses, but x⁻¹ is a power."""
        is_function = isinstance(base, Func) or (
            isinstance(base, Sym) and base.name in "fgh"
        )
        if sup == INVERSE and (is_function or _is_capital(base)):
            return "inverse"
        return "transpose" if sup == Sym("T") and _is_capital(base) else None

    def relation(self, sides: tuple[Node, ...], signs: tuple[str, ...]) -> str:
        said = [self.say(side) for side in sides]
        if signs == ("map",) and isinstance(sides[1], Relation):
            start, end = map(self.say, sides[1].sides)
            return self.form("map", name=said[0], start=start, end=end)
        if not self.words.comparisons.keys() & set(signs):
            rest = zip(signs, said[1:], strict=True)
            return " ".join([said[0], *(f"{self.name(s)} {side}" for s, side in rest)])
        # Pair by pair, or a < b < c would sound as if a is smaller than both.
        pairs = zip(said, signs, said[1:], strict=False)
        return self.words.joined.join(self.compare(*pair) for pair in pairs)

    def compare(self, left: str, sign: str, right: str) -> str:
        if sign in self.words.comparisons:
            return self.words.comparisons[sign].format(left=left, right=right)
        return f"{left} {self.name(sign)} {right}"


def full_names(said: str, style: str) -> str:
    """म॰स॰ and ल॰स॰ in full, once where the book itself explains them in brackets."""
    for short, name in SHORT_NAMES.get(style, SHORT_NAMES["hindi"]).items():
        said = re.sub(rf"(?<![\u0900-\u096f]){short}॰\s?स(?:॰|(?=\s|$))", name, said)
        said = re.sub(rf"({name})\s*\(\s*{name}\s*\)", r"\1", said)
    return said


def tidy(said: str) -> str:
    """One comma for each pause. The ॰ of any other short form is not said."""
    said = re.sub(r"[\s,]*,[\s,]*", ", ", said.replace(SHORTENED, " "))
    return re.sub(r" {2,}", " ", said).strip(" ,")


def speaker(whole: Node, style: str) -> Callable[[Node], str]:
    """Speaks any part of one equation, and looks through the equation only once."""
    ready = _Speaker(whole, WORDINGS[style])
    return lambda node: tidy(full_names(ready.say(node), style))


def speak(node: Node, style: str) -> str:
    return speaker(node, style)(node)
