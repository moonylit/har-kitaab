"""The language of an uploaded book is found, shown and can be corrected."""

import json
from pathlib import Path

import pytest
from test_library import (  # noqa: F401
    KIND,
    Upload,
    ask,
    books,
    finish,
    pdf_of,
    photo_of,
    port,
    sent,
)

from sumjho import book_language, reader
from sumjho.book_language import language_in
from sumjho.languages import LANGUAGES

TRANSLATIONS = Path(__file__).parents[1] / "data" / "translations"
IN_ENGLISH = "Find the zeroes of the polynomial, and show that the sum is equal to 3."
PRINTED = {
    "hi": "यदि $x = 2$ है, तो y का मान ज्ञात कीजिए।",
    "en": IN_ENGLISH,
    "mr": "जर $x = 2$ आहे, तर y ची किंमत काढा.",
    "bn": "যদি $x = 2$ হয়, তবে y এর মান নির্ণয় করো।",
    "te": "$x = 2$ అయితే, y విలువ కనుక్కోండి.",
    "ta": "$x = 2$ எனில், y இன் மதிப்பைக் காண்க.",
}


@pytest.mark.parametrize("code", PRINTED)
def test_the_words_of_a_page_show_its_language(code):
    assert language_in(PRINTED[code]) == code


@pytest.mark.parametrize("code", ["hi", "mr", "bn", "te", "ta"])
def test_our_own_pages_are_known_in_their_language_and_in_english(code):
    words = json.loads((TRANSLATIONS / f"{code}.json").read_text(encoding="utf-8"))

    assert language_in("\n".join(words["english"])) == code
    assert language_in("\n".join(words["english"].values())) == "en"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "x = 2, y = 3",
        "MATHEMATICS Textbook for Class X",
        "अध्याय १",
        # Hindi in an old font: Latin letters, but no words.
        "Hkkjr dk lafo/kku of ;k is xf.kr vkSj la[;k,¡ izFke in okLrfod la[;k,¡ gSa "
        * 9,
    ],
)
def test_nothing_is_guessed_from_too_little(text):
    assert language_in(text) == ""


def test_a_hindi_word_does_not_turn_an_english_book_around():
    assert language_in(f"{IN_ENGLISH} गणित {IN_ENGLISH}") == "en"
    assert language_in(f"{PRINTED['hi']} {'xyz ' * 5}") == "hi"


def test_the_words_inside_a_pdf_are_enough(books, sent, monkeypatch):  # noqa: F811
    monkeypatch.setattr(book_language, "language_in", lambda _: "ta")

    code = books.add([Upload("a.pdf", pdf_of(1))])

    assert books.about(code)["language"] == "ta" and sent == []
    finish(books, code, 1)
    assert sent == [("001-001.png", "ta-IN")]


@pytest.fixture
def pages(monkeypatch):
    """What Sarvam reads on the pages of a chapter, one after the other."""
    texts, asked = [], []

    def read_pages(client, pictures, raw_dir, language):
        [picture] = pictures
        asked.append((picture.name, language))
        number = int(picture.stem.rpartition("-")[2]) - 1
        raw_dir.mkdir(parents=True, exist_ok=True)
        blocks = [{"layout_tag": "paragraph", "text": texts[number]}]
        results = {
            "documents": [{"filename": picture.name, "pages": [{"blocks": blocks}]}]
        }
        (raw_dir / "results.json").write_text(json.dumps(results), encoding="utf-8")
        (raw_dir / "results.zip").write_bytes(b"zip")

    monkeypatch.setattr(reader, "read_pages", read_pages)
    return texts, asked


def test_the_first_page_that_shows_it_settles_a_scan(books, pages):  # noqa: F811
    texts, asked = pages
    texts += ["1", PRINTED["mr"], PRINTED["mr"]]
    code = books.add([Upload("a.pdf", pdf_of(3))])
    assert books.about(code)["language"] == ""
    assert "not known yet" in books.book_page(code)

    state = finish(books, code, 1)

    assert (state["state"], state["language"]) == ("ready", "mr")
    # Only the page that showed it is read twice, now as Marathi like all after it.
    assert asked[:2] == [("001-001.png", ""), ("001-002.png", "")]
    assert sorted(asked[2:]) == [("001-002.png", "mr-IN"), ("001-003.png", "mr-IN")]
    assert books.left == 26
    assert '<html lang="mr">' in books.chapter_page(code, 1)
    assert '<option value="mr" lang="mr" selected>' in books.book_page(code)


