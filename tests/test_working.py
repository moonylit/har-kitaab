"""A sum worked out on paper is told step by step, and every step comes out."""

import math
import random
import re

import pytest

from sumjho.document import read_document
from sumjho.equation import parse
from sumjho.languages import LANGUAGES, STYLE_CODES, WORDINGS
from sumjho.reader_page import reader_page, reading_texts
from sumjho.speech import speak
from sumjho.working import Step, column_steps, division_steps, ladder_steps

EUCLID = [
    r"$$368 \overline{)437(1}$$",
    r"$$\phantom{0}\underline{368}$$",
    r"$$69 \overline{)368(5}$$",
    r"$$\phantom{0}\underline{345}$$",
    r"$$23 \overline{)69(3}$$",
    r"$$\phantom{0}\underline{69}$$",
    "x",
]
# How Sarvam read the table of the scanned book, with all marks of the array lost.
LOST = (
    "arrayc|l 3 & 12, 15, 18, 27 2 & 4, 5, 6, 9 3 & 2, 5, 3, 9 & 2, 5, 1, 3 array "
    r"= 3 \times 2 \times 3 \times 2 \times 5 \times 3 = 540."
)


def page(*texts, tag="formula"):
    return read_document([{"layout_tag": tag, "text": text} for text in texts])


def said(blocks, style="hindi"):
    return reading_texts("क", [blocks], style)[1:-1]


def test_a_division_that_finds_the_hcf_is_told_like_a_teacher():
    assert said(page(*EUCLID)) == [
        "अब देखते हैं कि यह हल कैसे हुआ। 437 को 368 से भाग दिया, भागफल 1 आया।",
        "437 में से 368 घटाया, 69 बचा।",
        "अब 368 को 69 से भाग दिया, भागफल 5 आया।",
        "69 गुणा 5, 345। 368 में से 345 घटाया, 23 बचा।",
        "अब 69 को 23 से भाग दिया, भागफल 3 आया।",
        "23 गुणा 3, 69। 69 में से 69 घटाया, कुछ नहीं बचा।",
        (
            "शेष शून्य है, भाग पूरा हुआ। आख़िर में जिससे भाग दिया वह 23 है, "
            "इसलिए 368 और 437 का महत्तम समापवर्तक 23 है।"
        ),
    ]


@pytest.mark.parametrize("style", ["hinglish", "hindi", "english"])
def test_every_style_of_a_hindi_page_tells_the_steps(style):
    lines = said(page(*EUCLID), style)

    assert len(lines) == len(EUCLID)
    assert WORDINGS[style].steps["start"] in lines[0]
    assert WORDINGS[style].steps["nothing left"] in lines[-1]


@pytest.mark.parametrize("code", LANGUAGES)
def test_every_language_has_words_for_every_step(code):
    for style in LANGUAGES[code].styles:
        assert WORDINGS[style].steps.keys() == WORDINGS["hindi"].steps.keys()
        assert all(WORDINGS[style].steps.values())


def test_the_whole_division_in_one_line_or_one_array_is_told_the_same():
    inside = [text.strip("$") for text in EUCLID]
    rows = r" \\ ".join(inside)
    told = said(page(*EUCLID))

    assert said(page(f"$${rows}$$")) == told
    assert said(page(rf"$$\begin{{array}}{{r}} {rows} \end{{array}}$$")) == told
    assert said(page(" ".join(inside))) == told


def test_a_line_that_was_not_read_is_still_told():
    lines = said(page(*EUCLID[:3], *EUCLID[4:]))

    assert "368 में से 345 घटाया, 23 बचा।" in lines[2]
    assert "महत्तम समापवर्तक 23" in lines[-1]


def test_a_misread_number_is_said_and_put_right():
    lines = said(page(*EUCLID[:3], "$343$", *EUCLID[4:]))

    assert "यहाँ 343 पढ़ा गया, पर हिसाब से 345 आता है।" in lines[3]


def test_a_division_that_does_not_come_out_is_not_explained():
    lines = said(page(r"$$368 \overline{)437(2}$$", "$368$"))

    assert lines == ["437 में 368 से भाग, भागफल 2", "368"]


def test_the_number_of_a_question_is_no_division():
    assert said(page("2) 48", tag="paragraph")) == ["2) 48"]


def test_a_long_quotient_is_told_digit_by_digit():
    lines = said(page(r"$$23 \overline{)47656(2072}$$", "46", "165", "161", "46", "46"))

    assert "पहले 47 में 23, 2 बार गया।" in lines[0]
    assert "ऊपर से 6, 5 नीचे उतारा, 165 हुआ।" in lines[2]
    assert "भागफल में शून्य लगाया" in lines[2]
    assert "शेष शून्य है" in lines[-1]


