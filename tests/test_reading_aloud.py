"""The page reads itself from the title to the end, words and equations together."""

import json

import pytest
from browser import run_in_browser

from sumjho.audio import audio_name
from sumjho.document import read_document
from sumjho.languages import LANGUAGES
from sumjho.reader_page import reader_page, reading_texts, spoken_texts
from sumjho.site import SITE_PAGES, build_site

TITLE = "परीक्षा"
END = LANGUAGES["hi"].page["page end"]
TABLE = (
    "<table><tr><th>x</th><th>y</th></tr>"
    "<tr><td>1</td><td>$z^2 = 4$</td></tr><tr><td></td><td></td></tr></table>"
)
BLOCKS = [
    {"layout_tag": "section-title", "text": "भाग 1"},
    {
        "layout_tag": "paragraph",
        "text": "यदि $x^2 = 4$, तो x क्या है? 2.5 नहीं। <b> देखो.",
    },
    {"layout_tag": "formula", "text": r"$$x=\frac{1}{2}$$"},
    {"layout_tag": "table", "text": TABLE},
]
HALF = "x बराबर है one upon two"
LINES = [
    TITLE,
    "भाग 1",
    "यदि x square बराबर है four, तो x क्या है?",
    "2.5 नहीं।",
    "<b> देखो.",
    HALF,
    "x, y",
    "x: one, y: z square बराबर है four",
    END,
]


def texts(blocks, title=TITLE, style="hinglish", code="hi"):
    return reading_texts(title, [read_document(blocks)], style, LANGUAGES[code])


def test_every_line_is_read_in_the_order_of_the_page():
    assert texts(BLOCKS) == LINES


def test_equations_inside_a_sentence_follow_the_style():
    assert texts(BLOCKS, style="hindi")[2] == "यदि एक्स का वर्ग बराबर 4, तो एक्स क्या है?"


def test_a_sentence_that_is_not_translated_is_said_in_one_language_only():
    for style in ("english", "tamil"):
        said = texts(BLOCKS, style=style)

        assert said[2] == "यदि एक्स का वर्ग बराबर 4, तो एक्स क्या है?"
        assert said[-1] == LANGUAGES["hi"].texts(style).page["page end"]


def test_a_line_that_is_only_an_equation_uses_its_own_recording():
    assert HALF in spoken_texts(read_document(BLOCKS), "hinglish")


def test_a_title_that_is_also_the_first_line_is_read_once():
    assert texts(BLOCKS, title="भाग 1")[:2] == ["भाग 1", LINES[2]]


def test_a_row_of_a_table_with_wide_cells_is_read_without_names():
    wide = '<table><tr><th colspan="2">x</th></tr><tr><td>1</td><td>2</td></tr></table>'

    assert texts([{"layout_tag": "table", "text": wide}])[1:-1] == ["x", "one, two"]


def paragraph(text, tag="paragraph"):
    return [{"layout_tag": tag, "text": text}]


@pytest.mark.parametrize(
    ("printed", "said"),
    [
        ("तैयार करनारू समीकरण", "तैयार करना: समीकरण"),
        ("कक्षा IX के पाठः 2.6 में", "कक्षा 9 के पाठ: 2.6 में"),
        ("वीडियोः प्रगति", "वीडियो: प्रगति"),
        ("अतः यह प्रायः सही है", "अतः यह प्रायः सही है"),
        ("इन्हें '=' चिह्न के एक ओर रखें", "इन्हें बराबर चिह्न के एक ओर रखें"),
        ("'5.5 सेमी लंबाई, 12.5 सेमी² है", "5.5 सेंटीमीटर लंबाई, 12.5 वर्ग सेंटीमीटर है"),
        ("दूसरी से 3x व 2.5x चुनें", "दूसरी से three x व two point five x चुनें"),
        ("a का मान", "A का मान"),
        ("देखें www.a.in", "देखें www.a.in"),
        ("this is a circle", "this is a circle"),
    ],
)
def test_words_are_said_as_a_person_would_read_them(printed, said):
    assert texts(paragraph(printed))[1] == said


def test_letters_in_a_sentence_are_said_in_the_language():
    said = texts(paragraph("x ची किंमत काढा"), style="marathi", code="mr")

    assert said[1] == "एक्स ची किंमत काढा"


