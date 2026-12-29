"""The student's own books: kept on this computer and read one chapter at a time."""

import html
import io
import json
import sys
import threading
import uuid
from collections import OrderedDict
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import pypdfium2
from PIL import Image, ImageOps, UnidentifiedImageError
from sarvamai import SarvamAI

from sumjho import book, brand, reader
from sumjho.chapters import Chapter, Names, chapters_of, names_for, parts
from sumjho.document import Block, read_document
from sumjho.languages import LANGUAGES
from sumjho.languages.base import Language
from sumjho.pages import DPI
from sumjho.reader import ReadingError
from sumjho.reader_page import reader_page, words_to_translate
from sumjho.rewording import WordDesk

RUPEES_PER_PAGE = 0.5
# PDFium may only be used by one thread at a time.
PDF_LOCK = threading.Lock()
MOST_PAGES = 800
PAGES_KEPT = 12
SCAN_SIDE = 1400
COVER_SIDE = 960
LONGEST_SIDE = 3000
BOOK_PAGE = Path(__file__).with_name("site_files") / "book.html"
HEAD = f"""<meta name="theme-color" content="{brand.VIOLET}">
<link rel="icon" href="/icon-192.png">
<link rel="stylesheet" href="/site.css">"""


class NotABook(ValueError):
    """What is wrong with the files, in words for the student."""


@dataclass(frozen=True)
class Upload:
    name: str
    content: bytes


def _is_pdf(upload: Upload) -> bool:
    return upload.content[:1024].lstrip().startswith(b"%PDF")


def _save_photo(upload: Upload, number: int, path: Path) -> None:
    """Upright and not larger than Sarvam needs; a dark one is refused at once."""
    try:
        with Image.open(io.BytesIO(upload.content)) as opened:
            photo = ImageOps.exif_transpose(opened).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise NotABook(f"फ़ाइल {number} न PDF है, न JPEG या PNG फ़ोटो।") from None
    photo.thumbnail((LONGEST_SIDE, LONGEST_SIDE))
    photo.save(path, quality=90)
    if book.too_dark([path]):
        raise NotABook(
            f"फ़ोटो {number} में रोशनी कम है, समीकरण ग़लत पढ़े जा सकते हैं। "
            "उसे ज़्यादा रोशनी में दोबारा लें।"
        )


def _save_whole(picture: Image.Image, path: Path) -> None:
    """Two requests may come at once, and none may see half a picture."""
    half = path.with_suffix(f".{uuid.uuid4().hex}")
    picture.save(half, "JPEG", quality=80)
    half.replace(path)