def _on_paper(divisor, dividend):
    """The numbers that stand under a long division, worked out in another way."""
    under, rest = [], ""
    for n, digit in enumerate(str(dividend)):
        rest = str(int(rest + digit))
        if int(rest) >= divisor:
            if under:
                under.append(int(rest))
            product = int(rest) // divisor * divisor
            under.append(product)
            rest = str(int(rest) - product)
            brought = n
    return [*under, int(rest)] if brought is not None else []


@pytest.mark.parametrize("seed", range(10))
def test_any_division_is_told_line_by_line_and_comes_out(seed):
    mix = random.Random(seed)
    for _ in range(300):
        divisor = mix.randint(1, 999)
        dividend = mix.randint(divisor, 999_999)
        quotient = dividend // divisor
        under = _on_paper(divisor, dividend)
        lines = [rf"{divisor} \overline{{)}}{dividend}({quotient}}}", *map(str, under)]

        steps = division_steps(lines)

        assert len(steps) == len(lines) and all(steps)
        names = [step.name for line in steps for step in line]
        assert "misread" not in names
        for step in (step for line in steps for step in line):
            n = step.numbers
            if step.name.startswith("take away"):
                assert n["m"] - n["p"] == n["r"]
            if step.name == "times":
                assert n["d"] * n["q"] == n["p"]
            if step.name == "goes":
                assert n["m"] // n["d"] == n["q"]
        assert names[-1] == ("left" if dividend % divisor else "nothing left")


@pytest.mark.parametrize("seed", range(5))
def test_any_hcf_found_by_division_is_the_hcf(seed):
    mix = random.Random(seed)
    for _ in range(200):
        small, large = sorted(mix.sample(range(2, 5000), 2))
        lines, a, b = [], small, large
        while a:
            lines.append(rf"{a} \overline{{)}}{b}({b // a}}}")
            under = _on_paper(a, b)
            lines += map(str, under[:-1])
            a, b = b % a, a
        lines.append("x")

        steps = division_steps(lines)

        assert len(steps) == len(lines)
        last = steps[-1][-1]
        if len([line for line in lines if "overline" in line]) > 1:
            assert last.numbers == {"a": small, "b": large, "g": math.gcd(small, large)}


def test_a_table_whose_marks_were_lost_is_a_table_again():
    blocks = page(f"$${LOST}$$")
    lines = said(blocks)

    assert blocks[0].kind == "table" and len(blocks[0].rows) == 4
    assert "12, 15, 18, 27 को 3 से भाग दिया।" in lines[0]
    assert lines[1] == "यह आया: 4, 5, 6, 9। अब 2 से भाग दिया।"
    assert "यही 12, 15, 18, 27 का लघुत्तम समापवर्त्य है।" in lines[3]
    assert lines[4].endswith("बराबर 540")
    assert not re.search("array|&", " ".join(lines))


@pytest.mark.parametrize(
    "text",
    [
        "2 | 84\n2 | 42\n3 | 21\n  | 7",
        r"$\begin{array}{c|c} 2 & 84 \\ 2 & 42 \\ 3 & 21 \\ & 7 \end{array}$",
        r"$\begin{array}{c|c} 84 & 2 \\ 42 & 2 \\ 21 & 3 \\ 7 & \end{array}$",
        "arrayc|c 2 & 84 2 & 42 3 & 21 & 7 array",
    ],
)
def test_finding_the_factors_ends_with_their_product(text):
    lines = said(page(text))

    assert len(lines) == 4
    assert "84 को 2 से भाग दिया।" in lines[0]
    assert lines[1] == "यह आया: 42। अब 2 से भाग दिया।"
    assert "इसलिए 84 बराबर 2 गुणा 2 गुणा 3 गुणा 7।" in lines[3]


def test_a_table_of_html_is_told_too():
    rows = "".join(
        f"<tr><td>{a}</td><td>{b}</td></tr>"
        for a, b in [(11, "33, 55, 22"), ("", "3, 5, 2")]
    )
    lines = said(page(f"<table>{rows}</table>", tag="table"))

    assert "यही 33, 55, 22 का लघुत्तम समापवर्त्य है।" in lines[-1]
    assert "330" in lines[-1]


