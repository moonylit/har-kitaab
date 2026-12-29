import itertools
import json
import math
import re

import pytest
from browser import run_in_browser

from sumjho import brand
from sumjho.audio import audio_name
from sumjho.document import read_document
from sumjho.languages import LANGUAGES
from sumjho.reader_page import spoken_texts
from sumjho.site import MASKABLE, SITE_PAGES, build_site

WIDE = "<table><tr>" + "<td>लंबा शब्द</td>" * 12 + "</tr></table>"


def readings():
    blocks = read_document(
        [
            {"layout_tag": "formula", "text": r"$$x=\frac{1}{2}$$"},
            {"layout_tag": "paragraph", "text": "और $y^2 = 4$ भी"},
            {"layout_tag": "table", "text": WIDE},
            {"layout_tag": "formula", "text": r"$$AB\parallel CD$$"},
        ]
    )
    return {page.name: blocks for page in SITE_PAGES}


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """A site where only the pure Hindi lines are recorded."""
    folder = tmp_path_factory.mktemp("site")
    audio = folder / "audio"
    audio.mkdir()
    for text in spoken_texts(readings()["p4"], "hindi"):
        (audio / audio_name(text)).write_bytes(b"0123456789")
    (audio / "from-another-book.mp3").write_bytes(b"private")
    build_site(readings(), audio, folder / "out")
    return folder / "out"


def test_site_has_only_our_nine_pages_and_their_audio(site):
    folders = {path.parent.name for path in site.glob("*/index.html")}

    assert folders == {"p1", "p2", "p3", "p4", "p5", "mr", "bn", "te", "ta"}
    assert not (site / "audio" / "from-another-book.mp3").exists()


def test_a_page_that_is_not_ours_to_share_is_refused(tmp_path):
    with pytest.raises(ValueError, match="another-book"):
        build_site({**readings(), "another-book": []}, tmp_path, tmp_path / "out")


def test_a_missing_page_is_refused(tmp_path):
    with pytest.raises(ValueError, match="p1"):
        build_site({}, tmp_path, tmp_path / "out")


def test_home_page_links_to_every_page(site):
    home = (site / "index.html").read_text(encoding="utf-8")

    for page in SITE_PAGES:
        assert f'href="{page.name}/"' in home
        assert page.title in home


def test_every_page_is_in_its_own_language(site):
    for page in SITE_PAGES:
        text = (site / page.name / "index.html").read_text(encoding="utf-8")
        assert f'<html lang="{page.language}">' in text
        assert LANGUAGES[page.language].page["all pages"] in text
        voice = "" if page.language == "hi" else f"/{page.language}"
        assert f'const ASK_AT = "../question{voice}";' in text


def test_tess_india_pages_carry_the_credit_and_licence(site):
    credited = {
        page.name
        for page in SITE_PAGES
        if "creativecommons.org/licenses/by-sa/3.0"
        in (site / page.name / "index.html").read_text(encoding="utf-8")
    }

    assert credited == {"p1", "p2", "p3"}


def test_site_can_be_added_to_the_home_screen(site):
    manifest = json.loads((site / "manifest.webmanifest").read_text(encoding="utf-8"))

    assert manifest["display"] == "standalone"
    assert {(icon["sizes"], icon["purpose"]) for icon in manifest["icons"]} == {
        (size, purpose)
        for size in ("192x192", "512x512")
        for purpose in ("any", "maskable")
    }
    assert all((site / icon["src"]).is_file() for icon in manifest["icons"])


def test_every_page_has_the_name_the_colours_and_a_way_home(site):
    home = (site / "index.html").read_text(encoding="utf-8")
    assert "{{" not in home and brand.LOGO in home

    for page in SITE_PAGES:
        text = (site / page.name / "index.html").read_text(encoding="utf-8")
        assert re.search(
            r'<a class="home" href="../" aria-label="Sumjho[^>]+><svg', text
        )
        assert brand.VIOLET in text and brand.LIME in text and "{{" not in text


def test_a_phone_may_cut_the_icon_to_a_circle():
    size = 200
    icon = brand.icon(size, MASKABLE)

    # Android keeps the circle of 40 percent around the middle.
    for x, y in itertools.product(range(size), repeat=2):
        if math.dist((x, y), (size / 2, size / 2)) > size * 0.4:
            assert icon.getpixel((x, y)) == (0x5B, 0x34, 0xB5)


