"""Sarvam's voice for a line at the moment it is played, on this computer only.

The Sarvam key stays here and never reaches the page.
"""

import threading
from pathlib import Path

import httpx
from sarvamai import SarvamAI

from sumjho.audio import (
    MAX_CHARACTERS,
    RUPEES_PER_1000_CHARACTERS,
    audio_name,
    make_audio,
)
from sumjho.languages import LANGUAGES
from sumjho.reader import ReadingError

ADDRESS = "/voice"
# What a page calls the language of a line, and what Sarvam calls it.
CODES = {"en-IN": "en-IN"} | {
    code: language.sarvam_code for code, language in LANGUAGES.items()
}


class LimitReached(ReadingError):
    """The next line would cost more than was agreed to."""


class VoiceDesk:
    """Makes a line once and keeps it. No more is spent than was agreed to."""

    def __init__(self, client: SarvamAI, folder: Path, rupees: float):
        self.client, self.folder = client, folder
        self.left = int(rupees * 1000 / RUPEES_PER_1000_CHARACTERS)
        self.lock = threading.Lock()
        self.making: dict[str, threading.Lock] = {}

    def sound(self, text: str, language: str) -> bytes:
        name = audio_name(text, language)
        with self.lock:
            making = self.making.setdefault(name, threading.Lock())
        # A line asked for twice at the same moment is also paid for only once.
        with making:
            file = self.folder / name
            if not file.exists():
                self._pay(text)
                try:
                    make_audio(self.client, [text], self.folder, language)
                except httpx.HTTPError as error:
                    problem = type(error).__name__
                    raise ReadingError(
                        f"Sarvam could not be reached: {problem}."
                    ) from None
            return file.read_bytes()

    def _pay(self, text: str) -> None:
        if len(text) > MAX_CHARACTERS:
            raise ReadingError("A line is too long for Sarvam's voice.")
        with self.lock:
            if len(text) > self.left:
                raise LimitReached("The agreed rupees for the voice are used up.")
            # Not given back after an error, because Sarvam may have counted the line.
            self.left -= len(text)
