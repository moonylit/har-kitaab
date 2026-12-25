"""Speak an equation tree in Hindi with fixed rules, so it is clear by ear alone.

A short form ("3 बटा 5", "वर्गमूल 2") is used only when nothing touches it. Otherwise
the start and end are said. A power or subscript without an end is one item long.
"""

import re
from dataclasses import fields, is_dataclass

from har_kitaab.equation import (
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

LETTERS = {
    "a": "ए",
    "b": "बी",
    "c": "सी",
    "d": "डी",
    "e": "ई",
    "f": "एफ़",
    "g": "जी",
    "h": "एच",
    "i": "आई",
    "j": "जे",
    "k": "के",
    "l": "एल",
    "m": "एम",
    "n": "एन",
    "o": "ओ",
    "p": "पी",
    "q": "क्यू",
    "r": "आर",
    "s": "एस",
    "t": "टी",
    "u": "यू",
    "v": "वी",
    "w": "डब्ल्यू",
    "x": "एक्स",
    "y": "वाई",
    "z": "ज़ेड",
}
NAMES = {
    "alpha": "अल्फ़ा",
    "beta": "बीटा",
    "gamma": "गामा",
    "delta": "डेल्टा",
    "theta": "थीटा",
    "phi": "फ़ाई",
    "lambda": "लैम्डा",
    "pi": "पाई",
    "triangle": "त्रिभुज",
    "angle": "कोण",
    "circ": "डिग्री",
    "sin": "साइन",
    "cos": "कॉस",
    "tan": "टैन",
    "cosec": "कोसेक",
    "sec": "सेक",
    "cot": "कॉट",
    "+": "धन",
    "-": "ऋण",
    ".": "गुणा",
    "cdot": "गुणा",
    "times": "गुणा",
    "div": "भाग",
    "pm": "धन या ऋण",
    "=": "बराबर",
    "ne": "बराबर नहीं",
    "sim": "समरूप",
}
COMPARISONS = {
    "<": "से छोटा",
    ">": "से बड़ा",
    "le": "से छोटा या बराबर",
    "ge": "से बड़ा या बराबर",
}
BRACKETS = {"(": "कोष्ठक", "[": "बड़ा कोष्ठक"}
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


class _Speaker:
    def __init__(self, whole: Node):
        names = _symbols(whole)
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
                name = BRACKETS[opening]
                return f"{name} शुरू, {self.say(body)}, {name} खत्म,"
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
        return f"{whole} दशमलव {' '.join(decimals)}" if point else whole

    def name(self, name: str) -> str:
        if name.lower() not in LETTERS:
            return NAMES[name]
        letter = LETTERS[name.lower()]
        return f"कैपिटल {letter}" if name in self.both_cases else letter

    def row(self, items: tuple[Node, ...]) -> str:
        said = []
        for before, item, after in zip(
            (None, *items), items, (*items[1:], None), strict=False
        ):
            if self.is_function_input(before, item):
                said.append(f"ऑफ़ {self.say(item.body)}")
            else:
                said.append(self.say(item, not (_touches(before) or _touches(after))))
        return " ".join(said)

    def is_function_input(self, before: Node | None, item: Node) -> bool:
        return (
            isinstance(before, Sym)
            and before.name in FUNCTION_LETTERS
            and isinstance(item, Group)
            and isinstance(item.body, Num | Sym)
        )

    def fraction(self, top: Node, bottom: Node, alone: bool) -> str:
        if alone and _is_flat(top) and _is_flat(bottom):
            return f"{self.say(top)} बटा {self.say(bottom)}"
        return f"भिन्न शुरू, ऊपर {self.say(top)}, नीचे {self.say(bottom)}, भिन्न खत्म,"

    def root(self, body: Node, index: Node | None, alone: bool) -> str:
        if index is None:
            name = "वर्गमूल"
        elif index == Num("3"):
            name = "घनमूल"
        else:
            name = f"मूल जिसका घातांक {self.say(index)}"
        if alone and _is_single(body):
            return f"{name} {self.say(body)}"
        end = name if index is None else "मूल"
        return f"{name} शुरू, {self.say(body)}, {end} खत्म,"

    def script(self, base: Node, sub: Node | None, sup: Node | None) -> str:
        said = self.say(base)
        if sub is not None:
            end = "" if _is_single(sub) else ", पादांक खत्म,"
            said += f" पादांक {self.say(sub)}{end}"
        if sup is None:
            return said
        if sup == Sym("circ"):
            return f"{said} डिग्री"
        if isinstance(base, Func) and sup == Num("2"):
            return f"{said} वर्ग"
        whole = "" if _is_single(base) else "पूरे "
        if sup in (Num("2"), Num("3")):
            return f"{said} {whole}का {'वर्ग' if sup == Num('2') else 'घन'}"
        end = "" if _is_single(sup) else ", घात खत्म,"
        return f"{said} {whole}की घात {self.say(sup)}{end}"

    def relation(self, sides: tuple[Node, ...], signs: tuple[str, ...]) -> str:
        said = [self.say(side) for side in sides]
        if not COMPARISONS.keys() & set(signs):
            rest = zip(signs, said[1:], strict=True)
            return " ".join([said[0], *(f"{NAMES[s]} {side}" for s, side in rest)])
        # Pair by pair, or a < b < c would sound as if a is smaller than both.
        pairs = zip(said, signs, said[1:], strict=False)
        return ", और ".join(self.compare(*pair) for pair in pairs)

    def compare(self, left: str, sign: str, right: str) -> str:
        if sign in COMPARISONS:
            return f"{left}, {right} {COMPARISONS[sign]}"
        return f"{left} {NAMES[sign]} {right}"


def speak(node: Node, whole: Node | None = None) -> str:
    """Speak a node; whole is the equation it comes from, if it is only a part."""
    said = _Speaker(whole or node).say(node)
    return re.sub(r"[\s,]*,[\s,]*", ", ", said).strip(" ,")
