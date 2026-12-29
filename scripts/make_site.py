"""Build the website in output/site/ from the reading test. This sends and costs nothing.

With --serve it also opens the site on this computer for a try. Add --translate to
translate the words of the pages, --voice to record them, or --voice-questions to send
spoken questions to Sarvam. With --books the site also takes the student's own PDFs and
photos, with --live-words their sentences are put into the language you choose, and with
--live-voice Sarvam says every line that is not recorded. All of these show the cost and
ask first.
"""

import argparse
import sys
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from sumjho import audio, book, reader, translation
from sumjho.document import Block, read_document
from sumjho.languages import LANGUAGES, STYLE_CODES, WORDINGS
from sumjho.library import RUPEES_PER_PAGE, Library
from sumjho.questions import QuestionDesk, cost_in_rupees
from sumjho.reader_page import reading_texts, spoken_texts, words_to_translate
from sumjho.rewording import WordDesk
from sumjho.server import SumjhoSite
from sumjho.site import SITE_PAGES, build_site, language_of
from sumjho.voice import ADDRESS, VoiceDesk

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "results" / "raw"
SITE = ROOT / "output" / "site"
AUDIO = ROOT / "output" / "audio"
# Kept in the repo, because these pages may be shared and a person can correct them there.
TRANSLATIONS = ROOT / "data" / "translations"
PORT = 8000
QUESTIONS_AT_ONCE = 60
BOOKS = ROOT / "output" / "books"
# The sentences of the student's own books in their other styles.
WORDS = ROOT / "output" / "words"
PAGES_AT_ONCE = 40
VOICE_RUPEES = 20
WORDS_RUPEES = 20


def question_desk(most: int) -> QuestionDesk:
    client = reader.sarvam_client(ROOT / ".env")
    cost = cost_in_rupees(most)
    reader.ask_to_pay(
        f"Send up to {most} spoken questions to Sarvam, for at most {cost:.2f} rupees "
        "+ GST in all? Each clip goes to Sarvam only when you press the button."
    )
    return QuestionDesk(client, most)


def voice_desk(rupees: float) -> VoiceDesk:
    client = reader.sarvam_client(ROOT / ".env")
    reader.ask_to_pay(
        f"Let Sarvam say lines that are not recorded, for at most {rupees:.2f} rupees "
        "+ GST in all? A line is only made when you listen, and never twice."
    )
    return VoiceDesk(client, AUDIO, rupees)


def word_desk(rupees: float) -> WordDesk:
    client = reader.sarvam_client(ROOT / ".env")
    reader.ask_to_pay(
        "Let Sarvam put the sentences of your books into the language you choose, for at "
        f"most {rupees:.2f} rupees + GST in all? A chapter is only sent when it is opened in "
        "a new language, and no sentence is paid for twice."
    )
    return WordDesk(client, WORDS, rupees)


def own_books(most: int, voice_at: str, words: WordDesk) -> Library:
    client = reader.sarvam_client(ROOT / ".env")
    reader.ask_to_pay(
        f"Send up to {most} pages of uploaded books to Sarvam, for at most "
        f"{most * RUPEES_PER_PAGE:.2f} rupees + GST in all? A chapter is only sent when "
        "it is opened, and never twice."
    )
    return Library(client, BOOKS, ROOT / "results", most, voice_at, words)


def saved_translations() -> dict[str, translation.Translations]:
    return {code: translation.load(TRANSLATIONS / f"{code}.json") for code in LANGUAGES}


def translate_pages(readings: dict[str, list[Block]]) -> None:
    saved = saved_translations()
    words: dict[str, list[str]] = {code: [] for code in LANGUAGES}
    for page in SITE_PAGES:
        words[page.language] += words_to_translate(page.title, [readings[page.name]])
    cost = sum(
        translation.cost_in_rupees(
            words[code], saved[code], translation.styles_from(code)
        )
        for code in LANGUAGES
    )
    if not cost:
        print("All the words are already translated. Nothing to pay.")
        return
    client = reader.sarvam_client(ROOT / ".env")
    reader.ask_to_pay(f"Translate the pages for about {cost:.2f} rupees + GST?")
    for code, language in LANGUAGES.items():
        lost = translation.translate(
            client,
            words[code],
            language.sarvam_code,
            translation.styles_from(code),
            TRANSLATIONS / f"{code}.json",
        )
        print(f"{code}: {len(lost)} sentences lost an equation and stay as printed")


