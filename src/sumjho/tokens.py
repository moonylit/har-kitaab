"""Cut LaTeX into tokens, after leaving out what only changes how it looks."""

import re


class ParseError(ValueError):
    """The equation could not be read safely."""


FUNCTIONS = {"sin", "cos", "tan", "cosec", "sec", "cot", "log"}
FUNCTIONS |= {"ln", "det", "max", "min", "arg"}
# These are also read without a backslash. "min" and "max" are left out, since a
# sentence may use them as words.
BARE_FUNCTIONS = ("cosec", "sin", "cos", "tan", "sec", "cot", "log")

FONT = re.compile(
    r"\\(?:math(?:rm|bf|bb|it|cal|sf)|boldsymbol|operatorname|text(?:bf|it|rm))"
    r"\s*\{([^{}]*)\}"
)
CASES_ARRAY = re.compile(
    r"\\left\s*\\\{\s*\\begin\{array\}\s*\{[^{}]*\}(.*?)\\end\{array\}\s*\\right\s*\.",
    re.DOTALL,
)
LOOKS = "displaystyle|textstyle|limits|nolimits|left|right|quad|qquad"
SPACING = re.compile(rf"\\(?:[,;:!> ]|{LOOKS}|[bB]igg?[lrm]?|middle)")
NEGATED = {
    "=": r"\ne ",
    r"\in": r"\notin ",
    r"\subset": r"\nsubset ",
    r"\parallel": r"\nparallel ",
    r"\mid": r"\nmid ",
}
NUMBER = r"\d+(?:\.\d+)?"
# 1,00,000 or 100,000 without spaces is one number, but 10, 100 is a list.
LONG_NUMBER = (
    r"(?<![\d,.])(?:\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+)(?![\d,])(?:\.\d+)?"
)
RECURRING = r"\d+\.\d*\\(?:overline|bar|dot)\s*\{\s*\d+\s*\}"
TOKEN = re.compile(
    r"\\text\{[^{}]*\}|\\\|"
    r"|\\begin\{array\}\s*\{[^{}]*\}|\\(?:begin|end)\{\w+\}"
    r"|\\\\|\\[A-Za-z]+|\\[,;:! {}|%]"
    rf"|{RECURRING}|{LONG_NUMBER}|{NUMBER}"
    r"|\.{3}|'+|::|(?<![A-Za-z])Rs\.?(?=\s*\d)"
    rf"|{'|'.join(BARE_FUNCTIONS)}|[A-Za-z]|\S"
)


def _without_font(match: re.Match) -> str:
    """Bold or upright letters are the same letters; a longer word is text."""
    body = match[1].strip()
    if body in FUNCTIONS:
        return rf"\{body} "
    is_word = len(body) > 1 and body.isalpha() and not body.isupper()
    return rf"\text{{{body}}}" if is_word else f" {body} "


# 23 \overline{)69(3} and 23 \overline{)69} (3 are both 69 divided by 23 on paper.
LONG_DIVISION = re.compile(
    r"\s*([^=]+?)\s*(?:\\overline\s*\{\s*\\?\)|\\?\)\s*\\overline\s*\{)"
    r"([^(){}]+)\}?\s*(?:\(\s*([^(){}]*))?\}?\s*[.,]?\s*"
)
# Only for how it looks: lines, gaps, colours and boxes. What is inside them stays.
DRAWN = r"boxed|fbox|mathop|smash|ensuremath"
LAYOUT = re.compile(
    r"\\(?:h?phantom|vphantom|hspace\*?|vspace\*?|label|tag\*?|cline|color|kern)"
    r"\s*\{[^{}]*\}"
    r"|\\(?:hline|allowbreak|nonumber|notag|noindent|centering|(?:math)?strut|enspace|thinspace)"
    rf"(?![A-Za-z])|\\(?:{DRAWN})(?=\s*\{{)"
)


def _long_division(match: re.Match) -> str:
    parts = [match[2], match[1], match[3]]
    return r"\longdiv" + "".join(f"{{{p.strip()}}}" for p in parts if p and p.strip())


REWRITES = (
    (CASES_ARRAY, r"\\begin{cases}\1\\end{cases}"),
    (FONT, _without_font),
    (re.compile(r"\\left\s*(?:\||\\vert\b)"), r"\\lvert "),
    (re.compile(r"\\right\s*(?:\||\\vert\b)"), r"\\rvert "),
    (
        re.compile(r"\\underset\s*\{([^{}]*)\}\s*\{\s*\\lim\s*\}"),
        r"\\lim_{\1}",
    ),
    (
        re.compile(r"\\not\s*(=|\\(?:in|subset|parallel|mid)\b)"),
        lambda match: NEGATED[match[1]],
    ),
    (re.compile(r"\\degree\b"), r"^{\\circ}"),
    (re.compile(r"(?<=\d)\{,\}(?=\d)"), ","),
    (re.compile(r"\\\\\s*\[[\d.]+\s*[a-z]+\]"), r"\\\\"),
    # The full stop or comma of the sentence around the equation.
    (re.compile(r"(?<![\\.])[.,;]\s*$"), ""),
)


def tokens(latex: str) -> list[str]:
    latex = LAYOUT.sub(" ", latex)
    if division := LONG_DIVISION.fullmatch(latex):
        latex = _long_division(division)
    for pattern, new in REWRITES:
        latex = pattern.sub(new, latex)
    if re.search(r"\\(?:left|right)\s*\.", latex):
        raise ParseError("an invisible bracket (\\left. or \\right.) is not supported")
    return [t for t in TOKEN.findall(latex) if not SPACING.fullmatch(t)]
