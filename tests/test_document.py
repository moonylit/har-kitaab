import pytest

from har_kitaab.document import (
    Block,
    Cell,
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


@pytest.mark.parametrize(
    ("text", "equations"),
    [
        ("जर ३x + २ = ११, तर x ची किंमत काढा.", ["3x + 2 = 11"]),
        ("যদি ২x + ৩ = ৭ হয়, তবে x এর মান কত?", ["2x + 3 = 7"]),
        ("౫x - ౨ = ౮ అయితే x విలువ ఎంత?", ["5x - 2 = 8"]),
        ("௪x + ௧ = ௯ எனில் x இன் மதிப்பு என்ன?", ["4x + 1 = 9"]),
        (r"$$x = 2 \text{ किंवा } x = 3$$", ["x = 2", "x = 3"]),
        (r"$$x = 2 \text{ বা } x = 3$$", ["x = 2", "x = 3"]),
        (r"$$x = 2 \text{ లేదా } x = 3$$", ["x = 2", "x = 3"]),
        (r"$$x = 2 \text{ அல்லது } x = 3$$", ["x = 2", "x = 3"]),
    ],
)
def test_equations_are_found_in_other_languages_and_with_their_digits(text, equations):
    assert equations_in(read_document([{"text": text}])) == equations


@pytest.mark.parametrize(
    "text",
    [
        "sinθ = लंब/कर्ण",
        "sinθ = লম্ব/অতিভুজ",
        "sinθ = ఎదుటి భుజం/కర్ణం",
        "sinθ = எதிர்ப்பக்கம்/கர்ணம்",
    ],
)
def test_words_of_every_language_belong_to_a_formula_line(text):
    [latex] = equations_in(read_block("formula", text))

    assert latex.count(r"\text{") == 2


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

    assert table == Block(
        "table", rows=((Cell((Prose("2"),)), Cell((Equation("x^{2} + 1"),))),)
    )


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


def test_exercise_parts_are_separate_lines_and_equations():
    text = "1. हल निकालिए:\n(i) y²-4y-7=0 (ii) 3y²+y-9=0\n(iii) x²=1\n2. फिर जाँचिए।"

    blocks = read_block("ordered-list", text)

    assert [block.lines[0][0].text for block in blocks] == [
        "1. हल निकालिए:",
        "(i) ",
        "(ii) ",
        "(iii) ",
        "2. फिर जाँचिए।",
    ]
    assert equations_in(blocks) == ["y^{2}-4y-7=0", "3y^{2}+y-9=0", "x^{2}=1"]


def test_part_numbers_inside_a_line_never_join_two_equations():
    assert found("हल: x = 1 (ii) y = 2 (iv) f (x) = 3") == [
        "x = 1",
        "y = 2",
        "f (x) = 3",
    ]


def test_a_mention_of_a_part_does_not_break_the_sentence():
    [block] = read_block("paragraph", "ध्यान दें : भाग (ii) में, योग है।")

    assert block.lines == ((Prose("ध्यान दें : भाग (ii) में, योग है।"),),)


@pytest.mark.parametrize(
    ("text", "equations"),
    [
        ("पेड़ों की गिनती = 30 – y (कैसे?)", ["30 - y"]),
        ("दूरी (मीटर में) = y (20 – y)", ["y (20 - y)"]),
        ("मान = (y - 1)(9 - y) = 9y - y²", ["(y - 1)(9 - y) = 9y - y^{2}"]),
        ("फिर y² - 11 = 25 (मान लिया कि कुल = 25)", ["y^{2} - 11 = 25"]),
        ("(2 ×4) + 1 = 9 = पहला मान", [r"(2 \times 4) + 1 = 9"]),
        ("[जैसे 8y² = (4y²) ×2] लिखते हैं", [r"8y^{2} = (4y^{2}) \times 2"]),
        ("आँगन 75 m² है और गति 6 km/h है", []),
    ],
)
def test_maths_is_found_beside_hindi_words(text, equations):
    line = split_line(text)

    assert [part.latex for part in line if isinstance(part, Equation)] == equations


@pytest.mark.parametrize(
    ("text", "meaning"),
    [
        ("x = -b/2a", r"x = -\frac{b}{2a}"),
        ("√(b² - 4ac)/2a = x", r"\frac{\sqrt{b^2 - 4ac}}{2a} = x"),
        ("25/4x² = 1", r"\frac{25}{4}x^2 = 1"),
    ],
)
def test_letters_over_2a_are_one_fraction(text, meaning):
    [latex] = found(text)

    assert parse(latex) == parse(meaning)


def test_a_remark_after_a_formula_is_not_maths():
    [block] = read_block("formula", "∠APB = 90° (क्यों?)")

    equation, remark = block.lines[0]
    assert parse(equation.latex) == parse(r"\angle APB = 90^{\circ}")
    assert remark.text.strip() == "(क्यों?)"


def test_picture_description_is_kept_apart_from_the_text_of_the_book():
    [block] = read_block("image", "AB = 13 है")

    assert block == Block("image", ((Prose("AB = 13 है"),),))


def test_new_symbols_are_found_in_a_sentence():
    assert found("यहाँ ∴ x = 2 है") == [r"\therefore  x = 2"]
    assert found("यदि A ∪ B = C है") == [r"A \cup  B = C"]
    assert found("यदि f'(x) = 2x है") == ["f'(x) = 2x"]
    assert found("योग 45,678 + 12 है") == ["45,678 + 12"]
    assert found("यदि 2 : 3 = 4 : 6 है") == ["2 : 3 = 4 : 6"]


def test_an_item_number_before_a_colon_is_not_a_ratio():
    assert found("उदाहरण 1: 2x + 3 = 5") == ["2x + 3 = 5"]
    assert found("प्रश्न 5 : x + 2 = 7") == ["x + 2 = 7"]


def test_marked_maths_may_use_the_geometry_symbols():
    assert split_line("$AB ∥ CD$") == (Equation(r"AB \parallel  CD"),)


def heads(html):
    [table] = read_block("table", f"<table>{html}</table>")
    return [[cell.head for cell in row] for row in table.rows]


def test_table_names_its_rows_and_columns():
    named = "<tr><td>वर्ग</td><td>f</td></tr><tr><td>0-10</td><td>5</td></tr>"
    sideways = "<tr><td>x</td><td>1</td></tr><tr><td>f</td><td>4</td></tr>"

    assert heads(named) == heads(sideways) == [["col", "col"], ["row", ""]]


def test_table_of_numbers_has_no_names():
    assert heads("<tr><td>1</td><td>2</td></tr><tr><td>3</td><td>4</td></tr>") == [
        ["", ""],
        ["", ""],
    ]


def test_merged_cells_keep_the_names_in_place():
    html = (
        '<tr><td rowspan="2">नाम</td><td colspan="2">अंक</td></tr>'
        "<tr><td>गणित</td><td>हिंदी</td></tr>"
        '<tr><td rowspan="2">राम</td><td>7</td><td>8</td></tr>'
        "<tr><td>9</td><td>6</td></tr>"
    )

    assert heads(html) == [["col", "col"], ["col", "col"], ["row", "", ""], ["", ""]]
