"""Everyday questions, with the endings that Marathi, Bengali, Telugu and Tamil words get."""

import json

import pytest
from browser import run_in_browser

from sumjho.document import read_document
from sumjho.reader_page import reader_page

# The parts that are asked for, from the inside out or the other way round.
ASKED = {
    "marathi": {
        "अंशात काय आहे": "numerator",
        "अंशामध्ये काय आहे": "numerator",
        "छेदामध्ये काय आहे": "denominator",
        "छेदाला काय म्हणतात": "denominator",
        "वर्गमूळाच्या आत काय आहे": "root",
        "वर्गमुळामध्ये काय आहे": "root",
        "denominatorमध्ये काय आहे": "denominator",
        "घातामध्ये काय आहे": "power",
        "xचा घात": "power x",
        "एक्सचा घात काय आहे": "power x",
        "डाव्या बाजूच्या छेदात काय आहे": "denominator left",
        "वरच्या भागात काय आहे": "above",
        "अंशाच्या खाली काय आहे": "denominator",
        "numeratorच्या खाली काय आहे": "denominator",
        "छेदाच्या वर काय आहे": "numerator",
        "मागच्या ओळीत काय बदलले": "change",
        "मागच्या ओळीपेक्षा काय बदलले": "change",
        "अंशाच्या वर काय आहे": None,
        "मुळाच्या खाली काय आहे": None,
        "वर्गमुळाच्या खाली काय आहे": None,
        "मुळाचा घातांक": None,
        "कंसातला घात": None,
        "पुढच्या ओळीत काय आहे": None,
        "छेद सोडून सांगा": None,
        "समीकरणाची मुळे कोणती": None,
    },
    "bengali": {
        "লবে কী আছে": "numerator",
        "লবটিতে কী আছে": "numerator",
        "হরটা কী": "denominator",
        "বর্গমূলে কী আছে": "root",
        "বর্গমূলের ভিতরে কী আছে": "root",
        "numeratorে কী আছে": "numerator",
        "ঘাতটা কত": "power",
        "xএর ঘাত": "power x",
        "এক্সের ঘাত কত": "power x",
        "বাঁদিকের হরে কী আছে": "denominator left",
        "উপরেরটা বলো": "above",
        "লবের নিচে কী আছে": "denominator",
        "হরের উপরে কী আছে": "numerator",
        "আগের লাইনের থেকে কী বদলেছে": "change",
        "লবের উপরে কী আছে": None,
        "মূলের নিচে কী আছে": None,
        "বর্গমূলের নিচে কী আছে": None,
        "বর্গমূলের সূচক": None,
        "বন্ধনীতে ঘাত কত": None,
        "পরের লাইনে কী আছে": None,
        "হর ছাড়া বলো": None,
    },
    "telugu": {
        "లవంలో ఏముంది": "numerator",
        "లవానికి ఏమిటి": "numerator",
        "హారము ఏమిటి": "denominator",
        "హారంలోని సంఖ్య": "denominator",
        "వర్గమూలంలో ఏముంది": "root",
        "వర్గమూలం లోపల ఏముంది": "root",
        "denominatorలో ఏముంది": "denominator",
        "ఘాతాంకంలో ఏముంది": "power",
        "xయొక్క ఘాతం": "power x",
        "ఎడమవైపున హారంలో ఏముంది": "denominator left",
        "పై భాగంలో ఏముంది": "above",
        "కింది భాగంలో ఏముంది": "below",
        "లవం కింద ఏముంది": "denominator",
        "హారం పైన ఏముంది": "numerator",
        "ముందటి పంక్తితో ఏమి మారింది": "change",
        "హారం కింద ఏముంది": None,
        "వర్గమూలం కింద ఏముంది": None,
        "వర్గమూల సూచికలో ఏముంది": None,
        "బ్రాకెట్‌లో ఘాతం": None,
        "తర్వాతి పంక్తిలో ఏముంది": None,
        "హారం కాకుండా చెప్పు": None,
    },
    "tamil": {
        "தொகுதியில் என்ன இருக்கிறது": "numerator",
        "தொகுதி எண்ணில் என்ன": "numerator",
        "தொகுதியைச் சொல்": "numerator",
        "பகுதி எண்ணில் என்ன இருக்கிறது": "denominator",
        "பகுதி எண்ணைச் சொல்": "denominator",
        "விகுதியில் என்ன": "denominator",
        "வர்க்கமூலத்தின் உள்ளே என்ன": "root",
        "வர்க்கமூலத்தில் என்ன": "root",
        "வர்க்கமூலத்துக்குள் என்ன": "root",
        "denominatorஇல் என்ன": "denominator",
        "அடுக்கில் என்ன": "power",
        "xஇன் அடுக்கு": "power x",
        "எக்ஸின் அடுக்கு": "power x",
        "இடது பக்கத்தின் பகுதி எண்ணில் என்ன": "denominator left",
        "மேல் பகுதியில் என்ன": "above",
        "கீழ்ப் பகுதியில் என்ன": "below",
        "தொகுதியின் கீழே என்ன": "denominator",
        "தொகுதிக்குக் கீழே என்ன": "denominator",
        "பகுதி எண்ணுக்கு மேலே என்ன": "numerator",
        "முந்தைய வரியில் என்ன மாறியது": "change",
        "மெதுவாகச் சொல்": "slow",
        "தொகுதிக்கு மேலே என்ன": None,
        "வர்க்கமூலத்தின் கீழே என்ன": None,
        "மூல எண்ணில் என்ன": None,
        "அடைப்புக்குள் உள்ள அடுக்கு": None,
        "அடுத்த வரியில் என்ன": None,
        "பகுதியில் என்ன": None,
        "பி அடுக்கு": None,
        "பகுதி எண் தவிர": None,
    },
    "hinglish": {
        "numerator ke neeche kya hai": "denominator",
        "हर के ऊपर क्या है": "numerator",
        "under the numerator": "denominator",
        "under the root": "root",
        "square root ke andar": "root",
        "square root ke neeche": None,
        "denominator ke neeche": None,
    },
}
CASES = [(style, text) for style, texts in ASKED.items() for text in texts]
SCRIPT = """<script>
const result = CASES.map(([name, text]) => {
  useStyle(name);
  const asked = understand(text);
  if (!asked) return null;
  const { parts, slow, change, letter, move } = asked;
  return [...parts.sort(), letter, slow && "slow", change && "change", move].filter(Boolean).join(" ");
});
fetch("/result", {method: "POST", body: JSON.stringify(result)});
</script>"""


@pytest.fixture(scope="module")
def understood(tmp_path_factory):
    folder = tmp_path_factory.mktemp("endings")
    blocks = read_document([{"layout_tag": "formula", "text": "$$x=2$$"}])
    script = SCRIPT.replace("CASES", json.dumps(CASES, ensure_ascii=False))
    page = reader_page("x", [blocks]).replace("</body>", script + "</body>")
    return run_in_browser(folder, page, folder / "profile")


@pytest.mark.parametrize("case", range(len(CASES)))
def test_a_question_with_an_ending_asks_for_the_right_part_or_nothing(understood, case):
    style, text = CASES[case]

    assert understood[case] == ASKED[style][text], text
