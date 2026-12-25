from pathlib import Path

import pytest

from har_kitaab.equation import FUNCTIONS, OPERATORS, RELATIONS, SYMBOLS, parse
from har_kitaab.pages import load_key
from har_kitaab.speech import COMPARISONS, NAMES, speak

KEY = load_key(Path(__file__).resolve().parents[1] / "data" / "key.json")


def say(latex):
    return speak(parse(latex))


@pytest.mark.parametrize(
    ("latex", "hindi"),
    [
        ("3/5", "3 बटा 5"),
        (r"\frac{x+1}{x-1}", "भिन्न शुरू, ऊपर एक्स धन 1, नीचे एक्स ऋण 1, भिन्न खत्म"),
        (r"\sqrt{2}+\sqrt{3}", "वर्गमूल 2 धन वर्गमूल 3"),
        (r"\sqrt{b^2-4ac}", "वर्गमूल शुरू, बी का वर्ग ऋण 4 ए सी, वर्गमूल खत्म"),
        ("10.50", "10 दशमलव 5 0"),
        (r"\sin^2\theta", "साइन वर्ग थीटा"),
        (r"b^2-4ac\ge 0", "बी का वर्ग ऋण 4 ए सी, 0 से बड़ा या बराबर"),
        ("a<b<c", "ए, बी से छोटा, और बी, सी से छोटा"),
        ("A=a", "कैपिटल ए बराबर ए"),
        (r"\frac{\text{लम्ब}}{\text{कर्ण}}", "लम्ब बटा कर्ण"),
    ],
)
def test_equation_is_spoken_in_hindi(latex, hindi):
    assert say(latex) == hindi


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
    ],
)
def test_look_alike_equations_never_sound_the_same(look_alikes):
    assert len({say(latex) for latex in look_alikes}) == len(look_alikes)


def test_all_key_equations_sound_different_and_use_no_leftover_latex():
    spoken = [say(row["latex"]) for row in KEY]

    assert len(set(spoken)) == len(KEY)
    assert not any(
        character.isascii() and character.isalpha() for character in "".join(spoken)
    )


def test_every_name_the_parser_accepts_can_be_spoken():
    assert (
        FUNCTIONS | OPERATORS | RELATIONS | SYMBOLS == NAMES.keys() | COMPARISONS.keys()
    )
