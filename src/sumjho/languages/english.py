"""The texts of a page while a student has chosen English, in a book of any language."""

from dataclasses import dataclass

ENGLISH_PARTS = {
    "again": "again",
    "slow": "slower",
    "numerator": "numerator",
    "denominator": "denominator",
    "above": "top",
    "below": "bottom",
    "root": "root",
    "power": "power",
    "left": "left side",
    "right": "right side",
    "next": "next",
    "back": "back",
    "change": "what changed",
}


@dataclass(frozen=True)
class Texts:
    help: tuple[str, ...]
    page: dict[str, str]
    messages: dict[str, str]
    asking: dict[str, str | dict]


ENGLISH_TEXTS = Texts(
    help=(
        "“Play or stop the whole page” button: hear the page from top to bottom, words and equations. Press it again to stop, and once more to go on from there",
        "“Open equation” button: go into the equation you just heard",
        "You can also read the page with your screen reader as usual",
        "On a phone: tap an equation, or double tap with TalkBack. Then use the buttons at the bottom",
        "Tab: go to the next equation",
        "Down arrow: go into the equation, such as the top or bottom of a fraction, a root or a power",
        "Up arrow: come out",
        "Right arrow: next part",
        "Left arrow: previous part",
        "Space: hear it again",
        "B, or the “What changed” button on a phone: hear only the difference from the equation before",
        "Enter, or the “Ask a question” button on a phone: ask about a part, such as “say the second denominator”, “what is the power of x” or “say the denominator slowly”",
    ),
    page={
        "help title": "How to listen",
        "styles title": "Language of the page",
        "voices title": "Which voice speaks",
        "voices note": "If no button is on, your screen reader reads the equations.",
        "recorded voice": "Listen in the recorded voice",
        "own voice": "Listen in the voice of this phone or computer",
        "no voice": "This phone or computer has no voice of its own for this language.",
        "whole page": "Whole page",
        "read": "Play or stop the whole page",
        "slower": "Slower",
        "faster": "Faster",
        "speed": "Speed",
        "line back": "Line before",
        "line next": "Next line",
        "open equation": "Open equation",
        "book page": "Page number",
        "page end": "End of the page.",
        "translated": "A machine translated these words, and they can be wrong. The book itself is in another language.",
        "controls": "Buttons for the equation",
        "go in": "Go in",
        "come out": "Come out",
        "back": "Back",
        "next": "Next",
        "again": "Again",
        "change": "What changed",
        "ask": "Ask a question",
        "question": "Write a question, such as: say the denominator again",
        "send": "Ask",
        "equation": "equation",
        "page": "Page",
        "pages": "Pages",
        "empty page": "Nothing on this page could be read.",
        "machine description": "There is a picture. A machine described it and can be wrong:",
        "image": "There is a picture without a description.",
        "all pages": "Sumjho: all pages",
        "our page": "Sumjho wrote this page.",
    },
    messages={
        "nothingInside": "There is nothing more inside",
        "atWhole": "You are at the whole equation",
        "lastEquation": "This is the last equation",
        "firstEquation": "This is the first equation",
        "lastPart": "This is the last part",
        "firstPart": "This is the first part",
    },
    asking={
        "unreadable": "This equation could not be read",
        "stop": ".",
        "notUnderstood": "was not understood. You can ask for:",
        "noSuchPart": "This equation has no {name}.",
        "noSuchPlace": "This equation has no such part.",
        "fewer": "The {name} is there only {count} times in this equation.",
        "found": "{count} parts found.",
        "pickOne": "Say the number.",
        "noSlowVoice": "There is no slow voice here. Make your screen reader slower to hear it.",
        "voiceNote": "The microphone is on only after you press this button. Speak after the beep, then press the button again. This short clip of your voice goes to the company Sarvam to find the words. We do not keep it.",
        "voiceOff": "Spoken questions are off here. Write your question below.",
        "startTalking": "Ask by voice",
        "doneTalking": "Done, send it",
        "wait": "Wait, your question is being recognised.",
        "heard": "Heard:",
        "previousUnreadable": "The equation before could not be read, so the change is not known.",
        "nothingHeard": "Nothing was heard. Speak after the beep.",
        "notSent": "The question could not be recognised. Try again or write it.",
        "noMicrophone": "The microphone did not open. Allow it in the browser or write your question.",
        "names": {"english": ENGLISH_PARTS},
    },
)
