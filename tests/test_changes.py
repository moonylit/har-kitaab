"""What changed between one line of working and the next."""

import json
from itertools import pairwise
from pathlib import Path

import pytest

from har_kitaab.changes import what_changed
from har_kitaab.document import to_latex
from har_kitaab.equation import parse
from har_kitaab.languages import WORDINGS

# The line before, the line after, and what is said.
CHANGES = [
    ("x+5=7", "x=7-5", "left side: plus five हटा। right side: minus five जुड़ा"),
    ("x-3=0", "x-3+3=0+3", "दोनों sides: plus three जुड़ा"),
    ("2x=6", "x=3", "left side: two से multiply हटा। right side: six की जगह three"),
    # The same thing done to both sides.
    ("p(x)=q(x)", "p(x)/c=q(x)/c", "दोनों sides: c से divide हुआ"),
    ("p(x).c=q(x).c", "p(x)=q(x)", "दोनों sides: c से multiply हटा"),
    ("x+1=y", r"3\times(x+1)=3y", "दोनों sides: three से multiply हुआ"),
    ("x+1=y", "[x+1]^2=y^2", "दोनों sides: square हुआ"),
    ("x=2", "x^3=8", "left side: cube हुआ। right side: two की जगह eight"),
    # Only a part was multiplied, or nothing was.
    ("x+1", "2x+1", "x की जगह two x"),
    ("-x", "2-x", "two जुड़ा"),
    ("x", r"\sin x", "x की जगह साइन x"),
    ("x", "p(x)", "x की जगह p of x"),
    (r"\vec{a}", r"\vec{a}\times\vec{b}", "vector A की जगह vector A cross vector b"),
    ("A", "A^T", "A की जगह A transpose"),
    (
        "3x+2=8+1",
        "3x+2=9",
        "right side: eight plus one की जगह nine। left side वही है",
    ),
    ("x^2+5x+6", "x^2+2x+3x+6", "plus five x हटा, plus two x जुड़ा, plus three x जुड़ा"),
    ("x+4=y", "x+9=y", "left side: plus four की जगह plus nine। right side वही है"),
    # The sign for "therefore" is not a change in the equation.
    (
        "x=7-5",
        r"\therefore x=2",
        "right side: seven minus five की जगह two। left side वही है",
    ),
    ("x=2", r"\Rightarrow x=2", "कुछ नहीं बदला"),
    # The place inside is named, however deep it is.
    (
        r"x=\frac{4+2}{3}",
        r"x=\frac{6}{3}",
        "right side, ऊपर: four plus two की जगह six। left side वही है",
    ),
    (r"\sqrt{x+1}", r"\sqrt{x}", "root के अंदर: plus one हटा"),
    ("x>2", "x<2", "सिर्फ़ sign बदला, अब x, two से छोटा है"),
    ("7=x", "x=7", "दोनों sides की अदला-बदली हुई"),
    # A long part that is gone is not said again.
    (
        "55x-x^2+3=750",
        "x(55-x)+3=750",
        (
            "left side: अब x bracket शुरू, fifty five minus x, bracket खत्म, plus three। "
            "right side वही है"
        ),
    ),
    (r"a+\frac{b+1}{c}", "a-c", "एक हिस्सा अब minus c"),
    ("(x+1)^2=2(x-3)", "x^2=9", "पूरी line बदली, अब x square बराबर है nine"),
    ("a=b=c", "a=b=d", "side three: c की जगह d"),
    ("5+x=y", "x+5=y", "left side: five plus x की जगह x plus five। right side वही है"),
    # With x, the order of the terms matters, so nothing is called kept.
    (
        r"2\times3+4\times5",
        r"2\times5+4\times3+1",
        "अब two into five plus four into three plus one",
    ),
    ("x+1=3", "2x-4", "अब two x minus four"),
    # A and a are told apart even when each line has only one of them.
    ("A", "a", "capital A की जगह A"),
]


@pytest.mark.parametrize(("before", "after", "said"), CHANGES)
def test_only_the_change_is_said(before, after, said):
    assert what_changed(parse(before), parse(after), "hinglish") == said


def test_the_change_is_said_in_every_style():
    before, after = parse("x+5=7"), parse("x=7-5")

    assert what_changed(before, after, "hindi") == (
        "बायाँ पक्ष: धन 5 हटा। दायाँ पक्ष: ऋण 5 जुड़ा"
    )
    squared = parse("(x+5)^2=7^2")
    assert what_changed(before, squared, "hindi") == "दोनों पक्ष: वर्ग हुआ"
    assert what_changed(before, squared, "english") == "both sides: squared"
    assert what_changed(before, after, "english") == (
        "left side: plus 5 removed. right side: minus 5 added"
    )


@pytest.mark.parametrize("style", WORDINGS)
def test_no_change_in_school_maths_is_missed(style):
    """Each equation beside the next one: only the same words may give no change."""
    school = Path(__file__).resolve().parents[1] / "data" / "school_maths.json"
    chapters = json.loads(school.read_text(encoding="utf-8"))
    trees = [parse(to_latex(text)) for one in chapters for text in one["equations"]]
    nothing = WORDINGS[style].forms["nothing changed"]

    for before, after in pairwise(trees):
        assert what_changed(before, before, style) == nothing
        assert what_changed(before, after, style) != nothing, (before, after)
