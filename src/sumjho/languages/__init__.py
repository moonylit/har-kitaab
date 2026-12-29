"""Every language a page can be in. A new one is one more file, added here."""

from dataclasses import replace

from sumjho.languages import bengali, english, hindi, hinglish, marathi, tamil, telugu
from sumjho.languages.base import STYLE_CODES, Language
from sumjho.languages.bengali import BENGALI, BENGALI_PAGE
from sumjho.languages.english import Texts
from sumjho.languages.english_book import ENGLISH_PAGE
from sumjho.languages.hindi import HINDI_PAGE
from sumjho.languages.marathi import MARATHI, MARATHI_PAGE
from sumjho.languages.tamil import TAMIL, TAMIL_PAGE
from sumjho.languages.telugu import TELUGU, TELUGU_PAGE
from sumjho.wording import ENGLISH, HINDI, HINGLISH

__all__ = [
    "APP_TEXTS",
    "LANGUAGES",
    "STYLE_CODES",
    "STYLE_NAMES",
    "UNCHECKED",
    "WORDINGS",
]

PAGES = (
    HINDI_PAGE,
    ENGLISH_PAGE,
    MARATHI_PAGE,
    BENGALI_PAGE,
    TELUGU_PAGE,
    TAMIL_PAGE,
)
STYLE_NAMES = {"hinglish": "हिंग्लिश", "hindi": "शुद्ध हिंदी"} | {
    page.printed: page.name for page in PAGES if page.code != "hi"
}
STYLE_TEXTS = {"hinglish": hinglish.hinglish_texts(HINDI_PAGE)} | {
    page.printed: Texts(page.help, page.page, page.messages, page.asking)
    for page in PAGES
}
# Nobody who speaks these has checked the words we wrote in them.
UNCHECKED = ("marathi", "bengali", "telugu", "tamil")


def _in_every_style(page: Language) -> Language:
    """A page in one of the four newer languages opens in it, any other one in Hinglish."""
    first = {page.printed: page.name} if page.printed in UNCHECKED else {}
    return replace(page, styles=first | STYLE_NAMES, style_texts=STYLE_TEXTS)


LANGUAGES = {page.code: _in_every_style(page) for page in PAGES}
# Our own texts outside the reading page. The first language is used until one is chosen.
APP_TEXTS = {
    "hinglish": hinglish.APP,
    "hindi": hindi.APP,
    "english": english.APP,
    "marathi": marathi.APP,
    "bengali": bengali.APP,
    "telugu": telugu.APP,
    "tamil": tamil.APP,
}
WORDINGS = {
    "hinglish": HINGLISH,
    "hindi": HINDI,
    "english": ENGLISH,
    "marathi": MARATHI,
    "bengali": BENGALI,
    "telugu": TELUGU,
    "tamil": TAMIL,
}
