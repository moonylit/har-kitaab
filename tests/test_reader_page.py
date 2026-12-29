import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from sumjho.document import equations_in, read_document, to_latex
from sumjho.equation import parse
from sumjho.languages import WORDINGS
from sumjho.languages.hindi import HINDI_PAGE
from sumjho.languages.hinglish import ASKING
from sumjho.pages import find_edge
from sumjho.reader_page import (
    changes_from_previous,
    equation_tree,
    reader_page,
)

TABLE = "<table><tr><td>29</td><td>3/5</td></tr></table>"
QUADRATIC = r"x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}"


def texts(tree):
    return [part["text"] for part in tree["parts"]]


def test_quadratic_formula_opens_into_named_places():
    whole = equation_tree(QUADRATIC, "hindi")
    fraction = whole["parts"][1]
    top, bottom = fraction["parts"]
    root = top["parts"][1]

    assert texts(whole)[0] == "बायाँ पक्ष: एक्स"
    assert top["text"].startswith("ऊपर: ऋण बी")
    assert bottom["text"] == "नीचे: 2 ए"
    assert texts(root)[0].startswith("मूल के अंदर: बी का वर्ग")
    assert texts(root["parts"][0]) == ["बी का वर्ग", "ऋण 4 ए सी"]


def test_power_opens_into_base_and_power():
    assert texts(equation_tree("x^2", "hindi")) == ["आधार: एक्स", "घात: 2"]


def test_parts_are_named_in_the_chosen_style():
    fraction = r"\frac{1}{x}"

    assert texts(equation_tree(fraction, "hinglish")) == ["ऊपर: one", "नीचे: x"]
    assert texts(equation_tree(fraction, "english")) == ["top: 1", "bottom: x"]
    assert texts(equation_tree("a=b=c", "hinglish"))[2] == "side three: c"


def test_a_mixed_number_opens_into_its_whole_and_fraction():
    mixed = equation_tree(r"2\frac{1}{3}", "english")

    assert texts(mixed) == ["2", "top: 1", "bottom: 3"]


def test_limits_after_a_bracket_are_not_called_a_power():
    limits = equation_tree("[x]_0^2", "english")

    assert texts(limits)[1:] == ["lower limit: 0", "upper limit: 2"]


def test_the_name_of_a_place_is_the_same_in_every_style():
    def places(latex, style):
        return [part["place"] for part in equation_tree(latex, style)["parts"]]

    for style in WORDINGS:
        assert places(r"\frac{1}{x}", style) == ["top", "bottom"]
        assert places("{}^{n}C_{r}", style) == ["upper number", "lower number"]
        assert places("a=b=c", style) == ["side", "side", "side"]


@pytest.mark.parametrize(("part", "place"), [("Frac(", "top"), ("Root(", "in root")])
def test_every_fraction_and_root_of_school_maths_can_be_reached(part, place):
    """Or a question about it would be told that there is none."""

    def count(tree):
        return (tree["place"] == place) + sum(map(count, tree["parts"]))

    school = Path(__file__).resolve().parents[1] / "data" / "school_maths.json"
    chapters = json.loads(school.read_text(encoding="utf-8"))
    for text in [text for chapter in chapters for text in chapter["equations"]]:
        latex = to_latex(text)
        tree = equation_tree(latex, "english")
        assert count(tree) == repr(parse(latex)).count(part), latex


def test_every_style_opens_into_the_same_parts():
    def shape(tree):
        return [shape(part) for part in tree["parts"]]

    trees = [equation_tree(QUADRATIC, style) for style in WORDINGS]

    assert shape(trees[0]) == shape(trees[1]) == shape(trees[2])


def formulas(*equations):
    return read_document(
        [{"layout_tag": "formula", "text": f"$${latex}$$"} for latex in equations]
    )


def test_page_keeps_headings_prose_tables_and_equations_in_order():
    page = reader_page(
        "परीक्षा",
        [
            read_document(
                [
                    {"reading_order": 3, "layout_tag": "table", "text": TABLE},
                    {
                        "reading_order": 1,
                        "layout_tag": "section-title",
                        "text": "भाग 1",
                    },
                    {
                        "reading_order": 2,
                        "layout_tag": "paragraph",
                        "text": "यदि x² = 4 है <b>",
                    },
                ]
            )
        ],
    )

    order = [
        ">भाग 1</span></h2>",
        ">यदि ",
        'aria-label="x square बराबर है four"',
        "है &lt;b&gt;</span></p>",
        "<td>29</td>",
    ]
    positions = [page.index(piece) for piece in order]
    assert positions == sorted(positions)


def test_book_has_a_heading_and_a_link_for_every_page():
    title = {"layout_tag": "section-title", "text": "भाग 1"}

    page = reader_page("किताब", [read_document([title]), []])

    links = re.findall(r'<a href="#(\w+)">', page)
    assert links == re.findall(r'<h2 id="(\w+)"', page) == ["p1", "p2"]
    assert re.search(r"<h3><span [^>]*>भाग 1</span></h3>", page)
    assert HINDI_PAGE.page["empty page"] in page


def test_plus_minus_is_a_sign_in_the_picture_too():
    page = reader_page("परीक्षा", [formulas(QUADRATIC)])

    assert re.search(r"<mo[^>]*>(±|&#x0*B1;)</mo>", page)


