"""What a scanned book of competitive exams has and our own test pages did not."""

import random

import pytest

from sumjho.document import Equation, read_document
from sumjho.equation import parse
from sumjho.languages import LANGUAGES
from sumjho.reader_page import equation_tree, reader_page, reading_texts
from sumjho.sums import is_wrong, likely_print

HINDI = LANGUAGES["hi"]
ASKING = HINDI.texts("hindi").asking
LADDER = r"\begin{array}{c|l} 3 & 12, 15 \\ \hline 2 & 4, 5 \\ & 2, 5 \end{array}"


def said(text, tag="paragraph", style="hindi"):
    blocks = read_document([{"layout_tag": tag, "text": text}])
    # The title is the first line and the end of the page the last.
    return reading_texts("क", [blocks], style)[1:-1]


def latex_of(text, tag="paragraph"):
    blocks = read_document([{"layout_tag": tag, "text": text}])
    lines = [line for block in blocks for line in block.lines]
    return [part.latex for line in lines for part in line if isinstance(part, Equation)]


def test_finding_the_lcm_in_columns_is_a_table_and_the_rest_an_equation():
    lines = said(rf"का ल0स0 $${LADDER} = 3 \times 2 \times 2 \times 5 = 60.$$")

    assert lines == [
        "का लघुत्तम समापवर्त्य",
        "अब देखते हैं कि यह हल कैसे हुआ। 12, 15 को 3 से भाग देने पर यह आया: 4, 5।",
        (
            "4, 5 को 2 से भाग देने पर यह आया: 2, 5। "
            "जिसमें 2 का भाग पूरा नहीं जाता, वह वैसे ही नीचे आया: 5।"
        ),
        (
            "सबसे नीचे यह रह गया: 2, 5। इन सबको आपस में गुणा करने पर 60 आता है। "
            "यही 12, 15 का लघुत्तम समापवर्त्य है।"
        ),
        "बराबर 3 गुणा 2 गुणा 2 गुणा 5 बराबर 60",
    ]


def test_two_columns_side_by_side_are_two_tables():
    blocks = read_document(
        [{"layout_tag": "formula", "text": rf"${LADDER} \quad {LADDER}$"}]
    )

    assert [block.kind for block in blocks] == ["table", "table"]


def test_an_array_in_brackets_is_still_a_matrix():
    text = r"$\left[\begin{array}{cc}1&2\\3&4\end{array}\right]$"

    assert said(text, "formula")[0].startswith("2 गुणा 2 आव्यूह शुरू")


@pytest.mark.parametrize(
    "latex",
    [r"368 \overline{)437(1}", r"368 \overline{)437} (1", r"368 ) \overline{437} (1"],
)
def test_long_division_says_what_is_divided_by_what(latex):
    assert said(f"$${latex}$$", "formula") == [
        (
            "अब देखते हैं कि यह हल कैसे हुआ। 437 को 368 से भाग दिया, भागफल 1 आया। "
            "437 में से 368 घटाया, 69 बचा।"
        )
    ]
    assert said(r"$$\phantom{0}\underline{368}$$", "formula") == ["368"]


@pytest.mark.parametrize(
    "text",
    [
        "(a) 15/17 (b) 16/17 (c) 15/19",
        "(a) $15 / 17(b)16 / 17(c)15 / 19$",
        r"$(a) \frac{15}{17} (b) \frac{16}{17} (c) \frac{15}{19}$",
        "(1) 15/17 (2) 16/17 (3) 15/19",
    ],
)
def test_answers_to_choose_from_are_not_one_long_fraction(text):
    [line] = said(text, "formula")

    assert "भिन्न शुरू" not in line and line.count(" बटा ") == 3


@pytest.mark.parametrize(
    "text", ["f(a) - f(b) = 3", "x = (a) + (b)", "P(1) + P(2) = 1"]
)
def test_brackets_that_belong_to_the_maths_stay(text):
    assert len(latex_of(text)) == 1


@pytest.mark.parametrize(
    "text",
    ["का म0स0 = 23", "का म०स० = 23", "का म०स ० = 23", r"$का म^{\circ}स^{\circ} = 23$"],
)
def test_the_short_form_of_hcf_does_not_become_zero_equals_23(text):
    [line] = said(text)

    assert (
        line.startswith("का महत्तम समापवर्तक ")
        and "0" not in line
        and "डिग्री" not in line
    )


def test_real_zeros_after_hindi_words_stay():
    assert said("मान 0 है, 2.0 तथा 100") == ["मान 0 है, 2.0 तथा 100"]


def test_hindi_words_inside_a_fraction_are_read():
    [line] = said(r"$\frac{अंशों का म0स0}{हरों का ल0स0}$", "formula")

    assert line == "अंशों का महत्तम समापवर्तक बटा हरों का लघुत्तम समापवर्त्य"


