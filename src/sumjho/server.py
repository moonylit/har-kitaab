"""The website on this computer, with the student's own books and spoken questions."""

import re
from email.parser import BytesParser
from email.policy import HTTP
from urllib.parse import urlsplit

from sumjho.library import Library, NotABook, Upload
from sumjho.questions import SiteWithQuestions

BOOKS = "/books"
MAX_UPLOAD_BYTES = 200_000_000
ONE_BOOK = re.compile(r"^/books/([0-9a-f]{12})/$")
ONE_CHAPTER = re.compile(r"^/books/([0-9a-f]{12})/(\d{1,3})/(state)?$")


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
    """Without a library the site has only its ready pages."""

    def __init__(self, *args, library: Library | None = None, **options):
        self.library = library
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
            elif one := ONE_CHAPTER.match(path):
                code, number = one[1], int(one[2])
                state = self.library.state(code, number)
                if one[3]:
                    self._answer(200, state)
                elif state["state"] == "ready":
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
        if not self.library or not path.startswith(BOOKS):
            super().do_POST()
        elif not self._is_from_this_site():
            self._refuse(403, "not from this site")
        elif path == BOOKS:
            self._take_book(self.library)
        elif (one := ONE_CHAPTER.match(path)) and not one[3]:
            try:
                self.library.start(one[1], int(one[2]))
                self._answer(200, self.library.state(one[1], int(one[2])))
            except KeyError:
                self._refuse(404, "no such chapter")
        else:
            self._refuse(404, "no such place")

    def _take_book(self, library: Library) -> None:
        kind = self.headers.get("Content-Type", "")
        size = self.headers.get("Content-Length", "")
        if not kind.startswith("multipart/form-data"):
            self._refuse(415, "फ़ाइल नहीं मिली।")
        elif not size.isdecimal() or not 0 < int(size) <= MAX_UPLOAD_BYTES:
            self._refuse(413, "किताब 200 MB से बड़ी है। उसे हिस्सों में डालें।")
        else:
            uploads, fields = parse_form(kind, self.rfile.read(int(size)))
            try:
                self._answer(
                    200, {"id": library.add(uploads, fields.get("language", "hi"))}
                )
            except NotABook as error:
                self._answer(422, {"error": str(error)})

    def _page(self, text: str) -> None:
        body = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)
