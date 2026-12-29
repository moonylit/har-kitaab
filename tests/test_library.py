"""Own books, from the upload to the reader page, with a made-up Sarvam."""

import http.client
import io
import json
import threading
import time
from functools import partial
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

import pypdfium2
import pytest
from PIL import Image

from sumjho import chapters, library, reader
from sumjho.library import PAGES_KEPT, Library, NotABook, Upload
from sumjho.server import SumjhoSite, parse_form


def pdf_of(count):
    pdf, out = pypdfium2.PdfDocument.new(), io.BytesIO()
    for n in range(count):
        pdf.new_page(200 + n, 300)  # Every page looks different.
    pdf.save(out)
    return out.getvalue()


def photo_of(colour, size=(300, 400), kind="JPEG"):
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, kind)
    return out.getvalue()


@pytest.fixture
def sent(monkeypatch):
    names = []

    def read_pages(client, pictures, raw_dir, language):
        [picture] = pictures
        names.append((picture.name, language))
        raw_dir.mkdir(parents=True, exist_ok=True)
        blocks = [{"layout_tag": "formula", "text": r"$$x=\frac{1}{2}$$"}]
        results = {
            "documents": [{"filename": picture.name, "pages": [{"blocks": blocks}]}]
        }
        (raw_dir / "results.json").write_text(json.dumps(results), encoding="utf-8")
        (raw_dir / "results.zip").write_bytes(b"zip")

    monkeypatch.setattr(reader, "read_pages", read_pages)
    return names


@pytest.fixture
def books(tmp_path, sent):
    return Library(SimpleNamespace(), tmp_path / "books", tmp_path / "results", 30)


def finish(books, code, number, style=""):
    books.start(code, number, style)
    for _ in range(200):
        state = books.state(code, number, style)
        if state["state"] != "reading":
            return state
        time.sleep(0.02)
    raise AssertionError("still reading")


class FakePdf(list):
    def __init__(self, texts, toc=()):
        super().__init__(
            SimpleNamespace(
                get_textpage=lambda text=text: SimpleNamespace(
                    get_text_bounded=lambda: text
                )
            )
            for text in texts
        )
        self.get_toc = lambda: [
            SimpleNamespace(
                level=level,
                get_title=lambda title=title: title,
                get_dest=lambda page=page: SimpleNamespace(get_index=lambda: page),
            )
            for level, title, page in toc
        ]
        self.close = lambda: None


def found(monkeypatch, *pdf):
    monkeypatch.setattr(chapters.pypdfium2, "PdfDocument", lambda _: FakePdf(*pdf))
    return [(c.title, c.first, c.last) for c in chapters.chapters_of("x.pdf", "x")[0]]


def test_bookmarks_give_the_chapters(monkeypatch):
    toc = [(0, "Maths", 0), (1, "One", 1), (1, "Two", 3)]
    assert found(monkeypatch, [""] * 5, toc) == [
        ("शुरू के पन्ने", 0, 0),
        ("One", 1, 2),
        ("Two", 3, 4),
    ]


def test_headings_give_the_chapters(monkeypatch):
    texts = [
        "विषय सूची\nअध्याय १ संख्याएँ\nअध्याय २ बहुपद\nअध्याय ३ रेखाएँ",
        "अध्या य १\nसंख्सं या एँ\nपाठ",
        "अध्याय १ संख्याएँ\nand so on",
        "Chapter 2: Polynomials\nin Chapter 1 we saw",
        "more",
    ]
    assert found(monkeypatch, texts) == [
        ("शुरू के पन्ने", 0, 0),
        ("अध्याय 1", 1, 2),
        ("Chapter 2: Polynomials", 3, 4),
    ]


def test_without_chapters_the_parts_are_named_after_their_pages(monkeypatch):
    assert found(monkeypatch, [""] * 23) == [
        ("पन्ने 1 से 10", 0, 9),
        ("पन्ने 11 से 20", 10, 19),
        ("पन्ने 21 से 23", 20, 22),
    ]
    assert found(monkeypatch, [""] * 12) == [("x", 0, 11)]


