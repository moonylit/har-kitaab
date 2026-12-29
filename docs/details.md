# Sumjho in detail

Every feature, test and limit, longer than in the [README](../README.md).

**Status:** nine pages work on a computer. No blind student has tried it yet.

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

Four rows were not exact matches. An AI assistant suggested how to mark them and Ayaan approved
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

### Phone-like photos

`python scripts/run_photo_test.py` does the same for three photos in `data/photos/`, for
about 1.50 rupees. Result of one run on 2026-12-26, counting only exact matches:

| Photo | Exact match |
|---|---|
| p1, straight | 10 of 10 |
| p2, tilted, camera at an angle | 10 of 10 |
| p5, low light | 2 of 12 |

In low light Sarvam still gave neat equations, but wrong ones: `tan 30°` became `30°`, and
`∠A + ∠B + ∠C = 180°` became `21 + 28 + 26 = 180`. A listener can't notice that. So
`make_reader_page.py` now stops before sending a photo that is too dark, and asks for a new
one. The limit is a guess between one bad photo and two good ones.

The photos are made by a script from the clean pages. **No photo from a real phone has been
tried yet**, and neither have curved pages, shadows of a hand or handwriting.

## Seven ways to say an equation

Fixed rules, no AI, turn each equation into words. A list on every page switches between
seven styles, and the page remembers the choice. The three that most of the work went into:

| Style | x² + 5x = 0 |
|---|---|
| Hinglish (default) | x square plus five x बराबर है zero |
| Pure Hindi | एक्स का वर्ग धन 5 एक्स बराबर 0 |
| English | x squared plus 5 x is equal to 0 |

Marathi, Bengali, Telugu and Tamil are below. The names of the
sides of a triangle that Hindi books write inside equations, such as लम्ब, are said in English in
Hinglish and English. The printed equation does not change. The 50 test equations are written
out in these three styles in `results/spoken_equations.md`. **No person has checked the wording yet.**

## The whole app in one language

The student chooses a language once, on any screen: Hinglish, pure Hindi, English, Marathi,
Bengali, Telugu or Tamil. From then on everything is in it: every button, message and label of
the home page, of the page of a book and of its chapters, the equations, the questions, the help
and the voice. The device remembers it. All our texts are in `src/sumjho/languages/`.

The words of the book itself change too, where they are translated. A sentence that is not is
shown and said in the language of the book, never half in each, and the page says so. How an
uploaded book gets its sentences is under "Your own book"; the rest of this part is about the
website and `make_reader_page.py`. Its nine pages
have every sentence in all seven languages.

- `--translate`, for `make_site.py` and `make_reader_page.py`, sends the sentences to Sarvam's
  translation. It shows the cost and asks first, and no sentence is paid for twice.
- Equations are never translated. Each one is replaced by a mark such as {1} and put back
  afterwards. If a mark is lost or doubled, the sentence stays as the book has it.
- Hinglish is made from the English translation. Our own buttons and help are in Hinglish too.
- A page in translated words says that a machine translated them and that they can be wrong.
- The words for the website are kept in `data/translations/`, where a person can correct them.

**Do not trust the translation of maths without checking it.** The nine pages of the website were
translated on 26 December 2026. No sentence lost an equation, but of the 161 English sentences
82 were corrected afterwards, and in about 40 of them the maths itself was wrong. "Real only when
the number is not negative" had become "only when it is negative", and similar triangles had
become isosceles and congruent ones. The 109 Hinglish sentences sounded translated, so they
were written again in the words a teacher would use in class. On 29 December the sentences in
Marathi, Bengali, Telugu and Tamil, and those of the four small pages in Hindi and Hinglish, were
written too, without Sarvam's translation. An AI assistant did all this; no teacher or speaker of
the languages has checked it yet.
A new book gets the translation without any such check.

## Books in Marathi, Bengali, Telugu and Tamil

`python scripts/make_reader_page.py book.pdf --language mr` makes the whole page in the
language of the book: the reading, the buttons, the words of the equations, the questions and
the voice. The codes are `mr`, `bn`, `te` and `ta`; Hindi is used if none is given. The same four
can also be chosen for a book in any other language, with the same explanations, questions and
help as Hindi.

