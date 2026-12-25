"""Read the ten test pages with Sarvam once, then score the saved answer."""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sarvamai import SarvamAI

from har_kitaab import reader, scoring
from har_kitaab.pages import load_key

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = ROOT / "results" / "raw"
KEY = DATA / "key.json"
LOCK = DATA / "key.sha256"
MARKS = DATA / "marks.json"
REVIEW = ROOT / "results" / "review.html"
PICTURES = [
    DATA / "pages" / f"p{n}_{name}"
    for n in range(1, 6)
    for name in ("clean.png", "scan.jpg")
]


def said_yes(question: str) -> bool:
    return input(f"{question} Type yes: ").strip().lower() == "yes"


def confirm_key() -> None:
    print("Compare every row in data/check_key.html with its page first.")
    if said_yes("Is every row of the key what is printed?"):
        LOCK.write_text(scoring.key_hash(KEY) + "\n", encoding="utf-8")
        print("The key is confirmed and locked.")


def run_sarvam(again: bool) -> None:
    missing = [p.name for p in PICTURES if not p.exists()]
    if missing:
        raise reader.ReadingError(f"These pages are missing: {', '.join(missing)}")
    load_dotenv(ROOT / ".env")
    if not os.environ.get("SARVAM_API_KEY"):
        raise reader.ReadingError("SARVAM_API_KEY is empty in .env.")
    if again or "job_id" not in reader.load_job(RAW):
        print("This sends 10 pages to Sarvam and costs about 5 rupees.")
        if not said_yes("Send them?"):
            raise reader.ReadingError("Nothing was sent.")
    if again:
        reader.set_aside(RAW)
    client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])
    reader.read_pages(client, PICTURES, RAW)


def mark_unsure(rows: list[dict], job_id: str) -> None:
    marks = scoring.load_marks(MARKS, job_id)
    answers = {"r": "right", "w": "wrong"}
    for row in (row for row in rows if row["status"] == "unsure"):
        print(f"\n{row['id']}\n  key:    {row['latex']}\n  Sarvam: {row['seen']}")
        answer = input("r = right, w = wrong, Enter = skip: ").strip().lower()
        if answer in answers:
            marks = {**marks, row["id"]: answers[answer]}
            scoring.save_marks(MARKS, job_id, marks)


def score_saved_run(mark: bool) -> None:
    confirmed = scoring.key_is_confirmed(KEY, LOCK)
    job_id = reader.load_job(RAW)["job_id"]
    key, texts = load_key(KEY), reader.page_texts(RAW)
    rows = scoring.score(key, texts, scoring.load_marks(MARKS, job_id))
    if mark:
        mark_unsure(rows, job_id)
        rows = scoring.score(key, texts, scoring.load_marks(MARKS, job_id))
    lines = scoring.verdict(rows, confirmed)
    REVIEW.write_text(scoring.review_html(rows, lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"All rows: {REVIEW.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--again", action="store_true", help="pay for a new run")
    parser.add_argument("--confirm-key", action="store_true", help="lock key.json")
    parser.add_argument("--mark", action="store_true", help="mark the unsure rows")
    options = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if options.confirm_key:
            confirm_key()
            return
        if options.again or not reader.is_complete(RAW):
            run_sarvam(options.again)
            print("Raw text of p4:\n" + reader.page_texts(RAW).get("p4_clean", ""))
        score_saved_run(options.mark)
    except (reader.ReadingError, ValueError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
