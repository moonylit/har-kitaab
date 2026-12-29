"""The graph of an equation: its shape, its points and the curve that is played."""

import math
import re
from fractions import Fraction
from itertools import pairwise

import pytest

from sumjho.graph import SAMPLES, read_graph, say_graph
from sumjho.languages import WORDINGS


def lines(latex):
    return [(line.name, *line.parts) for line in read_graph(latex).lines]


def test_a_parabola_is_described_and_then_its_points():
    assert lines("y=x^2-4x+3") == [
        ("parabola up",),
        ("lowest", "x=2", "y=-1"),
        ("meets x", "x=1", "x=3"),
        ("meets y", "y=3"),
        ("heard", "-2", "6"),
    ]
    assert say_graph(read_graph("y=x^2-4x+3"), "english") == (
        "A parabola that opens upward. From left to right it comes down to its lowest "
        "point, then goes up. Lowest point: x is equal to 2, y is equal to minus 1. "
        "It meets the x axis at: x is equal to 1, x is equal to 3. "
        "It meets the y axis at: y is equal to 3. The sound covers x from minus 2 to 6."
    )


@pytest.mark.parametrize(
    ("latex", "expected"),
    [
        ("y=2x+3", [("line",), ("rises",), ("meets x", r"x=-\frac{3}{2}")]),
        ("y=5-x", [("line",), ("falls",), ("meets x", "x=5")]),
        ("y=-x^2-1", [("parabola down",), ("highest", "x=0", "y=-1"), ("never x",)]),
        ("p(x)=x^3", [("cubic",), ("rises",), ("meets x", "x=0"), ("meets y", "y=0")]),
        ("y=(x-1)^2(x+2)", [("cubic",), ("two turns up",), ("upper turn", "x=-1", "y=4")]),
        ("y=|x-2|", [("modulus up",), ("lowest", "x=2", "y=0"), ("meets x", "x=2")]),
        ("y=3-2|x|", [("modulus down",), ("highest", "x=0", "y=3")]),
        (r"y=\frac{1}{x}", [("two parts fall",), ("gap", "x=0"), ("never x",), ("never y",)]),
        (r"y=\frac{-3}{2x-1}", [("two parts rise",), ("gap", r"x=\frac{1}{2}")]),
        (r"f(x)=\sin x", [("wave", "0", r"2\pi"), ("highest", r"x=\frac{\pi}{2}", "y=1")]),
        (r"y=-2\cos 2x", [("wave", "0", r"\pi"), ("lowest", "x=0", "y=-2")]),
    ],
)  # fmt: skip
def test_each_kind_of_curve(latex, expected):
    assert lines(latex)[: len(expected)] == expected


def test_only_a_number_that_is_rounded_is_said_as_approximate():
    assert ("meets x", r"x\approx -1.41", r"x\approx 1.41") in lines("y=x^2-2")
    # The turning point of this one is exact, and so is one of its three zeros.
    assert ("meets x", r"x\approx -1.73", "x=0", r"x\approx 1.73") in lines("y=x^3-3x")
    assert ("lowest", "x=1.2", "y=-0.72") in lines("y=0.5x^2-1.2x")
    said = say_graph(read_graph("y=x^2-2"), "english")
    assert "x is approximately equal to 1 point 4 1" in said


def test_two_close_points_are_not_said_as_the_same_one():
    [zeros] = [line for line in lines("y=x^2-2x+0.99999") if line[0] == "meets x"]

    assert zeros == ("meets x", r"x\approx 0.997", r"x\approx 1.003")


@pytest.mark.parametrize(
    "latex",
    [
        "x^2+5x=0",
        "x+y=5",
        "x=y^2",
        "y=3",
        "y=ax+b",
        "y=mx+c",
        "y=x^4",
        r"y=\sqrt{x}",
        r"y=\tan x",
        r"y=\log x",
        r"y=\sin^2 x",
        r"y=\sin x+1",
        r"y=x\sin x",
        r"y=\sin 30^\circ",
        r"y=\frac{x^2-1}{x-1}",
        r"y=\frac{1}{x}+1",
        "y=f(x)=x^2",
        "P(x)=x",
        "y>2x+1",
        "2x-3",
        r"\nosuchsign",
    ],
)
def test_an_equation_that_the_rules_do_not_fully_know_has_no_graph(latex):
    assert read_graph(latex) is None


