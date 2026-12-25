"""The words of the three speaking styles. The grammar around them is in speech.py."""

from dataclasses import dataclass

HINDI_LETTERS = {
    "a": "ए",
    "b": "बी",
    "c": "सी",
    "d": "डी",
    "e": "ई",
    "f": "एफ़",
    "g": "जी",
    "h": "एच",
    "i": "आई",
    "j": "जे",
    "k": "के",
    "l": "एल",
    "m": "एम",
    "n": "एन",
    "o": "ओ",
    "p": "पी",
    "q": "क्यू",
    "r": "आर",
    "s": "एस",
    "t": "टी",
    "u": "यू",
    "v": "वी",
    "w": "डब्ल्यू",
    "x": "एक्स",
    "y": "वाई",
    "z": "ज़ेड",
}
# A small "a" on its own can be read as the article "uh", so it is written "A".
ENGLISH_LETTERS = {
    **{letter: letter for letter in HINDI_LETTERS},
    **{letter.upper(): letter.upper() for letter in HINDI_LETTERS},
    "a": "A",
}

HINDI_NAMES = {
    "alpha": "अल्फ़ा",
    "beta": "बीटा",
    "gamma": "गामा",
    "delta": "डेल्टा",
    "theta": "थीटा",
    "phi": "फ़ाई",
    "lambda": "लैम्डा",
    "pi": "पाई",
    "triangle": "त्रिभुज",
    "angle": "कोण",
    "circ": "डिग्री",
    "sin": "साइन",
    "cos": "कॉस",
    "tan": "टैन",
    "cosec": "कोसेक",
    "sec": "सेक",
    "cot": "कॉट",
    "+": "धन",
    "-": "ऋण",
    ".": "गुणा",
    "cdot": "गुणा",
    "times": "गुणा",
    "div": "भाग",
    "pm": "धन या ऋण",
    "=": "बराबर",
    "ne": "बराबर नहीं",
    "sim": "समरूप",
}
# Greek letters and sin, cos ... stay in Hindi script, so a Hindi voice says them right.
HINGLISH_NAMES = HINDI_NAMES | {
    "triangle": "triangle",
    "angle": "angle",
    "circ": "degree",
    "+": "plus",
    "-": "minus",
    ".": "into",
    "cdot": "into",
    "times": "into",
    "div": "divided by",
    "pm": "plus minus",
    "=": "बराबर है",
    "ne": "not equal to",
    "sim": "similar to",
}
# The other two styles have no words for these yet.
ONLY_HINGLISH_NAMES = {
    "cong": "congruent to",
    "parallel": "parallel to",
    "perp": "perpendicular to",
    "therefore": "इसलिए",
    "because": "क्योंकि",
}
ENGLISH_NAMES = HINGLISH_NAMES | {
    "alpha": "alpha",
    "beta": "beta",
    "gamma": "gamma",
    "delta": "delta",
    "theta": "theta",
    "phi": "phi",
    "lambda": "lambda",
    "pi": "pi",
    "circ": "degrees",
    "sin": "sine",
    "cos": "cosine",
    "tan": "tangent",
    "cosec": "cosecant",
    "sec": "secant",
    "cot": "cotangent",
    ".": "times",
    "cdot": "times",
    "times": "times",
    "pm": "plus or minus",
    "=": "is equal to",
    "ne": "is not equal to",
    "sim": "is similar to",
}
ENGLISH_COMPARISONS = {
    "<": "{left} is less than {right}",
    ">": "{left} is greater than {right}",
    "le": "{left} is less than or equal to {right}",
    "ge": "{left} is greater than or equal to {right}",
}


@dataclass(frozen=True)
class Wording:
    letters: dict[str, str]
    names: dict[str, str]
    capital: str
    point: str
    numbers_in_words: bool
    comparisons: dict[str, str]
    joined: str
    brackets: dict[str, str]
    bracket: str
    function_of: str
    short_fraction: str
    fraction: str
    roots: dict[str, str]
    other_root: str
    short_root: str
    root: str
    sub: str
    bare_sub_numbers: bool
    sub_end: str
    function_square: str
    whole: str
    whole_square: str
    powers: dict[str, str]
    power: str
    power_end: str
    places: dict[str, str]