| Language | x² + 5x = 0 |
|---|---|
| Marathi | एक्स चा वर्ग अधिक 5 एक्स बरोबर 0 |
| Bengali | এক্স এর বর্গ প্লাস 5 এক্স সমান 0 |
| Telugu | ఎక్స్ వర్గం ప్లస్ 5 ఎక్స్ సమానం 0 |
| Tamil | x வர்க்கம் கூட்டல் 5 x சமம் 0 |

- **No speaker of these four languages has checked the words yet.** The app says so on every
  page that is heard in one of them.
- Digits of the script, such as ३ or ৩, are read as numbers.
- Tamil equations keep English letters, because Tamil writes b and p, or d and t, alike.
- `data/language_pages/` has one page of our own in each language, with the 8 equations of
  `data/languages.json`. `python scripts/run_language_test.py` sends the four pages to Sarvam
  for about 2 rupees, after asking.
- Result of one run on 2026-12-26, counting only exact matches: Marathi 8 of 8, Bengali 8 of 8,
  Tamil 8 of 8, Telugu 6 of 8. In Telugu Sarvam lost `sin` and `cos` in one equation and the
  fraction line in another. The page says that these two can't be read. The pictures are clean
  pages made by a script, not scans, and one page in each language is a very small test.
- Sarvam's voice is recorded for these four pages. Spoken questions have not been tried in
  these languages, and neither has a real book.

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
- Diagrams, number lines, constructions and graphs that are printed in a book are not read. A graph
  can be heard from its equation, see "Hear the graph".
- A sign we don't know is never guessed. The page says that it did not fully understand the
  equation, and then says it sign by sign, as it is written.
- Letters are only called capital when the same equation also has the small letter.

## From a PDF or a page picture to a reader page

`python scripts/make_reader_page.py chapter.pdf` turns a PDF, or pictures of pages, into one
reader page in `output/`. It shows the cost and asks before it sends anything to Sarvam.
Headings, text, tables and equations stay in the order of the book, with a link to every
page. Without a file it uses the saved scans of the reading test. It stops at pages that are
too dark to read safely; `--dark-ok` sends them anyway.

Tab goes to an equation. Down goes into a fraction, root or power, up comes back out, right
and left move between parts, and space repeats. An equation that can't be read says so.
Sarvam's descriptions of pictures carry a warning, because one we checked was wrong.

Add `--voice` for Sarvam's voice on the whole page in Hinglish, or `--voice hindi` for pure
Hindi. It shows the cost and asks first. Its button is there in every style and
switches to the recorded one. The same page and the same line are never paid for twice, and
audio is not kept in this repo.

**Tried on one real chapter:** chapter 4 of the NCERT Class 10 maths book in Hindi, 12 pages
from the PDF, not from photos. The code finds 209 equations, and they match the book. One
more, the quadratic formula in the summary, lost its fraction line in Sarvam's text, so it
is shown as plain text. The rules were improved while looking at this chapter, so another
book may do worse. An AI assistant compared the pages; no person has checked them yet. The book is
not kept in this repo.

**Not tried yet:** photos from a real phone, a screen reader, and listening by blind readers.

## Your own book

```powershell
python scripts/make_site.py --serve --books 40 --live-words 20 --live-voice 20
```

The home page then takes a PDF, or many photos of pages at once, chosen with one button or dropped on it. The number is the most pages
that may be sent to Sarvam; the cost is shown and agreed to first.

- A PDF is split into chapters by its bookmarks, or by lines such as "अध्याय 4" and "Chapter 4".
  Without either it is cut into parts of 10 pages, named after their pages. Several PDFs
  together become the chapters of one book.
- On a wide screen the page of the book stands beside its text. A mark on it moves along with
  the reading, paragraph by paragraph, and a click on the page reads on from there. On a phone
  the page comes up from below while it is read, and can be closed. A screen reader leaves the
  picture out.
- After the text comes a large button for the next chapter, and then the list of all of them.
- While a chapter is read, one small page fills for each page that is ready. If something goes
  wrong, the page says what, with a button to try again.
- Photos stay in the order of their names. A photo that is too dark is refused at once.
- Only the chapter that is opened is sent, and a page that was read is not paid for again. Only the
  first page of a scanned book may be read twice, as told below.
- The books stay in `output/books/` on this computer and never become part of the website.
- With `--live-voice` an uploaded book is heard in Sarvam's voice, or else in the voice of the
  phone or computer.
- With `--live-words 20` the sentences change with the language too, not only the equations. The
  number is the most rupees, before GST, that may be spent on this until the server is started
  again.

