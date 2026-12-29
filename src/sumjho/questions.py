"""Turns a spoken question into words with Sarvam, on this computer only.

The Sarvam key stays here and never reaches the page. Clips are not saved.
"""

import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler

import httpx
from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

from sumjho.languages import LANGUAGES
from sumjho.languages.base import Language
from sumjho.reader import NoCredits, ReadingError

ADDRESS = "/question"
# A page in another language than Hindi asks at its own address, such as /question/mr.
ADDRESSES = {
    ADDRESS if code == "hi" else f"{ADDRESS}/{code}": language
    for code, language in LANGUAGES.items()
}
MODEL = "saaras:v4"
# Price before GST, from Sarvam's pricing page on 2026-12-25. It is billed per second.
RUPEES_PER_MINUTE = 0.49
MAX_SECONDS = 10
# Ten seconds from a phone are far smaller; Sarvam refuses clips over 30 seconds.
MAX_BYTES = 1_000_000
TIMEOUT_SECONDS = 20
# What browsers record, and the file name that tells Sarvam the same.
CLIP_NAMES = {
    "audio/webm": "question.webm",
    "audio/mp4": "question.mp4",
    "audio/ogg": "question.ogg",
}
# Words a listener could easily mistake for others.
KEYTERMS = ["numerator", "denominator", "root", "power", "left side", "right side"]
PARTS = ("numerator", "denominator", "root", "power", "change")


def keyterms(language: Language) -> list[str]:
    """The English words, and those of the pure style of the language."""
    names = next(
        n
        for style, n in reversed(language.asking["names"].items())
        if style != "english"
    )
    return [*KEYTERMS, *(names[part] for part in PARTS)]


def cost_in_rupees(questions: int) -> float:
    """The most that this many questions can cost, before GST."""
    return questions * MAX_SECONDS * RUPEES_PER_MINUTE / 60


def words_in(client: SarvamAI, clip: bytes, kind: str, language: Language) -> str:
    """Tried only once, because the student is waiting and can ask again."""
    try:
        answer = client.speech_to_text.transcribe(
            file=(CLIP_NAMES[kind], clip, kind),
            model=MODEL,
            mode="codemix",
            language_code=f"{language.spoken_code}-IN",
            keyterms=keyterms(language),
            request_options={"max_retries": 0, "timeout_in_seconds": TIMEOUT_SECONDS},
        )
    except ApiError as error:
        if error.status_code == 402:
            raise NoCredits("The Sarvam credits are empty.") from None
        raise ReadingError(f"Sarvam gave error {error.status_code}.") from None
    except httpx.HTTPError as error:
        problem = type(error).__name__
        raise ReadingError(f"Sarvam could not be reached: {problem}.") from None
    return answer.transcript


class QuestionDesk:
    """Counts the clips sent, so that no more is spent than was agreed to."""

    def __init__(self, client: SarvamAI, most: int):
        self.client = client
        self.left = most
        self.lock = threading.Lock()

    def ask(self, clip: bytes, kind: str, language: Language) -> str:
        with self.lock:
            if self.left < 1:
                raise NoCredits("No questions are left. Start the server again.")
            self.left -= 1
        return words_in(self.client, clip, kind, language)


class SiteWithQuestions(SimpleHTTPRequestHandler):
    """Serves the site. Without a desk, voice questions are off."""

    def __init__(self, *args, desk: QuestionDesk | None = None, **options):
        self.desk = desk
        super().__init__(*args, **options)

    def do_GET(self):
        if self.path in ADDRESSES and self.desk:
            self._answer(200, {"on": True, "seconds": MAX_SECONDS})
        else:
            super().do_GET()

    def do_POST(self):
        # Another website, open in the same browser, must not spend the credits.
        if not self._is_from_this_site():
            self._refuse(403, "not from this site")
        elif self.path not in ADDRESSES or not self.desk:
            self._refuse(404, "voice questions are off")
        else:
            self._take_question(self.desk)

    def _take_question(self, desk: QuestionDesk) -> None:
        kind = self.headers.get("Content-Type", "").partition(";")[0].strip().lower()
        size = self.headers.get("Content-Length", "")
        if kind not in CLIP_NAMES:
            self._refuse(415, "not a sound clip we know")
        elif not size.isdecimal() or not 0 < int(size) <= MAX_BYTES:
            self._refuse(413, "the clip is empty or too long")
        else:
            clip = self.rfile.read(int(size))
            try:
                self._answer(200, {"text": desk.ask(clip, kind, ADDRESSES[self.path])})
            except NoCredits as error:
                print(error, file=sys.stderr)
                self._refuse(402, "no questions are left")
            except ReadingError as error:
                print(error, file=sys.stderr)
                self._refuse(502, "the question was not heard")

    def _is_from_this_site(self) -> bool:
        port = self.server.server_port
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        host = self.headers.get("Host")
        return host in hosts and self.headers.get("Origin") == f"http://{host}"

    def _refuse(self, status: int, problem: str) -> None:
        # The clip may still be unread, so the connection cannot be used again.
        self.close_connection = True
        self._answer(status, {"error": problem})

    def _answer(self, status: int, value: dict) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)
