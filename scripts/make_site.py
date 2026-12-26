"""Build the website in output/site/ from the reading test. Nothing is sent or paid.

With --serve it also opens the site on this computer for a try. Add --voice-questions to
send spoken questions to Sarvam; it shows the cost and asks first.
"""

import argparse
import sys
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from har_kitaab import book, reader
from har_kitaab.document import read_document
from har_kitaab.questions import QuestionDesk, SiteWithQuestions, cost_in_rupees
from har_kitaab.site import SITE_PAGES, build_site

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "results" / "raw"
SITE = ROOT / "output" / "site"
PORT = 8000
QUESTIONS_AT_ONCE = 60


def question_desk(most: int) -> QuestionDesk:
    client = reader.sarvam_client(ROOT / ".env")
    cost = cost_in_rupees(most)
    reader.ask_to_pay(
        f"Send up to {most} spoken questions to Sarvam, for at most {cost:.2f} rupees "
        "+ GST in all? Each clip goes to Sarvam only when you press the button."
    )
    return QuestionDesk(client, most)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true", help="show it on this computer")
    parser.add_argument(
        "--voice-questions",
        nargs="?",
        type=int,
        const=QUESTIONS_AT_ONCE,
        metavar="MOST",
        help=f"with --serve: send at most this many ({QUESTIONS_AT_ONCE}) to Sarvam",
    )
    options = parser.parse_args()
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
    build_site(readings, ROOT / "output" / "audio", SITE)
    print(f"Wrote {SITE.relative_to(ROOT)}")
    if options.serve:
        try:
            most = options.voice_questions
            desk = question_desk(most) if most else None
        except reader.ReadingError as error:
            sys.exit(str(error))
        print(f"Open http://localhost:{PORT} and press Ctrl+C here to stop.")
        handler = partial(SiteWithQuestions, directory=SITE, desk=desk)
        ThreadingHTTPServer(("127.0.0.1", PORT), handler).serve_forever()


if __name__ == "__main__":
    main()
