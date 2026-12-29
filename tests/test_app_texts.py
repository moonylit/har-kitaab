"""The whole app in the chosen language: every text on every screen."""

import json
import re
from pathlib import Path

import pytest
from browser import run_in_browser
from test_library import Upload, books, finish, pdf_of, sent  # noqa: F401
from test_site import readings

from sumjho import app_texts
from sumjho.languages import APP_TEXTS, STYLE_CODES, STYLE_NAMES
from sumjho.languages.base import SCRIPTS, script_of
from sumjho.site import build_site

FILES = Path(app_texts.__file__).with_name("site_files")
SCREENS = {
    name: (FILES / name).read_text(encoding="utf-8")
    for name in ("home.html", "book.html")
}
FIRST = APP_TEXTS[app_texts.FIRST]


def slots(text):
    return sorted(set(re.findall(r"\{(\w+)\}", text)))


@pytest.mark.parametrize("style", APP_TEXTS)
def test_every_language_has_every_text_with_the_same_places(style):
    texts = APP_TEXTS[style]

    one = {name for name in texts if name.endswith(" (one)")}
    assert texts.keys() - one == {name for name in FIRST if not name.endswith(" (one)")}
    assert all(text.strip() for text in texts.values())
    assert {n for n, t in texts.items() if slots(t) != slots(FIRST.get(n, t))} == set()
    assert style in STYLE_NAMES and style in STYLE_CODES


@pytest.mark.parametrize("screen", SCREENS)
def test_no_screen_has_words_that_stay_when_the_language_changes(screen):
    page = SCREENS[screen]
    body = re.sub(
        r"<(script|style)\b.*?</\1>|<math.*?</math>|<!--.*?-->",
        "",
        page,
        flags=re.DOTALL,
    )
    # The name of the app, and the names of the languages, are the same in all of them.
    body = re.sub(r"<option.*?</option>|<title>Sumjho</title>", "", body)
    left = re.findall(r">([^<>]+)<", body)

    assert {t.strip() for t in left} - {
        "",
        "Sumjho",
        "{{logo}}",
        "{{pages}}",
        "{{chapters}}",
        "{{languages}}",
        "{{title}}",
    } == set()
    script = " ".join(re.findall(r"<script>(.*?)</script>", page, re.DOTALL))
    assert not re.search(r"[\u0900-\u0d7f]", script)
    assert not re.search(r'\s(aria-label|alt|title|placeholder)="[^"]', body)


@pytest.mark.parametrize("screen", SCREENS)
def test_every_text_that_a_screen_asks_for_exists(screen):
    page = SCREENS[screen]
    asked = set(re.findall(r'data-ui(?:-label|-alt|-content)?="([^"]+)"', page))
    asked |= set(re.findall(r'appLanguage\.text\("([^"]+)"', page))
    asked |= set(re.findall(r'(?:show\([^,()]+, |say\()"([^"]+)"', page))

    assert asked and asked <= FIRST.keys()


@pytest.mark.parametrize("screen", SCREENS)
def test_every_part_that_a_script_looks_for_is_on_the_screen(screen):
    page = SCREENS[screen]
    wanted = set(re.findall(r'getElementById\("([^"]+)"\)', page))

    assert wanted and wanted <= set(re.findall(r'\sid="([^"]+)"', page))


def test_our_own_names_are_known_in_every_language():
    for style in APP_TEXTS:
        title = app_texts.text("some pages", style, first=11, last=20)
        assert app_texts.names_in(title)["english"] == "Pages 11 to 20"
    assert app_texts.names_in("Real Numbers") == {}


def test_a_name_is_safe_inside_a_page():
    asked = app_texts.own_name('"><script>', {"english": "<b>"}, "hi")

    assert "<" not in asked and asked.count('"') == 2


HARNESS = """<!DOCTYPE html><iframe width="360" height="740"></iframe><script>
const frame = document.querySelector("iframe");
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const load = (url) => new Promise((done) => {
  frame.onload = () => done(frame.contentDocument);
  frame.src = url;
});
// Everything that is seen or read out, without the names of the languages themselves.
const words = (page) => {
  const copy = page.body.cloneNode(true);
  copy.querySelectorAll("select, #styles, #translated, script, style, math, .equation, [lang]").forEach((one) => one.remove());
  const labels = [...copy.querySelectorAll("[aria-label], [alt], [title]")]
    .map((one) => ["aria-label", "alt", "title"].map((name) => one.getAttribute(name) ?? "").join(" "));
  return [copy.textContent, ...labels].join(" ");
};
const about = (page) => [page.documentElement.lang, words(page), page.title,
  page.documentElement.scrollWidth <= 360];
async function run() {
  const result = {};
  let page = await load("/");
  const choice = () => page.querySelector("[data-language-choice]");
  result.opens = [choice().value, page.documentElement.lang];
  result.offers = [...choice().options].map((option) => option.textContent);
  for (const name of [...choice().options].map((option) => option.value)) {
    page = await load("/");
    choice().value = name;
    choice().dispatchEvent(new Event("change", {bubbles: true}));
    result[name] = {home: about(page), kept: localStorage.getItem("sumjho-style")};
    page = await load("/book.html");
    result[name].chosen = choice().value;
    result[name].book = about(page);
    page = await load("/chapter.html");
    await wait(50);
    result[name].chapter = about(page);
    result[name].pressed = page.querySelector("#styles").value;
  }
  page.querySelector("#styles").value = "hindi";
  page.querySelector("#styles").dispatchEvent(new Event("change"));
  page = await load("/");
  result.back = choice().value;
  return result;
}
run().catch((error) => ({error: String(error.stack)})).then((result) =>
  fetch("/result", {method: "POST", body: JSON.stringify(result)}));
</script>"""


@pytest.fixture
def app(books, tmp_path):  # noqa: F811
    """The home page, a book with two unnamed parts and one of its chapters."""
    folder = tmp_path / "out"
    build_site(readings(), tmp_path / "audio", folder)
    code = books.add([Upload("a.pdf", pdf_of(20))], "hi")
    finish(books, code, 1)
    (folder / "book.html").write_text(books.book_page(code), encoding="utf-8")
    (folder / "chapter.html").write_text(books.chapter_page(code, 1), encoding="utf-8")
    return run_in_browser(folder, HARNESS, tmp_path / "profile")


def test_the_choice_changes_every_screen_and_is_kept(app):
    assert app["opens"] == ["hinglish", "hi"] and app["back"] == "hindi"
    assert app["offers"] == [STYLE_NAMES[style] for style in APP_TEXTS]
    for style in APP_TEXTS:
        seen = app[style]
        assert seen["kept"] == seen["chosen"] == seen["pressed"] == style
        for screen in ("home", "book", "chapter"):
            lang, words, title, fits = seen[screen]
            assert (lang, fits) == (STYLE_CODES[style], True), (style, screen)
            own = script_of(app_texts.text("stop", style))
            others = "".join(s for code, s in SCRIPTS.items() if code != own)
            assert re.findall(f"[{others}]+", words + title) == [], (style, screen)
        assert app_texts.text("which chapter to hear", style) in seen["book"][1]
        assert app_texts.text("pages count", style, count=10) in seen["book"][1]
        assert (
            app_texts.text("some pages", style, first=1, last=10) in seen["chapter"][2]
        )
        assert app_texts.text("all chapters", style) in seen["chapter"][1]


def test_the_texts_are_safe_inside_the_script():
    assert "{{" not in app_texts.script()
    assert json.dumps(FIRST["my books"], ensure_ascii=False) in app_texts.script()
