"""Sarvam's voice for the Hindi lines. Saved audio is never paid for twice."""

import base64
import hashlib
import json
from collections.abc import Iterable
from pathlib import Path

from sarvamai import SarvamAI

from har_kitaab.reader import NO_SDK_RETRIES, ReadingError, call

HINDI = "hi-IN"
VOICE = {
    "model": "bulbul:v3",
    "speaker": "shubh",
    "output_audio_codec": "mp3",
}
MAX_CHARACTERS = 2500
# Pay-as-you-go price before GST, from Sarvam's pricing page on 2026-12-25.
RUPEES_PER_1000_CHARACTERS = 3.0


def _voice(language: str) -> dict[str, str]:
    return {"language_code": language} | VOICE


def audio_name(text: str, language: str = HINDI) -> str:
    """The same words in the same voice always get the same file name."""
    content = json.dumps([_voice(language), text], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:32] + ".mp3"


def missing_texts(
    texts: Iterable[str], folder: Path, language: str = HINDI
) -> list[str]:
    unique = dict.fromkeys(texts)
    return [t for t in unique if not (folder / audio_name(t, language)).exists()]


def cost_in_rupees(texts: list[str]) -> float:
    return sum(map(len, texts)) * RUPEES_PER_1000_CHARACTERS / 1000


def make_audio(
    client: SarvamAI, texts: Iterable[str], folder: Path, language: str = HINDI
) -> int:
    """Make only the audio that is not saved yet; return how many files were made."""
    needed = missing_texts(texts, folder, language)
    too_long = [text for text in needed if len(text) > MAX_CHARACTERS]
    if too_long:
        raise ReadingError(f"{len(too_long)} lines are too long for Sarvam's voice.")
    folder.mkdir(parents=True, exist_ok=True)
    for text in needed:
        answer = call(
            lambda text=text: client.text_to_speech.convert(
                text=text, **_voice(language), request_options=NO_SDK_RETRIES
            )
        )
        if len(answer.audios) != 1:
            raise ReadingError("Sarvam did not send exactly one audio for a line.")
        # Renamed at the end, so a half-written file never counts as saved.
        partial = folder / "partial.tmp"
        partial.write_bytes(base64.b64decode(answer.audios[0]))
        partial.replace(folder / audio_name(text, language))
    return len(needed)


def saved_audio(
    texts: Iterable[str], folder: Path, language: str = HINDI
) -> dict[str, str]:
    """Links, relative to the reader page, for the lines that have audio."""
    names = {text: audio_name(text, language) for text in texts}
    return {
        text: f"{folder.name}/{name}"
        for text, name in names.items()
        if (folder / name).exists()
    }
