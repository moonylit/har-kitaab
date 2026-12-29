"""The page of a book that is printed in English, with the same three styles as a Hindi one."""

from sumjho.languages.base import ENGLISH_PARTS, Language
from sumjho.languages.english import ENGLISH_TEXTS, Texts
from sumjho.languages.hindi import HINDI, HINDI_PAGE

ENGLISH_PAGE = Language(
    code="en",
    name="English",
    printed="english",
    styles=HINDI.styles,
    help=ENGLISH_TEXTS.help,
    page=ENGLISH_TEXTS.page,
    messages=ENGLISH_TEXTS.messages,
    asking=ENGLISH_TEXTS.asking
    | {"names": HINDI.asking["names"] | {"english": ENGLISH_PARTS}},
    style_texts={
        "hinglish": HINDI_PAGE.style_texts["hinglish"],
        "hindi": Texts(HINDI.help, HINDI.page, HINDI.messages, HINDI.asking),
    },
)
