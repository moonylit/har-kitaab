from pathlib import Path

import pytest

from har_kitaab.equation import FUNCTIONS, OPERATORS, RELATIONS, SYMBOLS, parse
from har_kitaab.pages import load_key
from har_kitaab.speech import speak
from har_kitaab.wording import WORDINGS

KEY = load_key(Path(__file__).resolve().parents[1] / "data" / "key.json")
STYLES = list(WORDINGS)


def say(latex, style="hindi"):
    return speak(parse(latex), style)


def test_hinglish_comes_first_so_it_is_the_default():
    assert STYLES == ["hinglish", "hindi", "english"]


@pytest.mark.parametrize(
    ("latex", "hindi"),
    [
        ("x^2+5x=0", "एक्स का वर्ग धन 5 एक्स बराबर 0"),
        ("3/5", "3 बटा 5"),
        (r"\frac{x+1}{x-1}", "भिन्न शुरू, ऊपर एक्स धन 1, नीचे एक्स ऋण 1, भिन्न खत्म"),
        (r"\sqrt{2}+\sqrt{3}", "वर्गमूल 2 धन वर्गमूल 3"),
        (r"\sqrt{b^2-4ac}", "वर्गमूल शुरू, बी का वर्ग ऋण 4 ए सी, वर्गमूल खत्म"),
        ("10.50", "10 दशमलव 5 0"),
        (r"\sin^2\theta", "साइन वर्ग थीटा"),
        (r"b^2-4ac\ge 0", "बी का वर्ग ऋण 4 ए सी, 0 से बड़ा या बराबर"),
        ("a<b<c", "ए, बी से छोटा, और बी, सी से छोटा"),
        ("A=a", "बड़ा ए बराबर ए"),
        ("p(x)+c", "पी कोष्ठक में एक्स, धन सी"),
        (r"\frac{\text{लम्ब}}{\text{कर्ण}}", "लम्ब बटा कर्ण"),
    ],
)
def test_equation_is_spoken_in_hindi(latex, hindi):
    assert say(latex) == hindi


@pytest.mark.parametrize(
    ("latex", "hinglish"),
    [
        ("x^2+5x=0", "x square plus five x is equal to zero"),
        ("3/5", "three by five"),
        (
            r"\frac{x+1}{x-1}",
            "fraction शुरू, ऊपर x plus one, नीचे x minus one, fraction खत्म",
        ),
        (r"\sqrt{2}+\sqrt{3}", "root two plus root three"),
        (r"\sqrt[3]{8}", "cube root eight"),
        ("(x+1)^2", "bracket शुरू, x plus one, bracket खत्म, whole square"),
        (r"2\times 3", "two into three"),
        ("x^n", "x to the power n"),
        ("10.50", "ten point five zero"),
        ("14514", "fourteen thousand five hundred fourteen"),
        ("250000", "two lakh fifty thousand"),
        (r"\sin^2\theta", "साइन square थीटा"),
        (r"b^2-4ac\ge 0", "b square minus four A c is greater than or equal to zero"),
        ("p(x)+c", "p of x, plus c"),
        (r"\triangle ABC", "triangle A B C"),
        ("A=a", "capital A is equal to A"),
    ],
)
def test_equation_is_spoken_in_hinglish(latex, hinglish):
    assert say(latex, "hinglish") == hinglish


@pytest.mark.parametrize(
    ("latex", "english"),
    [
        ("x^2+5x=0", "x squared plus 5 x is equal to 0"),
        ("3/5", "3 over 5"),
        (
            r"\frac{x+1}{x-1}",
            "start fraction, x plus 1, over, x minus 1, end fraction",
        ),
        (r"\sqrt{2}", "square root of 2"),
        (
            r"\sqrt{b^2-4ac}",
            "start square root, b squared minus 4 A c, end square root",
        ),
        ("(x+1)^2", "open bracket, x plus 1, close bracket, all squared"),
        ("a<b<c", "A is less than b, and b is less than c"),
        (r"\sin^2\theta", "sine squared theta"),
        (r"30^\circ", "30 degrees"),
    ],
)
def test_equation_is_spoken_in_english(latex, english):
    assert say(latex, "english") == english


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize(
    "look_alikes",
    [
        [r"\frac{x+1}{x-1}", "x+1/x-1", r"x+\frac{1}{x-1}", r"\frac{x+1}{x}-1"],
        [r"\frac{25}{4}x^2", r"\frac{25}{4x^2}", r"\frac{25x^2}{4}"],
        [r"\sqrt{2}+3", r"\sqrt{2+3}"],
        [r"\sqrt{2}x", r"\sqrt{2x}", r"x\sqrt{2}"],
        [r"\sqrt{5}^2", r"\sqrt{5^2}"],
        [r"2^{\frac{1}{3}}", r"\frac{2^1}{3}"],
        ["x^{n+1}", "x^n+1"],
        ["a_{n+1}", "a_n+1", "a_{n}1"],
        [r"\frac{-b}{a}", r"-\frac{b}{a}"],
        ["(x+1)^2", "x+1^2"],
        [r"2\frac{1}{3}", r"\frac{21}{3}", r"\frac{2}{3}"],
        [r"x^3\sqrt{8}", r"x\sqrt[3]{8}"],
        [r"x^2\sqrt{8}", r"x\sqrt{8}"],
        ["a_{20}1", "a_{21}"],
        [r"a\pm b", "a+-b"],
        ["p(x)", "px", "p(x+1)"],
        ["A+a", "a+A"],
        ["007", "7"],
    ],
)
def test_look_alike_equations_never_sound_the_same(look_alikes, style):
    assert len({say(latex, style) for latex in look_alikes}) == len(look_alikes)


@pytest.mark.parametrize("style", STYLES)
def test_all_key_equations_sound_different_in_every_style(style):
    assert len({say(row["latex"], style) for row in KEY}) == len(KEY)


def test_pure_hindi_has_no_english_letters_or_maths_words():
    spoken = " ".join(say(row["latex"]) for row in KEY)

    assert not any(character.isascii() and character.isalpha() for character in spoken)
    assert not {"प्लस", "माइनस", "कैपिटल", "ऑफ़"} & set(spoken.split())


@pytest.mark.parametrize("style", STYLES)
def test_every_name_the_parser_accepts_can_be_spoken(style):
    words = WORDINGS[style]
    assert (
        FUNCTIONS | OPERATORS | RELATIONS | SYMBOLS
        == words.names.keys() | words.comparisons.keys()
    )
