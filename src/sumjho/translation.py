"""The words of a page in its other styles. Sarvam translates them, never the equations."""

import json
import re
from collections.abc import Iterable
from pathlib import Path

from sarvamai import SarvamAI

from sumjho.document import Equation, Line, Prose
from sumjho.reader import NO_SDK_RETRIES, ReadingError, call

MODEL = "mayura:v1"
MAX_CHARACTERS = 1000
# Pay-as-you-go price before GST, from Sarvam's pricing page on 2026-12-26.
RUPEES_PER_1000_CHARACTERS = 2.0
ENGLISH = "en-IN"
# Stands for the first, second, ... equation while a sentence is translated.
MARK = re.compile(r"\{(\d+)\}")
INDIAN = re.compile(r"[\u0900-\u0d7f]")
ENGLISH_WORD = re.compile(r"[A-Za-z]{2}")

# For each style, what is said for the words of the book.
Translations = dict[str, dict[str, str]]


def words_of(line: Line) -> str:
    """The sentence as it is sent: {1} stands for its first equation."""
    number = 0
    text = ""
    for part in line:
        if isinstance(part, Equation):
            number += 1
            text += f"{{{number}}}"
        else:
            text += part.text
    return " ".join(text.split())


def has_own_words(line: Line, language: str = "hi") -> bool:
    is_ours = ENGLISH_WORD if language == "en" else INDIAN
    return any(isinstance(part, Prose) and is_ours.search(part.text) for part in line)


def can_be_translated(line: Line, language: str = "hi") -> bool:
    """A sentence whose own words look like a mark could not be put together again."""
    words = [part.text for part in line if isinstance(part, Prose)]
    return has_own_words(line, language) and not any(map(MARK.search, words))


def in_other_words(line: Line, words: str) -> Line:
    """The translated words with the equations of the line back in their places."""
    equations = [part for part in line if isinstance(part, Equation)]
    before = " " if isinstance(line[0], Prose) and line[0].text[:1].isspace() else ""
    pieces = MARK.split(before + words)
    parts = [
        equations[int(piece) - 1] if n % 2 else Prose(piece)
        for n, piece in enumerate(pieces)
    ]
    return tuple(part for part in parts if part != Prose(""))


def keeps_equations(words: str, translated: str) -> bool:
    return bool(translated.strip()) and sorted(MARK.findall(words)) == sorted(
        MARK.findall(translated)
    )


def load(file: Path) -> Translations:
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def save(file: Path, translations: Translations) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    partial = file.with_suffix(".tmp")
    text = json.dumps(translations, ensure_ascii=False, indent=1) + "\n"
    partial.write_text(text, encoding="utf-8", newline="\n")
    partial.replace(file)


def missing(words: Iterable[str], style: str, translations: Translations) -> list[str]:
    known = translations.get(style, {})
    return [text for text in dict.fromkeys(words) if text not in known]


def styles_from(language: str) -> list[str]:
    """What this model is used for; the other styles come from rewording.py."""
    return ["english", "hinglish"] if language == "hi" else ["english"]


def cost_in_rupees(words: list[str], translations: Translations, styles: list) -> float:
    """Hinglish is made from the English words, which are guessed to be 1.3 times as long."""
    english = missing(words, "english", translations)
    characters = sum(map(len, english))
    if "hinglish" in styles:
        known = translations.get("english", {})
        needed = missing(words, "hinglish", translations)
        characters += sum(len(known.get(text, text)) * 1.3 for text in needed)
    return characters * RUPEES_PER_1000_CHARACTERS / 1000


def _ask(client: SarvamAI, text: str, source: str, target: str, mode: str) -> str:
    if len(text) > MAX_CHARACTERS:
        raise ReadingError("A sentence is too long for Sarvam's translation.")
    answer = call(
        lambda: client.text.translate(
            input=text,
            source_language_code=source,
            target_language_code=target,
            mode=mode,
            model=MODEL,
            request_options=NO_SDK_RETRIES,
        )
    )
    return " ".join(answer.translated_text.split())


def translate(
    client: SarvamAI, words: Iterable[str], language: str, styles: list, file: Path
) -> list[str]:
    """Fill the file, sentence by sentence. Returns what came back without its equations.

    Such a sentence is not saved, so the page keeps the words of the book for it.
    """
    words = list(dict.fromkeys(words))
    lost: list[str] = []
    for style in ("english", *(["hinglish"] if "hinglish" in styles else [])):
        for text in missing(words, style, load(file)):
            saved = load(file)
            if style == "english":
                new = _ask(client, text, language, ENGLISH, "formal")
            elif text in saved.get("english", {}):
                source = saved["english"][text]
                new = _ask(client, source, ENGLISH, language, "code-mixed")
            else:
                continue
            if keeps_equations(text, new):
                save(file, saved | {style: saved.get(style, {}) | {text: new}})
            else:
                lost.append(text)
    return lost
