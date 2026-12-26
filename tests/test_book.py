import json
from types import SimpleNamespace

import pytest
from PIL import Image

from har_kitaab import book, reader


@pytest.fixture
def chapter(tmp_path):
    """A PDF of three pages, of which the last two look the same."""
    pages = [Image.new("RGB", (200, 300), colour) for colour in ("red", "blue", "blue")]
    path = tmp_path / "chapter.pdf"
    pages[0].save(path, save_all=True, append_images=pages[1:])
    return path


@pytest.fixture
def sent(monkeypatch):
    """Pictures that would have been sent and paid for."""
    names = []

    def read_pages(client, pictures, raw_dir, language):
        [picture] = pictures
        names.append(picture.name)
        raw_dir.mkdir(parents=True)
        block = {"layout_tag": "paragraph", "text": picture.name}
        results = {
            "documents": [{"filename": picture.name, "pages": [{"blocks": [block]}]}]
        }
        (raw_dir / "results.json").write_text(json.dumps(results), encoding="utf-8")
        (raw_dir / "results.zip").write_bytes(b"zip")

    monkeypatch.setattr(reader, "read_pages", read_pages)
    return names


def test_pdf_becomes_one_picture_per_page_in_order(chapter, tmp_path):
    photo = tmp_path / "photo.JPG"
    Image.new("RGB", (20, 20)).save(photo, "JPEG")

    pictures = book.page_pictures([chapter, photo], tmp_path / "out")

    assert [p.name for p in pictures] == ["001.png", "002.png", "003.png", "photo.JPG"]
    with Image.open(pictures[0]) as first:
        assert first.getpixel((5, 5))[0] > 200


@pytest.mark.parametrize("name", ["notes.txt", "missing.pdf", "broken.pdf"])
def test_other_files_are_refused(tmp_path, name):
    if name != "missing.pdf":
        (tmp_path / name).write_bytes(b"not a page")

    with pytest.raises(reader.ReadingError, match=name):
        book.page_pictures([tmp_path / name], tmp_path / "out")


def test_every_page_is_read_once_and_kept_in_order(chapter, sent, tmp_path):
    results = tmp_path / "results"
    pictures = book.page_pictures([chapter], tmp_path / "out")

    assert len(book.unread(pictures, results)) == 2
    book.read_book(SimpleNamespace(), pictures, results)
    book.read_book(SimpleNamespace(), pictures, results)

    assert len(sent) == 2
    assert book.unread(pictures, results) == {}
    pages = book.book_blocks(pictures, results)
    assert pages[0][0]["text"] == "001.png"
    assert pages[1] == pages[2] != pages[0]


def test_a_failed_page_does_not_lose_the_others(chapter, sent, monkeypatch, tmp_path):
    results = tmp_path / "results"
    pictures = book.page_pictures([chapter], tmp_path / "out")
    works = reader.read_pages

    def fails_on_first(client, chosen, raw_dir, language):
        if chosen[0].name == "001.png":
            raise reader.ReadingError("The Sarvam job failed.")
        works(client, chosen, raw_dir, language)

    monkeypatch.setattr(reader, "read_pages", fails_on_first)
    with pytest.raises(reader.ReadingError, match="failed"):
        book.read_book(SimpleNamespace(), pictures, results)

    assert list(book.unread(pictures, results).values()) == [pictures[0]]