@pytest.mark.parametrize(
    ("foot", "said"),
    [
        ("2 www.TESS-India.edu.in", ["पेज नंबर 2"]),
        ("www.TESS-India.edu.in", []),
        ("यह अभ्यास घर पर करें", ["यह अभ्यास घर पर करें"]),
    ],
)
def test_the_foot_of_a_page_says_only_its_number(foot, said):
    blocks = paragraph(foot, "footer")

    assert texts(blocks)[1:-1] == said
    assert foot in reader_page(TITLE, [read_document(blocks)])


def test_a_header_that_the_next_line_repeats_is_read_once():
    heading = paragraph("সমীকরণের পুনরালোচনা", "section-title")

    assert texts([*paragraph("সমী", "header"), *heading]) == texts(heading)
    assert texts([*paragraph("গণিত", "header"), *heading])[1] == "গণিত"


def test_pictures_and_empty_pages_are_read_too():
    words = LANGUAGES["hi"].page
    pictures = [
        {"layout_tag": "image", "text": "A circle"},
        {"layout_tag": "image", "text": ""},
    ]

    assert texts(pictures)[1:-1] == [
        words["machine description"],
        "A circle",
        words["image"],
    ]
    assert texts([])[1:-1] == [words["empty page"]]


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_end_of_the_page_is_said_in_its_language(code):
    for style in LANGUAGES[code].styles:
        [_, line, end] = texts(BLOCKS[2:3], code=code, style=style)

        assert line
        assert end == LANGUAGES[code].texts(style).page["page end"]


@pytest.mark.parametrize("missing", [None, "भाग 1", HALF])
def test_the_site_takes_the_recordings_of_a_page_only_if_none_is_missing(
    missing, tmp_path
):
    blocks = read_document(BLOCKS)
    audio = tmp_path / "audio"
    audio.mkdir()
    page = SITE_PAGES[0]
    for text in {*spoken_texts(blocks, "hinglish"), *texts(BLOCKS, title=page.title)}:
        if text != missing:
            (audio / audio_name(text)).write_bytes(b"sound")

    build_site({p.name: blocks for p in SITE_PAGES}, audio, tmp_path / "out")

    site = (tmp_path / "out" / "p1" / "index.html").read_text(encoding="utf-8")
    links = json.loads(site.partition("const AUDIO = ")[2].partition(";\n")[0])
    assert ("भाग 1" in links) == (missing is None)
    # A missing sentence does not take the equations away.
    assert (HALF in links) == (missing != HALF)


SCRIPT = """<script>
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
window.addEventListener("focus", (event) => {
  if (event.isTrusted) event.stopImmediatePropagation();
}, true);
const played = [];
let hold = false;
let fail = false;
// Without this the browser would look for the made-up files and report an error.
Object.defineProperty(player, "src", {writable: true, value: ""});
HTMLMediaElement.prototype.play = function () {
  const text = Object.keys(AUDIO).find((one) => this.src.endsWith(AUDIO[one]));
  played.push(text);
  if (fail) return Promise.reject(new Error("no sound"));
  if (!hold) setTimeout(() => this.onended(), 5);
  return Promise.resolve();
};
const press = (id) => document.getElementById(id).click();
const take = () => played.splice(0);
const finish = async (count) => {
  for (let n = 0; n < 200 && played.length < count; n++) await wait(50);
  await wait(400);
  return take();
};
async function run() {
  const result = {hidden: reader.hidden, helpHidden: document.querySelector("#help li").hidden};
  result.buttons = [...reader.querySelectorAll("button")]
    .map((button) => [button.offsetHeight, button.scrollWidth <= button.clientWidth]);
  SCENARIO
  return result;
}
run().catch((error) => ({error: String(error.stack)})).then((result) =>
  fetch("/result", {method: "POST", body: JSON.stringify(result)}));
</script>"""

