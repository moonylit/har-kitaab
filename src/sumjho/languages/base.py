"""What a language needs: how its equations sound and every text on its pages."""

import re
from dataclasses import dataclass, field

from sumjho.languages.english import ENGLISH_PARTS, ENGLISH_TEXTS, Texts

__all__ = ["ENGLISH_PARTS", "Language", "QuestionWords"]


@dataclass(frozen=True)
class QuestionWords:
    """Words of this language, on top of the Hindi and English ones in questions.js."""

    ask: dict[str, str] = field(default_factory=dict)
    orders: tuple[str, ...] = ()
    numbers: tuple[str, ...] = ()


@dataclass(frozen=True)
class Language:
    code: str
    name: str
    # Styles of speaking an equation and their buttons. The first one is the default.
    styles: dict[str, str]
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
    # Our own texts in another style of this language, such as Hinglish.
    style_texts: dict[str, Texts] = field(default_factory=dict)

    @property
    def sarvam_code(self) -> str:
        """What the book is printed in."""
        return f"{self.code}-IN"

    @property
    def spoken_code(self) -> str:
        """What is spoken outside the English style; an English book is heard in Hindi."""
        return "hi" if self.code == "en" else self.code

    def texts(self, style: str) -> "Texts | Language":
        """The help, buttons and messages of the page while this style is chosen."""
        return (
            ENGLISH_TEXTS if style == "english" else self.style_texts.get(style, self)
        )

    def voice_code(self, text: str, style: str) -> str:
        """An English voice cannot say words of the book that are not translated."""
        is_english = style == "english" and not re.search(r"[\u0900-\u0d7f]", text)
        return "en-IN" if is_english else f"{self.spoken_code}-IN"