def test_only_the_opened_chapter_is_sent_and_only_once(books, sent):
    code = books.add([Upload("a.pdf", pdf_of(3)), Upload("b.pdf", pdf_of(2))], "mr")
    assert [c["title"] for c in books.about(code)["chapters"]] == ["a", "b"]
    assert sent == []

    assert finish(books, code, 1)["state"] == "ready"
    finish(books, code, 1)

    assert sorted(sent) == [(f"001-00{n}.png", "mr-IN") for n in (1, 2, 3)]
    assert books.left == 27
    assert books.state(code, 2)["state"] == ("new")
    page = books.chapter_page(code, 1)
    assert '<html lang="mr">' in page
    side = page.split('<aside id="chapters"')[1]
    assert (
        f'href="/books/{code}/#read-1"' in side and 'aria-current="page">a</a>' in side
    )
    assert f'href="/books/{code}/#read-2"' in side and ">b</a>" in side
    assert f'<a class="go" href="/books/{code}/#read-2">' in page


def test_no_more_pages_are_sent_than_agreed(books, sent):
    books.left = 2
    code = books.add([Upload("a.pdf", pdf_of(3))], "hi")

    state = finish(books, code, 1)

    assert state["state"] == "new" and state["text"] == {
        "name": "more than agreed",
        "values": {"pages": 3, "left": 2},
    }
    assert sent == [] and books.left == 2


def test_photos_stay_in_their_order(books):
    photos = [
        Upload("9.jpg", photo_of("white")),
        Upload("1.png", photo_of("yellow", kind="PNG")),
    ]
    code = books.add(photos, "hi")

    assert books.about(code)["pages"] == [["001.jpg", None], ["002.jpg", None]]
    assert finish(books, code, 1) == {
        "state": "ready",
        "done": 2,
        "total": 2,
        "text": None,
        "language": "hi",
    }


@pytest.mark.parametrize(
    ("uploads", "problem"),
    [
        ([], "नहीं मिली"),
        ([Upload("a.txt", b"text")], "न PDF"),
        ([Upload("a.pdf", b"%PDF broken")], "नहीं खुली"),
        ([Upload("a.pdf", pdf_of(1)), Upload("b.jpg", photo_of("white"))], "अलग-अलग"),
        (
            [Upload("b.jpg", photo_of("white")), Upload("a.jpg", photo_of("black"))],
            "फ़ोटो 2",
        ),
    ],
)
def test_other_files_are_refused_and_leave_nothing_behind(books, uploads, problem):
    with pytest.raises(NotABook, match=problem):
        books.add(uploads, "hi")
    assert books.books() == []
    assert not books.folder.exists() or not list(books.folder.iterdir())


def test_a_crash_ends_the_waiting(books, monkeypatch):
    code = books.add([Upload("a.pdf", pdf_of(1))], "hi")
    monkeypatch.setattr(threading, "excepthook", lambda _: None)
    monkeypatch.setattr(library.book, "read_book", lambda *_: 1 / 0)

    assert finish(books, code, 1)["text"] == {"name": "went wrong", "values": {}}


@pytest.mark.parametrize(
    ("error", "text"),
    [
        (reader.NotReached("x"), "no internet"),
        (reader.NoCredits("x"), "no credits"),
        (reader.ReadingError("x"), "pages failed"),
    ],
)
def test_the_student_is_told_what_went_wrong(books, monkeypatch, error, text):
    def read_pages(*_):
        raise error

    monkeypatch.setattr(reader, "read_pages", read_pages)
    code = books.add([Upload("a.pdf", pdf_of(1))], "hi")

    assert finish(books, code, 1)["text"] == {"name": text, "values": {}}