def test_an_english_page_is_read_again_as_english(books, pages):  # noqa: F811
    texts, asked = pages
    texts += [PRINTED["en"], PRINTED["en"]]
    code = books.add([Upload("a.pdf", pdf_of(2))])

    assert finish(books, code, 1)["state"] == "ready"
    assert asked[0] == ("001-001.png", "")
    assert sorted(asked[1:]) == [("001-001.png", "en-IN"), ("001-002.png", "en-IN")]
    assert books.left == 27


def test_a_page_alone_is_not_read_twice(books, pages):  # noqa: F811
    texts, asked = pages
    texts += [PRINTED["hi"]]
    code = books.add([Upload("a.pdf", pdf_of(1))])

    assert finish(books, code, 1)["state"] == "ready"
    assert asked == [("001-001.png", "")] and books.left == 29


def test_the_first_reading_stays_if_no_page_is_left(books, pages):  # noqa: F811
    texts, asked = pages
    texts += [PRINTED["hi"], PRINTED["hi"]]
    books.left = 2
    code = books.add([Upload("a.pdf", pdf_of(2))])

    assert finish(books, code, 1)["state"] == "ready"
    assert asked == [("001-001.png", ""), ("001-002.png", "hi-IN")]
    assert books.left == 0


def test_the_student_is_asked_when_no_page_shows_it(books, pages):  # noqa: F811
    texts, asked = pages
    texts += ["$x = 2$"]
    code = books.add([Upload("a.pdf", pdf_of(1))])

    state = finish(books, code, 1)
    assert state["state"] == "new" and state["text"]["name"] == "which language"
    assert not books.pages_read(code, 1)

    books.set_language(code, "bn")
    assert finish(books, code, 1)["state"] == "ready"
    assert len(asked) == 1 and '<html lang="bn">' in books.chapter_page(code, 1)


def test_a_wrong_language_is_corrected_without_reading_again(books, sent):  # noqa: F811
    older = books.add([Upload("a.pdf", pdf_of(1))], "hi")
    newer = books.add([Upload("b.pdf", pdf_of(1))], "hi")
    finish(books, older, 1)
    assert '<html lang="hi">' in books.chapter_page(older, 1)
    order = [one["id"] for one in books.books()]

    books.set_language(older, "mr")

    assert '<html lang="mr">' in books.chapter_page(older, 1)
    assert len(sent) == 1 and [one["id"] for one in books.books()] == order
    assert {older, newer} == {*order}


def test_the_language_is_corrected_from_the_page_of_the_book(port, books):  # noqa: F811
    code = books.add([Upload("a.pdf", pdf_of(1))], "hi")

    assert ask(port, "POST", f"/books/{code}/in-en")[0] == 200
    assert books.about(code)["language"] == "en"
    assert ask(port, "POST", f"/books/{code}/in-xx")[0] == 404
    assert ask(port, "POST", "/books/000000000000/in-en")[0] == 404
    other = {"Origin": "http://bad.example"}
    assert ask(port, "POST", f"/books/{code}/in-hi", **other)[0] == 403


def test_a_form_without_a_language_is_taken(port, books):  # noqa: F811
    body = (
        b'--cut\r\nContent-Disposition: form-data; name="files"; filename="a.jpg"\r\n\r\n'
        + photo_of("white")
        + b"\r\n--cut--\r\n"
    )
    status, answer = ask(port, "POST", "/books", body, Content_Type=KIND)

    assert status == 200
    assert books.about(json.loads(answer)["id"])["language"] == ""


def test_sarvam_gets_no_language_while_there_is_none(tmp_path, monkeypatch):
    options = {}

    class DocAi:
        def parse(self, **asked):
            options.update(asked)
            return type("Job", (), {"job_id": "job-1"})

    picture = tmp_path / "a.png"
    picture.write_bytes(b"picture")
    reader._start(type("Client", (), {"doc_ai": DocAi()}), [picture], tmp_path, "")

    assert "language" not in options


def test_every_language_we_find_can_be_read():
    assert {*book_language.SCRIPTS, "en", "mr"} == {*LANGUAGES}
