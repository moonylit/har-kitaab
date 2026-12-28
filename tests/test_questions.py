"""Typed questions about the open equation, asked in a real browser."""

import json

import pytest
from browser import run_in_browser

from sumjho.document import read_document
from sumjho.languages.hindi import HINDI_PAGE
from sumjho.reader_page import reader_page, spoken_texts

EQUATIONS = {
    "half": r"x=\frac{1}{2}",
    "quadratic": r"x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}",
    "two fractions": r"\frac{1}{2}+\frac{x}{2}",
    "nested": r"\frac{\frac{a}{b}}{c}",
    "powers": r"\frac{a^2}{b}=x^{\frac{1}{3}}",
    "chain": "a=b=c",
    "mixed": r"2\frac{1}{3}",
    "sum": r"\sum_{i=1}^{n} x_i",
    "choose": "{}^{n}C_{r}",
    "unreadable": r"\nosuchsign x",
    "after unreadable": "x+5=7",
    "next line": "x=7-5",
    "steps": r"x=\frac{8}{2}=4",
    "letters": r"x^3+y^2=\theta^4",
    "x twice": "x^2=x^3+a_1^2",
}
ASKING = HINDI_PAGE.texts("hinglish").asking
AS_WRITTEN = f"{ASKING['as written']} nosuchsign x"
NOT_UNDERSTOOD = ASKING["notUnderstood"]
MOVED = "left side: plus five हटा। right side: minus five जुड़ा"
# The equation, the questions one after the other, and the last answer.
ANSWERS = [
    ("half", ["denominator phir se bolo"], "नीचे: two"),
    ("half", ["Denominator फिर से बोलो।"], "नीचे: two"),
    ("half", ["हर क्या है?"], "नीचे: two"),
    ("half", ["डिनॉमिनेटर बता दो"], "नीचे: two"),
    ("half", ["what is the denominator"], "नीचे: two"),
    ("half", ["neeche kya hai"], "नीचे: two"),
    ("half", ["numerator batao"], "ऊपर: one"),
    ("half", ["अंश बोलो"], "ऊपर: one"),
    ("half", ["upar wala numerator"], "ऊपर: one"),
    ("half", ["left side"], "left side: x"),
    ("half", ["बायाँ पक्ष"], "left side: x"),
    ("half", ["बायां पक्ष"], "left side: x"),
    ("half", ["R.H.S. kya hai"], "right side: one upon two"),
    ("half", ["दाईं तरफ़ क्या है"], "right side: one upon two"),
    ("half", ["phir se"], "x बराबर है one upon two"),
    ("half", ["numerator", "ek baar phir se bolo"], "ऊपर: one"),
    ("half", ["left", "अगला"], "right side: one upon two"),
    ("half", ["right", "pichla"], "left side: x"),
    ("half", ["left", "peeche"], "यह पहला हिस्सा है"),
    ("half", ["root ke andar kya hai"], "इस equation में root नहीं है।"),
    ("half", ["power"], "इस equation में power नहीं है।"),
    ("quadratic", ["root ke andar"], "root के अंदर: b square minus four A c"),
    ("quadratic", ["वर्गमूल में क्या है"], "root के अंदर: b square minus four A c"),
    ("quadratic", ["root", "power"], "power: two"),
    ("quadratic", ["root", "denominator"], "नीचे: two A"),
    (
        "two fractions",
        ["denominator"],
        (
            "2 हिस्से मिले। 1: नीचे: two (one upon two)। "
            "2: नीचे: two (plus x upon two)। नंबर बताइए।"
        ),
    ),
    ("two fractions", ["numerator", "doosra"], "ऊपर: x"),
    ("two fractions", ["numerator", "नंबर 1"], "ऊपर: one"),
    ("two fractions", ["numerator", "२"], "ऊपर: x"),
    ("two fractions", ["numerator", "do", "denominator"], "नीचे: two"),
    (
        "two fractions",
        ["numerator", "9"],
        "2 हिस्से मिले। 1: ऊपर: one। 2: ऊपर: x। नंबर बताइए।",
    ),
    (
        "nested",
        ["denominator"],
        "2 हिस्से मिले। 1: नीचे: b। 2: नीचे: c। नंबर बताइए।",
    ),
    ("nested", ["numerator ka denominator"], "नीचे: b"),
    ("powers", ["left side ki power"], "power: two"),
    ("powers", ["power ka denominator"], "नीचे: three"),
    ("powers", ["denominator of the right side"], "नीचे: three"),
    ("powers", ["root ki power"], "“root ki power” ऐसा हिस्सा इस equation में नहीं है।"),
    (
        "chain",
        ["left side"],
        "3 हिस्से मिले। 1: side one: A। 2: side two: b। 3: side three: c। नंबर बताइए।",
    ),
    ("mixed", ["denominator"], "नीचे: three"),
    ("sum", ["ऊपर क्या है"], "ऊपर की limit: n"),
    ("sum", ["numerator"], "इस equation में numerator नहीं है।"),
    ("choose", ["neeche"], "नीचे: r"),
    ("choose", ["denominator"], "इस equation में denominator नहीं है।"),
    ("letters", ["x ki power"], "power: three"),
    ("letters", ["वाई की पावर क्या है"], "power: two"),
    ("letters", ["what is the power of theta"], "power: four"),
    ("letters", ["θ ki power"], "power: four"),
    ("letters", ["z ki power"], "“z ki power” ऐसा हिस्सा इस equation में नहीं है।"),
    ("letters", ["left", "theta ki power"], "power: four"),
    ("letters", ["left side me x ki power"], "power: three"),
    (
        "letters",
        ["right side me x ki power"],
        "“right side me x ki power” ऐसा हिस्सा इस equation में नहीं है।",
    ),
    (
        "x twice",
        ["x ki power"],
        "2 हिस्से मिले। 1: power: two। 2: power: three। नंबर बताइए।",
    ),
    ("x twice", ["x ki doosri power"], "power: three"),
    ("x twice", ["a ki power"], "power: two"),
    ("two fractions", ["doosra denominator"], "नीचे: two"),
    ("two fractions", ["दूसरा अंश बोलो"], "ऊपर: x"),
    # Counted from the start, wherever the student is.
    ("two fractions", ["doosra numerator", "first numerator"], "ऊपर: one"),
    ("nested", ["pehla denominator"], "नीचे: b"),
    ("nested", ["second denominator"], "नीचे: c"),
    ("half", ["doosra denominator"], "इस equation में denominator सिर्फ़ 1 है।"),
    ("half", ["teesra root"], "इस equation में root नहीं है।"),
    ("unreadable", ["denominator"], AS_WRITTEN),
    ("next line", ["kya badla"], MOVED),
    ("next line", ["पिछली लाइन से क्या बदला?"], MOVED),
    ("next line", ["is line me kya change hua"], MOVED),
    ("next line", ["what changed"], MOVED),
    ("next line", ["left", "left side me kya badla"], MOVED),
    ("next line", ["kya badla", "phir se"], "x बराबर है seven minus five"),
    ("half", ["kya badla"], "यह पहली equation है"),
    ("unreadable", ["kya badla"], ASKING["unreadable"]),
    ("after unreadable", ["kya badla"], ASKING["previousUnreadable"]),
    # In a = b = c the side before is the line before.
    ("steps", ["left", "3", "kya badla"], "eight upon two की जगह four"),
]
REFUSED = [
    "",
    "kal mausam kaisa hai",
    "bata do",
    "2",
    "denominator nahi numerator",
    "x",
    "x ka denominator",
    "x aur y ki power",
    "2x ki power",
    "what is a power",
    "pehle denominator bolo",
    "doosre denominator ki power",
    "pehla doosra denominator",
    "doosra",
    "x me kya badla",
    "denominator 2",
    "root ka index",
    "मूल का घातांक",
    "root ke neeche",
    "bracket ke andar ki power",
    "हर बार",
    "agla denominator",
    "agla pichla",
    "pichli line ka denominator",
    "pichli line se denominator",
    "agle me kya badla",
    "kya nahi badla",
]
SCRIPT = """<script>
window.addEventListener("focus", (event) => {
  if (event.isTrusted) event.stopImmediatePropagation();
}, true);
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const spokenSlowly = [];
let phoneVoices = [];
const realVoices = window.speechSynthesis;
const voicesChanged = () => realVoices.dispatchEvent(new Event("voiceschanged"));
Object.defineProperty(window, "speechSynthesis", {value: {
  cancel() {}, getVoices: () => phoneVoices,
  speak: (line) => spokenSlowly.push([line.text, line.lang, line.rate]),
}});
Object.defineProperty(window, "SpeechSynthesisUtterance", {
  value: function (text) { this.text = text; }});
const typed = async (text) => {
  question.value = text;
  askForm.requestSubmit();
  await wait(80);
  return spoken.textContent;
};
async function run() {
  const result = {answers: [], understood: REFUSED.map(understand)};
  voice.click(); // Off, so the screen reader says each answer.
  for (const [index, questions] of CASES) {
    equations[index].click();
    let answer;
    for (const text of questions) answer = await typed(text);
    result.answers.push(answer);
  }
  equations[0].click();
  result.noVoice = await typed("denominator dheere bolo");
  phoneVoices = [{lang: "hi-IN", localService: false}];
  await typed("phir se dheere");
  result.farAwayVoice = [...spokenSlowly];
  phoneVoices = [{lang: "hi-IN", localService: true}];
  result.slow = await typed("denominator dheere bolo");
  result.slowIsLive = spoken.getAttribute("aria-live");
  await typed("phir se");
  result.spokenSlowly = [...spokenSlowly];
  const rates = [];
  HTMLMediaElement.prototype.play = function () {
    rates.push(this.playbackRate);
    return Promise.resolve();
  };
  voice.click();
  equations[0].click();
  await typed("धीरे बोलो");
  await typed("phir se");
  voice.click();
  result.rates = rates;
  const buttons = () => [voice, phoneVoice].map((button) => button.getAttribute("aria-pressed"));
  const saidOnPhone = async (act) => {
    spokenSlowly.length = 0;
    await act();
    return [...spokenSlowly];
  };
  phoneVoices = [{lang: "hi-IN", localService: false}];
  voicesChanged();
  result.noPhoneVoice = [phoneVoice.hidden, noVoice.hidden];
  phoneVoices = [{lang: "hi-IN", localService: true}];
  voicesChanged();
  result.phoneVoice = [phoneVoice.hidden, noVoice.hidden];
  phoneVoice.click();
  equations[0].click();
  result.onPhone = await saidOnPhone(() => typed("denominator"));
  result.onPhoneIsLive = spoken.getAttribute("aria-live");
  result.phoneLabel = equations[0].getAttribute("aria-label");
  result.changeOnPhone = await saidOnPhone(() => typed("kya badla"));
  voice.click();
  result.onlyRecorded = buttons();
  result.unrecorded = await saidOnPhone(() => typed("root"));
  phoneVoice.click();
  result.onlyPhone = buttons();
  useStyle("english");
  result.noEnglishVoice = [phoneVoice.hidden, buttons()[1]];
  useStyle("hinglish");
  useStyle("hindi");
  equations[0].click();
  result.hindi = [await typed("root"), await typed("denominator"), await typed("kuch bhi")];
  result.kept = question.value;
  openAsk(false);
  controls.hidden = true;
  equations[1].dispatchEvent(new KeyboardEvent("keydown",
    {key: "Enter", bubbles: true, cancelable: true}));
  result.enter = [controls.hidden, askForm.hidden, current === equations[1],
    document.activeElement === question, askOpen.getAttribute("aria-expanded")];
  question.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true}));
  result.escape = [askForm.hidden, document.activeElement === askOpen];
  return result;
}
run().catch((error) => ({error: String(error)})).then((result) =>
  fetch("/result", {method: "POST", body: JSON.stringify(result)}));
</script>"""


