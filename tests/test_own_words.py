"""The sentences of an uploaded book in its other styles, from the upload to the page."""

import json

import pytest
from test_library import Upload, finish, pdf_of
from test_rewording import FakeChat

from sumjho import reader
from sumjho.library import Library
from sumjho.rewording import WordDesk

SENTENCE = "If {1}, find y."
HINGLISH = "अगर {1}, तो y find कीजिए।"


@pytest.fixture
def chat():
    return FakeChat({SENTENCE: HINGLISH})


@pytest.fixture
def books(tmp_path, monkeypatch, chat):
    sent = []

    def read_pages(client, pictures, raw_dir, language):
        [picture] = pictures
        sent.append(language)
        raw_dir.mkdir(parents=True, exist_ok=True)
        blocks = [{"layout_tag": "paragraph", "text": "If $x = 2$, find $y$."}]
        results = {
            "documents": [{"filename": picture.name, "pages": [{"blocks": blocks}]}]
        }
        (raw_dir / "results.json").write_text(json.dumps(results), encoding="utf-8")
        (raw_dir / "results.zip").write_bytes(b"zip")

    monkeypatch.setattr(reader, "read_pages", read_pages)
    library = Library(
        None,
        tmp_path / "books",
        tmp_path / "results",
        30,
        words=WordDesk(chat, tmp_path / "words", 10),
    )
    library.sent = sent
    return library


def word_styles(page):
    found = page.split('id="word-styles">')[1].split("</script>")[0]
    return json.loads(found)


def test_an_english_book_goes_from_the_upload_to_the_chosen_style(books):
    code = books.add([Upload("Lines.pdf", pdf_of(1))], "en")

    assert finish(books, code, 1, "hinglish")["state"] == "ready"
    page = books.chapter_page(code, 1)

    assert books.sent == ["en-IN"]
    assert "अगर x बराबर है two, तो y find कीजिए।" in page
    assert "If x is equal to 2, find y." in page
    assert word_styles(page)["translated"] == ["hinglish"]
    assert "/question/en" in page


def test_a_chapter_that_was_read_before_gets_its_words_without_reading_again(
    books, chat
):
    words, books.words = books.words, None
    code = books.add([Upload("Lines.pdf", pdf_of(1))], "en")
    finish(books, code, 1, "hinglish")
    assert "अगर" not in books.chapter_page(code, 1)

    later = Library(None, books.folder, books.results, 0, words=words)

    assert later.state(code, 1, "hinglish")["state"] == "new" and later.pages_read(
        code, 1
    )
    assert finish(later, code, 1, "hinglish")["state"] == "ready"
    assert "अगर" in later.chapter_page(code, 1)
    assert books.sent == ["en-IN"] and len(chat.sent) == 2


def test_a_chapter_opens_without_the_new_words_and_asks_again_later(books, chat):
    code = books.add([Upload("Lines.pdf", pdf_of(1))], "en")
    books.words.left = 0

    assert finish(books, code, 1, "hinglish")["state"] == "ready"
    page = books.chapter_page(code, 1)
    assert "If x is equal to 2, find y." in page and "अगर" not in page
    assert word_styles(page)["translated"] == []
    assert "hinglish" in word_styles(page)["untranslated"]

    books.words.left = 10
    assert finish(books, code, 1, "hinglish")["state"] == "ready"
    assert "अगर" in books.chapter_page(code, 1)


def test_words_that_were_made_before_are_shown_without_paying(books, chat, tmp_path):
    code = books.add([Upload("Lines.pdf", pdf_of(1))], "en")
    finish(books, code, 1, "hinglish")

    free = WordDesk(None, tmp_path / "words", 0)
    later = Library(None, books.folder, books.results, 0, words=free)

    assert later.state(code, 1, "hinglish")["state"] == "ready"
    assert "अगर" in later.chapter_page(code, 1)
