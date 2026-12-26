"""Our own equations for every chapter of classes 6 to 12, and their look-alikes."""

import json
from collections import defaultdict
from pathlib import Path

import pytest
from latex2mathml.converter import convert

from har_kitaab.document import to_latex
from har_kitaab.equation import ParseError, parse
from har_kitaab.languages import LANGUAGES, WORDINGS
from har_kitaab.speech import speak

LIST = Path(__file__).resolve().parents[1] / "data" / "school_maths.json"
CHAPTERS = json.loads(LIST.read_text(encoding="utf-8"))
EQUATIONS = sorted(
    {to_latex(text) for entry in CHAPTERS for text in entry["equations"]}
)
STYLES = list(WORDINGS)


def say(latex, style="hinglish"):
    return speak(parse(latex), style)


def test_every_class_from_6_to_12_is_listed():
    assert {entry["class"] for entry in CHAPTERS} == set(range(6, 13))
    assert all(entry["equations"] for entry in CHAPTERS)


@pytest.mark.parametrize("latex", EQUATIONS)
def test_every_listed_equation_gets_a_picture_and_words(latex):
    assert convert(latex)
    for style in STYLES:
        assert say(latex, style)


@pytest.mark.parametrize("style", STYLES)
def test_no_two_listed_equations_sound_the_same(style):
    said = defaultdict(set)
    for latex in EQUATIONS:
        said[say(latex, style)].add(repr(parse(latex)))

    assert [line for line, trees in said.items() if len(trees) > 1] == []


def test_pure_hindi_uses_no_english_letters():
    english = [
        latex
        for latex in EQUATIONS
        if any("a" <= c <= "z" for c in say(latex, "hindi"))
    ]

    assert english == []