def test_three_tables_side_by_side_are_told_one_after_another():
    text = (
        r"$\begin{array}{c|cc|cc|c} 2 & 84 & 2 & 126 & 2 & 140 \\ 2 & 42 & 3 & 63 & 2 & 70"
        r" \\ 3 & 21 & 3 & 21 & 5 & 35 \\ & 7 & & 7 & & 7 \end{array}$"
    )
    blocks = page(text)

    assert [len(block.rows) for block in blocks] == [4, 4, 4]
    assert "140 बराबर 2 गुणा 2 गुणा 5 गुणा 7।" in said(blocks)[-1]


FROM_THE_BOOK = [
    ("3", "15, 18, 24, 27, 36"),
    ("3", "5, 6, 8, 9, 12"),
    ("2", "5, 2, 8, 3, 4"),
    ("2", "5, 1, 4, 3, 2"),
    ("", "5, 1, 2, 3, 1"),
]


@pytest.mark.parametrize("style", WORDINGS)
def test_the_rows_of_a_table_are_not_said_twice(style):
    """A listener heard 5, 1, 2, 3, 1 again and again, and could not follow the working."""
    rows = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in FROM_THE_BOOK)
    blocks = page(f"<table>{rows}</table>", tag="table")
    language = LANGUAGES[STYLE_CODES[style]] if style != "english" else LANGUAGES["hi"]
    lines = reading_texts("क", [blocks], style, language)[1:-1]

    for n, (divisor, numbers) in enumerate(FROM_THE_BOOK):
        printed = ", ".join(speak(parse(one), style) for one in numbers.split(", "))
        # Each row is said while it is marked, and only there; the first is also in the answer.
        assert [printed in line for line in lines] == [
            row == n or (row == 4 and n == 0) for row in range(5)
        ]
        assert lines[n].count(printed) == 1
        assert not divisor or speak(parse(divisor), style) in lines[n]


