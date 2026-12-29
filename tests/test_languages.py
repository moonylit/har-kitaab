"""Every language has every text, sounds right by its own rules and answers questions."""

import json
import re
import string
from dataclasses import fields

import pytest
from browser import run_in_browser

from sumjho.changes import what_changed
from sumjho.document import read_document
from sumjho.equation import parse
from sumjho.languages import APP_TEXTS, LANGUAGES, STYLE_CODES, UNCHECKED, WORDINGS
from sumjho.languages.base import ENGLISH_PARTS
from sumjho.reader_page import reader_page, spoken_texts
from sumjho.speech import speak
from sumjho.wording import HINDI

HINDI_PAGE = LANGUAGES["hi"]
NEW = {code: language for code, language in LANGUAGES.items() if code != "hi"}
SCRIPTS = {
    "en": "",
    "mr": "\u0900-\u097f",
    "bn": "\u0980-\u09ff\u0964",
    "te": "\u0c00-\u0c7f",
    "ta": "\u0b80-\u0bff",
}


def slots(text):
    return sorted(name for _, name, _, _ in string.Formatter().parse(text) if name)


@pytest.mark.parametrize("code", NEW)
def test_english_has_every_text_with_the_same_slots(code):
    english = NEW[code].texts("english")

    assert len(english.help) == len(HINDI_PAGE.help)
    for kind in ("page", "messages", "asking"):
        ours, hindi = getattr(english, kind), getattr(HINDI_PAGE, kind)
        assert ours.keys() == hindi.keys()
        for name, text in ours.items():
            assert name == "names" or slots(text) == slots(hindi[name]), name


def test_a_page_in_hinglish_says_equation_and_not_samikaran():
    texts = HINDI_PAGE.texts("hinglish")
    ours = [*texts.help, *texts.page.values(), *texts.messages.values()]
    ours += [text for text in texts.asking.values() if isinstance(text, str)]

    assert [text for text in ours if "समीकरण" in text] == []
    assert len(texts.help) == len(HINDI_PAGE.help)
    for kind in ("page", "messages", "asking"):
        hinglish, hindi = getattr(texts, kind), getattr(HINDI_PAGE, kind)
        assert hinglish.keys() == hindi.keys()
        for name, text in hinglish.items():
            assert name == "names" or slots(text) == slots(hindi[name]), name


@pytest.mark.parametrize(
    ("style", "said"),
    [
        ("hinglish", "साइन थीटा बराबर है perpendicular upon hypotenuse"),
        ("hindi", "साइन थीटा बराबर लम्ब बटा कर्ण"),
        ("english", "sine theta is equal to perpendicular over hypotenuse"),
    ],
)
def test_the_sides_of_a_triangle_are_said_in_the_words_of_the_style(style, said):
    ratio = parse(r"\sin\theta=\frac{\text{लम्ब}}{\text{कर्ण}}")

    assert speak(ratio, style) == said


@pytest.mark.parametrize("code", NEW)
def test_a_page_has_every_text_with_the_same_slots(code):
    language = NEW[code]

    assert len(language.help) == len(HINDI_PAGE.help)
    for kind in ("page", "messages", "asking"):
        ours, hindi = getattr(language, kind), getattr(HINDI_PAGE, kind)
        assert ours.keys() == hindi.keys()
        for name, text in ours.items():
            assert name == "names" or slots(text) == slots(hindi[name]), name
    assert language.printed in language.asking["names"]
    for names in language.asking["names"].values():
        assert names.keys() == ENGLISH_PARTS.keys()


@pytest.mark.parametrize("style", WORDINGS)
def test_every_wording_fills_the_same_slots(style):
    for field in fields(HINDI):
        hindi, ours = getattr(HINDI, field.name), getattr(WORDINGS[style], field.name)
        if field.name == "comparisons" or isinstance(hindi, bool):
            continue
        pairs = [(hindi, ours)] if isinstance(hindi, str) else []
        if isinstance(hindi, dict) and field.name != "letters":
            pairs = [(hindi[name], ours[name]) for name in hindi]
        for theirs, text in pairs:
            assert slots(text) == slots(theirs), (field.name, text)


