"""Find out which language a book is printed in, from its own words."""

import re
from collections import Counter
from pathlib import Path

import pypdfium2

SCRIPTS = {
    "hi": "\u0900-\u0963\u0971-\u097f",  # Marathi has the same letters.
    "bn": "\u0980-\u09e5",
    "te": "\u0c00-\u0c65",
    "ta": "\u0b80-\u0be5",
}
# Small words that hardly any page is without. They are not words of the other language.
HINDI = frozenset(
    [
        "है",
        "हैं",
        "और",
        "के",
        "को",
        "में",
        "से",
        "पर",
        "यह",
        "वह",
        "कि",
        "यदि",
        "अगर",
        "नहीं",
        "कीजिए",
        "करें",
        "क्या",
        "इस",
        "उस",
    ]
)
MARATHI = frozenset(
    [
        "आहे",
        "आहेत",
        "आणि",
        "नाही",
        "नाहीत",
        "मध्ये",
        "असेल",
        "असतील",
        "असतात",
        "काढा",
        "करा",
        "शोधा",
        "जर",
        "तर",
        "पण",
        "हे",
        "हा",
        "ते",
        "त्या",
        "चा",
        "ची",
        "चे",
        "च्या",
        "ला",
        "किंवा",
        "होते",
    ]
)
# Endings of Marathi words, and a letter that no Hindi word has.
MARATHI_SIGNS = re.compile(r"(?:च्या|ातील|ांना)(?![\u0900-\u0963])|ळ")
ENGLISH = frozenset(
    [
        "the",
        "of",
        "and",
        "is",
        "are",
        "to",
        "in",
        "that",
        "if",
        "find",
        "then",
        "which",
        "with",
        "for",
        "from",
        "be",
        "we",
        "this",
        "by",
        "as",
        "on",
    ]
)
LATIN_WORD = re.compile(r"(?<![\\A-Za-z])[A-Za-z]{2,}(?![A-Za-z])")
# A page of an Indian book has Latin letters in its maths, and an English one may have a
# word in another script.
INDIAN_SHARE = 0.3
FEWEST_LETTERS = 12
# Different ones. By chance an old font makes one or two of them, but not "the" too.
FEWEST_WORDS = 4
ENGLISH_SHARE = 0.12
# The first pages are often only covers and lists.
PAGES_LOOKED_AT = 25


def language_in(text: str) -> str:
    """The code of the language, or nothing if these words do not settle it.

    A PDF with an old Hindi font gives Latin rubbish, so only real English words count.
    """
    letters = {c: len(re.findall(f"[{s}]", text)) for c, s in SCRIPTS.items()}
    code, most = max(letters.items(), key=lambda pair: pair[1])
    latin = LATIN_WORD.findall(text)
    if most >= max(FEWEST_LETTERS, INDIAN_SHARE * sum(map(len, latin))):
        return _hindi_or_marathi(text) if code == "hi" else code
    known = [word.lower() for word in latin if word.lower() in ENGLISH]
    is_english = (
        "the" in known
        and len({*known}) >= FEWEST_WORDS
        and len(known) >= ENGLISH_SHARE * len(latin)
    )
    return "en" if is_english else ""


def _hindi_or_marathi(text: str) -> str:
    words = Counter(re.findall(f"[{SCRIPTS['hi']}]+", text))
    hindi = sum(words[word] for word in HINDI)
    marathi = sum(words[word] for word in MARATHI) + len(MARATHI_SIGNS.findall(text))
    return "" if hindi == marathi else "hi" if hindi > marathi else "mr"


def language_of_pdf(path: Path) -> str:
    """From the text inside the PDF. A scan has none, and then nothing is found."""
    pdf = pypdfium2.PdfDocument(path)
    try:
        pages = range(min(len(pdf), PAGES_LOOKED_AT))
        return language_in(
            "\n".join(pdf[n].get_textpage().get_text_bounded() for n in pages)
        )
    finally:
        pdf.close()
