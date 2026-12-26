"""Every language a page can be in. A new one is one more file, added here."""

from har_kitaab.languages.hindi import HINDI_PAGE
from har_kitaab.wording import ENGLISH, HINDI, HINGLISH

LANGUAGES = {language.code: language for language in (HINDI_PAGE,)}
WORDINGS = {"hinglish": HINGLISH, "hindi": HINDI, "english": ENGLISH}
