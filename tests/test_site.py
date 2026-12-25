import json
import shutil
import subprocess
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest

from har_kitaab.audio import audio_name
from har_kitaab.document import read_document
from har_kitaab.pages import find_edge
from har_kitaab.reader_page import UNREADABLE, spoken_texts
from har_kitaab.site import SITE_PAGES, build_site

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


def test_site_has_only_the_five_pages_and_their_audio(site):
    folders = {path.parent.name for path in site.glob("*/index.html")}

    assert folders == {"p1", "p2", "p3", "p4", "p5"}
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
    assert {icon["sizes"] for icon in manifest["icons"]} == {"192x192", "512x512"}
    assert all((site / icon["src"]).is_file() for icon in manifest["icons"])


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
  const buttons = [...controls.querySelectorAll("button")];
  const choose = (name) => [...page.querySelectorAll("#styles button")]
    .find((button) => button.dataset.style === name).click();
  const voice = page.getElementById("voice");
  const about = (element) => [element.getAttribute("aria-label"), element.lang];
  result.styles = {};
  for (const name of ["hinglish", "english", "hindi"]) {
    choose(name);
    first.click();
    await wait(100);
    result.styles[name] = {label: about(first), said: spoken.textContent,
      saidIn: spoken.lang, voiceHidden: voice.hidden};
  }
  const last = [...page.querySelectorAll(".equation")].at(-1);
  choose("hinglish");
  last.click();
  controls.querySelector("[data-key=ArrowDown]").click();
  await wait(100);
  result.onlyHinglish = [spoken.textContent];
  choose("hindi");
  controls.querySelector("[data-key=' ']").click();
  await wait(100);
  result.onlyHinglish.push(spoken.textContent);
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

  result.pageSaved = await saved("/p4/");
  result.homeSaved = await saved("/");
  page.getElementById("voice").click();
  const sound = Object.values(frame.contentWindow.eval("AUDIO"))[0];
  const soundUrl = new URL(sound, frame.contentWindow.location).href;
  result.soundSaved = await saved(soundUrl);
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


class Server(SimpleHTTPRequestHandler):
    """Serves the site until the page asks it to act as if the network is gone."""

    def do_GET(self):
        if self.path == "/offline":
            self.server.offline = True
            self.send_response(204)
            self.end_headers()
        elif self.server.offline:
            self.close_connection = True
        elif self.path == "/harness":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HARNESS.encode("utf-8"))
        else:
            super().do_GET()

    def do_POST(self):
        self.server.result = json.loads(
            self.rfile.read(int(self.headers["Content-Length"]))
        )
        self.send_response(204)
        self.end_headers()
        self.server.done.set()

    def end_headers(self):
        # Only the site's own offline copy may answer once the network is gone.
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *_):
        pass


@pytest.fixture(scope="module")
def phone(site, tmp_path_factory):
    """What happens on a page of 360 by 740 pixels in a real browser."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Server, directory=site))
    server.offline, server.result, server.done = False, None, threading.Event()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = subprocess.Popen(
        [
            shutil.which("google-chrome") or find_edge(),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            f"--user-data-dir={tmp_path_factory.mktemp('profile')}",
            f"http://127.0.0.1:{server.server_port}/harness",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        assert server.done.wait(45), "the browser did not finish"
    finally:
        browser.kill()
        browser.wait()
        server.shutdown()
        server.server_close()
    assert "error" not in server.result, server.result
    return server.result


def test_tapping_an_equation_says_it_and_puts_the_buttons_next(phone):
    assert phone["hiddenAtFirst"]
    assert phone["tapped"] == "एक्स बराबर 1 बटा 2"
    assert phone["afterFirst"]
    assert phone["names"] == ["अंदर जाएँ", "बाहर आएँ", "पिछला", "अगला", "फिर सुनें"]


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
        assert seen["voiceHidden"] == (style != "hindi")


def test_the_recorded_voice_stops_in_a_style_without_one(phone):
    assert phone["shortLabel"] == "1"
    assert phone["voiceOff"] == ["false", "x is equal to 1 over 2"]


def test_changing_to_a_style_without_the_words_goes_back_to_the_whole(phone):
    assert phone["onlyHinglish"] == ["left side: A B", UNREADABLE]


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


def test_opened_pages_and_their_voice_work_without_a_network(phone):
    assert phone["pageSaved"] and phone["homeSaved"] and phone["soundSaved"]
    assert phone["offlinePage"] == 3
    assert phone["offlineHome"] == "हर किताब"
    assert phone["offlineSound"] == [206, "234"]
    assert phone["neverOpened"] == 0
