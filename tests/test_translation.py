"""The words of a page change with its style, and its equations stay the same."""

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from browser import run_in_browser

from sumjho.audio import audio_name
from sumjho.document import Equation, Prose, read_document
from sumjho.languages import LANGUAGES, STYLE_CODES
from sumjho.reader import ReadingError
from sumjho.reader_page import reader_page, reading_texts, words_to_translate
from sumjho.site import SITE_PAGES, build_site, language_of
from sumjho.translation import (
    can_be_translated,
    cost_in_rupees,
    in_other_words,
    keeps_equations,
    load,
    translate,
    words_of,
)

DATA = Path(__file__).parents[1] / "data" / "translations"
TITLE = "परीक्षा"
SENTENCE = "यदि {1}, तो {2} क्यों?"
BLOCKS = [
    {"layout_tag": "paragraph", "text": "यदि $x^2 = 4$, तो $y = 5$ क्यों? सोचो।"},
    {
        "layout_tag": "table",
        "text": "<table><tr><td>नाम</td><td>7</td></tr></table>",
    },
    {"layout_tag": "footer", "text": "www.a.in 9"},
]
WORDS = {
    "english": {
        TITLE: "Exam",
        SENTENCE: "Why {2} if {1}?",
        "सोचो।": "Think.",
        "नाम": "Name",
    },
    "hinglish": {TITLE: "Test", SENTENCE: "अगर {1} है, तो {2} क्यों?"},
}
X, Y = Equation("x^2 = 4"), Equation("y = 5")


def pages():
    return [read_document(BLOCKS)]


def hindi(words=WORDS):
    page = SimpleNamespace(language="hi")
    return language_of(page, {"hi": words})


def test_only_words_of_the_book_are_sent_and_equations_are_marked():
    assert words_to_translate(TITLE, pages()) == [TITLE, SENTENCE, "सोचो।", "नाम"]


@pytest.mark.parametrize(
    ("printed", "said"),
    [
        ("अगर $x = 2$ हो, तो रुको।", "अगर x बराबर two हो, तो रुको।"),
        (
            "यहाँ $0 \\le r < b$ होगा।",
            "यहाँ zero, r से छोटा या बराबर, और r, b से छोटा होगा।",
        ),
        ("अगर $x = 2$, तो रुको।", "अगर x बराबर है two, तो रुको।"),
        ("$x = 2$ और $y = 3$ हैं।", "x बराबर है two और y बराबर three हैं।"),
        ("$2 = 3$ होता।", None),
    ],
)
def test_a_sentence_with_its_own_verb_does_not_say_it_twice(printed, said):
    blocks = [read_document([{"layout_tag": "paragraph", "text": printed}])]

    heard = reading_texts("क", blocks, "hinglish")[1]

    if said:
        assert heard == said
    else:  # The warning after a wrong equation keeps all its words.
        assert "2 बराबर" not in heard and "बराबर नहीं निकलते" in heard


def test_the_equations_come_back_in_their_places():
    line = (Prose(" यदि "), X, Prose(" तो "), Y)

    assert words_of(line) == "यदि {1} तो {2}"
    assert in_other_words(line, "{2} if {1}.") == (
        Prose(" "),
        Y,
        Prose(" if "),
        X,
        Prose("."),
    )


def test_words_that_look_like_a_mark_are_not_translated():
    assert not can_be_translated((Prose("समुच्चय {1} और "), X))
    assert not can_be_translated((Prose("only English"), X))
    assert can_be_translated((Prose("यदि "), X))


def test_every_line_is_said_in_the_words_of_its_style():
    def said(style):
        return reading_texts(TITLE, pages(), style, hindi())

    assert said("english") == [
        "Exam",
        "Why y is equal to 5 if x squared is equal to 4?",
        "Think.",
        "Name, 7",
        "Page number 9",
        "End of the page.",
    ]
    assert said("hindi")[:2] == [TITLE, "यदि एक्स का वर्ग बराबर 4, तो वाई बराबर 5 क्यों?"]
    # A sentence without a translation keeps the words of the book.
    assert said("hinglish")[:3] == [
        "Test",
        "अगर x square बराबर four है, तो y बराबर है five क्यों?",
        "सोचो।",
    ]