@pytest.mark.parametrize("code", NEW)
def test_only_the_script_of_the_language_is_used(code):
    """A letter of another script would be silent, or spelled out, in this voice."""
    language, words = NEW[code], WORDINGS[NEW[code].printed]
    texts = [*language.help, *language.page.values(), *language.messages.values()]
    texts += [text for text in language.asking.values() if isinstance(text, str)]
    texts += [*words.names.values(), *words.texts.values(), *words.forms.values()]
    texts += [*words.steps.values(), *words.graph.values()]
    texts += [*language.words.ask.values(), *language.words.orders]
    foreign = re.compile(rf"[^\x00-\x7f“”\u200c\u200d{SCRIPTS[code]}]")

    assert [text for text in texts if foreign.search(text)] == []


@pytest.mark.parametrize(
    ("style", "fraction", "root", "square"),
    [
        (
            "marathi",
            "एक्स अधिक 1 छेद 2",
            "वर्गमूळ सुरू, बी चा वर्ग उणे 4 ए सी, वर्गमूळ संपले",
            "कंस सुरू, एक्स अधिक 1, कंस संपला, संपूर्ण चा वर्ग",
        ),
        (
            "bengali",
            "এক্স প্লাস 1 বাই 2",
            "বর্গমূল শুরু, বি এর বর্গ মাইনাস 4 এ সি, বর্গমূল শেষ",
            "বন্ধনী শুরু, এক্স প্লাস 1, বন্ধনী শেষ, পুরো রাশি এর বর্গ",
        ),
        (
            "telugu",
            "ఎక్స్ ప్లస్ 1 బై 2",
            "వర్గమూలం ప్రారంభం, బి వర్గం మైనస్ 4 ఎ సి, వర్గమూలం ముగింపు",
            "బ్రాకెట్ ప్రారంభం, ఎక్స్ ప్లస్ 1, బ్రాకెట్ ముగింపు, మొత్తం వర్గం",
        ),
        (
            "tamil",
            "x கூட்டல் 1 கீழ் 2",
            "வர்க்கமூலம் தொடக்கம், b வர்க்கம் கழித்தல் 4 A c, வர்க்கமூலம் முடிவு",
            "அடைப்பு தொடக்கம், x கூட்டல் 1, அடைப்பு முடிவு, முழுவதன் வர்க்கம்",
        ),
    ],
)
def test_equations_are_spoken_in_the_language(style, fraction, root, square):
    assert speak(parse(r"x+\frac{1}{2}"), style) == fraction
    assert speak(parse(r"\sqrt{b^2-4ac}"), style) == root
    assert speak(parse("(x+1)^2"), style) == square


