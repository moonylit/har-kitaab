"""The page of a book that is printed in English, which can also be heard in Hinglish."""

from dataclasses import replace

from sumjho.languages.base import ENGLISH_PARTS, Language
from sumjho.languages.english import ENGLISH_TEXTS
from sumjho.languages.hindi import HINDI, HINDI_PAGE

# In Hinglish the page only has to name the other place where the book's words are.
HINGLISH = HINDI_PAGE.style_texts["hinglish"]
TRANSLATED = "ये शब्द मशीन ने बदले हैं और ग़लत हो सकते हैं। किताब के अपने शब्द “English” में हैं।"

ENGLISH_PAGE = Language(
    code="en",
    name="English",
    styles={"english": "English", "hinglish": "हिंग्लिश"},
    help=ENGLISH_TEXTS.help,
    page=ENGLISH_TEXTS.page,
    messages=ENGLISH_TEXTS.messages,
    asking=ENGLISH_TEXTS.asking
    | {
        "names": {
            "english": ENGLISH_PARTS,
            "hinglish": HINDI.asking["names"]["hinglish"],
        }
    },
    style_texts={
        "hinglish": replace(HINGLISH, page=HINGLISH.page | {"translated": TRANSLATED})
    },
)
