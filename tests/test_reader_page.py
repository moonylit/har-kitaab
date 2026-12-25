import json
import re
import shutil
import subprocess

import pytest

from har_kitaab.pages import find_edge
from har_kitaab.reader_page import UNREADABLE, equation_tree, reader_page

QUADRATIC = r"x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}"


def texts(tree):
    return [part["text"] for part in tree["parts"]]


def test_quadratic_formula_opens_into_named_places():
    whole = equation_tree(QUADRATIC)
    fraction = whole["parts"][1]
    top, bottom = fraction["parts"]
    root = top["parts"][1]

    assert texts(whole)[0] == "बायाँ पक्ष: एक्स"
    assert top["text"].startswith("ऊपर: ऋण बी")
    assert bottom["text"] == "नीचे: 2 ए"
    assert texts(root)[0].startswith("मूल के अंदर: बी का वर्ग")
    assert texts(root["parts"][0]) == ["बी का वर्ग", "ऋण 4 ए सी"]


def test_power_opens_into_base_and_power():
    assert texts(equation_tree("x^2")) == ["आधार: एक्स", "घात: 2"]


def test_unreadable_equation_says_so_and_is_still_shown():
    page = reader_page("परीक्षा", [r"\int x < 1"])

    assert f'aria-label="{UNREADABLE}"' in page
    assert r"<code>\int x &lt; 1</code>" in page


KEY_PRESSES = [
    (["ArrowDown", "ArrowRight", "ArrowDown", "ArrowRight"], "नीचे: 2"),
    (["ArrowDown", "ArrowRight", "ArrowDown", "ArrowUp"], "दायाँ पक्ष: 1 बटा 2"),
    (["ArrowDown", " "], "बायाँ पक्ष: एक्स"),
    (["ArrowDown", "ArrowLeft"], "यह पहला हिस्सा है"),
    (["ArrowDown", "ArrowDown"], "इसके अंदर और कुछ नहीं है"),
    (["ArrowUp"], "आप पूरे समीकरण पर हैं"),
    (["ArrowRight"], "वाई का वर्ग"),
    (["ArrowRight", "ArrowRight"], "यह आख़िरी समीकरण है"),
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
  const results = [];
  for (const keys of SEQUENCES) {
    const seen = [];
    equations[0].focus();
    focused();
    seen.push(spoken.textContent);
    for (const key of keys) {
      const before = document.activeElement;
      before.dispatchEvent(
        new KeyboardEvent("keydown", {key, bubbles: true, cancelable: true}));
      if (document.activeElement !== before) focused();
      await wait(100);
      seen.push(spoken.textContent);
    }
    results.push(seen);
  }
  document.title = "DONE" + JSON.stringify(results);
})();
</script>"""


@pytest.fixture(scope="module")
def announced(tmp_path_factory):
    """What a real browser announces for each key sequence, from one launch."""
    folder = tmp_path_factory.mktemp("browser")
    sequences = json.dumps([keys for keys, _ in KEY_PRESSES])
    script = PRESS_SCRIPT.replace("SEQUENCES", sequences)
    page = folder / "page.html"
    page.write_text(
        reader_page("परीक्षा", [r"x=\frac{1}{2}", "y^2"]).replace(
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

    assert announced[case][0] == "एक्स बराबर 1 बटा 2"
    assert announced[case][-1] == last, keys
