"""What a language needs: how its equations sound and every text on its pages."""

import re
from dataclasses import dataclass, field

from sumjho.languages.english import ENGLISH_PARTS, Texts

__all__ = [
    "ASKED_LETTERS",
    "ENGLISH_PARTS",
    "STYLE_CODES",
    "Language",
    "QuestionWords",
    "forms",
    "script_of",
]

# The styles in which a page can be shown and heard, and the language each one is in.
STYLE_CODES = {
    "hinglish": "hi",
    "hindi": "hi",
    "english": "en",
    "marathi": "mr",
    "bengali": "bn",
    "telugu": "te",
    "tamil": "ta",
}
# The letters whose power can be asked for by name.
ASKED_LETTERS = (*"xyznmabcdpqr", "theta", "alpha", "beta")
# The letters of a language, without the signs that others borrow, such as "।".
SCRIPTS = {
    "hi": "\u0900-\u0963\u0966-\u097f",  # Marathi has the same ones.
    "bn": "\u0980-\u09ff",
    "te": "\u0c00-\u0c7f",
    "ta": "\u0b80-\u0bff",
}


def script_of(text: str) -> str:
    """The language whose letters these are, or nothing if they are only Latin ones."""
    return next((c for c, s in SCRIPTS.items() if re.search(f"[{s}]", text)), "")


def forms(stems: str, endings: str) -> str:
    """Every stem with every ending of its case, such as "in the" or "of the" numerator.

    Whole words are listed, so a question is never matched by a word that only starts alike.
    """
    return ", ".join(
        stem.strip() + ending
        for stem in stems.split(",")
        for ending in endings.split("|")
    )


@dataclass(frozen=True)
class QuestionWords:
    """Words of this language, on top of the Hindi and English ones in questions.js.

    "other" holds what changes a question into one that has no rule, such as "not".
    """

    ask: dict[str, str] = field(default_factory=dict)
    # The names of letters as they are heard and with an ending, such as "of x".
    letters: dict[str, str] = field(default_factory=dict)
    orders: tuple[str, ...] = ()
    numbers: tuple[str, ...] = ()


@dataclass(frozen=True)
class Language:
    code: str
    name: str
    # The style in which the words of the book stay as they are printed.
    printed: str
    help: tuple[str, ...]
    page: dict[str, str]
    # Said by the buttons of an equation, and recorded with its lines.
    messages: dict[str, str]
    # Never recorded.
    asking: dict[str, str | dict]
    words: QuestionWords = QuestionWords()
    # Patterns in the words of a book that are said in another way than they are printed.
    read_as: tuple[tuple[str, str], ...] = ()

    # For each style, the words of the book in it. Without them the page stays as printed.
    translations: dict[str, dict[str, str]] = field(default_factory=dict)
    # Filled in __init__.py, where all languages are known: the names on the buttons of the
    # styles, the first one being the default, and our own texts in each of them.
    styles: dict[str, str] = field(default_factory=dict)
    style_texts: dict[str, Texts] = field(default_factory=dict)

    @property
    def sarvam_code(self) -> str:
        """What the book is printed in."""
        return f"{self.code}-IN"

    def texts(self, style: str) -> Texts:
        """The help, buttons and messages of the page while this style is chosen."""
        return self.style_texts[style]

    def voice_code(self, text: str, style: str) -> str:
        """A voice cannot say words in the letters of another language."""
        chosen, script = STYLE_CODES[style], script_of(text)
        if script and script != ("hi" if chosen == "mr" else chosen):
            is_ours = script == ("hi" if self.code == "mr" else self.code)
            chosen = self.code if is_ours else script
        return f"{chosen}-IN"
