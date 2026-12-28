"""The picture of the page stands beside its text and shows what is being read."""

import io
import json

import pytest
from browser import run_in_browser
from PIL import Image
from test_library import books, finish, pdf_of, sent  # noqa: F401 - fixtures

from sumjho import reader
from sumjho.document import read_document
from sumjho.reader_page import reader_page, reading_texts

BOX = [0.1, 0.2, 0.9, 0.4]


def pages_from(folder, page):
    (folder / "results.json").write_text(
        json.dumps({"documents": [{"filename": "1.png", "pages": [page]}]}),
        encoding="utf-8",
    )
    return reader.page_blocks(folder)["1"]


@pytest.mark.parametrize(
    ("block", "size", "box"),
    [
        ({"bbox_norm": BOX}, (None, None), BOX),
        ({"coordinates": {"x1": 10, "y1": 40, "x2": 90, "y2": 80}}, (100, 200), BOX),
        ({"coordinates": {"x1": 10, "y1": 40}}, (100, 200), None),
        ({"coordinates": {"x1": 10, "y1": 40, "x2": 90, "y2": 80}}, (0, 0), None),
        ({}, (100, 200), None),
    ],
)
def test_where_a_block_stands_is_kept_if_sarvam_says_it(tmp_path, block, size, box):
    page = {"image_width": size[0], "image_height": size[1], "blocks": [block]}

    [kept] = pages_from(tmp_path, page)

    assert kept["bbox_norm"] == box


def test_the_small_pictures_belong_to_the_opened_chapter(books):  # noqa: F811
    from sumjho.library import SCAN_SIDE, Upload

    code = books.add([Upload("a.pdf", pdf_of(2))], "hi")
    with pytest.raises(KeyError):
        books.scan(code, 1, 1)
    finish(books, code, 1)

    with Image.open(io.BytesIO(books.scan(code, 1, 2))) as picture:
        assert picture.format == "JPEG" and max(picture.size) <= SCAN_SIDE
    assert f"/books/{code}/1/scan-2.jpg" in books.chapter_page(code, 1)
    for page in (0, 3):
        with pytest.raises(KeyError):
            books.scan(code, 1, page)


def test_every_chapter_has_a_cover_before_it_is_read(books, sent):  # noqa: F811
    from sumjho.library import COVER_SIDE, Upload

    code = books.add([Upload("a.pdf", pdf_of(20))], "hi")

    for number in (1, 2):
        with Image.open(io.BytesIO(books.cover(code, number))) as picture:
            assert picture.format == "JPEG" and max(picture.size) <= COVER_SIDE
        assert f"/books/{code}/{number}/cover.jpg" in books.book_page(code)
    with pytest.raises(KeyError):
        books.cover(code, 3)
    assert sent == []


def test_the_list_of_chapters_says_which_one_opens_at_once(books):  # noqa: F811
    from sumjho.library import Upload

    code = books.add([Upload("a.pdf", pdf_of(20))], "hi")
    assert "तैयार" not in books.book_page(code).split("<ol>")[1].split("</ol>")[0]
    finish(books, code, 1)
    assert books.book_page(code).split("</ol>")[0].count(", तैयार") == 1


SCRIPT = """<script>{
const place = () => mark.hidden ? null : [mark.style.left, mark.style.top, mark.style.width, mark.style.height];
const page = () => document.getElementById("scan-page").textContent;
const line = (text) => lines.findIndex(({element}) => element.textContent === text);
HTMLMediaElement.prototype.play = () => Promise.resolve();
const result = {start: [scan.hidden, page(), place()]};
startReading(line("पहली"));
result.first = [page(), place()];
startReading(line("बिना जगह"));
result.unknown = [page(), place()];
startReading(line("दूसरी"));
result.second = [page(), place()];
result.now = [now.textContent, now.hidden, follow.getAttribute("aria-hidden")];
quiet();
document.body.dispatchEvent(new KeyboardEvent("keydown", {key: " ", bubbles: true}));
result.space = isReading;
document.body.dispatchEvent(new KeyboardEvent("keydown", {key: " ", bubbles: true}));
result.spaceAgain = isReading;
// Until now the picture was closed, as on a phone; the reading must not stop for that.
scan.style.display = follow.style.display = "block";
Object.assign(document.getElementById("paper").style, {width: "100px", height: "100px", position: "fixed", top: 0, left: 0});
document.getElementById("paper").dispatchEvent(new MouseEvent("click", {clientX: 50, clientY: 70, bubbles: true}));
result.click = [isReading, lines[lineNow].element.textContent];
quiet();
document.getElementById("paper").dispatchEvent(new MouseEvent("click", {clientX: 1, clientY: 1, bubbles: true}));
result.beside = isReading;
fetch("/result", {method: "POST", body: JSON.stringify(result)});
}</script>"""


def test_the_mark_follows_the_reading_from_page_to_page(tmp_path):
    def paragraph(text, box=None):
        return {"layout_tag": "paragraph", "text": text, "bbox_norm": box}

    first = [paragraph("पहली", BOX), paragraph("बिना जगह")]
    second = [paragraph("दूसरी", [0, 0.5, 1, 0.75]), paragraph("$x=1$")]
    pages = [read_document(first), read_document(second)]
    page = reader_page(
        "क",
        pages,
        audio={text: "a.mp3" for text in reading_texts("क", pages, "hinglish")},
        scans=["1.jpg", "2.jpg"],
    )

    seen = run_in_browser(
        tmp_path, page.replace("</body>", SCRIPT + "</body>"), tmp_path / "profile"
    )

    assert seen["start"] == [False, "1 / 2", None]
    assert seen["first"] == ["1 / 2", ["10%", "20%", "80%", "20%"]]
    assert seen["unknown"] == ["1 / 2", None]
    assert seen["second"] == ["2 / 2", ["0%", "50%", "100%", "25%"]]
    assert seen["now"] == ["दूसरी", False, "true"]
    assert (seen["space"], seen["spaceAgain"]) == (True, False)
    assert seen["click"] == [True, "दूसरी"]
    assert not seen["beside"]


def test_a_page_without_a_picture_looks_as_before():
    page = reader_page("क", [read_document([{"layout_tag": "paragraph", "text": "ख"}])])

    assert "data-place=" not in page and "const SCANS = []" in page
