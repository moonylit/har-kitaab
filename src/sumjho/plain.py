"""Say an equation as it is written, when equation.py refuses to read it.

It opens what it knows, such as fractions, powers and roots, and says the rest sign by
sign, so nothing in the book is silent. The page warns that it was not fully understood.
"""

import re
import unicodedata

from sumjho import equation, signs
from sumjho.equation import ParseError
from sumjho.languages import WORDINGS
from sumjho.notation import plain_form
from sumjho.speech import full_names, speak, tidy
from sumjho.tokens import tokens
from sumjho.wording import HINGLISH_NAMES

INVISIBLE = re.compile(r"\\(?:left|right|middle)\s*\.")
OPENS = {"{", "["}
# "a, b से छोटा" needs both sides, so here the sign is said in English, between them.
IN_ORDER = HINGLISH_NAMES | signs.NAMES
IN_ORDER |= {"<": "less than", ">": "greater than"}
IN_ORDER |= {"le": "less than or equal to", "ge": "greater than or equal to"}
IN_ORDER |= {"lvert": "vertical line", "rvert": "vertical line"}
IN_ORDER |= {"|": "vertical line", "vert": "vertical line", "%": "percent"}


# Arrows, operators and shapes of Unicode, which a voice leaves out without a word.
SIGN = re.compile(
    r"=|(?<=[\s)])\+(?=[\s(])"
    r"|[\u00ac\u00b1\u00d7\u00f7\u2190-\u230b\u25a0-\u25ff\u27c0-\u27ff\u2900-\u2aff]"
)


def name_of(sign: str) -> str:
    """Unicode has an English name for every sign; a command is its own name."""
    is_sign = len(sign) == 1 and not (sign.isascii() or sign.isalnum())
    return unicodedata.name(sign, sign).lower() if is_sign else sign


def with_named_signs(text: str, style: str) -> str:
    """The words of the book with its loose signs in words, as in (HCF) × (LCM)."""
    return SIGN.sub(
        lambda sign: f" {say_as_written(plain_form(sign[0]), style)} ", text
    )


def _tokens(latex: str) -> list[str]:
    return tokens(INVISIBLE.sub(" ", latex))


class _Reader:
    def __init__(self, latex: str, style: str):
        self.tokens = _tokens(latex)
        self.position = 0
        self.style, self.words = style, WORDINGS[style]

    def peek(self) -> str:
        return self.tokens[self.position] if self.position < len(self.tokens) else ""

    def take(self) -> str:
        self.position += 1
        return self.tokens[self.position - 1]

    def understood(self, some: list[str]) -> str | None:
        """What is inside braces is often fine by itself."""
        try:
            return speak(equation.parse(" ".join(some)), self.style)
        except ParseError:
            return None

    def group(self, closing: str) -> str:
        """What follows an opened { or [, up to its end, or up to the end of all."""
        start, depth = self.position, 1
        while self.peek() and depth:
            token = self.take()
            depth += (token in OPENS) - (token == closing)
        inside = self.tokens[start : self.position - (not depth)]
        if (said := self.understood(inside)) is not None:
            return said
        inner = _Reader("", self.style)
        inner.tokens = inside
        return inner.all()

    def argument(self) -> str:
        if self.peek() != "{":
            return self.one() if self.peek() else ""
        self.take()
        return self.group("}")

    def all(self) -> str:
        said = []
        while self.peek():
            said.append(self.one())
        return " ".join(filter(None, said))

    def one(self) -> str:
        token = self.take()
        words = self.words
        name = token.removeprefix("\\")
        name = equation.ALIASES.get(name, name)
        if token == "{":
            return self.group("}")
        if token == "}" or token.startswith((r"\begin{", r"\end{")):
            return ","
        if token in ("&", r"\\", ",", ";"):
            return ", "
        if token in ("^", "_"):
            return self.script(token)
        if name == "frac":
            return words.fraction.format(top=self.argument(), bottom=self.argument())
        if name == "sqrt":
            index = self.take() and self.group("]") if self.peek() == "[" else ""
            root = words.other_root.format(index=index) if index else words.roots["2"]
            return words.root.format(name=root, body=self.argument())
        if token == "/":
            return words.names["div"]
        if name in equation.BIG:
            return words.forms.get(name) or signs.BIG[name]
        if known := words.names.get(name) or IN_ORDER.get(name):
            return known
        if (said := self.understood([token])) is not None:
            return said
        return name_of(name)

    def script(self, mark: str) -> str:
        if self.peek() == r"\circ" or self.tokens[self.position :][:3] == [
            "{",
            r"\circ",
            "}",
        ]:
            self.argument()
            return self.words.names["circ"]
        said = self.argument()
        if mark == "_":
            return self.words.sub.format(sub=said) + self.words.sub_end
        return self.words.power.format(power=said) + self.words.power_end


def say_as_written(latex: str, style: str) -> str:
    """Empty only if there is nothing to say."""
    return tidy(full_names(_Reader(latex, style).all(), style))
