"""The website on this computer, with the student's own books and spoken questions."""

import json
import re
import sys
from email.parser import BytesParser
from email.policy import HTTP
from urllib.parse import parse_qs, urlsplit

from sumjho.languages import APP_TEXTS
from sumjho.library import Library, NotABook, Upload
from sumjho.questions import SiteWithQuestions
from sumjho.reader import ReadingError
from sumjho.voice import ADDRESS as VOICE
from sumjho.voice import CODES, LimitReached, VoiceDesk

BOOKS = "/books"
MAX_UPLOAD_BYTES = 200_000_000
MAX_LINE_BYTES = 20_000
ONE_BOOK = re.compile(r"^/books/([0-9a-f]{12})/$")
ONE_CHAPTER = re.compile(r"^/books/([0-9a-f]{12})/(\d{1,3})/(state)?$")
ONE_LANGUAGE = re.compile(r"^/books/([0-9a-f]{12})/in-([a-z]{2})$")
ONE_COVER = re.compile(r"^/books/([0-9a-f]{12})/(\d{1,3})/cover\.jpg$")
ONE_SCAN = re.compile(r"^/books/([0-9a-f]{12})/(\d{1,3})/scan-(\d{1,3})\.jpg$")


def parse_form(kind: str, body: bytes) -> tuple[list[Upload], dict[str, str]]:
    """The files, in the order they were chosen, and the other fields of the form."""
    message = BytesParser(policy=HTTP).parsebytes(
        b"Content-Type: " + kind.encode("latin-1") + b"\r\n\r\n" + body
    )
    uploads, fields = [], {}
    for part in message.iter_parts() if message.is_multipart() else ():
        content = part.get_payload(decode=True) or b""
        if name := part.get_filename():
            uploads.append(Upload(name, content))
        elif name := part.get_param("name", header="content-disposition"):
            fields[name] = content.decode("utf-8", "replace")
    return uploads, fields


class SumjhoSite(SiteWithQuestions):
    """Without a library the site has only its ready pages.

    Without a voice desk only the saved recordings are in Sarvam's voice.
    """

    def __init__(
        self,
        *args,
        library: Library | None = None,
        voice: VoiceDesk | None = None,
        **options,
    ):
        self.library, self.voice = library, voice
        super().__init__(*args, **options)

    def do_GET(self):
        path = urlsplit(self.path).path
        if not self.library or not path.startswith(BOOKS):
            super().do_GET()
            return
        try:
            if path == BOOKS:
                self._answer(200, {"books": self.library.books()})
            elif one := ONE_BOOK.match(path):
                self._page(self.library.book_page(one[1]))
            elif one := ONE_COVER.match(path):
                self._send("image/jpeg", self.library.cover(one[1], int(one[2])))
            elif one := ONE_SCAN.match(path):
                scan = self.library.scan(one[1], int(one[2]), int(one[3]))
                self._send("image/jpeg", scan)
            elif one := ONE_CHAPTER.match(path):
                code, number = one[1], int(one[2])
                if one[3]:
                    self._answer(200, self.library.state(code, number, self._style()))
                elif self.library.pages_read(code, number):
                    self._page(self.library.chapter_page(code, number))
                else:
                    self.send_response(302)
                    self.send_header("Location", f"/books/{code}/#c{number}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
            else:
                self.send_error(404)
        except KeyError:
            self.send_error(404)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path == VOICE and self.voice:
            self._say(self.voice)
        elif not self.library or not path.startswith(BOOKS):
            super().do_POST()
        elif not self._is_from_this_site():
            self._refuse(403, "not from this site")
        elif path == BOOKS:
            self._take_book(self.library)
        elif (one := ONE_CHAPTER.match(path)) and not one[3]:
            try:
                chapter = (one[1], int(one[2]), self._style())
                self.library.start(*chapter)
                self._answer(200, self.library.state(*chapter))
            except KeyError:
                self._refuse(404, "no such chapter")
        elif one := ONE_LANGUAGE.match(path):
            try:
                self.library.set_language(one[1], one[2])
                self._answer(200, {"language": one[2]})
            except KeyError:
                self._refuse(404, "no such book or language")
        else:
            self._refuse(404, "no such place")

    def _say(self, voice: VoiceDesk) -> None:
        """One line as sound. The page is told why if there is none."""
        size = self.headers.get("Content-Length", "")
        # Another website, open in the same browser, must not spend the credits.
        if not self._is_from_this_site():
            self._refuse(403, "not from this site")
            return
        if not size.isdecimal() or not 0 < int(size) <= MAX_LINE_BYTES:
            self._refuse(413, "the line is empty or too long")
            return
        try:
            asked = json.loads(self.rfile.read(int(size)))
            text, language = asked["text"], CODES[asked["language"]]
        except (ValueError, KeyError, TypeError):
            self._refuse(400, "not a line")
            return
        if not isinstance(text, str) or not text.strip():
            self._refuse(400, "not a line")
            return
        try:
            sound = voice.sound(text, language)
        except LimitReached as error:
            print(error, file=sys.stderr)
            self._refuse(402, "voice limit")
        except ReadingError as error:
            print(error, file=sys.stderr)
            self._refuse(502, "voice failed")
        else:
            self._send("audio/mpeg", sound)

    def _take_book(self, library: Library) -> None:
        kind = self.headers.get("Content-Type", "")
        size = self.headers.get("Content-Length", "")
        if not kind.startswith("multipart/form-data"):
            self._refuse_book(415, NotABook("no file"))
        elif not size.isdecimal() or not 0 < int(size) <= MAX_UPLOAD_BYTES:
            self._refuse_book(413, NotABook("too big"))
        else:
            uploads, fields = parse_form(kind, self.rfile.read(int(size)))
            try:
                code = library.add(uploads, fields.get("language", ""))
                self._answer(200, {"id": code})
            except NotABook as error:
                self._refuse_book(422, error)

    def _style(self) -> str:
        """The language the student has chosen, as in ?language=english."""
        [style] = parse_qs(urlsplit(self.path).query).get("language", [""])[:1]
        return style if style in APP_TEXTS else ""

    def _refuse_book(self, status: int, problem: NotABook) -> None:
        # The files may still be unread, so the connection cannot be used again.
        self.close_connection = True
        self._answer(status, {"error": str(problem), "text": problem.as_json()})

    def _page(self, text: str) -> None:
        self._send("text/html; charset=utf-8", text.encode("utf-8"))

    def _send(self, kind: str, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)