def make_voices(readings: dict[str, list[Block]], styles: list[str]) -> None:
    """Record every page in these styles, or in the first one of its language."""
    needed: dict[str, list[str]] = {}
    saved = saved_translations()
    for page in SITE_PAGES:
        language, blocks = language_of(page, saved), readings[page.name]
        for style in styles or [next(iter(language.styles))]:
            if style != "english" and STYLE_CODES[style] != language.code:
                continue
            for text in (
                *spoken_texts(blocks, style, language),
                *reading_texts(page.title, [blocks], style, language),
            ):
                code = language.voice_code(text, style)
                needed.setdefault(code, []).append(text)
    needed = {code: audio.missing_texts(t, AUDIO, code) for code, t in needed.items()}
    lines = [text for texts in needed.values() for text in texts]
    if not lines:
        print("All the audio is already saved. Nothing to pay.")
        return
    client = reader.sarvam_client(ROOT / ".env")
    cost = audio.cost_in_rupees(lines)
    reader.ask_to_pay(
        f"Make {len(lines)} lines of audio for about {cost:.2f} rupees + GST?"
    )
    for code, texts in needed.items():
        print(f"{code}: made {audio.make_audio(client, texts, AUDIO, code)} lines")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true", help="show it on this computer")
    parser.add_argument(
        "--translate", action="store_true", help="translate the words of the pages"
    )
    parser.add_argument(
        "--voice",
        nargs="*",
        choices=WORDINGS,
        metavar="STYLE",
        help="make the recordings in these styles, or in the first one of each language",
    )
    parser.add_argument(
        "--voice-questions",
        nargs="?",
        type=int,
        const=QUESTIONS_AT_ONCE,
        metavar="MOST",
        help=f"with --serve: send at most this many ({QUESTIONS_AT_ONCE}) to Sarvam",
    )
    parser.add_argument(
        "--books",
        nargs="?",
        type=int,
        const=PAGES_AT_ONCE,
        metavar="MOST",
        help=f"with --serve: take own books and send at most this many ({PAGES_AT_ONCE}) pages",
    )
    parser.add_argument(
        "--live-words",
        nargs="?",
        type=float,
        const=WORDS_RUPEES,
        metavar="RUPEES",
        help="with --books: put their sentences into the chosen language for at most "
        f"this ({WORDS_RUPEES})",
    )
    parser.add_argument(
        "--live-voice",
        nargs="?",
        type=float,
        const=VOICE_RUPEES,
        metavar="RUPEES",
        help=f"with --serve: say every line in Sarvam's voice for at most this ({VOICE_RUPEES})",
    )
    options = parser.parse_args()
    if options.live_voice is not None and (
        not options.serve or options.live_voice <= 0
    ):
        parser.error("--live-voice needs --serve and a number above 0")
    if options.books is not None and (not options.serve or options.books < 1):
        parser.error("--books needs --serve and a number above 0")
    if options.live_words is not None and (
        options.books is None or options.live_words <= 0
    ):
        parser.error("--live-words needs --books and a number above 0")
    if options.voice_questions is not None and (
        not options.serve or options.voice_questions < 1
    ):
        parser.error("--voice-questions needs --serve and a number above 0")
    if not reader.is_complete(RAW):
        sys.exit("Run the reading test first.")
    # The clean pictures, because Sarvam read all their test equations right.
    readings = {
        name.removesuffix("_clean"): read_document(blocks)
        for name, blocks in reader.page_blocks(RAW).items()
        if name.endswith("_clean")
    }
    for page in SITE_PAGES:
        if page.language != "hi":
            picture = ROOT / "data" / "language_pages" / f"{page.name}.png"
            folder = book.raw_folder(picture, ROOT / "results")
            if not reader.is_complete(folder):
                sys.exit("Run scripts/run_language_test.py first.")
            [blocks] = reader.page_blocks(folder).values()
            readings[page.name] = read_document(blocks)
    try:
        if options.translate:
            translate_pages(readings)
        if options.voice is not None:
            make_voices(readings, options.voice)
    except reader.ReadingError as error:
        sys.exit(str(error))
    voice_at = ADDRESS if options.live_voice else ""
    build_site(readings, AUDIO, SITE, saved_translations(), voice_at)
    print(f"Wrote {SITE.relative_to(ROOT)}")
    if options.serve:
        try:
            most = options.voice_questions
            desk = question_desk(most) if most else None
            library = None
            if options.books:
                # Words that were made before are shown without paying for more.
                rupees = options.live_words
                words = word_desk(rupees) if rupees else WordDesk(None, WORDS, 0)
                library = own_books(options.books, voice_at, words)
            voice = voice_desk(options.live_voice) if options.live_voice else None
        except reader.ReadingError as error:
            sys.exit(str(error))
        print(f"Open http://localhost:{PORT} and press Ctrl+C here to stop.")
        handler = partial(
            SumjhoSite, directory=SITE, desk=desk, library=library, voice=voice
        )
        ThreadingHTTPServer(("127.0.0.1", PORT), handler).serve_forever()


if __name__ == "__main__":
    main()
