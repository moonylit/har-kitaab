<p align="center"><img src="docs/banner.png" width="100%" alt="Sumjho. किताब डालो, गणित सुनो। Maths you can hear."></p>

**Sumjho lets a blind student listen to a maths book.** Upload a PDF or photos of its pages. One
button reads the page aloud, words and equations together, and every equation opens part by part.

It is for students who study maths in Indian languages: Hindi, English, Marathi, Bengali, Telugu
and Tamil. Sumjho finds the language of a book by itself. The name is "sum" + "samjho" (understand).

![The home page: the name Sumjho, one large button to add a PDF or photos, and an equation to listen to](docs/home.png)

## What it does

- **Reads the whole page.** Headings, sentences, tables and equations, in the order of the book.
- **Opens an equation.** Go into a fraction, a root or a power, and hear one part at a time.
- **Answers questions.** Ask "denominator phir se bolo" or "x ki power", typed or spoken.
- **Says what changed.** "क्या बदला" tells the difference from the line before.
- **Lets you hear a graph.** For an equation such as y = x² − 4x + 3, a tone rises and falls with the
  curve, from the left ear to the right. Then its shape and its main points are said.
- **Speaks your language.** Pick Hinglish, Hindi, English, Marathi, Bengali, Telugu or Tamil once, and
  the whole app is in it: the book, the voice, every button and every message.

![The reading page: the scanned page on the left, an equation with the spoken part marked in lime, and large buttons to go in, out, back and on](docs/reading.png)

It works with a keyboard, with a screen reader's own voice or without one, and with very big text.

<p align="center"><img src="docs/phone.png" width="100%" alt="Four phone screens: the home page, the chapters of a book, a page while it is read, and an open equation"></p>

## How it works

| Step | Done by |
|---|---|
| Read the scanned page | Sarvam Document AI |
| Turn each equation into words and parts | Our own fixed rules, no AI |
| Work out a graph and play it | Our own fixed rules and the browser, no AI |
| Put the sentences of an uploaded book into the language you pick | Sarvam 105B |
| Translate the ready pages of the website | Sarvam Mayura, corrected by an AI assistant |
| Speak | Sarvam Bulbul, or the voice of the phone |
| Understand a spoken question | Sarvam Saaras, then our own rules |

A new sentence is used only if its equations, numbers and names are all still there. If one side of
a sum does not come out equal to the other, the page says so and never corrects the book by itself.

## Try it

You need Python 3.13 and a Sarvam API key. On Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e . --group dev
copy .env.example .env
```

Put the key in `.env`. The first time only, let Sarvam read our own test pages:

```powershell
python scripts/run_reading_test.py
python scripts/run_language_test.py
```

Then start Sumjho and open http://localhost:8000:

```powershell
python scripts/make_site.py --serve --books 40 --live-words 20 --live-voice 20
```

That allows up to 40 pages, 20 rupees for sentences and 20 rupees for the voice. Every script shows
the cost and asks before anything is sent, and nothing is paid for twice. Your books stay on your
computer.

## Results so far

| Test | Equations read right |
|---|---|
| Five scanned Hindi pages | 49 of 50, two of them after a look at the page |
| Photos in good light, two pages | 20 of 20 |
| Photo in low light, one page | 2 of 12, so dark photos are now refused |
| Marathi, Bengali and Tamil, one page each | 24 of 24 |
| Telugu, one page | 6 of 8 |

These are small tests, and the scans and photos were made from clean pages by a script. The tests
also check on every push that 373 school equations from class 6 to 12 all get words and a picture.

## What is still missing

- No blind student and no screen reader user has tried it yet.
- No teacher has checked the spoken words, and no speaker of Marathi, Bengali, Telugu or Tamil has
  checked the words in those languages. The app says so there.
- Sarvam's voice has read a page of one real uploaded Hindi book. A real English book, new sentences
  from the chat model and a spoken question have only been tested with made-up answers.
- Graphs and diagrams printed in a book are not read. A graph is only made from its equation, and only
  for lines, parabolas, cubic curves, |x|, 1/x, sine and cosine.
- It runs on your own computer. A public website would need a server with a limit for each visitor.

More: [every feature, test and limit in detail](docs/details.md) and [where the test pages come from](data/LICENSES.md).

Made by Mohammad Ayaan for the Sarvam year-end hackathon, with an AI coding assistant.