def test_books_of_photos_can_be_told_apart(books):
    for colour in ("white", "yellow"):
        books.add([Upload("a.jpg", photo_of(colour))], "hi")
    books.add([Upload("Lines.pdf", pdf_of(1))], "hi")

    names = [one["names"].get("english", one["title"]) for one in books.books()]

    assert sorted(names) == ["Lines", "My book 1", "My book 2"]


def test_a_name_of_our_own_is_in_the_language_of_the_book(books):
    code = books.add([Upload("a.jpg", photo_of("white"))], "en")
    finish(books, code, 1)

    page = books.chapter_page(code, 1)

    assert "<title>All pages</title>" in page and "सारे पन्ने" in page


@pytest.fixture
def port(tmp_path, books):
    (tmp_path / "index.html").write_text("home", encoding="utf-8")
    handler = partial(SumjhoSite, directory=tmp_path, library=books)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_port
    server.shutdown()
    server.server_close()


def ask(port, method, path, body=None, **headers):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    usual = {"Origin": f"http://127.0.0.1:{port}"}
    changed = {name.replace("_", "-"): value for name, value in headers.items()}
    connection.request(method, path, body, usual | changed)
    answer = connection.getresponse()
    return answer.status, answer.read().decode("utf-8")


def form(name, content):
    head = 'Content-Disposition: form-data; name="{}"'
    return (
        b"--cut\r\n"
        + head.format("language").encode()
        + b"\r\n\r\nhi\r\n--cut\r\n"
        + f'{head.format("files")}; filename="{name}"\r\n\r\n'.encode()
        + content
        + b"\r\n--cut--\r\n"
    )


KIND = "multipart/form-data; boundary=cut"


def test_a_book_goes_from_the_form_to_the_reader(port):
    status, body = ask(
        port, "POST", "/books", form("गणित.pdf", pdf_of(1)), Content_Type=KIND
    )
    code = json.loads(body)["id"]

    assert status == 200
    assert "गणित" in ask(port, "GET", "/books")[1]
    assert "गणित" in ask(port, "GET", f"/books/{code}/")[1]
    assert ask(port, "GET", f"/books/{code}/1/")[0] == 302
    assert ask(port, "POST", f"/books/{code}/1/")[0] == 200
    for _ in range(200):
        if (
            json.loads(ask(port, "GET", f"/books/{code}/1/state")[1])["state"]
            == "ready"
        ):
            break
        time.sleep(0.02)
    status, page = ask(port, "GET", f"/books/{code}/1/")
    assert status == 200 and 'class="equation"' in page


def test_another_website_cannot_add_or_read_a_book(port, books):
    other = {"Origin": "http://bad.example", "Content_Type": KIND}
    assert ask(port, "POST", "/books", form("a.pdf", pdf_of(1)), **other)[0] == 403
    assert books.books() == []


@pytest.mark.parametrize("path", ["/books/..", "/books/000000000000/", "/books/x/1/"])
def test_unknown_books_are_not_found(port, path):
    assert ask(port, "GET", path)[0] == 404


def test_the_bytes_of_a_file_are_not_changed():
    content = bytes(range(256)) * 3 + b"\r\n"
    uploads, fields = parse_form(KIND, form("a.pdf", content))
    assert uploads == [Upload("a.pdf", content)] and fields == {"language": "hi"}


def test_a_chapter_that_was_opened_before_is_not_made_again(monkeypatch, tmp_path):
    library = Library(None, tmp_path, tmp_path, 1)
    made = []
    monkeypatch.setattr(
        library, "_make_chapter_page", lambda *key: made.append(key) or f"{key}"
    )

    pages = [library.chapter_page("a", 1) for _ in range(3)]

    assert len(set(pages)) == 1 and made == [("a", 1)]
    for number in range(2, PAGES_KEPT + 2):
        library.chapter_page("a", number)
    assert len(library.opened) == PAGES_KEPT and ("a", 1) not in library.opened