@pytest.mark.parametrize(
    "latex",
    [
        # A power that was read as a number beside its letter.
        "y=x2",
        # The number of the equation, printed beside it.
        r"y=x^2-4x+3 \quad (2)",
        "y=1/2x",
        r"y=\sin 2x \cdot 3",
        r"y=2\frac{1}{2}x",
        "y=2X",
    ],
)
def test_nothing_is_guessed_where_the_print_is_not_clear(latex):
    assert read_graph(latex) is None


CURVES = {
    "y=x^2-4x+3": lambda x: x**2 - 4 * x + 3,
    "y=-2x^2+3x+7": lambda x: -2 * x**2 + 3 * x + 7,
    "y=(2x-1)(x+3)": lambda x: (2 * x - 1) * (x + 3),
    r"y=\frac{x}{3}-2": lambda x: x / 3 - 2,
    "p(x)=x^3-4x": lambda x: x**3 - 4 * x,
    "y=-x^3+3x+1": lambda x: -(x**3) + 3 * x + 1,
    "y=2|x+1|-3": lambda x: 2 * abs(x + 1) - 3,
}


def number(text):
    text = text.split("approx ")[-1].split("=")[-1]
    if fraction := re.fullmatch(r"(-?)\\frac\{(\d+)\}\{(\d+)\}", text):
        sign, top, bottom = fraction.groups()
        return Fraction(int(f"{sign}{top}"), int(bottom))
    return Fraction(text)


@pytest.mark.parametrize("latex", CURVES)
def test_what_is_said_and_played_fits_the_equation(latex):
    curve, graph = CURVES[latex], read_graph(latex)
    said = {line.name: line.parts for line in graph.lines}
    start, end = map(number, said["heard"])
    places = [start + (end - start) * n / (SAMPLES - 1) for n in range(SAMPLES)]
    values = [curve(x) for x in places]

    # Higher on the curve is always higher in the sound.
    ordered = [height for _, height in sorted(zip(values, graph.heights, strict=True))]
    assert ordered == sorted(ordered)
    changes = sum(a * b < 0 or b == 0 for a, b in pairwise(values))
    assert len(said["meets x"]) == changes
    for zero in said["meets x"]:
        near = [
            curve(number(zero) + step) for step in (Fraction(-1, 200), Fraction(1, 200))
        ]
        assert min(near) <= 0 <= max(near)
    assert number(said["meets y"][0]) == curve(Fraction(0))
    for name, best in (("lowest", min), ("highest", max)):
        if name in said:
            x, y = map(number, said[name])
            assert curve(x) == y == best([y, *values])


def test_a_wave_is_played_once_from_start_to_end():
    heights = read_graph(r"y=3\sin 2x").heights

    assert heights == tuple(
        round((math.sin(2 * math.pi * n / (SAMPLES - 1)) + 1) * 500)
        for n in range(SAMPLES)
    )


def test_there_is_silence_where_the_curve_has_a_gap():
    heights = read_graph(r"y=\frac{1}{x}").heights

    assert heights[SAMPLES // 2] is None
    assert heights[0] is not None and heights[-1] is not None


def test_every_language_can_say_every_line_of_a_graph():
    names = WORDINGS["hindi"].graph
    for style, words in WORDINGS.items():
        assert words.graph.keys() == names.keys(), style
        for name, text in words.graph.items():
            places = re.findall(r"\{\w+\}", text)
            assert places == re.findall(r"\{\w+\}", names[name]), (style, name)
        assert re.search(r"[{}\\]", say_graph(read_graph(r"y=-x^2+2"), style)) is None
