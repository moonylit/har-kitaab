"""The graph of an equation: its shape, its points and the curve that is played."""

import json
import math
import re
from fractions import Fraction
from itertools import groupby, pairwise

import pytest
from browser import run_in_browser

from sumjho.document import read_document
from sumjho.graph import SAMPLES, read_graph, say_graph
from sumjho.languages import LANGUAGES, WORDINGS
from sumjho.reader_page import reader_page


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


@pytest.mark.parametrize("latex", ["p(x)=x^3-4x", "y=-x^3+3x+1", "y=x^3-6x^2+9x"])
def test_both_turns_of_a_cubic_curve_can_be_heard(latex):
    heights = [height for height, _ in groupby(read_graph(latex).heights)]
    threes = zip(heights, heights[1:], heights[2:], strict=False)
    turns = [b for a, b, c in threes if (b - a) * (b - c) > 0]

    assert len(turns) == 2 and abs(turns[0] - turns[1]) > 250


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


HARNESS = """<!DOCTYPE html><iframe width="360" height="740" allow="autoplay"></iframe><script>
const frame = document.querySelector("iframe");
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
async function run() {
  await new Promise((done) => { frame.onload = done; frame.src = "/page.html"; });
  const page = frame.contentDocument;
  const view = frame.contentWindow;
  // The tone itself is made up, so the test needs no speaker.
  const played = [];
  const param = (name) => ({
    setValueAtTime: (value, time) => played.push([name, value, time]),
    linearRampToValueAtTime: (value, time) => played.push([name, value, time]),
    setTargetAtTime() {}, cancelScheduledValues() {},
  });
  const node = (names) => function () {
    names.forEach((name) => { this[name] = param(name); });
    this.connect = (next) => next;
    this.start = () => { view.source = this; };
    this.stop = (time) => { this.stopped = time; };
  };
  view.AudioContext = function () { this.currentTime = 0; this.resume = () => {}; };
  view.OscillatorNode = node(["frequency"]);
  view.GainNode = node(["gain"]);
  view.StereoPannerNode = node(["pan"]);

  const [curve, other] = page.querySelectorAll(".equation");
  const button = page.getElementById("hear-graph");
  const drawing = page.getElementById("graph");
  const spoken = page.getElementById("spoken");
  const press = (element, code) => element.dispatchEvent(
    new KeyboardEvent("keydown", {key: "x", code, bubbles: true, cancelable: true}));
  const result = {name: button.textContent};
  curve.click();
  result.offered = !button.hidden;
  button.click();
  await wait(100);
  result.whilePlaying = [spoken.textContent, drawing.hidden];
  result.played = [...played];
  view.source.onended();
  await wait(100);
  result.after = [spoken.textContent, spoken.getAttribute("aria-live")];
  button.click();
  const second = view.source;
  button.click();
  await wait(100);
  result.stopped = [Number.isFinite(second.stopped), second.onended, spoken.textContent];
  other.click();
  await wait(100);
  result.other = [button.hidden, drawing.hidden];
  press(other, "KeyG");
  await wait(100);
  result.noGraph = spoken.textContent;
  press(curve, "KeyG");
  result.byKey = view.source !== second;
  page.getElementById("ask-open").click();
  result.asked = Number.isFinite(view.source.stopped);
  press(curve, "KeyG");
  page.getElementById("controls-close").click();
  result.closed = Number.isFinite(view.source.stopped);
  return result;
}
run().catch((error) => ({error: String(error.stack)})).then((result) =>
  fetch("/result", {method: "POST", body: JSON.stringify(result)}));
</script>"""


def page_of(*equations):
    blocks = [{"layout_tag": "formula", "text": f"$${latex}$$"} for latex in equations]
    return reader_page("Graphs", [read_document(blocks)], language=LANGUAGES["en"])


@pytest.fixture(scope="module")
def heard(tmp_path_factory):
    """A curve and an equation without a graph, on a phone with a screen reader."""
    folder = tmp_path_factory.mktemp("graph")
    page = page_of("y=x^2-4x+3", "x^2+5x=0")
    (folder / "page.html").write_text(page, encoding="utf-8")
    return run_in_browser(folder, HARNESS, folder / "profile")


def test_the_tone_goes_down_and_up_and_from_left_to_right(heard):
    pitches = [value for name, value, _ in heard["played"] if name == "frequency"]
    sides = [value for name, value, _ in heard["played"] if name == "pan"]
    middle = SAMPLES // 2

    assert pitches[:middle] == sorted(pitches[:middle], reverse=True)
    assert pitches[middle:] == sorted(pitches[middle:])
    assert sides == [-1, 1]


def test_the_words_come_only_after_the_tone(heard):
    words = WORDINGS["hinglish"].graph["parabola up"]

    assert heard["offered"] and heard["name"] == "Graph सुनें"
    assert heard["whilePlaying"] == ["", False]
    assert heard["after"][0].startswith(words)
    assert heard["after"][1] == "assertive"


def test_a_second_press_or_closing_stops_it(heard):
    assert heard["stopped"] == [True, None, ""]
    assert heard["byKey"] and heard["asked"] and heard["closed"]


def test_an_equation_without_a_graph_has_no_button_and_says_so(heard):
    assert heard["other"] == [True, True]
    assert heard["noGraph"] == LANGUAGES["hi"].texts("hinglish").asking["noGraph"]


def test_only_a_curve_brings_its_graph_along():
    page = page_of("x^2+5x=0", "y=2x+3")
    [graph] = re.findall(r"data-graph='([^']*)'", page)

    assert json.loads(graph)["said"].keys() == WORDINGS.keys()