RECORDED = """
  const announced = [];
  new MutationObserver(() => announced.push([spoken.textContent, spoken.getAttribute("aria-live")]))
    .observe(spoken, {childList: true});
  document.getElementById("read").focus();
  press("read");
  result.whole = await finish(LINE_COUNT);
  result.announced = announced.filter(([text, live]) => text && live !== "off");
  result.focus = document.activeElement.id;
  result.marked = document.querySelectorAll(".read").length;

  hold = true;
  press("read");
  press("line-next");
  press("line-next");
  result.moved = take();
  result.markedLine = document.querySelector(".read").textContent;
  press("read");
  player.onended();
  await wait(400);
  result.paused = [isReading, take()];
  press("read");
  press("line-back");
  result.again = take();

  press("open-equation");
  result.opened = [take(), current === equations[0], controls.hidden, isReading];
  press("line-next");
  result.closes = [controls.hidden, take()];
  equations[1].click();
  result.tapStops = [take(), isReading];
  hold = false;
  press("read");
  result.fromTap = await finish(4);
  for (let n = 0; n < 20; n++) press("line-next");
  result.lastLine = take().at(-1);
  useStyle("hindi");
  hold = true;
  press("read");
  result.style = [style, take()];
  fail = true;
  press("line-back");
  await wait(150);
  result.failed = [isReading, spoken.textContent, spoken.getAttribute("aria-live")];
  let times = 0;
  announce = () => { times += 1; };
  equations[0].click();
  await wait(50);
  player.onerror();
  result.failedTap = times;
"""


def page_with(audio, title=TITLE, pages=None):
    pages = pages or [read_document(BLOCKS)]
    return reader_page(title, pages, audio)


def try_page(page, scenario, folder):
    script = SCRIPT.replace("SCENARIO", scenario)
    html = page.replace("</body>", script + "</body>")
    return run_in_browser(folder, html, folder / "profile")


@pytest.fixture(scope="module")
def read(tmp_path_factory):
    every = [*LINES, *spoken_texts(read_document(BLOCKS), "hinglish")]
    audio = {text: f"audio/{n}.mp3" for n, text in enumerate(dict.fromkeys(every))}
    scenario = RECORDED.replace("LINE_COUNT", str(len(LINES)))
    return try_page(page_with(audio), scenario, tmp_path_factory.mktemp("read"))


def test_one_button_reads_the_whole_page_in_order(read):
    assert not read["hidden"] and not read["helpHidden"]
    assert read["whole"] == LINES


def test_nothing_is_said_to_a_screen_reader_while_the_page_reads(read):
    assert read["announced"] == []
    assert read["focus"] == "read"
    assert read["marked"] == 0


def test_lines_can_be_skipped_paused_and_playedagain(read):
    assert read["moved"] == LINES[:3]
    assert read["markedLine"].startswith("यदि")
    assert read["paused"] == [False, []]
    assert read["again"] == [LINES[2], LINES[1]]


def test_the_equation_playedlast_opens_and_reading_goes_on_from_there(read):
    said, is_first, is_hidden, is_reading = read["opened"]
    assert said[-1] == "x square बराबर है four"
    assert (is_first, is_hidden, is_reading) == (True, False, False)
    assert read["closes"][0]
    assert read["tapStops"] == [[HALF], False]


def test_reading_goes_on_from_the_tapped_equation(read):
    assert read["fromTap"] == LINES[5:]


def test_the_last_line_is_the_end(read):
    assert read["lastLine"] == END


def test_a_style_without_recordings_changes_to_the_recorded_one(read):
    assert read["style"] == ["hinglish", [END]]


def test_a_line_without_sound_is_left_to_the_screen_reader(read):
    assert read["failed"] == [False, LINES[-2], "assertive"]
    assert read["failedTap"] == 1


def test_the_buttons_are_big_and_their_words_fit(read):
    for height, fits in read["buttons"]:
        assert height >= 48 and fits


CLICKS = """
  hold = true;
  const line = (n) => document.querySelectorAll("[data-said]")[n];
  line(3).click();
  result.fromMiddle = [isReading, take(), line(3).classList.contains("read")];
  line(3).click();
  result.again = [isReading, take()];
  line(7).querySelector("td").click();
  result.row = take();
  // Words marked with the mouse, to copy them, are no wish to hear them.
  window.getSelection().selectAllChildren(line(2));
  line(1).click();
  result.marking = take();
  window.getSelection().removeAllRanges();
  equations[0].click();
  result.equation = take();
  hold = false;
  line(6).click();
  result.toTheEnd = await finish(3);
  result.pointer = getComputedStyle(line(2)).cursor;
"""


