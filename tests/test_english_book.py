"""A book printed in English: its maths, its sentences and the names of its parts."""

import pytest
from test_library import FakePdf

from sumjho import chapters
from sumjho.chapters import ENGLISH_NAMES
from sumjho.document import Equation, read_document
from sumjho.languages import LANGUAGES
from sumjho.reader_page import reader_page, reading_texts, words_to_translate

ENGLISH = LANGUAGES["en"]


def marked(text, tag="paragraph"):
    """The lines, with every equation between two bars."""
    return [
        "".join(
            f"|{part.latex}|" if isinstance(part, Equation) else part.text
            for part in line
        )
        for block in read_document([{"layout_tag": tag, "text": text}])
        for line in block.lines
    ]


@pytest.mark.parametrize("tag", ["paragraph", "formula"])
@pytest.mark.parametrize(
    ("printed", "read"),
    [
        ("If x = 2, find x + 3.", "If |x = 2|, find |x + 3|."),
        ("so x = 5 or x = - 3", "so |x = 5| or |x = - 3|"),
        ("In triangle ABC, AB = AC.", "In triangle ABC, |AB = AC|."),
        ("Solve: 2x + 3 = 7", "Solve: |2x + 3 = 7|"),
        ("a + b - c is a number", "|a + b - c| is a number"),
        ("The x-axis and the y-axis meet.", "The x-axis and the y-axis meet."),
        ("a right-angled triangle", "a right-angled triangle"),
        ("It runs at 5 m/s.", "It runs at 5 m/s."),
        ("See e.g. Fig. 6.2 on www.a.in/b", "See e.g. Fig. 6.2 on www.a.in/b"),
        ("Sides are xyz = 3", "Sides are |xyz = 3|"),
    ],
)
def test_maths_between_english_words_is_found(printed, read, tag):
    assert marked(printed, tag) == [read]


def test_a_formula_with_names_is_one_equation():
    assert marked("Area = length × breadth", "formula") == [
        r"|\text{Area} = \text{length} \times  \text{breadth}|"
    ]


def test_sentences_end_at_a_full_stop_but_not_after_a_short_form():
    text = "As shown in Fig. 6.3, $x = 2$. Find y. Is it e.g. 5?"
    pages = [read_document([{"layout_tag": "paragraph", "text": text}])]

    assert words_to_translate("Lines", pages, ENGLISH) == [
        "Lines",
        "As shown in Fig. 6.3, {1}.",
        "Find y.",
        "Is it e.g. 5?",
    ]
    assert reading_texts("Lines", pages, "english", ENGLISH)[:3] == [
        "Lines",
        "As shown in Fig. 6.3, x is equal to 2.",
        "Find y.",
    ]


def test_the_page_opens_in_english_and_speaks_hinglish_in_a_hindi_voice():
    page = reader_page("Lines", [read_document([])], language=ENGLISH)

    assert '<html lang="en">' in page and 'const LANGUAGE = "hi";' in page
    assert page.index('data-style="english"') < page.index('data-style="hinglish"')
    assert ENGLISH.voice_code("Find y.", "english") == "en-IN"
    assert ENGLISH.voice_code("Find y.", "hinglish") == "hi-IN"


def test_parts_without_a_name_are_named_in_english(monkeypatch):
    monkeypatch.setattr(chapters.pypdfium2, "PdfDocument", lambda _: FakePdf([""] * 23))

    found, _ = chapters.chapters_of("x.pdf", "x", ENGLISH_NAMES)

    assert [c.title for c in found] == [
        "Pages 1 to 10",
        "Pages 11 to 20",
        "Pages 21 to 23",
    ]