class Library:
    """most is how many pages may be sent to Sarvam until the server is started again.

    voice_at is where the chapters ask for Sarvam's voice, or empty without it.
    words puts the sentences of a chapter into its other styles, before it opens.
    """

    def __init__(
        self,
        client: SarvamAI,
        folder: Path,
        results: Path,
        most: int,
        voice_at: str = "",
        words: WordDesk | None = None,
    ):
        self.client, self.folder, self.results = client, folder, results
        self.left, self.voice_at, self.words = most, voice_at, words
        self.lock = threading.Lock()
        self.reading: set[tuple[str, int]] = set()
        self.problems: dict[tuple[str, int], str] = {}
        # Chapters whose sentences were asked for, and whether all of them came.
        self.worded: dict[tuple[str, int], bool] = {}
        # The chapters opened last. A chapter that is ready never changes.
        self.opened: OrderedDict[tuple[str, int], str] = OrderedDict()

    def add(self, uploads: list[Upload], language: str) -> str:
        """Nothing is sent yet. Several PDFs are taken as the chapters of one book."""
        if not uploads or language not in LANGUAGES:
            raise NotABook("कोई फ़ाइल नहीं मिली।")
        code = uuid.uuid4().hex[:12]
        folder = self.folder / f"new-{code}"
        folder.mkdir(parents=True)
        try:
            about = self._sort(uploads, folder, names_for(language))
            about["language"] = language
            (folder / "book.json").write_text(
                json.dumps(about, ensure_ascii=False, indent=1), encoding="utf-8"
            )
            folder.rename(self.folder / code)
        except BaseException:
            for file in folder.iterdir():
                file.unlink()
            folder.rmdir()
            raise
        return code

    def _sort(self, uploads: list[Upload], folder: Path, names: Names) -> dict:
        pages: list[list] = []
        chapters: list[Chapter] = []
        photos = 0
        pdfs = [upload for upload in uploads if _is_pdf(upload)]
        if pdfs and len(pdfs) < len(uploads):
            raise NotABook("PDF और फ़ोटो एक साथ नहीं, अलग-अलग किताब में डालें।")
        for number, upload in enumerate(uploads, 1):
            if not pdfs:
                name = f"{number:03}.jpg"
                _save_photo(upload, number, folder / name)
                pages.append([name, None])
                photos += 1
                continue
            name = f"{number:03}.pdf"
            (folder / name).write_bytes(upload.content)
            try:
                with PDF_LOCK:
                    found, count = chapters_of(
                        folder / name, Path(upload.name).stem, names
                    )
            except pypdfium2.PdfiumError:
                raise NotABook(
                    f"“{upload.name}” नहीं खुली। शायद उस पर पासवर्ड है।"
                ) from None
            start = len(pages)
            chapters += [
                Chapter(c.title, c.first + start, c.last + start) for c in found
            ]
            pages += [[name, page] for page in range(count)]
        if len(pages) > MOST_PAGES:
            raise NotABook(f"किताब में {MOST_PAGES} से ज़्यादा पन्ने हैं।")
        if photos:
            chapters = parts(photos, names.all_pages, names)
        return {
            "title": Path(uploads[0].name).stem if len(pdfs) == 1 else names.my_book,
            "pages": pages,
            "chapters": [asdict(chapter) for chapter in chapters],
        }

    def books(self) -> list[dict]:
        files = sorted(
            self.folder.glob("[0-9a-f]*/book.json"),
            key=lambda file: file.stat().st_mtime,
            reverse=True,
        )
        return [
            {
                "id": f.parent.name,
                "title": about["title"],
                "chapters": len(about["chapters"]),
            }
            for f in files
            for about in [json.loads(f.read_text(encoding="utf-8"))]
        ]

    def about(self, code: str) -> dict:
        file = self.folder / code / "book.json"
        if not code.isalnum() or not file.is_file():
            raise KeyError(code)
        return json.loads(file.read_text(encoding="utf-8"))

    def _chapter(self, code: str, number: int) -> dict:
        chapters = self.about(code)["chapters"]
        if not 1 <= number <= len(chapters):
            raise KeyError(number)
        return chapters[number - 1]

    def _pictures(self, code: str, number: int) -> list[Path]:
        """The pictures of one chapter; those of PDF pages are made once."""
        folder, chapter = self.folder / code, self._chapter(code, number)
        pictures = []
        for name, page in self.about(code)["pages"][
            chapter["first"] : chapter["last"] + 1
        ]:
            picture = folder / name
            if page is not None:
                picture = folder / f"{Path(name).stem}-{page + 1:03}.png"
                if not picture.exists():
                    with PDF_LOCK:
                        pdf = pypdfium2.PdfDocument(folder / name)
                        try:
                            drawn = (
                                pdf[page].render(scale=DPI / 72).to_pil().convert("RGB")
                            )
                        finally:
                            pdf.close()
                    half = picture.with_suffix(".part")
                    drawn.save(half, "PNG")
                    half.replace(picture)
            pictures.append(picture)
        return pictures

    def _drawn(self, code: str, number: int) -> list[Path] | None:
        chapter = self._chapter(code, number)
        pictures = []
        for name, page in self.about(code)["pages"][
            chapter["first"] : chapter["last"] + 1
        ]:
            stem = Path(name).stem
            file = name if page is None else f"{stem}-{page + 1:03}.png"
            pictures.append(self.folder / code / file)
        return pictures if all(p.exists() for p in pictures) else None

    def state(self, code: str, number: int) -> dict:
        chapter = self._chapter(code, number)
        total = chapter["last"] - chapter["first"] + 1
        drawn = self._drawn(code, number)
        done = 0
        if drawn:
            done = sum(
                reader.is_complete(book.raw_folder(p, self.results)) for p in drawn
            )
        key = (code, number)
        with self.lock:
            name = (
                "ready"
                if done == total and not self._wants_words(key)
                else "reading"
                if key in self.reading
                else "new"
            )
            problem = "" if name != "new" else self.problems.get(key, "")
        return {"state": name, "done": done, "total": total, "problem": problem}

    def _wants_words(self, key: tuple[str, int]) -> bool:
        return bool(self.words and self.words.is_on) and key not in self.worded

    def start(self, code: str, number: int) -> None:
        """Reads the chapter in the background; a second call while it runs does nothing."""
        self._chapter(code, number)
        key = (code, number)
        with self.lock:
            if key in self.reading:
                return
            self.reading.add(key)
            self.problems.pop(key, None)
        threading.Thread(target=self._read, args=key, daemon=True).start()

    def _read(self, code: str, number: int) -> None:
        # Kept if the thread dies in a way we did not expect, so nobody waits forever.
        problem = "कुछ गड़बड़ हुई। दोबारा कोशिश करें।"
        try:
            pictures = self._pictures(code, number)
            folders = book.unread(pictures, self.results)
            if dark := book.too_dark(list(folders.values())):
                names = ", ".join(str(pictures.index(p) + 1) for p in dark)
                raise NotABook(f"पन्ना {names} बहुत गहरा है, इसलिए नहीं भेजा गया।")
            unpaid = sum("job_id" not in reader.load_job(folder) for folder in folders)
            with self.lock:
                if unpaid > self.left:
                    raise NotABook(
                        f"इस अध्याय के {unpaid} पन्ने पढ़ने हैं, पर अभी {self.left} की ही "
                        "अनुमति है। कोई छोटा अध्याय चुनें।"
                    )
                self.left -= unpaid
            language = LANGUAGES[self.about(code)["language"]]
            book.read_book(self.client, pictures, self.results, language.sarvam_code)
            problem = ""
            if self._wants_words((code, number)):
                self._word(code, number)
        except NotABook as error:
            problem = str(error)
        except ReadingError as error:
            print(error, file=sys.stderr)
            problem = "कुछ पन्ने नहीं पढ़े जा सके। दोबारा कोशिश करें, पढ़े हुए पन्ने बचे हैं।"
        finally:
            with self.lock:
                self.reading.discard((code, number))
                if problem:
                    self.problems[(code, number)] = problem

    def _word(self, code: str, number: int) -> None:
        """Without the new words the chapter still opens, in those of the book."""
        came = False
        try:
            title, pages, language = self._printed(code, number)
            wanted = words_to_translate(title, pages, language)
            came = self.words.fill(language, wanted)
        finally:
            with self.lock:
                self.worded[code, number] = came

    def _printed(
        self, code: str, number: int
    ) -> tuple[str, list[list[Block]], Language]:
        """The title and the pages of a chapter that was read, as they are in the book."""
        blocks = book.book_blocks(self._pictures(code, number), self.results)
        return (
            self._chapter(code, number)["title"],
            [read_document(page) for page in blocks],
            LANGUAGES[self.about(code)["language"]],
        )

    def scan(self, code: str, number: int, page: int) -> bytes:
        """A small picture of one page of a chapter, to be seen beside its text."""
        pictures = self._drawn(code, number)
        if not pictures or not 1 <= page <= len(pictures):
            raise KeyError(page)
        small = pictures[page - 1].with_suffix(".small")
        if not small.exists():
            with Image.open(pictures[page - 1]) as opened:
                picture = opened.convert("RGB")
            picture.thumbnail((SCAN_SIDE, SCAN_SIDE))
            _save_whole(picture, small)
        return small.read_bytes()

    def cover(self, code: str, number: int) -> bytes:
        """A small picture of the first page of a chapter, also before it is read."""
        folder, chapter = self.folder / code, self._chapter(code, number)
        small = folder / f"cover-{number}.small"
        if not small.exists():
            name, page = self.about(code)["pages"][chapter["first"]]
            if page is None:
                with Image.open(folder / name) as opened:
                    picture = opened.convert("RGB")
            else:
                with PDF_LOCK:
                    pdf = pypdfium2.PdfDocument(folder / name)
                    try:
                        drawn = pdf[page]
                        scale = COVER_SIDE / max(drawn.get_size())
                        picture = drawn.render(scale=scale).to_pil().convert("RGB")
                    finally:
                        pdf.close()
            picture.thumbnail((COVER_SIDE, COVER_SIDE))
            _save_whole(picture, small)
        return small.read_bytes()

    def chapter_page(self, code: str, number: int) -> str:
        """The same reader as on every other page. Only for a chapter that is ready."""
        key = (code, number)
        with self.lock:
            if page := self.opened.get(key):
                self.opened.move_to_end(key)
                return page
            is_final = key not in self.reading and not self._wants_words(key)
            # Sentences that did not come are asked for again the next time it is opened.
            if self.worded.get(key) is False:
                del self.worded[key]
                is_final = False
        page = self._make_chapter_page(code, number)
        if not is_final:
            return page
        with self.lock:
            self.opened[key] = page
            while len(self.opened) > PAGES_KEPT:
                self.opened.popitem(last=False)
        return page

    def _make_chapter_page(self, code: str, number: int) -> str:
        about = self.about(code)
        title, pages, language = self._printed(code, number)
        if self.words:
            wanted = words_to_translate(title, pages, language)
            words = self.words.known(language, wanted)
            language = replace(language, translations=words)
        ask_at = "/question" if language.code == "hi" else f"/question/{language.code}"
        items = "\n".join(
            f'<li><a href="/books/{code}/#read-{n}"'
            f"{' aria-current="page"' if n == number else ''}>"
            f"{html.escape(c['title'])}</a></li>"
            for n, c in enumerate(about["chapters"], 1)
        )
        # After the text, so a screen reader reaches the chapter first.
        side = (
            f"{self._next_chapter(code, number, about['chapters'])}"
            '<aside id="chapters" aria-labelledby="chapters-title">\n'
            f'<h2 id="chapters-title">सभी अध्याय</h2>\n<ol>\n{items}\n</ol></aside>'
        )
        scans = [
            f"/books/{code}/{number}/scan-{n}.jpg" for n in range(1, len(pages) + 1)
        ]
        return reader_page(
            title,
            pages,
            head=HEAD,
            top=f'<a class="home" href="/">{brand.LOGO}</a>'
            f'<p><a href="/books/{code}/">{html.escape(about["title"])}</a></p>',
            foot=side,
            ask_at=ask_at,
            voice_at=self.voice_at,
            scans=scans,
            language=language,
        )

    def _next_chapter(self, code: str, number: int, chapters: list[dict]) -> str:
        if number == len(chapters):
            return ""
        title = html.escape(chapters[number]["title"])
        return (
            f'<a class="go" href="/books/{code}/#read-{number + 1}">'
            f"<span>अगला अध्याय: {title}</span></a>\n"
        )

    def _is_read(self, code: str, number: int) -> str:
        return " <mark>तैयार</mark>" if self.pages_read(code, number) else ""

    def pages_read(self, code: str, number: int) -> bool:
        state = self.state(code, number)
        return state["done"] == state["total"]

    def book_page(self, code: str) -> str:
        about = self.about(code)
        items = "\n".join(
            f'<li id="c{n}"><button type="button" data-number="{n}">'
            f"<span><b>{html.escape(c['title'])}</b> "
            f"<small>{c['last'] - c['first'] + 1} पन्ने</small>{self._is_read(code, n)}"
            "</span></button></li>"
            for n, c in enumerate(about["chapters"], 1)
        )
        return (
            brand.dressed(BOOK_PAGE.read_text(encoding="utf-8"))
            .replace("{{title}}", html.escape(about["title"]))
            .replace("{{cover}}", f"/books/{code}/1/cover.jpg")
            .replace("{{chapters}}", items)
        )
