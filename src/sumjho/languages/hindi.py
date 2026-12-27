"""The texts of a page in Hindi. Its three speaking styles are in wording.py."""

from dataclasses import replace

from sumjho.languages.base import ENGLISH_PARTS, Language
from sumjho.languages.hinglish import hinglish_texts

UNREADABLE = "यह समीकरण पढ़ा नहीं जा सका"
CLASSES = {"VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12}
READ_AS = (
    # Two ways in which old Hindi fonts lose a colon.
    (r"करनारू(?=\s)", "करना:"),
    (r"ः(?=\s+\d)|(?<=[ािीेो])ः(?=\s)", ":"),
    (r"['‘]=['’]", "बराबर"),
    # Quotes and square brackets are not heard.
    (r"['‘’\[\]]", ""),
    ("सेमी²", "वर्ग सेंटीमीटर"),
    ("सेमी³", "घन सेंटीमीटर"),
    (r"(?<!\S)सेमी(?=[\s,।])", "सेंटीमीटर"),
    *((rf"कक्षा {roman}(?=\s)", f"कक्षा {n}") for roman, n in CLASSES.items()),
)

HINDI = Language(
    code="hi",
    read_as=READ_AS,
    name="हिंदी",
    styles={"hinglish": "हिंग्लिश", "hindi": "शुद्ध हिंदी", "english": "English"},
    help=(
        "“पूरा पन्ना सुनें या रोकें” बटन: पूरा पन्ना ऊपर से नीचे तक सुनें, लिखी हुई बातें भी और समीकरण भी। वही बटन दोबारा दबाने पर आवाज़ रुकती है, और फिर वहीं से चलती है",
        "“समीकरण खोलें” बटन: अभी सुने हुए समीकरण के अंदर जाएँ",
        "चाहें तो पन्ना स्क्रीन रीडर से हमेशा की तरह भी पढ़ सकते हैं",
        "फ़ोन पर: समीकरण पर टैप करें, या TalkBack में दो बार टैप करें। फिर नीचे के बटन दबाएँ",
        "टैब: अगले समीकरण पर जाएँ",
        "नीचे तीर: समीकरण के अंदर जाएँ, जैसे भिन्न के ऊपर, नीचे, मूल या घात में",
        "ऊपर तीर: बाहर आएँ",
        "दायाँ तीर: अगला हिस्सा",
        "बायाँ तीर: पिछला हिस्सा",
        "स्पेस: फिर से सुनें",
        "B, या फ़ोन पर “क्या बदला” बटन: पिछले समीकरण से सिर्फ़ फ़र्क़ सुनें",
        (
            "एंटर, या फ़ोन पर “सवाल पूछें” बटन: किसी हिस्से के बारे में पूछें, जैसे “दूसरा "
            "denominator बोलो”, “x की power क्या है” या “हर धीरे बोलो”"
        ),
    ),
    page={
        "help title": "कैसे सुनें",
        "styles title": "पन्ना किस भाषा में हो",
        "voices title": "कौन सी आवाज़ बोले",
        "voices note": "कोई बटन चालू न हो, तो आपका स्क्रीन रीडर समीकरण पढ़ता है।",
        "recorded voice": "रिकॉर्ड की हुई आवाज़ में सुनें",
        "own voice": "इसी फ़ोन या कंप्यूटर की आवाज़ में सुनें",
        "no voice": "इस फ़ोन या कंप्यूटर में इस भाषा की अपनी आवाज़ नहीं है।",
        "voice limit": "Sarvam की आवाज़ की तय सीमा पूरी हो गई।",
        "voice failed": "Sarvam की आवाज़ अभी नहीं मिली। पन्ना दोबारा खोलकर फिर कोशिश करें।",
        "whole page": "पूरा पन्ना",
        "read": "पूरा पन्ना सुनें या रोकें",
        "slower": "धीरे",
        "faster": "तेज़",
        "speed": "रफ़्तार",
        "line back": "पिछली लाइन",
        "line next": "अगली लाइन",
        "open equation": "समीकरण खोलें",
        "book page": "पेज नंबर",
        "page end": "यह पन्ना यहाँ ख़त्म हुआ।",
        "translated": "ये शब्द मशीन ने बदले हैं और ग़लत हो सकते हैं। किताब के अपने शब्द “शुद्ध हिंदी” में हैं।",
        "controls": "समीकरण के बटन",
        "go in": "अंदर जाएँ",
        "come out": "बाहर आएँ",
        "back": "पिछला",
        "next": "अगला",
        "again": "फिर सुनें",
        "change": "क्या बदला",
        "ask": "सवाल पूछें",
        "question": "सवाल लिखें, जैसे: denominator फिर से बोलो",
        "send": "पूछें",
        "equation": "समीकरण",
        "page": "पन्ना",
        "pages": "पन्ने",
        "empty page": "इस पन्ने पर कुछ पढ़ा नहीं जा सका।",
        "machine description": "यहाँ एक चित्र है। मशीन ने इसके बारे में यह लिखा है, जो ग़लत हो सकता है:",
        "image": "यहाँ एक चित्र है, जिसका वर्णन नहीं है।",
        "all pages": "Sumjho: सभी पन्ने",
        "our page": "यह पन्ना Sumjho ने लिखा है।",
    },
    messages={
        "nothingInside": "इसके अंदर और कुछ नहीं है",
        "atWhole": "आप पूरे समीकरण पर हैं",
        "lastEquation": "यह आख़िरी समीकरण है",
        "firstEquation": "यह पहला समीकरण है",
        "lastPart": "यह आख़िरी हिस्सा है",
        "firstPart": "यह पहला हिस्सा है",
    },
    asking={
        "unreadable": UNREADABLE,
        "stop": "।",
        "notUnderstood": "समझ नहीं आया। आप पूछ सकते हैं:",
        "noSuchPart": "इस समीकरण में {name} नहीं है।",
        "noSuchPlace": "ऐसा हिस्सा इस समीकरण में नहीं है।",
        "fewer": "इस समीकरण में {name} सिर्फ़ {count} है।",
        "found": "{count} हिस्से मिले।",
        "pickOne": "नंबर बताइए।",
        "noSlowVoice": "यहाँ धीमी आवाज़ नहीं है। स्क्रीन रीडर की रफ़्तार कम करके सुनें।",
        "voiceNote": "माइक सिर्फ़ यह बटन दबाने पर चालू होता है। बीप के बाद बोलें, फिर बटन "
        "दोबारा दबाएँ। आपकी आवाज़ का यह छोटा टुकड़ा शब्द पहचानने के लिए Sarvam कंपनी को जाता "
        "है। हम उसे सहेजते नहीं।",
        "voiceOff": "बोलकर सवाल पूछना यहाँ बंद है। नीचे लिखकर पूछें।",
        "startTalking": "बोलकर पूछें",
        "doneTalking": "बोल लिया, भेजें",
        "wait": "रुकिए, सवाल पहचाना जा रहा है।",
        "heard": "सुना गया:",
        "previousUnreadable": "पिछला समीकरण पढ़ा नहीं जा सका, इसलिए बदलाव नहीं बता सकते।",
        "nothingHeard": "कुछ सुनाई नहीं दिया। बीप के बाद बोलें।",
        "notSent": "सवाल पहचाना नहीं जा सका। फिर कोशिश करें या लिखकर पूछें।",
        "noMicrophone": "माइक नहीं खुला। ब्राउज़र में इजाज़त दें या लिखकर पूछें।",
        "names": {
            "hinglish": {
                "again": "फिर से",
                "slow": "धीरे",
                "numerator": "numerator",
                "denominator": "denominator",
                "above": "ऊपर का हिस्सा",
                "below": "नीचे का हिस्सा",
                "root": "root",
                "power": "power",
                "left": "left side",
                "right": "right side",
                "next": "अगला",
                "back": "पिछला",
                "change": "क्या बदला",
            },
            "hindi": {
                "again": "फिर से",
                "slow": "धीरे",
                "numerator": "अंश",
                "denominator": "हर",
                "above": "ऊपर का हिस्सा",
                "below": "नीचे का हिस्सा",
                "root": "मूल",
                "power": "घात",
                "left": "बायाँ पक्ष",
                "right": "दायाँ पक्ष",
                "next": "अगला",
                "back": "पिछला",
                "change": "क्या बदला",
            },
            "english": ENGLISH_PARTS,
        },
    },
)

HINDI_PAGE = replace(HINDI, style_texts={"hinglish": hinglish_texts(HINDI)})