**The language of the book** is found by Sumjho itself. The words inside a PDF settle it, and
nothing is sent for that. A scan or a photo has none, so its first page is read without telling
Sarvam a language. The words that come back settle it, and the other pages are read with it. If a
page has only equations, the next one decides, and if none does, the app asks. The page of the
book says which language was found, and it can be corrected there without reading a page again.
Sarvam reads best when it knows the language, so the page that settled it is read a second time,
for half a rupee. A single Indian page is not, because the wait would be twice as long: pick the
language of the book before opening it, and it is read with it at once.

In an English book maths that is written without any mark, as in "If x = 2", is found between the
English words.

**How the sentences are changed.** Sarvam's chat model writes each sentence straight from the
printed one, in the language that is chosen and in no other. Changing the language later makes
the sentences then, while the reading goes on. By our own estimate a chapter costs about 3 rupees
for each language.

- Equations are sent as marks such as {1} and put back afterwards, as above.
- A new sentence is used only if its equations, numbers and names such as AB are still there, a
  "not" has neither come nor gone, "greater" has not become "less", and it is in the letters of the
  language that was asked for. In Hinglish a Hindi sentence must also keep its equations in the same
  order. In Telugu and Tamil "not" is often only the end of a verb, which the rules see less
  surely. Otherwise it is asked for once more, and then the words of the book stay.
- These rules cannot see every mistake, so the page says that a machine changed the words. The
  book's own words are one button away.
- A chapter that was read before gets its new sentences when it is opened from the page of its
  book. Its pages are not sent again.
- Every sentence is saved in `output/words/`, so it is never paid for twice, and it is still shown
  when the server runs without `--live-words`.
- If Sarvam cannot be reached or the rupees are used up, the chapter opens in the words of the
  book, and the rest is asked for the next time.

**Not tried yet:** the real chat model, a real English book, a photo whose language has to be
found, and a real book in Marathi, Bengali, Telugu or Tamil. The tests use made-up answers.

**Tried once:** a real Hindi book was uploaded and its text was read. Nobody has compared its
equations with the book yet, and the tests use made-up answers. A public website would need its own server with a limit for each visitor.

## Sarvam's voice for every line

`--live-voice 20` with `--serve` lets Sarvam say every line that has no recording: uploaded
books, English, "क्या बदला", the answers to questions and the example on the home page. The
number is the most rupees, before GST, that may be spent until the server is started again. The
script says so and asks first.

- A line is made when it is played. While a page reads itself, the next two lines are made too,
  so there is no wait between them.
- Every line is saved in `output/audio/`, so it is never paid for twice.
- Without the internet, or when the rupees are used up, the page says so and the voice of the
  phone or computer goes on. Without that voice either, the text is left to the screen reader.
- The key stays on the server, and another website cannot ask for a line.
- A question that was not understood is repeated, so its typed words go to Sarvam as well.
- A screen reader keeps its own voice.

**Tried once:** on 29 December 2026 it read a whole page of an uploaded Hindi book on a laptop, and
Ayaan found that it worked. The other uses are not tried yet; the tests use a made-up voice. The two
new texts in Marathi, Bengali, Telugu and Tamil have not been checked by a speaker.

## What a scanned exam book has

- A long division, the LCM table, factors, and sums under each other are told step by step, as a
  teacher does: "437 को 368 से भाग दिया, भागफल 1 आया। 437 में से 368 घटाया, 69 बचा।" Every step is
  worked out again first. A misread number is said and put right, and a sum that does not come
  out is only read as it stands. In a table with rows, each row is said once, while it is marked.
- Working in the margin is heard after the answer it belongs to. This is done only if the page
  shows a question on the left and no question on the right.
- Answers to choose from, (a) to (e) or (1) to (5), are heard one by one, even if Sarvam puts
  them all in one equation.
- म०स० and ल०स० are said in full, or as HCF and LCM. The small ring often comes back as a zero, and "का म0स0 = 23" was
  once heard as "0 = 23".
- About 100 signs from outside school maths are said by their English names, in every style.
- If both sides are plain numbers and do not come out equal, the page says so. If one
  look-alike sign would make them equal, such as ÷ for +, it is suggested and never put in. In
  a blurred scan the dots of ÷ touch its line, and Sarvam then reads +. An equation with
  letters is not checked this way.

These came from one real scanned Hindi book. The tests use its lines, retyped, not its pages.

## The page reads itself