@pytest.fixture(scope="module")
def asked(tmp_path_factory):
    names = list(EQUATIONS)
    cases = [[names.index(name), questions] for name, questions, _ in ANSWERS]
    script = SCRIPT.replace("REFUSED", json.dumps(REFUSED)).replace(
        "CASES", json.dumps(cases)
    )
    blocks = read_document(
        [
            {"layout_tag": "formula", "text": f"$${latex}$$"}
            for latex in EQUATIONS.values()
        ]
    )
    audio = {text: "audio/line.mp3" for text in spoken_texts(blocks, "hinglish")}
    page = reader_page("परीक्षा", [blocks], audio).replace("</body>", script + "</body>")
    folder = tmp_path_factory.mktemp("questions")
    return run_in_browser(folder, page, folder / "profile")


@pytest.mark.parametrize("case", range(len(ANSWERS)))
def test_question_is_answered_from_the_equation(asked, case):
    _, questions, answer = ANSWERS[case]

    assert asked["answers"][case] == answer, questions


@pytest.mark.parametrize("case", range(len(REFUSED)))
def test_unclear_question_is_never_guessed(asked, case):
    assert asked["understood"][case] is None, REFUSED[case]


def test_unknown_words_are_repeated_with_what_can_be_asked(asked):
    no_root, denominator, unknown = asked["hindi"]

    assert no_root == "इस समीकरण में मूल नहीं है।"
    assert denominator == "नीचे: 2"
    assert unknown.startswith(f"“kuch bhi” {NOT_UNDERSTOOD} फिर से, धीरे, अंश, हर")
    assert asked["kept"] == "kuch bhi"


