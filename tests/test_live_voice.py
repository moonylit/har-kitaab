"""Sarvam's voice for lines without a recording, made when they are played."""

import base64
import http.client
import json
import threading
import time
from functools import partial
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

import httpx
import pytest
from sarvamai.core.api_error import ApiError
from test_reading_aloud import BLOCKS, END, LINES, TITLE, try_page

from sumjho.audio import audio_name
from sumjho.document import read_document
from sumjho.languages import LANGUAGES
from sumjho.reader import ReadingError
from sumjho.reader_page import reader_page
from sumjho.server import SumjhoSite
from sumjho.voice import LimitReached, VoiceDesk


class FakeVoice:
    def __init__(self):
        self.sent, self.problem = [], None

    def convert(self, text, language_code, **_):
        self.sent.append((text, language_code))
        time.sleep(0.02)
        if self.problem:
            raise self.problem
        return SimpleNamespace(audios=[base64.b64encode(text.encode()).decode()])


@pytest.fixture
def sarvam():
    return FakeVoice()


@pytest.fixture
def desk(sarvam, tmp_path):
    client = SimpleNamespace(text_to_speech=sarvam)
    return VoiceDesk(client, tmp_path / "audio", rupees=0.03)  # Ten characters.


def test_a_line_is_paid_for_once_even_after_a_restart(desk, sarvam):
    askers = [threading.Thread(target=desk.sound, args=("एक", "hi-IN")) for _ in "abc"]
    for asker in askers:
        asker.start()
    for asker in askers:
        asker.join()
    again = VoiceDesk(desk.client, desk.folder, rupees=0)

    assert again.sound("एक", "hi-IN") == "एक".encode()
    assert sarvam.sent == [("एक", "hi-IN")]
    assert desk.left == 8


def test_no_more_is_spent_than_agreed_but_saved_lines_still_play(desk, sarvam):
    desk.sound("x" * 8, "en-IN")

    with pytest.raises(LimitReached):
        desk.sound("y" * 3, "en-IN")

    assert desk.sound("x" * 8, "en-IN")
    assert len(sarvam.sent) == 1


@pytest.mark.parametrize(
    "problem", [ApiError(status_code=402), httpx.ConnectError("no network")]
)
def test_a_problem_at_sarvam_leaves_nothing_behind(desk, sarvam, problem):
    sarvam.problem = problem
    with pytest.raises(ReadingError):
        desk.sound("एक", "hi-IN")
    assert not (desk.folder / audio_name("एक")).exists()


@pytest.fixture
def port(tmp_path, desk):
    handler = partial(SumjhoSite, directory=tmp_path, voice=desk)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_port
    server.shutdown()
    server.server_close()


