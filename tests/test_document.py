import pytest

from har_kitaab.document import (
    Block,
    Equation,
    Prose,
    equations_in,
    read_block,
    read_document,
    split_line,
)
from har_kitaab.equation import parse


def found(text):
    return [part.latex for part in split_line(text) if isinstance(part, Equation)]


@pytest.mark.parametrize(
    ("text", "equations"),
    [
        ("यदि p(x) = q(x), तो p(x)/c = q(x)/c", ["p(x) = q(x)", "p(x)/c = q(x)/c"]),
        ("हल कीजिए $x^2 = 4$ और $$y = 2$$", ["x^2 = 4", "y = 2"]),
        ("(जहाँ a = b)", ["a = b"]),
        ("1. 5x/6 का मान", ["5x/6"]),
        ("5.6² - 0. 3² = 31.27.", ["5.6^{2} - 0.3^{2} = 31.27"]),
    ],
)
def test_equations_are_found_inside_hindi_sentences(text, equations):
    assert found(text) == equations


@pytest.mark.parametrize(
    "text",
    [
        "छात्र-छात्राओं ने 10-12 दिन तक पढ़ा",
        "दिनांक 25/12/2026",
        "BTBC book के पाठ 2.6",
        "2 www.TESS-India.edu.in",
        "'=' चिह्न के एक ही ओर",
        "$x$ का मान 5 है",
    ],
)
def test_ordinary_text_is_not_taken_for_maths(text):
    assert found(text) == []


def test_no_words_are_lost_around_an_equation():
    line = split_line("(1) यदि x + 1 = 2, तो x ज्ञात करें।")

    shown = "".join(p.text if isinstance(p, Prose) else p.latex for p in line)

    assert shown == "(1) यदि x + 1 = 2, तो x ज्ञात करें।"


def test_hindi_words_belong_to_a_formula_line():
    [block] = read_block("formula", "sinθ = लम्ब/कर्ण")

    [latex] = equations_in([block])
    assert parse(latex) == parse(r"\sin\theta=\frac{\text{लम्ब}}{\text{कर्ण}}")


def test_table_becomes_rows_of_cells():
    [table] = read_block(
        "table", "<table><tr><td>2</td><td>x<sup>2</sup> + 1</td></tr></table>"
    )

    assert table == Block("table", rows=(((Prose("2"),), (Equation("x^{2} + 1"),)),))


def test_blocks_come_in_reading_order_and_none_is_left_out():
    blocks = read_document(
        [
            {"reading_order": 3, "layout_tag": "footer", "text": "• आख़िरी प्रश्न\n9"},
            {"reading_order": 1, "layout_tag": "section-title", "text": "शीर्षक"},
            {"reading_order": 2, "layout_tag": "image", "text": ""},
        ]
    )

    assert [block.kind for block in blocks] == ["heading", "image", "list"]


@pytest.mark.parametrize(
    "text",
    [
        "$$\n\\begin{aligned}\nx + x &= 2x \\\\\n&= 2(x) \\\\[4pt]\n&= 4\n\\end{aligned}\n$$",
        "\\begin{align*} x + x &= 2x \\\\ &= 2(x) \\\\ &= 4 \\end{align*}",
        "x + x = 2x\n= 2(x)\n= 4",
        "$x + x = 2x$\n$= 2(x)$\n$= 4$",
    ],
)
@pytest.mark.parametrize("tag", ["formula", "paragraph"])
def test_working_over_several_lines_is_one_equation(tag, text):
    [latex] = equations_in(read_block(tag, text))

    assert parse(latex) == parse("x + x = 2x = 2(x) = 4")


def test_separate_equations_in_one_formula_stay_separate():
    text = r"$$\begin{aligned} x &= 1 \\ y &= 2 \end{aligned}$$"

    equations = equations_in(read_block("formula", text))

    assert [parse(e) for e in equations] == [parse("x = 1"), parse("y = 2")]


@pytest.mark.parametrize(
    "text",
    [
        "3x - 2 = 0 या 2x + 1 = 0",
        r"$$ 3x - 2 = 0 \quad \text{या} \quad 2x + 1 = 0 $$",
    ],
)
def test_two_equations_joined_by_or_are_not_read_as_one(text):
    [block] = read_block("formula", text)

    first, middle, last = block.lines[0]
    assert parse(first.latex) == parse("3x - 2 = 0")
    assert middle.text.strip() == "या"
    assert parse(last.latex) == parse("2x + 1 = 0")


@pytest.mark.parametrize(
    ("text", "latex"),
    [
        ("2√(6)x = 1", r"2\sqrt{6}x = 1"),
        ("x = √(2/3)", r"x = \sqrt{2/3}"),
        ("√((x + 1)(x + 2)) = 0", r"\sqrt{(x + 1)(x + 2)} = 0"),
        ("√10 + √2 = x", r"\sqrt{10} + \sqrt{2} = x"),
    ],
)
def test_root_sign_covers_everything_under_it(text, latex):
    assert found(text) == [latex]
