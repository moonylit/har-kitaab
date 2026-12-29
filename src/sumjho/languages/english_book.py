"""The page of a book that is printed in English."""

from sumjho.languages.base import Language
from sumjho.languages.english import ENGLISH_TEXTS

ENGLISH_PAGE = Language(
    code="en",
    name="English",
    printed="english",
    help=ENGLISH_TEXTS.help,
    page=ENGLISH_TEXTS.page,
    messages=ENGLISH_TEXTS.messages,
    asking=ENGLISH_TEXTS.asking,
)