def ask(port, body, origin=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Origin": origin or f"http://127.0.0.1:{port}"}
    connection.request("POST", "/voice", body, headers)
    answer = connection.getresponse()
    return answer.status, answer.read()


def line(text, language="hi"):
    return json.dumps({"text": text, "language": language})


def test_the_page_gets_the_sound_of_a_line(port, sarvam):
    assert ask(port, line("एक")) == (200, "एक".encode())
    assert ask(port, line("one", "en-IN"))[0] == 200
    assert ask(port, line("ஒன்", "ta"))[0] == 200
    assert [code for _, code in sarvam.sent] == ["hi-IN", "en-IN", "ta-IN"]


def test_the_page_is_told_why_there_is_no_sound(port, sarvam):
    assert ask(port, line("x" * 11))[0] == 402
    sarvam.problem = ApiError(status_code=500)
    assert ask(port, line("x"))[0] == 502


@pytest.mark.parametrize(
    "body", ["", "no", "[]", line(""), line(5), line("x", "fr"), line("x" * 20_001)]
)
def test_anything_else_is_refused(port, sarvam, body):
    assert ask(port, body)[0] in (400, 413)
    assert sarvam.sent == []


def test_another_website_cannot_spend_the_credits(port, sarvam):
    assert ask(port, line("एक"), "http://bad.example")[0] == 403
    assert sarvam.sent == []


FAKE_SERVER = """
  const asked = [];
  let status = 200;
  const names = new Map();
  const send = window.fetch;
  window.fetch = async (address, options) => {
    if (address !== "/voice") return send(address, options);
    asked.push(JSON.parse(options.body));
    return {ok: status === 200, status, blob: async () => JSON.parse(options.body).text};
  };
  URL.createObjectURL = (text) => text;
  HTMLMediaElement.prototype.play = function () {
    played.push(this.src);
    if (!hold) setTimeout(() => this.onended(), 5);
    return Promise.resolve();
  };
  const usePhone = () => {
    window.speechSynthesis.getVoices = () => [{localService: true, lang: "hi-IN"}];
    window.SpeechSynthesisUtterance = function (text) { this.text = text; };
    window.speechSynthesis.speak = (line) => {
      played.push("phone: " + line.text);
      setTimeout(() => line.onend(), 5);
    };
    offerVoices();
  };
  const problemShown = () => document.getElementById("voice-problem").textContent;
"""


def live_page(blocks=BLOCKS, audio=None):
    return reader_page(TITLE, [read_document(blocks)], audio, voice_at="/voice")


def test_the_whole_page_is_read_in_sarvams_voice(tmp_path):
    scenario = f"""
  result.quiet = asked.length;
  result.noVoice = noVoice.hidden;
  hold = true;
  press("read");
  await wait(100);
  result.ahead = asked.map((one) => one.text);
  press("read");
  hold = false;
  press("read");
  result.whole = await finish({len(LINES) + 1});
  equations[0].click();
  await wait(100);
  result.tapped = take();
  useStyle("english");
  equations[1].click();
  await wait(100);
  result.english = asked.at(-1).language;
  result.twice = asked.length - new Set(asked.map((one) => one.language + one.text)).size;
"""
    seen = try_page(live_page(), FAKE_SERVER + scenario, tmp_path)

    assert not seen["hidden"] and seen["noVoice"]
    assert seen["quiet"] == 0
    assert seen["ahead"] == LINES[:3]
    assert seen["whole"] == [TITLE, *LINES]
    assert seen["tapped"] == ["x square बराबर है four"]
    assert seen["english"] == "en-IN"
    assert seen["twice"] == 0


@pytest.mark.parametrize(
    ("status", "text"), [(402, "voice limit"), (502, "voice failed")]
)
def test_the_phone_goes_on_and_the_page_says_why(status, text, tmp_path):
    why = LANGUAGES["hi"].texts("hinglish").page[text]
    scenario = f"""
  usePhone();
  hold = true;
  press("read");
  await wait(100);
  status = {status};
  hold = false;
  press("line-next");
  press("line-next");
  press("line-next");
  result.rest = (await finish({len(LINES) - 1})).filter((one) => one.startsWith("phone"));
  result.problem = [problemShown(), voiceProblem.hidden];
"""
    seen = try_page(live_page(), FAKE_SERVER + scenario, tmp_path)

    assert seen["rest"] == [f"phone: {said}" for said in (why, *LINES[3:])]
    assert seen["problem"] == [why, False]


def test_without_any_voice_the_page_is_not_silent_about_it(tmp_path):
    scenario = """
  status = 402;
  press("read");
  await wait(300);
  result.said = [spoken.textContent, spoken.getAttribute("aria-live"), isReading];
  result.shown = [voiceProblem.hidden, noVoice.hidden];
"""
    seen = try_page(live_page(), FAKE_SERVER + scenario, tmp_path)

    why = LANGUAGES["hi"].texts("hinglish").page["voice limit"]
    assert seen["said"] == [f"{why} {TITLE}", "assertive", False]
    assert seen["shown"] == [False, False]


def test_a_page_without_equations_is_read_too(tmp_path):
    blocks = [{"layout_tag": "paragraph", "text": "अकबर का जन्म कब हुआ?"}]
    scenario = "press('read'); result.whole = await finish(3);"

    seen = try_page(live_page(blocks), FAKE_SERVER + scenario, tmp_path)

    assert seen["whole"] == [TITLE, "अकबर का जन्म कब हुआ?", END]


def test_the_public_site_never_asks_for_a_live_voice():
    page = reader_page(TITLE, [read_document(BLOCKS)])
    assert 'const VOICE_AT = "";' in page
