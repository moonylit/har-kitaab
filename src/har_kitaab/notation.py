"""Turn HTML and Unicode maths into the LaTeX that the parser reads."""

import re

CHARACTERS = str.maketrans(
    {
        "−": "-",
        "–": "-",
        "×": r"\times ",
        "÷": r"\div ",
        "±": r"\pm ",
        "≠": r"\ne ",
        "≤": r"\le ",
        "≥": r"\ge ",
        "∼": r"\sim ",
        "~": r"\sim ",
        "√": r"\sqrt ",
        "△": r"\triangle ",
        "∠": r"\angle ",
        "≅": r"\cong ",
        "∥": r"\parallel ",
        "⊥": r"\perp ",
        "∦": r"\nparallel ",
        "≈": r"\approx ",
        "≡": r"\equiv ",
        "∝": r"\propto ",
        "∴": r"\therefore ",
        "∵": r"\because ",
        "→": r"\to ",
        "⇒": r"\implies ",
        "⇔": r"\iff ",
        "∈": r"\in ",
        "∉": r"\notin ",
        "⊂": r"\subset ",
        "⊆": r"\subseteq ",
        "⊄": r"\nsubset ",
        "⊃": r"\supset ",
        "⊇": r"\supseteq ",
        "∪": r"\cup ",
        "∩": r"\cap ",
        "∅": r"\emptyset ",
        "∀": r"\forall ",
        "∃": r"\exists ",
        "∘": r"\circ ",
        "∗": "*",
        "·": r"\cdot ",
        "⋅": r"\cdot ",
        "∓": r"\mp ",
        "∞": r"\infty ",
        "∑": r"\sum ",
        "Σ": r"\sum ",
        "∏": r"\prod ",
        "∫": r"\int ",
        "…": r"\ldots ",
        "⋯": r"\ldots ",
        "□": r"\square ",
        "′": "'",
        "″": "''",
        "γ": r"\gamma ",
        "δ": r"\delta ",
        "Δ": r"\Delta ",
        "ε": r"\epsilon ",
        "λ": r"\lambda ",
        "μ": r"\mu ",
        "ρ": r"\rho ",
        "σ": r"\sigma ",
        "φ": r"\phi ",
        "ϕ": r"\phi ",
        "ω": r"\omega ",
        "½": r"\frac{1}{2}",
        "¼": r"\frac{1}{4}",
        "¾": r"\frac{3}{4}",
        "⅓": r"\frac{1}{3}",
        "⅔": r"\frac{2}{3}",
        "°": r"^{\circ}",
        "α": r"\alpha ",
        "β": r"\beta ",
        "θ": r"\theta ",
        "π": r"\pi ",
    }
)
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹ⁿ⁻⁺", "0123456789n-+")
SUBSCRIPTS = str.maketrans("₀₁₂₃₄₅₆₇₈₉ₙ", "0123456789n")


def _with_bar(match: re.Match) -> str:
    return rf"\overline{{{re.sub('[^0-9]', '', match[1])}}}"


def plain_form(text: str) -> str:
    """Write HTML and Unicode maths the way the key writes it."""
    text = re.sub(r"<sup>(.*?)</sup>", r"^{\1}", text, flags=re.DOTALL)
    text = re.sub(r"<sub>(.*?)</sub>", r"_{\1}", text, flags=re.DOTALL)
    text = re.sub(
        "[⁰¹²³⁴⁵⁶⁷⁸⁹ⁿ⁻⁺]+", lambda m: f"^{{{m[0].translate(SUPERSCRIPTS)}}}", text
    )
    text = re.sub(
        "[₀₁₂₃₄₅₆₇₈₉ₙ]+", lambda m: f"_{{{m[0].translate(SUBSCRIPTS)}}}", text
    )
    # A letter or digits with a line drawn over them, as in x̄ and 0.3̅.
    text = re.sub("((?:[0-9][\u0304\u0305])+)", _with_bar, text)
    text = re.sub("([A-Za-z])[\u0304\u0305]", r"\\bar{\1}", text)
    # Books print 14 514 for 14514, and Sarvam writes that gap as "\\ ".
    text = re.sub(r"(?<=\d)\\? (?=\d{3}(?!\d))", "", text)
    return text.translate(CHARACTERS)