@pytest.mark.parametrize("seed", range(5))
def test_any_lcm_table_comes_out(seed):
    mix = random.Random(seed)
    for _ in range(200):
        numbers = [mix.randint(2, 400) for _ in range(mix.randint(2, 5))]
        rows, now = [], numbers
        for prime in (2, 3, 5, 7, 11, 13, 17, 19):
            while sum(n % prime == 0 for n in now) >= 2:
                rows.append((str(prime), ", ".join(map(str, now))))
                now = [n if n % prime else n // prime for n in now]
        if not rows:
            continue
        rows.append(("", ", ".join(map(str, now))))

        steps = ladder_steps(rows)

        assert len(steps) == len(rows) and all(steps)
        for (divisor, printed), row in zip(rows, steps, strict=True):
            told = [step.numbers.get("nums") for step in row if step.name != "lcm"]
            assert told.count(tuple(map(int, printed.split(", ")))) == 1
            assert not divisor or int(divisor) in [
                step.numbers.get("d") for step in row if step.name != "ladder same"
            ]
        assert sum(step.name == "ladder same" for row in steps for step in row) <= 1
        results = [step for step in steps[-1] if step.name == "lcm"]
        assert all(step.numbers["lcm"] == math.lcm(*numbers) for step in results)


@pytest.mark.parametrize(
    "rows",
    [
        [("1", "5"), ("2", "10"), ("3", "15")],
        [("2", "4"), ("3", "2")],
        [("x", "1"), ("y", "2")],
        [("5", "20"), ("6", "30"), ("", "7")],
    ],
)
def test_a_plain_table_of_numbers_stays_a_table(rows):
    assert ladder_steps(rows) == []


def test_a_misread_row_of_a_table_is_not_explained_wrongly():
    rows = [("3", "12, 15"), ("2", "4, 6"), ("5", "2, 3"), ("", "2, 3")]
    assert ladder_steps(rows) == []

    one_wrong = [("2", "84"), ("2", "42"), ("3", "27"), ("", "7")]
    assert ladder_steps(one_wrong) == []

    end_wrong = [("2", "84"), ("2", "42"), ("3", "21"), ("", "1")]
    steps = ladder_steps(end_wrong)
    assert [step.name for step in steps[2]] == ["ladder as read", "check with book"]
    assert [step.name for step in steps[3]] == ["ladder end"]

    middle_wrong = [("2", "84"), ("2", "42"), ("3", "27"), ("3", "9"), ("", "3")]
    steps = ladder_steps(middle_wrong)
    # The row after the misread one does not claim to come from it.
    assert [step.name for step in steps[1]] == ["ladder as read", "check with book"]
    assert steps[2] == (Step("ladder", {"nums": (27,), "d": 3}),)


def test_a_table_that_stops_before_its_last_result_still_says_it():
    steps = ladder_steps([("2", "12, 18"), ("3", "6, 9"), ("2", "2, 3")])

    assert [step.name for step in steps[2]] == [
        "ladder gives",
        "ladder next",
        "ladder gives",
        "lcm",
    ]
    assert steps[2][2].numbers == {"nums": (1, 3)}


@pytest.mark.parametrize(
    ("lines", "last"),
    [
        (["23", "+ 45", "68"], {"nums": (23, 45), "sum": 68}),
        (["68", "- 45", "23"], {"m": 68, "p": 45, "r": 23}),
        (["23", r"\times 45", "115", r"92 \times", "1035"], {"nums": (115, 920)}),
        (["23", r"\times 4", "92"], {"d": 23, "q": 4, "p": 92}),
    ],
)
def test_sums_under_each_other_are_told_with_their_result(lines, last):
    steps = column_steps(lines)

    assert len(steps) == len(lines)
    assert last.items() <= steps[-1][-1].numbers.items()


def test_sums_that_do_not_come_out_are_only_read():
    assert column_steps(["23", "+ 45", "69"]) == []
    assert column_steps(["12", "15", "18"]) == []


def _block(text, left, top, right, bottom, tag="paragraph"):
    return {"layout_tag": tag, "text": text, "bbox_norm": [left, top, right, bottom]}


def test_the_working_beside_an_answer_is_heard_after_it():
    """As on the first page of the scanned book, where the columns were mixed."""
    blocks = [
        _block("प्रश्न 1. सरलतम रूप क्या है?", 0.05, 0.66, 0.4, 0.69),
        *(
            _block(text, 0.6, 0.66 + n * 0.02, 0.75, 0.675 + n * 0.02, "formula")
            for n, text in enumerate(EUCLID)
        ),
        _block("हल : यह उत्तर है.", 0.06, 0.74, 0.4, 0.75),
        _block("प्रश्न 2. दूसरा सवाल", 0.05, 0.83, 0.6, 0.85),
        _block("∴ 368 तथा 437 का म0स0 = 23.", 0.6, 0.8, 0.9, 0.82),
        _block("हल : दूसरा उत्तर.", 0.06, 0.86, 0.6, 0.87),
    ]
    lines = said(read_document(blocks))

    assert lines[0].startswith("प्रश्न 1") and lines[1] == "हल: यह उत्तर है."
    assert lines[2].startswith("अब देखते हैं")
    assert "महत्तम समापवर्तक बराबर 23" in lines[9]
    assert lines[10].startswith("प्रश्न 2") and lines[11] == "हल: दूसरा उत्तर."


def test_a_page_in_two_columns_keeps_its_order():
    blocks = [
        _block("प्रश्न 1. पहला", 0.05, 0.1, 0.45, 0.2),
        _block("प्रश्न 2. दूसरा", 0.05, 0.3, 0.45, 0.4),
        _block("प्रश्न 3. तीसरा", 0.55, 0.1, 0.95, 0.2),
        _block(EUCLID[0], 0.55, 0.3, 0.95, 0.4, "formula"),
    ]

    lines = said(read_document(blocks))
    assert [line[:8] for line in lines[:3]] == ["प्रश्न 1", "प्रश्न 2", "प्रश्न 3"]


def test_an_equals_sign_among_the_words_is_said():
    assert said(page("35 तथा 42 का म0स0 = 7.", tag="paragraph")) == [
        "35 तथा 42 का महत्तम समापवर्तक बराबर 7."
    ]


@pytest.mark.parametrize("seed", range(20))
def test_broken_working_never_stops_the_page(seed):
    mix = random.Random(seed)
    pieces = [
        *EUCLID,
        LOST,
        "array",
        "arrayc|l",
        "&",
        "0",
        "1",
        "|",
        r"\\",
        "\n",
        "7 |",
    ]
    pieces += [r"\overline{)", "(", ")", "bmatrix", "9" * 40, "2 | 84\n | 42", "$$"]
    for _ in range(40):
        blocks = [
            {
                "layout_tag": mix.choice(["formula", "paragraph", "table"]),
                "text": " ".join(mix.choices(pieces, k=mix.randint(1, 8))),
                "bbox_norm": [mix.random() for _ in range(4)],
            }
            for _ in range(mix.randint(1, 6))
        ]
        language = mix.choice(list(LANGUAGES.values()))

        assert reader_page("क", [read_document(blocks)], language=language)
