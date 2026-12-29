"""The student's own books: kept on this computer and read one chapter at a time."""

import html
import io
import json
import os
import sys
import threading
import uuid
from collections import OrderedDict
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import pypdfium2
from PIL import Image, ImageOps, UnidentifiedImageError
from sarvamai import SarvamAI

from sumjho import app_texts, book, brand, reader
from sumjho.book_language import language_in, language_of_pdf
from sumjho.chapters import Chapter, chapters_of, parts
from sumjho.document import Block, read_document
from sumjho.languages import LANGUAGES
from sumjho.languages.base import Language
from sumjho.pages import DPI
from sumjho.reader import NoCredits, NotReached, ReadingError
from sumjho.reader_page import reader_page, words_to_translate
from sumjho.rewording import WordDesk, can_make

RUPEES_PER_PAGE = 0.5
# PDFium may only be used by one thread at a time.
PDF_LOCK = threading.Lock()
MOST_PAGES = 800
PAGES_KEPT = 12
SCAN_SIDE = 1400
COVER_SIDE = 960
LONGEST_SIDE = 3000
BOOK_PAGE = Path(__file__).with_name("site_files") / "book.html"
PROBLEMS = {NoCredits: "no credits", NotReached: "no internet"}
HEAD = f"""<meta name="theme-color" content="{brand.VIOLET}">
<link rel="icon" href="/icon-192.png">
<link rel="stylesheet" href="/site.css">"""