def test_slower_uses_the_voice_on_the_phone_and_only_once(asked):
    assert asked["slow"] == "नीचे: two"
    assert asked["slowIsLive"] == "off"
    assert asked["spokenSlowly"] == [["नीचे: two", "hi-IN", 0.6]]


def test_slower_without_a_voice_on_the_phone_says_so(asked):
    assert asked["noVoice"] == f"{ASKING['noSlowVoice']} नीचे: two"
    assert asked["farAwayVoice"] == []


def test_slower_slows_only_one_recorded_line(asked):
    assert asked["rates"] == [1, 0.6, 1]


def test_the_phone_voice_is_offered_only_if_it_is_on_the_phone(asked):
    assert asked["noPhoneVoice"] == [True, False]
    assert asked["phoneVoice"] == [False, True]
    assert asked["noEnglishVoice"] == [True, "false"]


def test_the_phone_voice_says_every_line_instead_of_the_screen_reader(asked):
    assert asked["onPhone"] == [["नीचे: two", "hi-IN", 1]]
    assert asked["onPhoneIsLive"] == "off"
    assert asked["phoneLabel"] == "1"
    assert asked["changeOnPhone"] == [["यह पहली equation है", "hi-IN", 1]]


def test_only_one_voice_is_on_and_the_phone_fills_what_is_not_recorded(asked):
    assert asked["onlyRecorded"] == ["true", "false"]
    assert asked["unrecorded"] == [["इस equation में root नहीं है।", "hi-IN", 1]]
    assert asked["onlyPhone"] == ["false", "true"]


def test_question_box_opens_with_enter_and_closes_with_escape(asked):
    assert asked["enter"] == [False, False, True, True, "true"]
    assert asked["escape"] == [True, True]


@pytest.mark.parametrize("style", ["hinglish", "hindi", "english"])
def test_every_kind_of_question_has_a_name_in_each_style(style):
    assert ASKING["names"][style].keys() == ASKING["names"]["hinglish"].keys()
