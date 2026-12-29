"""Our own texts on the home page and the pages of a book, in the chosen language.

site_files/language.js fills them in and changes them; here they are only written into the
page once, so nothing is empty before the script runs.
"""

import html
import json
import re
from pathlib import Path

from sumjho.languages import APP_TEXTS, STYLE_CODES, STYLE_NAMES

SCRIPT = Path(__file__).with_name("site_files") / "language.js"
FIRST = next(iter(APP_TEXTS))
ASKED = re.compile(r'(<[^<>]*\sdata-ui="([^"]*)"[^<>]*>)(?=</)')
ASKED_BY = {"label": "aria-label", "alt": "alt", "content": "content"}
ASKED_ATTRIBUTE = re.compile(rf'\sdata-ui-({"|".join(ASKED_BY)})="([^"]*)"')
# The names we give to parts of a book, as they may stand in an older book.json.
OUR_NAMES = (
    *("first pages", "some pages", "all pages", "chapter number"),
    *("my book", "my book number"),
)


def text(name: str, style: str = FIRST, **values: object) -> str:
    texts = APP_TEXTS[style]
    is_one = values.get("count") == 1 and f"{name} (one)" in texts
    return texts[f"{name} (one)" if is_one else name].format(**values)


def with_texts(page: str) -> str:
    """The page with its texts in the first language."""
    page = ASKED.sub(lambda found: found[1] + html.escape(text(found[2])), page)
    return ASKED_ATTRIBUTE.sub(
        lambda found: (
            f'{found[0]} {ASKED_BY[found[1]]}="{html.escape(text(found[2]))}"'
        ),
        page,
    )


def script() -> str:
    filled = SCRIPT.read_text(encoding="utf-8")
    for name, value in (
        ("texts", APP_TEXTS),
        ("names", STYLE_NAMES),
        ("codes", STYLE_CODES),
    ):
        ready = json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")
        filled = filled.replace(f"{{{{{name}}}}}", ready)
    return filled


def _data(value: dict) -> str:
    return html.escape(json.dumps(value, ensure_ascii=False))


def asks(name: str, **values: object) -> str:
    """The attributes of an element with one of our texts."""
    slots = f' data-ui-values="{_data(values)}"' if values else ""
    return f'data-ui="{name}"{slots}'


def names_in(title: str) -> dict[str, str]:
    """A name that we gave ourselves, in every language, or nothing."""
    for texts in APP_TEXTS.values():
        for name in OUR_NAMES:
            pattern = re.sub(r"\\{(\w+)\\}", r"(?P<\1>\\d+)", re.escape(texts[name]))
            if found := re.fullmatch(pattern, title):
                return {s: text(name, s, **found.groupdict()) for s in APP_TEXTS}
    return {}


def is_my_book(title: str) -> bool:
    """A book of photos, which got its name from us."""
    return names_in(title).get(FIRST, "").startswith(text("my book"))


def own_names(title: str, names: dict[str, str], code: str = "") -> dict[str, str]:
    """A name from the book in every language we have it in; code is that of the book."""
    known = names_in(title) or names
    return known | {"printed": title} | ({"lang": code} if code else {})


def own_name(title: str, names: dict[str, str], code: str = "") -> str:
    """The attributes of an element with such a name."""
    return f'data-ui-own="{_data(own_names(title, names, code))}"'