# The first equation is x = y³/2 and the second one is √(z+1) = 5.
QUESTIONS = {
    "mr": [
        ("छेद पुन्हा सांगा", "खाली: 2"),
        ("x चा घात", "या समीकरणात"),
        ("y चा घात", "घात: 3"),
        ("डावी बाजू", "डावी बाजू: एक्स"),
        ("मुळात काय आहे", "मुळाच्या आत: झेड अधिक 1"),
        ("काय बदलले", "पूर्ण ओळ बदलली"),
        ("छेद नको", "“छेद नको” समजले नाही"),
    ],
    "bn": [
        ("হর আবার বলো", "নিচে: 2"),
        ("এক্স এর ঘাত", "এমন অংশ"),
        ("y এর ঘাত", "ঘাত: 3"),
        ("বাঁ দিক", "বাঁ দিক: এক্স"),
        ("মূলের ভিতরে কী আছে", "মূলের ভিতরে: জেড প্লাস 1"),
        ("কী বদলেছে", "পুরো লাইন বদলেছে"),
        ("হর নয়", "“হর নয়” বোঝা যায়নি"),
    ],
    "en": [
        ("say the denominator again", "bottom: 2"),
        ("x ki power", "no such part"),
        ("what is the power of y", "power: 3"),
        ("left side", "left side: x"),
        ("what is inside the root", "z plus 1"),
        ("kya badla", "the whole line"),
        (
            "not the denominator",
            "“not the denominator” was not understood",
        ),
    ],
    "te": [
        ("హారం మళ్ళీ చెప్పు", "కింద: 2"),
        ("ఎక్స్ ఘాతం", "అలాంటి భాగం"),
        ("y ఘాతం", "ఘాతం: 3"),
        ("ఎడమ వైపు", "ఎడమ వైపు: ఎక్స్"),
        ("మూలం లోపల ఏముంది", "మూలం లోపల: జెడ్ ప్లస్ 1"),
        ("ఏమి మారింది", "పంక్తి మొత్తం మారింది"),
        ("హారం వద్దు", "“హారం వద్దు” అర్థం కాలేదు"),
    ],
    "ta": [
        ("பகுதி எண் மீண்டும் சொல்", "கீழே: 2"),
        ("x அடுக்கு", "அப்படி ஒரு பகுதி"),
        ("y அடுக்கு", "அடுக்கு: 3"),
        ("இடப்பக்கம்", "இடப்பக்கம்: x"),
        ("மூலத்தின் உள்ளே என்ன", "மூலத்தின் உள்ளே: z கூட்டல் 1"),
        ("என்ன மாறியது", "முழு வரியும் மாறியது"),
        ("பகுதி எண் வேண்டாம்", "“பகுதி எண் வேண்டாம்” புரியவில்லை"),
    ],
}
# Which equation each question above is about.
ABOUT = [0, 0, 0, 0, 1, 1, 0]
SCRIPT = """<script>
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
async function run() {
  const answers = [];
  useStyle("STYLE");
  for (const [index, text] of CASES) {
    equations[index].click();
    question.value = text;
    askForm.requestSubmit();
    await wait(80);
    answers.push(spoken.textContent);
  }
  const lang = [spoken.lang, equations[0].lang];
  const helpTitle = () => document.getElementById("help-title").textContent;
  const title = helpTitle();
  useStyle("english");
  equations[0].click();
  await wait(80);
  return {answers, lang, english: [spoken.textContent, spoken.lang],
    title, englishTitle: helpTitle(),
    styles: [...styleChoice.options].map((option) => option.textContent)};
}
run().catch((error) => ({error: String(error)})).then((result) =>
  fetch("/result", {method: "POST", body: JSON.stringify(result)}));
</script>"""


@pytest.mark.parametrize("code", NEW)
def test_a_page_answers_questions_in_its_language(code, tmp_path):
    language = NEW[code]
    texts = [r"$$x=\frac{y^3}{2}$$", r"$$\sqrt{z+1}=5$$"]
    blocks = read_document([{"layout_tag": "formula", "text": t} for t in texts])
    asked = [text for text, _ in QUESTIONS[code]]
    script = SCRIPT.replace(
        "CASES", json.dumps(list(zip(ABOUT, asked, strict=True)), ensure_ascii=False)
    ).replace("STYLE", language.printed)
    page = reader_page("x", [blocks], language=language)
    assert "{{" not in page

    seen = run_in_browser(
        tmp_path, page.replace("</body>", script + "</body>"), tmp_path / "profile"
    )

    for answer, (text, start) in zip(seen["answers"], QUESTIONS[code], strict=True):
        assert start in answer, text
    first = "en-IN" if code == "en" else code
    assert seen["lang"] == [first, first]
    said, spoken_in = seen["english"]
    assert (said, spoken_in) == ("x is equal to y cubed over 2", "en-IN")
    assert seen["title"] == language.page["help title"]
    assert seen["englishTitle"] == "How to listen"
    assert seen["styles"] == list(language.styles.values())


@pytest.mark.parametrize("code", LANGUAGES)
def test_every_book_can_be_heard_in_every_language(code):
    language = LANGUAGES[code]
    texts = [r"$$x=\frac{y^3}{2}$$", r"$$x=3$$"]
    blocks = read_document([{"layout_tag": "formula", "text": t} for t in texts])

    page = reader_page("x", [blocks], language=language)

    assert set(language.styles) == set(WORDINGS)
    for style, name in language.styles.items():
        assert f'<option value="{style}" lang="{STYLE_CODES[style]}">{name}<' in page
        said = spoken_texts(blocks, style, language)
        assert speak(parse(r"x=\frac{y^3}{2}"), style) in said
        voice = f"{STYLE_CODES[style]}-IN"
        assert {language.voice_code(text, style) for text in said} == {voice}