class FakeSarvam:
    def __init__(self, answer):
        self.requests = []
        self.answer = answer
        self.text = self

    def translate(self, **request):
        self.requests.append(request)
        return SimpleNamespace(translated_text=self.answer(request["input"]))


def test_hinglish_is_made_from_english_and_nothing_is_paid_twice(tmp_path):
    file = tmp_path / "words" / "hi.json"
    client = FakeSarvam(lambda text: f"<{text}>")
    styles = ["hinglish", "hindi", "english"]

    for _ in range(2):
        assert translate(client, ["एक {1}", "एक {1}"], "hi-IN", styles, file) == []

    asked = [
        (r["source_language_code"], r["target_language_code"], r["mode"])
        for r in client.requests
    ]
    assert asked == [("hi-IN", "en-IN", "formal"), ("en-IN", "hi-IN", "code-mixed")]
    assert load(file) == {
        "english": {"एक {1}": "<एक {1}>"},
        "hinglish": {"एक {1}": "<<एक {1}>>"},
    }
    assert cost_in_rupees(["एक {1}"], load(file), styles) == 0


def test_a_language_without_hinglish_is_only_put_into_english(tmp_path):
    client = FakeSarvam(lambda text: text)

    translate(client, ["एक"], "mr-IN", ["marathi", "english"], tmp_path / "mr.json")

    assert [request["target_language_code"] for request in client.requests] == ["en-IN"]


@pytest.mark.parametrize("answer", ["one", "one {1} {1}", "one {2}", " "])
def test_a_translation_that_loses_an_equation_is_not_used(answer, tmp_path):
    file = tmp_path / "hi.json"

    lost = translate(
        FakeSarvam(lambda _: answer), ["एक {1}"], "hi-IN", ["hinglish"], file
    )

    assert lost == ["एक {1}"]
    assert load(file) == {}


def test_a_sentence_that_is_too_long_is_not_sent(tmp_path):
    client = FakeSarvam(lambda text: text)

    with pytest.raises(ReadingError):
        translate(client, ["क" * 1001], "hi-IN", ["english"], tmp_path / "hi.json")

    assert client.requests == []


def test_english_lines_are_recorded_by_an_english_voice(tmp_path):
    audio = tmp_path / "audio"
    audio.mkdir()
    page = SITE_PAGES[0]
    words = {"english": WORDS["english"] | {page.title: "Rules"}}
    language = hindi(words)
    for text in reading_texts(page.title, pages(), "english", language):
        assert language.voice_code(text, "english") == "en-IN"
        (audio / audio_name(text, "en-IN")).write_bytes(b"sound")

    build_site(
        {p.name: read_document(BLOCKS) for p in SITE_PAGES},
        audio,
        tmp_path / "out",
        {"hi": words},
    )

    site = (tmp_path / "out" / "p1" / "index.html").read_text(encoding="utf-8")
    links = json.loads(site.partition("const AUDIO = ")[2].partition(";\n")[0])
    assert "Rules" in links and "Think." in links