@pytest.mark.parametrize(
    ("latex", "wrong"),
    [
        # Sarvam read + where the book prints ÷.
        (r"\frac{368}{437}=\frac{368+23}{437+23}=\frac{16}{19}", True),
        (r"\frac{368}{437}=\frac{368\div 23}{437\div 23}=\frac{16}{19}", False),
        (r"\therefore 2^2\times3\times7=84", False),
        (r"(300-12)=288", False),
        (r"10-2-3=5", False),
        (r"12\div2\times3=18", False),
        (r"2\frac{1}{2}=\frac{5}{2}", False),
        (r"\frac{2}{3}=0.67", False),
        (r"\frac{7}{20}=0.53", True),
        (r"x+1=5", False),
        (r"\frac{1}{0}=5", False),
        (r"1.75=\frac{175}{100}=\frac{7}{4}, 5.6=\frac{56}{10}", False),
        (r"16.5\%=16.5", False),
    ],
)
def test_sides_that_do_not_come_out_equal_are_noticed(latex, wrong):
    assert is_wrong(parse(latex)) is wrong
    text = equation_tree(latex, "hindi")["text"]
    assert (ASKING["not equal"] in text) is wrong


def test_the_sign_that_makes_it_equal_is_suggested_and_not_put_in():
    read = r"\frac{368}{437}=\frac{368+23}{437+23}=\frac{16}{19}"
    text = equation_tree(read, "english")["text"]

    assert "368 plus 23" in text.partition("Take care")[0]
    assert "Perhaps the book has: 368 over 437" in text
    assert "368 divided by 23" in text.partition("Perhaps")[2]


@pytest.mark.parametrize(
    "latex",
    [
        r"\frac{7}{20}=0.53",
        # Both 2 + 2 and 2 x 2 are 4, but nothing here is wrong.
        "2+2=4",
        # Two ways to make it equal: nobody can tell which one is printed.
        r"4\div 2=8-2+2",
        "x+2=5",
    ],
)
def test_without_one_clear_answer_nothing_is_suggested(latex):
    tree = parse(latex)
    assert not is_wrong(tree) or likely_print(tree) is None


SIGNS = [
    (r"\iint_D f\,dA", "double integral"),
    (r"\nabla\times\vec{F}", "nabla times vector"),
    (r"\frac{\partial f}{\partial x}", "partial f over partial x"),
    (r"A\wedge\neg B", "A and not B"),
    (r"\lfloor x\rfloor", "open floor, x, close floor"),
    (r"\langle u,v\rangle", "angle bracket"),
    (r"\cosh x", "hyperbolic cosine"),
    (r"x\ll y", "is much less than"),
    (r"A\subsetneq B", "proper subset"),
    (r"f\mapsto g", "maps to"),
]


@pytest.mark.parametrize(("latex", "words"), SIGNS)
def test_signs_beyond_school_have_a_name(latex, words):
    parse(latex)
    assert words in equation_tree(latex, "english")["text"]


@pytest.mark.parametrize("sign", "×÷⊕∧¬∂∇⌊≪⊊∮⊞⋈⟶△")
def test_no_sign_between_words_is_silent(sign):
    [line] = said(f"पहली संख्या {sign} दूसरी संख्या", style="english")

    assert sign not in line and len(line) > len("पहली संख्या दूसरी संख्या")


@pytest.mark.parametrize("style", HINDI.styles)
def test_what_is_not_understood_is_said_as_written(style):
    tree = equation_tree(r"\begin{odd}x^12\end{odd} \wow \frac{1}{2}", style)
    as_written = HINDI.texts(style).asking["as written"]

    assert tree["text"].startswith(as_written)
    assert "wow" in tree["text"] and "\\" not in tree["text"]


PIECES = [
    r"\frac{",
    r"\sqrt{",
    r"^",
    r"_",
    r"^{",
    r"}",
    r"{",
    r"(",
    r")",
    r"[",
    r"]",
    r"|",
    r"\left.",
    r"\right|",
    r"\begin{array}{c|l}",
    r"\end{array}",
    r"\begin{bmatrix}",
    r"\end{bmatrix}",
    r"&",
    r"\\",
    r"\hline",
    r"\overline{)",
    r"\text{",
    r"\circ",
    r"\times",
    r"+",
    r"-",
    r"=",
    r"<",
    r",",
    r";",
    r":",
    r".",
    r"'",
    r"%",
    r"1",
    r"2",
    r"368",
    r"0.36",
    r"x",
    r"A",
    r"\sin",
    r"\lim",
    r"\sum",
    r"\iint",
    r"म0स0",
    r"का",
    r"तथा",
    r"(a)",
    r"(b)",
    r"$",
    r"$$",
    r"\(",
    r"\]",
    r"•",
    r"∴",
    r"∂",
    r"√",
    r"\wow",
    r"<sup>",
    r"<table>",
    r"<tr>",
    r"<td>",
    r"</td>",
    r"<b",
]


@pytest.mark.parametrize("seed", range(20))
def test_no_mix_of_signs_stops_the_page(seed):
    """Whatever Sarvam sends back, the page opens."""
    mix = random.Random(seed)
    for _ in range(40):
        text = " ".join(mix.choices(PIECES, k=mix.randint(1, 20)))
        tag = mix.choice(["formula", "paragraph", "table", "section-title"])
        language = mix.choice(list(LANGUAGES.values()))
        blocks = read_document([{"layout_tag": tag, "text": text}])

        assert reader_page("क", [blocks], language=language)
