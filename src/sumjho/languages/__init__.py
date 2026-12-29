"""Every language a page can be in. A new one is one more file, added here."""

from sumjho.languages import english, hindi, hinglish
from sumjho.languages.bengali import BENGALI, BENGALI_PAGE
from sumjho.languages.english_book import ENGLISH_PAGE
from sumjho.languages.hindi import HINDI_PAGE
from sumjho.languages.marathi import MARATHI, MARATHI_PAGE
from sumjho.languages.tamil import TAMIL, TAMIL_PAGE
from sumjho.languages.telugu import TELUGU, TELUGU_PAGE
from sumjho.wording import ENGLISH, HINDI, HINGLISH

LANGUAGES = {
    language.code: language
    for language in (
        HINDI_PAGE,
        ENGLISH_PAGE,
        MARATHI_PAGE,
        BENGALI_PAGE,
        TELUGU_PAGE,
        TAMIL_PAGE,
    )
}
# Our own texts outside the reading page. The first language is used until one is chosen.
APP_TEXTS = {"hinglish": hinglish.APP, "hindi": hindi.APP, "english": english.APP}
STYLE_NAMES = HINDI_PAGE.styles
# What a style is spoken and marked in.
STYLE_CODES = {
    "hinglish": "hi",
    "hindi": "hi",
    "english": "en",
    "marathi": "mr",
    "bengali": "bn",
    "telugu": "te",
    "tamil": "ta",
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
