"""Every language a page can be in. A new one is one more file, added here."""

from har_kitaab.languages.bengali import BENGALI, BENGALI_PAGE
from har_kitaab.languages.hindi import HINDI_PAGE
from har_kitaab.languages.marathi import MARATHI, MARATHI_PAGE
from har_kitaab.languages.tamil import TAMIL, TAMIL_PAGE
from har_kitaab.languages.telugu import TELUGU, TELUGU_PAGE
from har_kitaab.wording import ENGLISH, HINDI, HINGLISH

LANGUAGES = {
    language.code: language
    for language in (HINDI_PAGE, MARATHI_PAGE, BENGALI_PAGE, TELUGU_PAGE, TAMIL_PAGE)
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
