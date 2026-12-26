"""What a language needs: how its equations sound and every text on its pages."""

from dataclasses import dataclass, field

ENGLISH_PARTS = {
    "again": "again",
    "slow": "slower",
    "numerator": "numerator",
    "denominator": "denominator",
    "above": "top",
    "below": "bottom",
    "root": "root",
    "power": "power",
    "left": "left side",
    "right": "right side",
    "next": "next",
    "back": "back",
    "change": "what changed",
}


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
    help: tuple[str, ...]
    page: dict[str, str]
    # Said by the buttons of an equation, and recorded with its lines.
    messages: dict[str, str]
    # Never recorded.
    asking: dict[str, str | dict]
    words: QuestionWords = QuestionWords()
    # Patterns in the words of a book that are said in another way than they are printed.
    read_as: tuple[tuple[str, str], ...] = ()

    @property
    def sarvam_code(self) -> str:
        return f"{self.code}-IN"
