"""The texts of a Hindi page while Hinglish is chosen, in the words used in class."""

from sumjho.languages.base import Language
from sumjho.languages.english import Texts

# Only what differs from Hindi.
PAGE = {
    "voices note": "कोई बटन चालू न हो, तो आपका स्क्रीन रीडर equation पढ़ता है।",
    "open equation": "Equation खोलें",
    "controls": "Equation के बटन",
    "equation": "equation",
}
MESSAGES = {
    "atWhole": "आप पूरी equation पर हैं",
    "lastEquation": "यह आख़िरी equation है",
    "firstEquation": "यह पहली equation है",
}
ASKING = {
    "unreadable": "यह equation पढ़ी नहीं जा सकी",
    "as written": "यह हिस्सा ठीक से समझ नहीं आया, जैसा लिखा है वैसा:",
    "not equal": "ध्यान दें, इसके दोनों sides बराबर नहीं निकलते। किताब से मिला लें।",
    "perhaps": "शायद किताब में यह है:",
    "noSuchPart": "इस equation में {name} नहीं है।",
    "noSuchPlace": "ऐसा हिस्सा इस equation में नहीं है।",
    "fewer": "इस equation में {name} सिर्फ़ {count} है।",
    "previousUnreadable": "पिछली equation पढ़ी नहीं जा सकी, इसलिए क्या बदला, यह नहीं बता सकते।",
}
HELP = (
    "“पूरा पन्ना सुनें या रोकें” बटन: पूरा पन्ना ऊपर से नीचे तक सुनें, लिखी हुई बातें भी और equations भी। वही बटन दोबारा दबाने पर आवाज़ रुकती है, और फिर वहीं से चलती है",
    "किसी भी line पर click या tap करें: पढ़ना वहीं से शुरू होता है। उसी line पर दोबारा करने से रुकता है",
    "“Equation खोलें” बटन: अभी सुनी हुई equation के अंदर जाएँ",
    "चाहें तो पन्ना स्क्रीन रीडर से हमेशा की तरह भी पढ़ सकते हैं",
    "फ़ोन पर: equation पर टैप करें, या TalkBack में दो बार टैप करें। फिर नीचे के बटन दबाएँ",
    "टैब: अगली equation पर जाएँ",
    "नीचे तीर: equation के अंदर जाएँ, जैसे fraction के ऊपर, नीचे, root या power में",
    "ऊपर तीर: बाहर आएँ",
    "दायाँ तीर: अगला हिस्सा",
    "बायाँ तीर: पिछला हिस्सा",
    "स्पेस: फिर से सुनें",
    "B, या फ़ोन पर “क्या बदला” बटन: पिछली equation से सिर्फ़ फ़र्क़ सुनें",
    "एंटर, या फ़ोन पर “सवाल पूछें” बटन: किसी हिस्से के बारे में पूछें, जैसे “दूसरा denominator बोलो”, “x की power क्या है” या “denominator धीरे बोलो”",
)


def hinglish_texts(hindi: Language) -> Texts:
    return Texts(
        help=HELP,
        page=hindi.page | PAGE,
        messages=hindi.messages | MESSAGES,
        asking=hindi.asking | ASKING,
    )
