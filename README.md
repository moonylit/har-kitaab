# Har Kitaab

Har Kitaab is being built to take a scanned Hindi maths book
and turn it into a book a blind student can read,
with every equation spoken in natural Hindi.

**Who it's for:** blind students who study maths in Hindi.

**Status: just started**

## Setup (Windows)

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e . --group dev
copy .env.example .env
```

Put your Sarvam API key in `.env`. That file is never committed.

While working, run only the tests related to your change, for example
`pytest tests/test_package.py`. GitHub runs ruff and all the tests on every push.

## Test pages

`data/key.json` lists the 50 equations on five test pages. It was confirmed by a person on
2026-12-25 and is locked by `data/key.sha256`. `data/check_key.html` shows it beside the
pages.

The pictures are in `data/pages/`, each as a clean page and a scan. p1 to p3 are real book
pages and p4 and p5 are our own. To make them again, open the two links in
`data/LICENSES.md` in a browser, save the PDFs as `data/source/SM07.pdf` and
`data/source/SM01.pdf`, then run `python scripts/make_test_pages.py` (it needs
Microsoft Edge).

## Reading test

`python scripts/run_reading_test.py` sends the ten test pictures to Sarvam in one job,
after asking, and scores the answer. It needs all ten pictures and the key in `.env`.
Only exact equations count as right; the rest stay unsure until a person marks them
with `--mark`. After checking the answer key by eye, lock it with `--confirm-key`.

Result of one run on 2026-12-25: **GO**, with 49 of 50 scan equations right (40 needed).

| Pages | Exact match | Right after marking | Wrong |
|---|---|---|---|
| Scan | 47 of 50 | 49 of 50 | 1 |
| Clean | 49 of 50 | 50 of 50 | 0 |

Four rows were not exact matches. Claude suggested how to mark them and Ayaan approved
the marks, so they were not judged independently:

- p3 scan, number 2: wrong. Sarvam wrote `2X` where the book has `2x`.
- p3 scan, number 5: right. The book itself splits the equation over two lines.
- p3 clean, number 5: right. Sarvam's text has an extra space.
- p5 scan, number 1: right. It is the same equation in plain text.

One scoring rule was fixed after the run: a gap inside a number, as in `14\ 514`, no
longer counts. That moved two rows to an exact match.

This is a small test: five pages, two of them our own, and the scans were made from clean
pages by a script, not by a scanner. It does not show how well Sarvam reads Hindi
textbooks in general. Sarvam mostly writes equations as LaTeX.

## Three ways to say an equation

Fixed rules, no AI, turn each equation into words. Buttons on every page switch between
three styles, and the page remembers the choice:

| Style | x² + 5x = 0 |
|---|---|
| Hinglish (default) | x square plus five x बराबर है zero |
| Pure Hindi | एक्स का वर्ग धन 5 एक्स बराबर 0 |
| English | x squared plus 5 x is equal to 0 |

Only the equations change. The rest of the page stays in Hindi, and so do Hindi words inside
an equation, such as लम्ब and कर्ण. The 50 test equations are written out in all three styles
in `results/spoken_equations.md`. **No person has checked the wording yet.**

## School maths from class 6 to 12

The words cover the usual school signs: sets, logs, limits, derivatives, integrals, sums,
matrices, vectors, complex numbers and more. `data/school_maths.json` has 373 equations of
our own for 88 chapters, and all of them are read in all three styles.
`results/school_maths.md` lists them by class and chapter, with what is not read.

- These are our own examples. No real chapter of class 6 to 9, 11 or 12 has been tried yet.
- The chapter names follow the NCERT books. For class 9 we only found the first part, and
  that list is not from NCERT's own site.
- In a table, each cell is linked to the names of its row and column, so a screen reader can
  say them. This has not been tried with a screen reader.
- Diagrams, graphs, number lines, constructions, long division and sums written in columns
  are not read.
- A sign we don't know is never guessed. The page says the equation can't be read.
- Letters are only called capital when the same equation also has the small letter.

## From a PDF or a page picture to a reader page

`python scripts/make_reader_page.py chapter.pdf` turns a PDF, or pictures of pages, into one
reader page in `output/`. It shows the cost and asks before it sends anything to Sarvam.
Headings, text, tables and equations stay in the order of the book, with a link to every
page. Without a file it uses the saved scans of the reading test.

Tab goes to an equation. Down goes into a fraction, root or power, up comes back out, right
and left move between parts, and space repeats. An equation that can't be read says so.
Sarvam's descriptions of pictures carry a warning, because one we checked was wrong.

Add `--voice` for Sarvam's voice on the equations in Hinglish, or `--voice hindi` for pure
Hindi. It shows the cost and asks first. The voice button only appears in a style that is
recorded. The same page and the same line are never paid for twice, and audio is not kept in this repo.

**Tried on one real chapter:** chapter 4 of the NCERT Class 10 maths book in Hindi, 12 pages
from the PDF, not from photos. The code finds 209 equations, and they match the book. One
more, the quadratic formula in the summary, lost its fraction line in Sarvam's text, so it
is shown as plain text. The rules were improved while looking at this chapter, so another
book may do worse. Claude compared the pages; no person has checked them yet. The book is
not kept in this repo.

**Not tried yet:** phone photos, a screen reader, and listening by blind readers.

## The website

`python scripts/make_site.py --serve` builds a phone-ready website in `output/site/` and
shows it on this computer. It costs nothing. It has a home page and test pages p1 to p5.

Tap an equation, or tap twice with TalkBack, and big buttons appear to go in, come out, go
back, go on and repeat. The site can be added to the home screen, and a page that was opened
once also opens without internet. p1 to p3 are from TESS-India (CC BY-SA 3.0), with credit
on each page. No other book can end up on the site.

The tests run it in a real browser at phone size, also with big text and without a network.
**Not tried yet:** TalkBack and a real phone. The site is not online yet.

Built for the Sarvam year-end hackathon.

Built with Claude Code
