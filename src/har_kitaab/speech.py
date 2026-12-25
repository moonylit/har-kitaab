"""Speak an equation tree with fixed rules, so it is clear by ear alone.

A short form ("3 बटा 5", "root two") is used only when nothing touches it. Otherwise
the start and end are said. A power or subscript without an end is one item long.
"""

import re
from dataclasses import fields, is_dataclass

from har_kitaab.equation import (
    PREFIX_SYMBOLS,
    Frac,
    Func,
    Group,
    Node,
    Num,
    Op,
    Relation,
    Root,
    Row,
    Script,
    Sym,
    Text,
)
from har_kitaab.wording import WORDINGS, Wording

FUNCTION_LETTERS = set("fghpq")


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
        for item in items
    )


def _is_single(node: Node) -> bool:
    return isinstance(node, Num | Sym | Func | Text)


def _touches(neighbour: Node | None) -> bool:
    return neighbour is not None and not isinstance(neighbour, Op)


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
    if isinstance(before, Script):
        return isinstance(item, Num | Root) and not isinstance(before.base, Func)
    return isinstance(before, Num) and isinstance(item, Num)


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


class NoWordError(ValueError):
    """The style has no word for a symbol, and nothing is guessed."""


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
                return text
            case Row(items):
                return self.row(items)
            case Group(opening, body):
                name = self.words.brackets[opening]
                return self.words.bracket.format(name=name, body=self.say(body))
            case Frac(top, bottom):
                return self.fraction(top, bottom, alone)
            case Root(body, index):
                return self.root(body, index, alone)
            case Script(base, sub, sup):
                return self.script(base, sub, sup)
            case Relation(sides, signs):
                return self.relation(sides, signs)
        raise TypeError(f"no rule for {type(node).__name__}")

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
            return self.sign(name)
        letters = self.words.letters
        letter = letters.get(name) or letters[name.lower()]
        return f"{self.words.capital} {letter}" if name in self.both_cases else letter

    def sign(self, name: str) -> str:
        if name not in self.words.names:
            raise NoWordError(f"no word for {name}")
        return self.words.names[name]

    def pause(self, before: Node | None, item: Node) -> bool:
        if isinstance(before, Op) and isinstance(item, Op):
            # "plus minus" is ±, so + followed by - needs a pause in that style.
            together = f"{self.sign(before.name)} {self.sign(item.name)}"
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
            else:
                said += self.say(item, not (_touches(before) or _touches(after)))
        return said.strip()

    def is_function_input(self, before: Node | None, item: Node) -> bool:
        return (
            isinstance(before, Sym)
            and before.name in FUNCTION_LETTERS
            and isinstance(item, Group)
            and isinstance(item.body, Num | Sym)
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
        whole = "" if _is_single(base) else f"{words.whole} "
        end = "" if _is_single(sup) else words.power_end
        return f"{said} {whole}{words.power.format(power=self.say(sup))}{end}"

    def relation(self, sides: tuple[Node, ...], signs: tuple[str, ...]) -> str:
        said = [self.say(side) for side in sides]
        if not self.words.comparisons.keys() & set(signs):
            rest = zip(signs, said[1:], strict=True)
            return " ".join([said[0], *(f"{self.sign(s)} {side}" for s, side in rest)])
        # Pair by pair, or a < b < c would sound as if a is smaller than both.
        pairs = zip(said, signs, said[1:], strict=False)
        return self.words.joined.join(self.compare(*pair) for pair in pairs)

    def compare(self, left: str, sign: str, right: str) -> str:
        if sign in self.words.comparisons:
            return self.words.comparisons[sign].format(left=left, right=right)
        return f"{left} {self.sign(sign)} {right}"


def speak(node: Node, style: str, whole: Node | None = None) -> str:
    """Speak a node; whole is the equation it comes from, if it is only a part."""
    said = _Speaker(whole or node, WORDINGS[style]).say(node)
    return re.sub(r"[\s,]*,[\s,]*", ", ", said).strip(" ,")