# Real focus events come late or never in a headless window, so they are blocked.
HARNESS = """<!DOCTYPE html><iframe width="360" height="740"></iframe><script>
const frame = document.querySelector("iframe");
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const load = (url) => new Promise((done) => {
  frame.onload = () => done(frame.contentDocument);
  frame.src = url;
});
const until = async (check) => {
  for (let n = 0; n < 100; n++) { if (await check()) return true; await wait(50); }
  return false;
};
const saved = (url) => until(async () => Boolean(await caches.match(url)));

async function run() {
  const result = {};
  let page = await load("/p4/");
  frame.contentWindow.addEventListener("focus", (event) => {
    if (event.isTrusted) event.stopImmediatePropagation();
  }, true);
  const controls = page.getElementById("controls");
  result.hiddenAtFirst = controls.hidden;
  const spoken = page.getElementById("spoken");
  const [first, second] = page.querySelectorAll(".equation");
  const buttons = [...page.querySelectorAll("#controls > button")];
  const choose = (name) => [...page.querySelectorAll("#styles button")]
    .find((button) => button.dataset.style === name).click();
  const voice = page.getElementById("voice");
  const about = (element) => [element.getAttribute("aria-label"), element.lang];
  const inStyle = () => page.querySelector("#styles [aria-pressed=true]").dataset.style;
  const played = () => {
    const { src } = frame.contentWindow.eval("player");
    return src && new URL(src).pathname.startsWith("/audio/");
  };
  result.opens = [inStyle(), voice.getAttribute("aria-pressed"), about(first)[0], played()];
  first.click();
  result.firstTap = played();
  await wait(100); // The made-up sound file is refused a moment later.
  result.styles = {};
  for (const name of ["hinglish", "english", "hindi"]) {
    choose(name);
    first.click();
    await wait(100);
    result.styles[name] = {label: about(first), said: spoken.textContent,
      saidIn: spoken.lang, voiceHidden: voice.hidden};
  }
  choose("hinglish");
  voice.click();
  result.voiceOn = [voice.getAttribute("aria-pressed"), inStyle()];
  voice.click();
  result.voiceStaysOff = voice.getAttribute("aria-pressed");
  const last = [...page.querySelectorAll(".equation")].at(-1);
  choose("hinglish");
  last.click();
  controls.querySelector("[data-key=ArrowDown]").click();
  await wait(100);
  result.samePart = [spoken.textContent];
  choose("hindi");
  controls.querySelector("[data-key=' ']").click();
  await wait(100);
  result.samePart.push(spoken.textContent);
  first.click();
  await wait(100);
  voice.click();
  result.shortLabel = first.getAttribute("aria-label");
  choose("english");
  result.voiceOff = [voice.getAttribute("aria-pressed"), about(first)[0]];
  choose("hindi");
  const press = async (name) => {
    buttons.find((button) => button.textContent === name).click();
    await wait(100);
    return spoken.textContent;
  };
  const fits = () => page.documentElement.scrollWidth <= 360;
  const boxes = () => buttons.map((button) => {
    const box = button.getBoundingClientRect();
    return {top: box.top, left: box.left, right: box.right, bottom: box.bottom,
            clipped: button.scrollWidth > button.clientWidth};
  });
  first.click();
  await wait(100);
  result.tapped = spoken.textContent;
  result.names = buttons.map((button) => button.textContent);
  result.afterFirst = first.nextElementSibling === controls;
  result.said = [];
  for (const name of ["अंदर जाएँ", "अगला", "अंदर जाएँ", "फिर सुनें", "बाहर आएँ", "पिछला", "बाहर आएँ"])
    result.said.push(await press(name));
  result.boxes = boxes();
  result.fits = fits();
  page.documentElement.style.fontSize = "200%";
  await wait(100);
  result.bigBoxes = boxes();
  result.spokenHeight = spoken.offsetHeight;
  result.bigFits = fits();
  await press("अगला");
  result.afterSecond = second.nextElementSibling === controls;
  await press("बंद करें");
  result.closed = [controls.hidden, page.activeElement === second, spoken.textContent];
  second.click();
  page.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape"}));
  result.closedByKey = controls.hidden;

  result.pageSaved = await saved("/p4/");
  result.homeSaved = await saved("/");
  page.getElementById("voice").click();
  const sound = Object.values(frame.contentWindow.eval("AUDIO"))[0];
  const soundUrl = new URL(sound, frame.contentWindow.location).href;
  result.soundSaved = await saved(soundUrl);
  const cache = await caches.open("sumjho");
  await cache.put("/p4/", new Response("<p>old</p>", {headers: {"Content-Type": "text/html"}}));
  page = await load("/p4/");
  result.afterUpdate = page.querySelectorAll(".equation").length;
  await until(async () => (await (await cache.match("/p4/")).text()) !== "<p>old</p>");
  await fetch("/offline");
  page = await load("/p4/");
  result.offlinePage = page?.querySelectorAll(".equation").length;
  result.styleKept = page?.querySelector("#styles [aria-pressed=true]").dataset.style;
  const part = await frame.contentWindow.fetch(soundUrl, {headers: {Range: "bytes=2-4"}});
  result.offlineSound = [part.status, await part.text()];
  page = await load("/");
  result.offlineHome = page?.querySelector("h1")?.textContent;
  page = await load("/p5/");
  result.neverOpened = page?.querySelectorAll(".equation").length ?? 0;
  return result;
}
run().catch((error) => ({error: String(error)})).then((result) =>
  fetch("/result", {method: "POST", body: JSON.stringify(result)}));
</script>"""