HINDI = Wording(
    letters=HINDI_LETTERS,
    names=HINDI_NAMES,
    capital="बड़ा",
    point="दशमलव",
    numbers_in_words=False,
    comparisons={
        "<": "{left}, {right} से छोटा",
        ">": "{left}, {right} से बड़ा",
        "le": "{left}, {right} से छोटा या बराबर",
        "ge": "{left}, {right} से बड़ा या बराबर",
    },
    joined=", और ",
    brackets={"(": "कोष्ठक", "[": "बड़ा कोष्ठक"},
    bracket="{name} शुरू, {body}, {name} खत्म,",
    function_of="कोष्ठक में {body},",
    short_fraction="{top} बटा {bottom}",
    fraction="भिन्न शुरू, ऊपर {top}, नीचे {bottom}, भिन्न खत्म,",
    roots={"2": "वर्गमूल", "3": "घनमूल"},
    other_root="मूल जिसका घातांक {index}",
    short_root="{name} {body}",
    root="{name} शुरू, {body}, {name} खत्म,",
    sub="पादांक {sub}",
    bare_sub_numbers=False,
    sub_end=", पादांक खत्म,",
    function_square="वर्ग",
    whole="पूरे",
    whole_square="पूरे",
    powers={"2": "का वर्ग", "3": "का घन"},
    power="की घात {power}",
    power_end=", घात खत्म,",
    places={
        "left": "बायाँ पक्ष",
        "right": "दायाँ पक्ष",
        "side": "पक्ष",
        "top": "ऊपर",
        "bottom": "नीचे",
        "in root": "मूल के अंदर",
        "index": "मूल का घातांक",
        "in bracket": "कोष्ठक के अंदर",
        "base": "आधार",
        "sub": "पादांक",
        "power": "घात",
    },
)
HINGLISH = Wording(
    letters=ENGLISH_LETTERS,
    names=HINGLISH_NAMES | ONLY_HINGLISH_NAMES,
    capital="capital",
    point="point",
    # A Hindi voice would read the digit 0 as शून्य, not as zero.
    numbers_in_words=True,
    comparisons={sign: f"{said} है" for sign, said in HINDI.comparisons.items()},
    joined=", और ",
    # Not "square bracket", which sounds like a power after x.
    brackets={"(": "bracket", "[": "big bracket"},
    bracket="{name} शुरू, {body}, {name} खत्म,",
    function_of="of {body},",
    short_fraction="{top} upon {bottom}",
    fraction="fraction शुरू, {top}, upon, {bottom}, fraction खत्म,",
    roots={"2": "root", "3": "cube root"},
    other_root="index {index} का root",
    short_root="{name} {body}",
    root="{name} शुरू, {body}, {name} खत्म,",
    sub="sub {sub}",
    # "A one" for a₁, but not "A n" for aₙ, which would also be a times n.
    bare_sub_numbers=True,
    sub_end=", sub खत्म,",
    function_square="square",
    whole="whole",
    whole_square="का whole",
    powers={"2": "square", "3": "cube"},
    power="की power {power}",
    power_end=", power खत्म,",
    places={
        "left": "left side",
        "right": "right side",
        "side": "side",
        "top": "ऊपर",
        "bottom": "नीचे",
        "in root": "root के अंदर",
        "index": "root का index",
        "in bracket": "bracket के अंदर",
        "base": "base",
        "sub": "sub",
        "power": "power",
    },
)
ENGLISH = Wording(
    letters=ENGLISH_LETTERS,
    names=ENGLISH_NAMES,
    capital="capital",
    point="point",
    numbers_in_words=False,
    comparisons=ENGLISH_COMPARISONS,
    joined=", and ",
    brackets={"(": "bracket", "[": "big bracket"},
    bracket="open {name}, {body}, close {name},",
    function_of="of {body},",
    short_fraction="{top} over {bottom}",
    fraction="start fraction, {top}, over, {bottom}, end fraction,",
    roots={"2": "square root", "3": "cube root"},
    other_root="root with index {index}",
    short_root="{name} of {body}",
    root="start {name}, {body}, end {name},",
    sub="sub {sub}",
    bare_sub_numbers=False,
    sub_end=", end sub,",
    function_square="squared",
    whole="all",
    whole_square="all",
    powers={"2": "squared", "3": "cubed"},
    power="to the power {power}",
    power_end=", end power,",
    places={
        "left": "left side",
        "right": "right side",
        "side": "side",
        "top": "top",
        "bottom": "bottom",
        "in root": "inside the root",
        "index": "index of the root",
        "in bracket": "inside the bracket",
        "base": "base",
        "sub": "sub",
        "power": "power",
    },
)

# The first one is the default.
WORDINGS = {"hinglish": HINGLISH, "hindi": HINDI, "english": ENGLISH}