def test_an_equation_with_an_unknown_sign_is_said_as_written_and_still_shown():
    page = reader_page("परीक्षा", [formulas(r"\nosuchsign x < 1")])

    said = f"{ASKING['as written']} nosuchsign x less than one"
    assert f'aria-label="{said}"' in page
    assert "<math" in page and "<mi>x</mi>" in page


def test_equations_in_a_table_are_compared_in_the_order_of_the_page():
    table = "<table><tr><td>x=2</td><td>x=3</td></tr></table>"
    blocks = [{"layout_tag": "table", "text": table}]
    blocks += [{"layout_tag": "formula", "text": "$$x=4$$"}]

    latex = equations_in(read_document(blocks))

    assert latex == ["x=2", "x=3", "x=4"]
    assert [
        change["english"] for change in changes_from_previous(latex, HINDI_PAGE)
    ] == [
        "right side: 3 instead of 2. left side is the same",
        "right side: 4 instead of 3. left side is the same",
    ]


WHOLE = "x बराबर है one upon two"
AUDIO = {
    WHOLE: "audio/whole.mp3",
    "left side: x": "audio/left.mp3",
    "y square": "audio/second.mp3",
}
KEY_PRESSES = [
    (["ArrowDown", "ArrowRight", "ArrowDown", "ArrowRight"], "नीचे: two"),
    (["ArrowDown", "ArrowRight", "ArrowDown", "ArrowUp"], "right side: one upon two"),
    (["ArrowDown", " "], "left side: x"),
    (["ArrowDown", "ArrowLeft"], "यह पहला हिस्सा है"),
    (["ArrowDown", "ArrowDown"], "इसके अंदर और कुछ नहीं है"),
    (["ArrowUp"], "आप पूरी equation पर हैं"),
    (["ArrowRight"], "y square"),
    (["ArrowRight", "ArrowRight"], "यह आख़िरी equation है"),
]

# A headless window may get focus late or never, so real focus events are blocked
# and sent by hand instead.
PRESS_SCRIPT = """<script>
window.addEventListener("focus", (event) => {
  if (event.isTrusted) event.stopImmediatePropagation();
}, true);
(async () => {
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));
  const focused = () => document.activeElement.dispatchEvent(new FocusEvent("focus"));
  const press = (key) => document.activeElement.dispatchEvent(
    new KeyboardEvent("keydown", {key, bubbles: true, cancelable: true}));
  const played = [];
  HTMLMediaElement.prototype.play = function () {
    played.push(this.src.split("/").pop());
    return Promise.resolve();
  };
  const results = [];
  voice.click(); // Off, so the screen reader says each line.
  for (const keys of SEQUENCES) {
    const seen = [];
    equations[0].focus();
    focused();
    seen.push(spoken.textContent);
    for (const key of keys) {
      const before = document.activeElement;
      press(key);
      if (document.activeElement !== before) focused();
      await wait(100);
      seen.push(spoken.textContent);
    }
    results.push(seen);
  }
  voice.click();
  equations[0].focus();
  focused();
  press("ArrowDown");
  const label = equations[0].getAttribute("aria-label");
  const live = spoken.getAttribute("aria-live");
  document.title = "DONE" + JSON.stringify({results, played, label, live});
})();
</script>"""


@pytest.fixture(scope="module")
def announced(tmp_path_factory):
    """What a real browser says for each key sequence, then with the voice on."""
    folder = tmp_path_factory.mktemp("browser")
    sequences = json.dumps([keys for keys, _ in KEY_PRESSES])
    script = PRESS_SCRIPT.replace("SEQUENCES", sequences)
    page = folder / "page.html"
    page.write_text(
        reader_page("परीक्षा", [formulas(r"x=\frac{1}{2}", "y^2")], AUDIO).replace(
            "</body>", script + "</body>"
        ),
        encoding="utf-8",
    )
    result = subprocess.run(
        [
            shutil.which("google-chrome") or find_edge(),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            f"--user-data-dir={folder / 'profile'}",
            "--virtual-time-budget=10000",
            "--dump-dom",
            page.as_uri(),
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )
    dom = result.stdout.decode("utf-8")
    return json.loads(re.search(r"<title>DONE(.*?)</title>", dom)[1])


@pytest.mark.parametrize("case", range(len(KEY_PRESSES)))
def test_keyboard_moves_through_the_equation(announced, case):
    keys, last = KEY_PRESSES[case]

    assert announced["results"][case][0] == WHOLE
    assert announced["results"][case][-1] == last, keys


def test_recorded_voice_plays_only_when_on_and_replaces_the_screen_reader(announced):
    assert announced["played"] == ["whole.mp3", "left.mp3"]
    assert announced["label"] == "1"
    assert announced["live"] == "off"


def test_machine_written_picture_descriptions_carry_a_warning():
    blocks = read_document(
        [
            {"layout_tag": "image", "text": "A circle"},
            {"layout_tag": "image", "text": "एक वृत्त"},
            {"layout_tag": "image", "text": ""},
        ]
    )

    page = reader_page("परीक्षा", [blocks])

    assert page.count(f">{HINDI_PAGE.page['machine description']}</span>") == 2
    assert re.search(r'<span lang="en"><span [^>]*>A circle</span></span>', page)
    assert re.search(r"<span><span [^>]*>एक वृत्त</span></span>", page)