def test_a_click_on_any_line_reads_on_from_there(tmp_path):
    every = [*LINES, *spoken_texts(read_document(BLOCKS), "hinglish")]
    audio = {text: f"audio/{n}.mp3" for n, text in enumerate(dict.fromkeys(every))}

    clicked = try_page(page_with(audio), CLICKS, tmp_path)

    assert clicked["fromMiddle"] == [True, [LINES[3]], True]
    assert clicked["again"] == [False, []]
    assert clicked["row"] == [LINES[7]]
    assert clicked["marking"] == []
    assert clicked["equation"] == ["x square बराबर है four"]
    assert clicked["toTheEnd"] == LINES[6:]
    assert clicked["pointer"] == "pointer"


PHONE_VOICE = """
  window.speechSynthesis.getVoices = () => [{localService: true, lang: "hi-IN"}];
  window.SpeechSynthesisUtterance = function (text) { this.text = text; };
  window.speechSynthesis.speak = (line) => {
    played.push(line.text);
    setTimeout(() => line.onend(), 5);
  };
  offerVoices();
  result.offered = !reader.hidden;
  const nav = document.querySelector("nav a[href='#p2']");
  if (nav) nav.click();
  press("read");
  result.whole = await finish(COUNT);
"""


def test_without_recordings_the_phone_reads_the_page(tmp_path):
    scenario = PHONE_VOICE.replace("COUNT", str(len(LINES)))

    seen = try_page(page_with({}), scenario, tmp_path)

    assert seen["hidden"] and seen["helpHidden"]
    assert seen["offered"]
    assert seen["whole"] == LINES


def test_a_link_to_a_page_also_moves_the_reading_there(tmp_path):
    pages = [read_document(BLOCKS), read_document(BLOCKS[:1])]

    seen = try_page(
        page_with({}, pages=pages), PHONE_VOICE.replace("COUNT", "3"), tmp_path
    )

    assert seen["whole"] == ["Page 2", "भाग 1", END]


SPEED = """
  const seen = () => [spoken.textContent, spoken.getAttribute("aria-live")];
  hold = true;
  press("faster");
  await wait(150);
  result.whenSilent = seen();
  press("read");
  result.first = player.playbackRate;
  press("faster");
  result.whileReading = [player.playbackRate, take(), ...seen()];
  for (let n = 0; n < 9; n++) press("faster");
  const ends = () => ["slower", "faster"]
    .map((id) => document.getElementById(id).getAttribute("aria-disabled"));
  result.fastest = [player.playbackRate, ...ends()];
  for (let n = 0; n < 9; n++) press("slower");
  result.slowest = [player.playbackRate, ...ends()];
  press("line-next");
  result.nextLine = player.playbackRate;
  result.kept = remembered(SPEED_KEY);
  equations[0].click();
  result.equation = player.playbackRate;
"""


def test_the_speed_changes_at_once_and_stays(tmp_path):
    every = [*LINES, *spoken_texts(read_document(BLOCKS), "hinglish")]
    audio = {text: f"audio/{n}.mp3" for n, text in enumerate(dict.fromkeys(every))}

    seen = try_page(page_with(audio), SPEED, tmp_path)

    assert seen["whenSilent"] == ["Speed 1.25", "assertive"]
    assert seen["first"] == 1.25
    # The line goes on, and a screen reader does not talk over it.
    assert seen["whileReading"] == [1.5, [TITLE], "Speed 1.5", "off"]
    assert seen["fastest"] == [2, "false", "true"]
    assert seen["slowest"] == [0.75, "true", "false"]
    assert (seen["nextLine"], seen["equation"], seen["kept"]) == (0.75, 0.75, "0.75")


PHONE_SPEED = """
  const rates = [];
  window.speechSynthesis.getVoices = () => [{localService: true, lang: "hi-IN"}];
  window.SpeechSynthesisUtterance = function (text) { this.text = text; };
  window.speechSynthesis.speak = (line) => rates.push([line.text, line.rate]);
  offerVoices();
  press("read");
  press("faster");
  result.rates = rates;
"""


def test_the_voice_of_the_phone_starts_the_line_again_at_the_new_speed(tmp_path):
    seen = try_page(page_with({}), PHONE_SPEED, tmp_path)

    assert seen["rates"] == [[TITLE, 1], [TITLE, 1.25]]
