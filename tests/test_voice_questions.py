"""Spoken questions from the button to the answer, with a made-up mic and Sarvam."""

import threading

import pytest
from browser import run_in_browser
from test_question_server import FakeSarvam

from sumjho.document import read_document
from sumjho.languages import LANGUAGES
from sumjho.questions import QuestionDesk
from sumjho.reader_page import reader_page

ASKING = LANGUAGES["hi"].texts("hinglish").asking
BLOCKS = read_document(
    [
        {"layout_tag": "formula", "text": r"$$x=\frac{1}{2}$$"},
        {"layout_tag": "formula", "text": "$$y=3$$"},
    ]
)
SCRIPT = """<script>
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const until = async (check) => {
  for (let n = 0; n < 100; n++) { if (check()) return true; await wait(50); }
  return false;
};
const opened = [];
const open = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
let isRefused = false;
navigator.mediaDevices.getUserMedia = async (options) => {
  if (isRefused) throw new DOMException("no", "NotAllowedError");
  const stream = await open(options);
  opened.push(stream);
  return stream;
};
const isOpen = () => opened.at(-1)?.getTracks().some((track) => track.readyState === "live");
const talk = async () => {
  mic.click();
  await until(() => recorder);
  const during = [mic.textContent, isOpen()];
  await wait(300);
  return during;
};
const answer = async () => {
  await until(() => heard.textContent);
  await wait(100);
  return spoken.textContent;
};
async function run() {
  const result = {};
  equations[0].click();
  askOpen.click();
  await until(() => askNote.textContent);
  result.opened = [mic.hidden, askNote.textContent, opened.length,
    mic.getAttribute("aria-describedby")];
  if (mic.hidden) {
    question.value = "denominator";
    askForm.requestSubmit();
    await wait(100);
    result.typed = spoken.textContent;
    return result;
  }
  result.during = await talk();
  mic.click();
  result.said = await answer();
  result.after = [mic.textContent, isOpen(), heard.textContent];
  await talk();
  equations[1].click();
  await wait(300);
  result.dropped = [recorder, isOpen(), spoken.textContent];
  equations[0].click();
  await talk();
  askOpen.click();
  await wait(300);
  result.closed = [recorder, isOpen()];
  askOpen.click();
  await until(() => !mic.hidden);
  maxSeconds = 0.3;
  mic.click();
  await until(() => recorder);
  await until(() => !recorder);
  result.tooLong = await answer();
  isRefused = true;
  mic.click();
  await wait(200);
  result.refused = spoken.textContent;
  isRefused = false;
  await talk();
  mic.click();
  await until(() => spoken.textContent === ASKING.noQuestionsLeft);
  result.noneLeft = spoken.textContent;
  return result;
}
run().catch((error) => ({error: String(error)})).then((result) =>
  fetch("/result", {method: "POST", body: JSON.stringify(result)}));
</script>"""


def run(folder, desk, ask_at="question"):
    page = reader_page("परीक्षा", [BLOCKS], ask_at=ask_at)
    page = page.replace("</body>", SCRIPT + "</body>")
    return run_in_browser(folder, page, folder / "profile", desk)


@pytest.fixture(scope="module")
def pages(tmp_path_factory):
    """The same page with the server and without it, at the same time."""
    sarvam = FakeSarvam()
    results = {"sent": sarvam.sent}
    desks = {"on": QuestionDesk(sarvam, 2), "off": None}

    def keep(name):
        results[name] = run(tmp_path_factory.mktemp(name), desks[name])

    threads = [threading.Thread(target=keep, args=(name,)) for name in desks]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def test_the_microphone_waits_for_the_button_and_says_where_the_clip_goes(pages):
    is_hidden, note, microphones_opened, described_by = pages["on"]["opened"]

    assert not is_hidden and microphones_opened == 0
    assert note == ASKING["voiceNote"] and "Sarvam" in note
    assert described_by == "ask-note"


def test_a_spoken_question_is_answered_from_the_equation(pages):
    assert pages["on"]["during"] == [ASKING["doneTalking"], True]
    assert pages["on"]["said"] == "नीचे: two"
    assert pages["on"]["after"] == [
        ASKING["startTalking"],
        False,
        "सुना गया: denominator फिर से बोलो",
    ]


def test_a_clip_is_thrown_away_when_the_student_moves_on(pages):
    recorder, is_open, said = pages["on"]["dropped"]

    assert (recorder, is_open, said) == (None, False, "y बराबर है three")
    assert pages["on"]["closed"] == [None, False]


def test_recording_stops_by_itself(pages):
    assert pages["on"]["tooLong"] == "नीचे: two"


def test_only_the_finished_questions_were_sent_as_sound(pages):
    assert len(pages["sent"]) == 2
    for request in pages["sent"]:
        _, clip, kind = request["file"]
        assert kind.startswith("audio/") and len(clip) > 100


def test_a_problem_is_said_and_typing_still_works(pages):
    assert pages["on"]["refused"] == ASKING["noMicrophone"]
    assert pages["on"]["noneLeft"] == ASKING["noQuestionsLeft"]


def test_without_the_server_voice_is_off_and_typing_works(pages):
    is_hidden, note, microphones_opened, _ = pages["off"]["opened"]

    assert is_hidden and microphones_opened == 0
    assert note == ASKING["voiceOff"]
    assert pages["off"]["typed"] == "नीचे: two"
