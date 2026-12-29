"""The part of an equation that is said is also marked in the picture of the equation."""

import json

import pytest
from browser import run_in_browser

from sumjho.document import read_document
from sumjho.reader_page import reader_page

QUADRATIC = r"x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}"
# An equation, the way into it, and what is marked there; None is the whole equation.
CASES = [
    (QUADRATIC, [], None),
    (QUADRATIC, [0], "x"),
    (QUADRATIC, [1, 0], "−b±b2−4ac"),
    (QUADRATIC, [1, 0, 1], "±b2−4ac"),
    (QUADRATIC, [1, 0, 1, 0], "b2−4ac"),
    (QUADRATIC, [1, 0, 1, 0, 0], "b2"),
    (QUADRATIC, [1, 0, 1, 0, 0, 1], "2"),
    (QUADRATIC, [1, 0, 1, 0, 1], "−4ac"),
    (QUADRATIC, [1, 1], "2a"),
    (QUADRATIC, [1, 1, 1], "a"),
    ("x^2+5x=0", [0, 1], "+5x"),
    (r"\frac{AB}{PQ}=\frac{BC}{QR}=\frac{CA}{RP}", [2, 1], "RP"),
    ("2(x+1)=6", [0, 1], "(x+1)"),
    ("(x+1)(x+2)=0", [0, 1], "(x+2)"),
]

SCRIPT = """<script>{
const minus = (text) => text.replaceAll("-", "−");
const result = CASES.map(([, path], number) => {
  const element = equations[number];
  const before = element.querySelector("math").textContent;
  showPart(element, treeOf(element), path);
  const marked = shownPart ? minus(shownPart.textContent) : null;
  showPart(element, treeOf(element), []);
  const isWhole = element.querySelector("math").textContent === before;
  return [marked, isWhole && !element.querySelector(".part")];
});
fetch("/result", {method: "POST", body: JSON.stringify(result)});
}</script>"""


@pytest.fixture(scope="module")
def marked(tmp_path_factory):
    folder = tmp_path_factory.mktemp("part")
    blocks = [{"layout_tag": "formula", "text": f"$${case[0]}$$"} for case in CASES]
    page = reader_page("क", [read_document(blocks)])
    script = SCRIPT.replace("CASES", json.dumps(CASES))
    html = page.replace("</body>", f"{script}</body>")
    return run_in_browser(folder, html, folder / "profile")


@pytest.mark.parametrize("number", range(len(CASES)))
def test_the_part_that_is_said_is_marked_and_nothing_is_lost(marked, number):
    assert marked[number] == [CASES[number][2], True]