One button, "पूरा पन्ना सुनें या रोकें", reads the page from the title to the end: headings,
sentences with the equations inside them, lists, tables row by row, and descriptions of
pictures. So a student does not need a second app for the words between the equations.

- The same button stops it, and then it goes on from the line where it stopped.
- "धीरे" and "तेज़" change the speed at once, from 0.75 to 2 times, for the recordings and for
  the voice of the phone. The choice stays for the next page. A screen reader keeps its own speed.
- Other buttons go one line back or on, or open the equation heard last, part by part.
  Reading then goes on from that equation.
- It uses Sarvam's voice if every line of the page has a recording or can be made now, or else
  the voice of the phone. With neither, the button is not shown.
- A click or tap on any line reads on from there, and a second one on the same line stops it.
- What is heard is also shown in words, for those who look as well. The space bar starts and stops
  the reading, unless something on the page has the focus.
- Nothing starts by itself. While the page reads, the focus stays on the button and nothing is
  announced, so a screen reader should stay silent. **This has not been tried with a real
  screen reader.**
- The credit and the instructions of our own page are not read, only the book's page. Of the
  foot of a page, the page number is read and the web address is not.
- Some things are said as a person would read them, and stay as printed on the screen: 2.5x,
  "सेमी²", "कक्षा IX" and a lone "=".

All nine pages of the website are recorded in the first style of their language, and the five
Hindi pages in pure Hindi too. English comes from the voice of the phone or computer.
**No person has checked how the recordings sound yet.**

## The website

`python scripts/make_site.py --serve` builds a phone-ready website in `output/site/` and
shows it on this computer. It costs nothing. It has a home page, test pages p1 to p5 and our own
page in Marathi, Bengali, Telugu and Tamil. It needs the saved readings of these pages, so run
the reading test and the language test first.

Tap an equation, or tap twice with TalkBack, and big buttons appear to go in, come out, go
back, go on, repeat and close. Escape closes them too. The part that is said is marked in the
equation, if the page can find it there for certain; otherwise the whole equation stays marked. The site can be added to the home screen, and a page that was opened
once also opens without internet. p1 to p3 are from TESS-India (CC BY-SA 3.0), with credit
on each page. No other book can end up on the site.

**Who speaks is the student's choice**, for each way of saying an equation:

- nothing switched on: the screen reader reads, as on any page
- the voice of the phone or computer itself: free, says every line, also without internet
- Sarvam's recorded voice, for equations: only where all equations of the page are recorded. That is every
  page in the first style of its language (Hinglish, Marathi, Bengali, Telugu, Tamil), and p1 to
  p5 in pure Hindi too. Lines that are not recorded, such as "क्या बदला" and the answers that
  name what is missing, come from the phone.

`python scripts/make_site.py --voice` makes these recordings. It shows the cost and asks
first. The last 388 lines, for the Hinglish sentences and pure Hindi, cost about 56 rupees + GST
on 2026-12-26.

A page with recordings opens in the recorded style, and a tap on an equation plays it at once.
Moving over an equation with a screen reader still reads it in the screen reader's own voice.
The button turns the recording off.

Only one of them speaks at a time. A browser voice that would send the text to a company is
not used. Many Windows computers have no Hindi voice of their own; the page then says so, and
without a recording or a screen reader it stays silent.

The tests run it in a real browser at phone size, also with big text and without a network.
**Not tried yet:** TalkBack and a real phone. The site is not online yet.

## The look

`src/sumjho/site_files/look.css` is inside every page, and `src/sumjho/brand.py` has the logo,
the icon and the three colours: violet, lime and lavender. All words have a contrast of at
least 6 to 1. Lime on lavender is hard to see, so there it is only a mark behind violet words.

- Each page has one large button for the next thing to do.
- The player is always at the bottom, and an open equation is a sheet above it.
- Buttons are at least 48 pixels high, and the focus always has a thick line around it.
- It was looked at from 320 to 1920 pixels wide, with text of twice the size, and the
  movements stop if the phone or computer asks for less of them.
- **No person with low vision has tried it yet.**

## What changed since the line before

In a solved example, each line is close to the one before it. Someone who sees the page finds
the difference at a glance. Here you press "क्या बदला" (or B), or ask "kya badla":

