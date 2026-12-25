from pathlib import Path

import pytest

from har_kitaab.equation import Frac, Num, ParseError, Relation, Row, Sym, parse
from har_kitaab.pages import load_key

KEY = load_key(Path(__file__).resolve().parents[1] / "data" / "key.json")


@pytest.mark.parametrize("row", KEY, ids=lambda row: f"{row['page']}-{row['number']}")
def test_every_key_equation_parses(row):
    parse(row["latex"])


def test_equation_has_left_and_right_sides():
    assert parse("x=3/5") == Relation((Sym("x"), Frac(Num("3"), Num("5"))), ("=",))


def test_only_the_next_item_goes_under_a_slash():
    assert parse("25/4x") == Row((Frac(Num("25"), Num("4")), Sym("x")))


@pytest.mark.parametrize(
    "latex",
    [
        "",
        "x+",
        "=5",
        r"\frac{1}{",
        r"\frac12",
        "x^12",
        r"\int x",
        "(x+1",
        "x)",
        "|x|",
        r"1/\sin x",
        r"\left.x\right)",
        "x^2^3",
    ],
)
def test_unclear_equations_are_refused(latex):
    with pytest.raises(ParseError):
        parse(latex)