@pytest.fixture(scope="module")
def phone(site, tmp_path_factory):
    """What happens on a page of 360 by 740 pixels in a real browser."""
    return run_in_browser(site, HARNESS, tmp_path_factory.mktemp("profile"))


def test_tapping_an_equation_says_it_and_puts_the_buttons_next(phone):
    assert phone["hiddenAtFirst"]
    assert phone["tapped"] == "एक्स बराबर 1 बटा 2"
    assert phone["afterFirst"]
    assert phone["names"] == [
        "अंदर जाएँ",
        "बाहर आएँ",
        "पिछला",
        "अगला",
        "फिर सुनें",
        "क्या बदला",
        "सवाल पूछें",
        "बंद करें",
    ]


def test_the_page_switches_between_the_three_styles(phone):
    english = "x is equal to 1 over 2"
    hindi = "एक्स बराबर 1 बटा 2"
    hinglish = "x बराबर है one upon two"

    for style, said, language in [
        ("hinglish", hinglish, "hi"),
        ("hindi", hindi, "hi"),
        ("english", english, "en-IN"),
    ]:
        seen = phone["styles"][style]
        assert seen["label"] == [said, language]
        assert (seen["said"], seen["saidIn"]) == (said, language)
        assert not seen["voiceHidden"]


def test_the_recorded_voice_brings_its_own_style(phone):
    assert phone["voiceOn"] == ["true", "hindi"]
    assert phone["voiceStaysOff"] == "false"


def test_the_first_tap_speaks_without_choosing_a_voice(phone):
    # The label stays whole, so a screen reader can read the equation before the tap.
    assert phone["opens"] == ["hindi", "true", "एक्स बराबर 1 बटा 2", ""]
    assert phone["firstTap"]


def test_the_recorded_voice_stops_in_a_style_without_one(phone):
    assert phone["shortLabel"] == "1"
    assert phone["voiceOff"] == ["false", "x is equal to 1 over 2"]


def test_changing_the_style_stays_on_the_same_part(phone):
    assert phone["samePart"] == ["left side: A B", "बायाँ पक्ष: ए बी"]


def test_the_chosen_style_is_remembered(phone):
    assert phone["styleKept"] == "hindi"


def test_buttons_move_through_the_equation(phone):
    assert phone["said"] == [
        "बायाँ पक्ष: एक्स",
        "दायाँ पक्ष: 1 बटा 2",
        "ऊपर: 1",
        "ऊपर: 1",
        "दायाँ पक्ष: 1 बटा 2",
        "बायाँ पक्ष: एक्स",
        "एक्स बराबर 1 बटा 2",
    ]


def test_buttons_follow_to_the_next_equation(phone):
    assert phone["afterSecond"]


def test_an_open_equation_can_be_closed_and_keeps_the_focus(phone):
    assert phone["closed"] == [True, True, ""]
    assert phone["closedByKey"]


@pytest.mark.parametrize(
    ("boxes", "fits"), [("boxes", "fits"), ("bigBoxes", "bigFits")]
)
def test_buttons_are_big_and_nothing_is_cut_off(phone, boxes, fits):
    assert phone[fits], "the page scrolls sideways"
    for box in phone[boxes]:
        assert box["bottom"] - box["top"] >= 48
        assert box["right"] - box["left"] >= 48
        assert box["left"] >= 0 and box["right"] <= 360 and box["bottom"] <= 740
        assert not box["clipped"]


def test_spoken_text_does_not_cover_a_phone_with_big_text(phone):
    assert phone["spokenHeight"] <= 740 / 3


def test_a_changed_page_is_shown_at_once_and_not_its_old_copy(phone):
    assert phone["afterUpdate"] == 3


def test_opened_pages_and_their_voice_work_without_a_network(phone):
    assert phone["pageSaved"] and phone["homeSaved"] and phone["soundSaved"]
    assert phone["offlinePage"] == 3
    assert phone["offlineHome"] == "किताब डालो,\nगणित सुनो।"
    assert phone["offlineSound"] == [206, "234"]
    assert phone["neverOpened"] == 0
