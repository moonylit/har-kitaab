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
        "∴": r"\therefore ",
        "∵": r"\because ",
        "°": r"^{\circ}",
        "α": r"\alpha ",
        "β": r"\beta ",
        "θ": r"\theta ",
        "π": r"\pi ",
    }
)
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹ⁿ", "0123456789n")
SUBSCRIPTS = str.maketrans("₀₁₂₃₄₅₆₇₈₉ₙ", "0123456789n")


def plain_form(text: str) -> str:
    """Write HTML and Unicode maths the way the key writes it."""
    text = re.sub(r"<sup>(.*?)</sup>", r"^{\1}", text, flags=re.DOTALL)
    text = re.sub(r"<sub>(.*?)</sub>", r"_{\1}", text, flags=re.DOTALL)
    text = re.sub(
        "[⁰¹²³⁴⁵⁶⁷⁸⁹ⁿ]+", lambda m: f"^{{{m[0].translate(SUPERSCRIPTS)}}}", text
    )
    text = re.sub(
        "[₀₁₂₃₄₅₆₇₈₉ₙ]+", lambda m: f"_{{{m[0].translate(SUBSCRIPTS)}}}", text
    )
    # Books print 14 514 for 14514, and Sarvam writes that gap as "\\ ".
    text = re.sub(r"(?<=\d)\\? (?=\d{3}(?!\d))", "", text)
    return text.translate(CHARACTERS)