@pytest.mark.parametrize(
    ("latex", "hinglish", "hindi", "english"),
    [
        (
            r"AB\parallel CD",
            "A B parallel to C D",
            "ए बी समांतर सी डी",
            "A B is parallel to C D",
        ),
        (r"\therefore x=2", None, "इसलिए एक्स बराबर 2", "therefore x is equal to 2"),
        (
            r"12\frac{1}{2}\%",
            "twelve सही one upon two, percent",
            "12 सही 1 बटा 2, प्रतिशत",
            "12 and 1 over 2, percent",
        ),
        (r"x\in A", "x belongs to A", "एक्स, ए का अवयव", "x belongs to A"),
        (r"\log_2 8", "लॉग base two, eight", "लॉग आधार 2, 8", "log base 2, 8"),
        (
            r"\frac{dy}{dx}",
            "d y by d x",
            "अवकलज डी वाई बटा डी एक्स",
            "d y by d x",
        ),
        (
            r"\int_0^1 x\,dx",
            "integral, zero से one तक, x d x",
            "समाकल, 0 से 1 तक, एक्स डी एक्स",
            "integral from 0 to 1, x d x",
        ),
        (
            r"\vec{a}\cdot\vec{b}",
            "vector A dot vector b",
            "सदिश ए अदिश गुणा सदिश बी",
            "vector A dot vector b",
        ),
        (r"n!", "n factorial", "एन क्रमगुणित", "n factorial"),
        (
            "(2n)!",
            "bracket शुरू, two n, bracket खत्म, का whole factorial",
            "कोष्ठक शुरू, 2 एन, कोष्ठक खत्म, पूरे का क्रमगुणित",
            "open bracket, 2 n, close bracket, all factorial",
        ),
        (
            r"\begin{cases} x, & x\ge 0 \\ -x, & x<0 \end{cases}",
            (
                "curly bracket शुरू, line one, x, जब x, zero से बड़ा या बराबर है, "
                "line two, minus x, जब x, zero से छोटा है, curly bracket खत्म"
            ),
            None,
            (
                "open curly bracket, line 1, x, if x is greater than or equal to 0, "
                "line 2, minus x, if x is less than 0, close curly bracket"
            ),
        ),
        (
            r"\begin{bmatrix}1&2\\3&4\end{bmatrix}",
            (
                "two by two matrix शुरू, row one, one comma two, "
                "row two, three comma four, matrix खत्म"
            ),
            None,
            None,
        ),
    ],
)
def test_new_forms_are_spoken_in_each_style(latex, hinglish, hindi, english):
    for style, expected in zip(
        LANGUAGES["hi"].styles, (hinglish, hindi, english), strict=True
    ):
        assert expected is None or say(latex, style) == expected


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize(
    "look_alikes",
    [
        [r"2\frac{1}{3}", r"2\times\frac{1}{3}", r"2\frac{3}{1}", r"\frac{21}{3}"],
        [r"12\frac{1}{2}\%", r"12\times\frac{1}{2}\%", r"12+\frac{1}{2}\%"],
        [r"0.1\overline{6}", r"0.\overline{16}", "0.16"],
        ["(n-r)!", "n-r!", "n!-r"],
        [r"\frac{dy}{dx}", r"\frac{y}{x}", r"\frac{d^2y}{dx^2}"],
        [r"\frac{d}{dx}(x+1)", r"\frac{d}{dx}x+1"],
        ["{}^{n}C_{r}", "n C_r", "{}^{n}P_{r}"],
        [r"\sum_{i=1}^{n} x_i", r"\sum x_i", r"\sum_{i=1} n x_i"],
        [r"\int x\,dx", r"\int_0^1 x\,dx"],
        [r"|a|+b", "|a+b|", "a+b"],
        [r"\overline{A\cup B}", r"\bar{A}\cup\bar{B}", r"A\cup B"],
        [r"\vec{a}\times\vec{b}", r"\vec{a}\cdot\vec{b}", r"\vec{a}\vec{b}"],
        [r"\overline{AB}", r"\overrightarrow{AB}", r"\overleftrightarrow{AB}", "AB"],
        ["(a,b)", "[a,b]", "(a,b]", "[a,b)", r"\{a,b\}"],
        [r"A\subset B", r"A\subseteq B", r"A\supset B", r"A\not\subset B"],
        [r"\sin^{-1}x", r"\frac{1}{\sin x}", r"\sin x^{-1}"],
        [r"\log_2 8", r"\log 28", r"\log 2 \times 8"],
        ["f(x)", "f'(x)", "f''(x)", "f^{-1}(x)"],
        [
            r"\begin{bmatrix}1&2\\3&4\end{bmatrix}",
            r"\begin{vmatrix}1&2\\3&4\end{vmatrix}",
            r"\begin{bmatrix}1&2&3&4\end{bmatrix}",
            r"\begin{bmatrix}1&3\\2&4\end{bmatrix}",
        ],
        [r"\lim_{x\to 0^+}x", r"\lim_{x\to 0^-}x", r"\lim_{x\to 0}x"],
        [r"A\to B", r"x\to 0", r"A\Rightarrow B", r"A\Leftrightarrow B"],
        ["2:3", "2,3", "2.3", r"\frac{2}{3}"],
        [r"\sqrt[n]{x}", r"\sqrt{x^n}", r"n\sqrt{x}"],
    ],
)
def test_new_look_alikes_never_sound_the_same(look_alikes, style):
    assert len({say(latex, style) for latex in look_alikes}) == len(look_alikes)


def test_a_square_root_with_a_small_2_is_the_same_root():
    assert parse(r"\sqrt[2]{x}") == parse(r"\sqrt{x}")


@pytest.mark.parametrize(
    "latex",
    [
        r"\iint x\,dx",
        r"\oint x",
        r"\begin{tikzpicture}x\end{tikzpicture}",
        r"\begin{bmatrix}1&2\\3\end{bmatrix}",
        r"\frac{x}{}",
        r"\sum_{i=1}^{n}",
        r"\unknownsign x",
    ],
)
def test_signs_we_do_not_know_are_refused_not_guessed(latex):
    with pytest.raises(ParseError):
        parse(latex)