class NotABook(ValueError):
    """What is wrong, as the name of one of our texts and what stands in its places."""

    def __init__(self, name: str, **values: object):
        super().__init__(app_texts.text(name, "hindi", **values))
        self.name, self.values = name, values

    def as_json(self) -> dict:
        return {"name": self.name, "values": self.values}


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
        raise NotABook("not a picture", number=number) from None
    photo.thumbnail((LONGEST_SIDE, LONGEST_SIDE))
    photo.save(path, quality=90)
    if book.too_dark([path]):
        raise NotABook("dark photo", number=number)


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
        self.problems: dict[tuple[str, int], NotABook] = {}
        # Chapters whose sentences were asked for, and whether all of them came.
        self.worded: dict[tuple[str, int, str], bool] = {}
        # The chapters opened last. A chapter that is ready never changes.
        self.opened: OrderedDict[tuple[str, int], str] = OrderedDict()

    def add(self, uploads: list[Upload], language: str = "") -> str:
        """Nothing is sent yet. Several PDFs are taken as the chapters of one book.

        Without a language, that of the words in the PDF is taken. Photos and scans have
        none; their first page settles it when it is read.
        """
        if not uploads:
            raise NotABook("no file")
        code = uuid.uuid4().hex[:12]
        folder = self.folder / f"new-{code}"
        folder.mkdir(parents=True)
        try:
            about = self._sort(uploads, folder)
            about["language"] = (
                language if language in LANGUAGES else self._look(folder)
            )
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

    def _look(self, folder: Path) -> str:
        with PDF_LOCK:
            found = map(language_of_pdf, sorted(folder.glob("*.pdf")))
            return next(filter(None, found), "")

    def set_language(self, code: str, language: str) -> None:
        """What was read stays; only what the words are taken for changes."""
        if language not in LANGUAGES:
            raise KeyError(language)
        with self.lock:
            about = self.about(code) | {"language": language}
            file = self.folder / code / "book.json"
            times = file.stat()
            half = file.with_suffix(f".{uuid.uuid4().hex}")
            half.write_text(
                json.dumps(about, ensure_ascii=False, indent=1), encoding="utf-8"
            )
            # The list of books is in the order in which they came.
            os.utime(half, ns=(times.st_atime_ns, times.st_mtime_ns))
            half.replace(file)
            for key in [key for key in self.opened if key[0] == code]:
                del self.opened[key]
            for key in [key for key in self.worded if key[0] == code]:
                del self.worded[key]

    def _find_language(self, code: str, pictures: list[Path]) -> Language:
        """That of the book, or else the one of the first page that shows it.

        These pages are read without telling Sarvam a language. The one that shows it is read
        again with it, because without it a table of the working can go missing.
        """
        for picture in pictures:
            if language := self.about(code)["language"]:
                return LANGUAGES[language]
            book.read_book(self.client, [picture], self.results, "")
            [blocks] = book.book_blocks([picture], self.results)
            text = "\n".join(block.get("text") or "" for block in blocks)
            if found := language_in(text):
                self.set_language(code, found)
                # One page alone would take twice as long. The others are read meanwhile.
                if found == "en" or len(pictures) > 1:
                    self._read_again(picture)
                return LANGUAGES[found]
        raise NotABook("which language")

    def _read_again(self, picture: Path) -> None:
        """Sarvam reads best when it is told the language, and English is only read well then.

        This costs one more page for each book, and is only done if one is left to be sent.
        """
        with self.lock:
            if self.left < 1:
                return
            self.left -= 1
        reader.set_aside(book.raw_folder(picture, self.results))

    def _sort(self, uploads: list[Upload], folder: Path) -> dict:
        pages: list[list] = []
        chapters: list[Chapter] = []
        photos = 0
        pdfs = [upload for upload in uploads if _is_pdf(upload)]
        if pdfs and len(pdfs) < len(uploads):
            raise NotABook("not together")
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
                    found, count = chapters_of(folder / name, Path(upload.name).stem)
            except pypdfium2.PdfiumError:
                raise NotABook("locked file", file=upload.name) from None
            start = len(pages)
            chapters += [
                Chapter(c.title, c.first + start, c.last + start) for c in found
            ]
            pages += [[name, page] for page in range(count)]
        if len(pages) > MOST_PAGES:
            raise NotABook("too many pages", most=MOST_PAGES)
        if photos:
            chapters = parts(photos, app_texts.text("all pages", "hindi"))
        # Books of photos have no name, so a number tells them apart.
        titles = [one["title"] for one in self.books()]
        number = sum(map(app_texts.is_my_book, titles)) + 1
        my_book = app_texts.text("my book number", "hindi", number=number)
        return {
            "title": Path(uploads[0].name).stem if len(pdfs) == 1 else my_book,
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
                "names": app_texts.own_names(about["title"], {}),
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

    def state(self, code: str, number: int, style: str = "") -> dict:
        """With a style the chapter is only ready once its sentences are in that style too."""
        chapter = self._chapter(code, number)
        total = chapter["last"] - chapter["first"] + 1
        drawn = self._drawn(code, number)
        done = 0
        if drawn:
            done = sum(
                reader.is_complete(book.raw_folder(p, self.results)) for p in drawn
            )
        key, language = (code, number), self.about(code)["language"]
        with self.lock:
            name = (
                "ready"
                if done == total and language and not self._wants_words((*key, style))
                else "reading"
                if key in self.reading
                else "new"
            )
            problem = self.problems.get(key) if name == "new" else None
        return {
            "state": name,
            "done": done,
            "total": total,
            "text": problem.as_json() if problem else None,
            "language": language,
        }

    def _wants_words(self, key: tuple[str, int, str]) -> bool:
        code, _, style = key
        if not self.words or not self.words.is_on or key in self.worded:
            return False
        return can_make(style, LANGUAGES[self.about(code)["language"]])

    def start(self, code: str, number: int, style: str = "") -> None:
        """Reads the chapter in the background; a second call while it runs does nothing."""
        self._chapter(code, number)
        key = (code, number)
        with self.lock:
            if key in self.reading:
                return
            self.reading.add(key)
            self.problems.pop(key, None)
        threading.Thread(target=self._read, args=(*key, style), daemon=True).start()

    def _read(self, code: str, number: int, style: str) -> None:
        # Kept if the thread dies in a way we did not expect, so nobody waits forever.
        problem: NotABook | None = NotABook("went wrong")
        try:
            pictures = self._pictures(code, number)
            folders = book.unread(pictures, self.results)
            if dark := book.too_dark(list(folders.values())):
                names = ", ".join(str(pictures.index(p) + 1) for p in dark)
                raise NotABook("dark pages", numbers=names)
            unpaid = sum("job_id" not in reader.load_job(folder) for folder in folders)
            with self.lock:
                if unpaid > self.left:
                    raise NotABook("more than agreed", pages=unpaid, left=self.left)
                self.left -= unpaid
            language = self._find_language(code, pictures)
            book.read_book(self.client, pictures, self.results, language.sarvam_code)
            problem = None
            if self._wants_words((code, number, style)):
                self._word(code, number, style)
        except NotABook as error:
            problem = error
        except ReadingError as error:
            print(error, file=sys.stderr)
            problem = NotABook(PROBLEMS.get(type(error), "pages failed"))
        finally:
            with self.lock:
                self.reading.discard((code, number))
                if problem:
                    self.problems[(code, number)] = problem

    def _word(self, code: str, number: int, style: str) -> None:
        """Without the new words the chapter still opens, in those of the book."""
        came = False
        try:
            title, pages, language = self._printed(code, number)
            wanted = self._sentences(title, pages, language)
            came = self.words.fill(language, wanted, style)
        finally:
            with self.lock:
                self.worded[code, number, style] = came
                self.opened.pop((code, number), None)

    def _sentences(
        self, title: str, pages: list[list[Block]], language: Language
    ) -> list[str]:
        """What has to be put into other words; the names we gave ourselves do not."""
        ours = app_texts.names_in(title)
        found = words_to_translate(title, pages, language)
        return [text for text in found if not ours or text != title]

    def _printed(
        self, code: str, number: int
    ) -> tuple[str, list[list[Block]], Language]:
        """The title and the pages of a chapter that was read, as they are in the book."""
        blocks = book.book_blocks(self._pictures(code, number), self.results)
        language = LANGUAGES[self.about(code)["language"]]
        title = self._chapter(code, number)["title"]
        # A name of our own is in the language of the book, like everything beside it.
        return (
            app_texts.names_in(title).get(language.printed, title),
            [read_document(page) for page in blocks],
            language,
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
            is_final = key not in self.reading
            # Sentences that did not come are asked for again the next time it is opened.
            for worded in [w for w, came in self.worded.items() if not came]:
                if worded[:2] == key:
                    del self.worded[worded]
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
        wanted = self._sentences(title, pages, language)
        words = self.words.known(language, wanted) if self.words else {}
        is_on = self.words and self.words.is_on
        missing = [
            style
            for style in language.styles
            if is_on and self.words.missing(language, wanted, style)
        ]
        for style, name in app_texts.names_in(title).items():
            words[style] = words.get(style, {}) | {title: name}
        language = replace(language, translations=words)
        items = "\n".join(
            f'<li><a href="/books/{code}/#read-{n}" {self._name(c["title"], language)}'
            f"{' aria-current="page"' if n == number else ''}>"
            f"{html.escape(c['title'])}</a></li>"
            for n, c in enumerate(about["chapters"], 1)
        )
        # After the text, so a screen reader reaches the chapter first.
        side = (
            f"{self._next_chapter(code, number, about['chapters'], language)}"
            '<aside id="chapters" aria-labelledby="chapters-title">\n'
            f'<h2 id="chapters-title" data-ui="all chapters"></h2>\n<ol>\n{items}\n</ol></aside>'
        )
        scans = [
            f"/books/{code}/{number}/scan-{n}.jpg" for n in range(1, len(pages) + 1)
        ]
        return reader_page(
            title,
            pages,
            head=HEAD,
            top=f'<a class="home" href="/">{brand.LOGO}</a>',
            book_link=f'<p><a href="/books/{code}/" {self._name(about["title"], language)}>'
            f"{html.escape(about['title'])}</a></p>",
            foot=app_texts.with_texts(side),
            ask_at="/question",
            voice_at=self.voice_at,
            scans=scans,
            language=language,
            words_at=f"/books/{code}/{number}/" if missing else "",
            missing=missing,
        )

    def _name(self, title: str, language: Language | None) -> str:
        """The title of a book or a chapter in every language we have it in."""
        if not language:
            return app_texts.own_name(title, {})
        return app_texts.own_name(title, self._known(title, language), language.code)

    def _known(self, title: str, language: Language) -> dict[str, str]:
        made = self.words.known(language, [title]) if self.words else {}
        names = {style: words[title] for style, words in made.items()}
        return names | {language.printed: title}

    def _next_chapter(
        self, code: str, number: int, chapters: list[dict], language: Language
    ) -> str:
        if number == len(chapters):
            return ""
        title = chapters[number]["title"]
        names = app_texts.own_names(title, self._known(title, language))
        words = html.escape(app_texts.text("next chapter", title=title))
        return (
            f'<a class="go" href="/books/{code}/#read-{number + 1}">'
            f"<span {app_texts.asks('next chapter', title=names)}>{words}</span></a>\n"
        )

    def _is_read(self, code: str, number: int) -> str:
        if not self.pages_read(code, number):
            return ""
        return f" <mark {app_texts.asks('ready')}>{app_texts.text('ready')}</mark>"

    def pages_read(self, code: str, number: int) -> bool:
        state = self.state(code, number)
        return state["done"] == state["total"] and bool(state["language"])

    def _languages(self, now: str) -> str:
        unknown = (
            ""
            if now
            else f'<option value="" selected {app_texts.asks("not known yet")}>'
            f"{app_texts.text('not known yet')}</option>"
        )
        return unknown + "".join(
            f'<option value="{code}" lang="{code}"{" selected" if code == now else ""}>'
            f"{language.name}</option>"
            for code, language in LANGUAGES.items()
        )

    def book_page(self, code: str) -> str:
        about = self.about(code)
        language = LANGUAGES.get(about["language"])
        items = "\n".join(
            f'<li id="c{n}"><button type="button" data-number="{n}">'
            f"<span><b {self._name(c['title'], language)}>"
            f"{html.escape(c['title'])}</b> "
            f"<small {app_texts.asks('pages count', count=count)}>"
            f"{app_texts.text('pages count', count=count)}</small>"
            f"{self._is_read(code, n)}"
            "</span></button></li>"
            for n, c in enumerate(about["chapters"], 1)
            for count in [c["last"] - c["first"] + 1]
        )
        return (
            app_texts.with_texts(brand.dressed(BOOK_PAGE.read_text(encoding="utf-8")))
            .replace("{{title names}}", self._name(about["title"], language))
            .replace("{{title}}", html.escape(about["title"]))
            .replace("{{cover}}", f"/books/{code}/1/cover.jpg")
            .replace("{{chapters}}", items)
            .replace("{{languages}}", self._languages(about["language"]))
        )