def test_a_voice_never_gets_the_letters_of_another_language():
    marathi = LANGUAGES["mr"]

    assert marathi.voice_code("x", "tamil") == "ta-IN"
    assert marathi.voice_code("उदाहरण", "tamil") == "mr-IN"
    assert marathi.voice_code("उदाहरण", "hindi") == "hi-IN"
    assert marathi.voice_code("உதாரணம்", "english") == "ta-IN"
    # The full stop of Hindi is also that of Bengali.
    assert marathi.voice_code("শেষ।", "bengali") == "bn-IN"
    assert marathi.voice_code("The end।", "english") == "en-IN"


SWITCH = """<script>
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const choose = (name) => {
  styleChoice.value = name;
  styleChoice.dispatchEvent(new Event("change"));
};
async function run() {
  const result = {};
  for (const name of Object.keys(CODES)) {
    choose(name);
    equations[0].click();
    await wait(80);
    const part = spoken.textContent;
    controls.querySelector("[data-key=ArrowDown]").click();
    await wait(80);
    const inside = spoken.textContent;
    question.value = ASKING.names[name].denominator;
    askForm.requestSubmit();
    await wait(80);
    result[name] = {
      page: document.documentElement.lang, title: document.querySelector("h1 span").lang,
      equation: [equations[0].lang, part], inside, asked: spoken.textContent, askAt: askAt(),
      help: document.querySelector("#help li").textContent,
      warned: !document.querySelector("[data-ui='words not checked']").hidden,
      own: languageOf(textIn(lines[1].said)), note: document.getElementById("untranslated").textContent,
      change: CHANGES[0][name],
    };
  }
  return result;
}
run().catch((error) => ({error: String(error.stack)})).then((result) =>
  fetch("/result", {method: "POST", body: JSON.stringify(result)}));
</script>"""


@pytest.mark.parametrize("code", ["hi", "en", "ta"])
def test_the_page_changes_completely_with_every_language(code, tmp_path):
    language = LANGUAGES[code]
    words = {"hi": "यह देखो।", "en": "Look at this.", "ta": "இதைப் பாருங்கள்."}[code]
    blocks = read_document(
        [
            {"layout_tag": "paragraph", "text": words},
            {"layout_tag": "formula", "text": r"$$x=\frac{y^3}{2}$$"},
            {"layout_tag": "formula", "text": r"$$x=\frac{y^3}{4}$$"},
        ]
    )
    page = reader_page("Title", [blocks], language=language, ask_at="/question")

    seen = run_in_browser(
        tmp_path, page.replace("</body>", SWITCH + "</body>"), tmp_path / "profile"
    )

    for style, now in seen.items():
        spoken_in = "en-IN" if style == "english" else STYLE_CODES[style]
        assert now["page"] == STYLE_CODES[style]
        assert now["equation"] == [spoken_in, speak(parse(r"x=\frac{y^3}{2}"), style)]
        assert now["inside"].endswith(speak(parse("x"), style))
        assert now["asked"].endswith(speak(parse("2"), style))
        assert now["change"] == what_changed(
            parse(r"x=\frac{y^3}{2}"), parse(r"x=\frac{y^3}{4}"), style
        )
        address = "" if STYLE_CODES[style] == "hi" else f"/{STYLE_CODES[style]}"
        assert now["askAt"] == f"/question{address}"
        assert now["help"] == language.texts(style).help[0]
        assert now["warned"] == (style in UNCHECKED)
        # A sentence that is not translated keeps the voice of the book, and the page says so.
        is_own = style == language.printed
        assert now["own"] == ("en-IN" if code == "en" else code)
        assert now["note"] == ("" if is_own else APP_TEXTS[style]["sentences stay"])
