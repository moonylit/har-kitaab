"""Find the chapters of an uploaded book without sending anything anywhere."""

import re
from dataclasses import dataclass
from pathlib import Path

import pypdfium2

# A book without chapters we can find is cut into parts of this many pages.
PART_PAGES = 10
TOP_LINES = 8
LONGEST_HEADING = 90
# A page naming this many chapters is a list of contents.
CONTENTS_CHAPTERS = 3
DIGITS = {
    ord(digit): str(value)
    for zero in "०০౦௦"
    for value, digit in enumerate(chr(ord(zero) + n) for n in range(10))
}
# Hindi text in a PDF often comes out with gaps inside the words, as in "अध्या य 1".
WORDS = (
    *("अध्याय", "पाठ", "इकाई", "प्रकरण", "অধ্যায়", "అధ్యాయం", "இயல்", "அத்தியாயம்"),
    *("chapter", "unit", "lesson"),
)
HEADING = re.compile(
    rf"^({'|'.join(' ?'.join(word) for word in WORDS)})"
    r"\s*[-:–.]?\s*(\d{1,2})\b\s*[-:–.|]?\s*(.*)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Names:
    """What we call the parts of a book that has no names for them itself."""

    first_pages: str = "शुरू के पन्ने"
    some_pages: str = "पन्ने {first} से {last}"
    all_pages: str = "सारे पन्ने"
    my_book: str = "मेरी किताब"


HINDI_NAMES = Names()
# An English voice cannot say Hindi names, so an English book has its own.
ENGLISH_NAMES = Names("First pages", "Pages {first} to {last}", "All pages", "My book")


def names_for(language: str) -> Names:
    return ENGLISH_NAMES if language == "en" else HINDI_NAMES


@dataclass(frozen=True)
class Chapter:
    """Pages first to last, counted from 0 with both ends in the chapter."""

    title: str
    first: int
    last: int


def _between(starts: list[tuple[str, int]], count: int, names: Names) -> list[Chapter]:
    """Each chapter ends where the next one starts, and no page is left out."""
    if starts[0][1] > 0:
        starts = [(names.first_pages, 0), *starts]
    ends = [first for _, first in starts[1:]] + [count]
    return [
        Chapter(title, first, max(first, end - 1))
        for (title, first), end in zip(starts, ends, strict=True)
    ]


def _from_outline(pdf: pypdfium2.PdfDocument) -> list[tuple[str, int]]:
    """The PDF's own bookmarks, from the first level that has more than one."""
    levels: dict[int, dict[int, str]] = {}
    for item in pdf.get_toc():
        dest, title = item.get_dest(), " ".join(item.get_title().split())
        page = dest.get_index() if dest else None
        if page is not None and title:
            levels.setdefault(item.level, {}).setdefault(page, title)
    for _, starts in sorted(levels.items()):
        if len(starts) > 1:
            return [(title, page) for page, title in sorted(starts.items())]
    return []


def _headings(text: str) -> list[tuple[int, str]]:
    """The number and title of every line that names a chapter; 0 if it is far down."""
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    found = []
    for place, line in enumerate(lines):
        match = HEADING.match(line.translate(DIGITS))
        if not match or len(line) > LONGEST_HEADING:
            continue
        word, number, title = match.groups()
        if word.isascii():
            title = title or next(iter(lines[place + 1 : place + 2]), "")
            name = f"{word.capitalize()} {number}: {title}".removesuffix(": ")
        else:
            # The words after it have the same gaps, and read aloud they make no sense.
            name = f"{word.replace(' ', '')} {number}"
        found.append((int(number) if place < TOP_LINES else 0, name))
    return found


def _from_text(pdf: pypdfium2.PdfDocument) -> list[tuple[str, int]]:
    """Pages that start with "अध्याय 4" or "Chapter 4", as long as the numbers go up."""
    starts, latest = [], 0
    for page in range(len(pdf)):
        found = _headings(pdf[page].get_textpage().get_text_bounded())
        if len({title for _, title in found}) >= CONTENTS_CHAPTERS:
            continue
        for number, title in found:
            # The same heading is often repeated at the top of every page.
            if number > latest:
                starts.append((title[:LONGEST_HEADING], page))
                latest = number
                break
    return starts if len(starts) > 1 else []


def parts(count: int, whole: str, names: Names = HINDI_NAMES) -> list[Chapter]:
    """Equal parts, named after their pages, so nobody takes them for real chapters."""
    if count <= PART_PAGES * 1.5:
        return [Chapter(whole, 0, count - 1)]
    return [
        Chapter(
            names.some_pages.format(
                first=first + 1, last=min(first + PART_PAGES, count)
            ),
            first,
            min(first + PART_PAGES, count) - 1,
        )
        for first in range(0, count, PART_PAGES)
    ]


def chapters_of(
    path: Path, name: str, names: Names = HINDI_NAMES
) -> tuple[list[Chapter], int]:
    """The chapters of a PDF and how many pages it has."""
    pdf = pypdfium2.PdfDocument(path)
    try:
        count = len(pdf)
        starts = _from_outline(pdf) or _from_text(pdf)
        if starts:
            return _between(starts, count, names), count
        return parts(count, name, names), count
    finally:
        pdf.close()