| Line before | This line | What you hear |
|---|---|---|
| x + 5 = 7 | x = 7 − 5 | left side: plus five हटा। right side: minus five जुड़ा |
| x² + 5x + 6 | x² + 2x + 3x + 6 | plus five x हटा, plus two x जुड़ा, plus three x जुड़ा |
| p(x) = q(x) | p(x)/c = q(x)/c | दोनों sides: c से divide हुआ |
| 3x + 2 = 8 + 1 | 3x + 2 = 9 | right side: eight plus one की जगह nine। left side वही है |

In a = b = c, each side is compared with the side before it. Fixed rules compare the two
equations, and no AI is used. It says what is different, not why, and it does not check if
the step is right.

- It always compares with the equation before it on the page, even if that one belongs to
  another question.
- If both sides are new, it says so and reads the whole line. On the pages Sarvam has read
  for us so far, that was about half of the answers (95 of 187).
- It names a multiplication or division only if it is written out. From 2x = 6 to x = 6/2, it
  does not say that both sides were divided by two.

**Not tried yet:** the wording with a person, and a screen reader.

## Hear the graph

Open an equation such as y = x² − 4x + 3 and press "Graph सुनें" (or G). For about four seconds a
tone follows the curve: higher where the curve is higher, and moving from the left ear to the
right. On all but low screens a small drawing of the curve is shown too. Then you hear:

> A parabola that opens upward. From left to right it comes down to its lowest point, then goes up.
> Lowest point: x is equal to 2, y is equal to minus 1. It meets the x axis at: x is equal to 1, x is
> equal to 3. It meets the y axis at: y is equal to 3. The sound covers x from minus 2 to 6.

Fixed rules work all of this out from the equation, and no AI is used. The browser makes the tone,
so it costs nothing and needs no Sarvam key.

| Has a graph | Example |
|---|---|
| Straight line | y = 2x + 3 |
| Parabola, also with brackets | f(x) = (x − 1)² + 2 |
| Cubic curve | p(x) = x³ − 4x |
| Modulus | y = \|x − 2\| |
| One number over a straight line | y = 1 over x, written as a fraction, with silence at the gap |
| One whole wave of sine or cosine, x in radians | y = 2 sin 3x |

- **It does not read a graph or a figure that is printed in a book.** It only knows the equation.
- The left side must be y, or a function such as f(x). So x² + 5x = 0 and x + y = 5 have no button,
  and neither have tan x, log x, √x, powers above 3, or an equation with other letters, such as
  y = mx + c.
- If the print is not clear, there is no button. In y = 1/2x written with a slash nobody can tell
  what stands below the line.
- A rounded number is said as "approximately", with at least two digits after the point. All others
  are exact.
- The tone and the words never sound together. A second press, or any other button, stops them.
- Of a curve that goes on for ever only the part around 0 and its main points is heard, and the last
  sentence says from where to where.

**Not tried yet:** with a blind student, with a screen reader, on a real phone, and with an equation
from a real book. No person has checked the wording, and no speaker has read the lines in Marathi,
Bengali, Telugu and Tamil.

## Questions about an equation

Open an equation, press "सवाल पूछें" (or Enter) and ask for one part, such as "denominator
phir se bolo", "हर धीरे बोलो" or "what is inside the root". You can ask for:

- the top (numerator), bottom (denominator), inside of the root, power, left or right side
- a part inside a part, such as "left side ki power"
- the power of one letter, such as "x ki power"
- one of several, such as "doosra denominator", counted from the start of the equation
- again, slower, next and back
- what changed since the line before

Fixed rules find the part, and its own line is read out. No AI writes answers. If two parts
fit, both are read with numbers to pick from. If the words are unclear, or the equation has
no such part, the page says so and does not guess. "Doosre denominator ki power" and "x + 1
ki power" are not understood yet.

**Typing** works on every page and costs nothing:

```powershell
python scripts/make_site.py --serve
```

**Speaking** needs the Sarvam key and costs money, at most about 0.08 rupees + GST for a
10-second question. This shows the most it can cost and asks first:

```powershell
python scripts/make_site.py --serve --voice-questions
```

A small server on this computer sends the clip to Sarvam and gets the words back. The key
never reaches the page, and we don't save clips. We have not found out how long Sarvam keeps
them. Without this server, the page says that voice is off.

**Not tried yet:** a real question sent to Sarvam, a screen reader, and a real phone. The
tests use a made-up microphone and made-up answers from Sarvam. A public website would need
its own HTTPS server for the key, with a limit on how much each visitor can ask.