SCRIPT = """<script>
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const words = () => [...document.querySelectorAll("h1, article p, article td")]
  .filter((element) => !element.closest("#controls")).map((element) =>
  [...element.querySelectorAll(".equation")].reduce(
    (text, one) => text.replace(one.textContent, `[${equations.indexOf(one)}]`),
    element.textContent.replace(controls.textContent, "")));
const look = () => ({
  words: words(),
  lang: document.documentElement.lang,
  wordLang: document.querySelector("article td").closest("[lang]").lang,
  read: document.getElementById("read").textContent,
  help: document.querySelector("#help li").textContent,
  group: reader.getAttribute("aria-label"),
  warned: !document.getElementById("translated").hidden,
  title: document.title,
  message: MESSAGES.lastEquation,
});
async function run() {
  const result = {};
  equations[1].click();
  for (const name of ["english", "hindi", "hinglish", "english"]) {
    styleChoice.value = name;
    styleChoice.dispatchEvent(new Event("change"));
    result[name] = look();
    result[name].next = equations[1].nextElementSibling === controls;
  }
  controls.querySelector("[data-key=ArrowDown]").click();
  await wait(100);
  result.part = spoken.textContent;
  const voices = (...codes) => {
    window.speechSynthesis.getVoices = () => codes.map((lang) => ({localService: true, lang}));
    offerVoices();
    return !reader.hidden;
  };
  result.offered = [voices("en-US"), voices("hi-IN"), voices()];
  return result;
}
run().catch((error) => ({error: String(error.stack)})).then((result) =>
  fetch("/result", {method: "POST", body: JSON.stringify(result)}));
</script>"""


@pytest.fixture(scope="module")
def seen(tmp_path_factory):
    folder = tmp_path_factory.mktemp("translated")
    page = reader_page(TITLE, pages(), language=hindi())
    assert "{{" not in page
    return run_in_browser(
        folder, page.replace("</body>", SCRIPT + "</body>"), folder / "profile"
    )


def test_the_whole_page_changes_with_the_style(seen):
    assert seen["english"]["words"][:5] == [
        "Exam",
        "Why [1] if [0]? Think.",
        "Name",
        "7",
        "www.a.in 9",
    ]
    assert seen["hindi"]["words"][:3] == [TITLE, "यदि [0], तो [1] क्यों? सोचो।", "नाम"]
    assert seen["hinglish"]["words"][:2] == ["Test", "अगर [0] है, तो [1] क्यों? सोचो।"]


def test_our_own_words_change_too(seen):
    english, own = seen["english"], seen["hindi"]
    assert (english["read"], english["group"]) == (
        "Play or stop the whole page",
        "Whole page",
    )
    assert english["help"].startswith("“Play or stop")
    assert english["message"] == "This is the last equation"
    assert english["title"] == "Exam"
    assert (english["lang"], own["lang"]) == ("en", "hi")
    assert english["wordLang"].startswith("en") and own["wordLang"] == "hi"
    assert own["read"] == "पूरा पन्ना सुनें या रोकें"


def test_translated_words_carry_a_warning(seen):
    assert seen["english"]["warned"] and seen["hinglish"]["warned"]
    assert not seen["hindi"]["warned"]


def test_the_open_equation_stays_open_in_every_style(seen):
    assert all(seen[name]["next"] for name in ("english", "hindi", "hinglish"))
    assert seen["part"] == "left side: y"


def test_an_english_voice_is_enough_for_a_page_in_english(seen):
    assert seen["offered"] == [True, False, False]


def test_the_saved_translations_of_the_website_keep_every_equation():
    # A person can correct these files by hand and lose a mark such as {1}.
    files = sorted((Path(__file__).parents[1] / "data" / "translations").glob("*.json"))
    assert [file.stem for file in files] == ["bn", "hi", "mr", "ta", "te"]
    for file in files:
        for words in load(file).values():
            lost = [
                text for text, new in words.items() if not keeps_equations(text, new)
            ]
            assert lost == [], file.name


@pytest.mark.parametrize("code", ["hi", "mr", "bn", "te", "ta"])
def test_the_ready_pages_have_every_sentence_in_every_language(code):
    saved = load(DATA / f"{code}.json")
    language = LANGUAGES[code]

    assert saved.keys() == language.styles.keys() - {language.printed}
    for style, words in saved.items():
        assert words.keys() == saved["english"].keys(), style
        for printed, new in words.items():
            assert keeps_equations(printed, new), (style, printed)
            assert re.findall(r"\d+\.\d+", printed) == re.findall(r"\d+\.\d+", new), new
            voices = {language.voice_code(new, style)}
            assert voices == {f"{STYLE_CODES[style]}-IN"}, (style, new)
