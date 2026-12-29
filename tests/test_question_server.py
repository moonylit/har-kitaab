"""The server for spoken questions, with a made-up Sarvam. Nothing is sent or paid."""

import http.client
import json
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from types import SimpleNamespace

import httpx
import pytest
from sarvamai.core.api_error import ApiError

from sumjho.questions import (
    ADDRESS,
    MAX_BYTES,
    QuestionDesk,
    SiteWithQuestions,
    cost_in_rupees,
)

SECRET = "made-up-key-for-this-test"


class FakeSarvam:
    def __init__(self, answer="denominator फिर से बोलो"):
        self.api_key = SECRET
        self.answer = answer
        self.sent = []
        self.speech_to_text = SimpleNamespace(transcribe=self.transcribe)

    def transcribe(self, **request):
        self.sent.append(request)
        if isinstance(self.answer, Exception):
            raise self.answer
        return SimpleNamespace(transcript=self.answer)


@pytest.fixture
def serve(tmp_path):
    servers = []
    (tmp_path / "index.html").write_text("page", encoding="utf-8")

    def start(desk):
        handler = partial(SiteWithQuestions, directory=tmp_path, desk=desk)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        servers.append(server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server.server_port

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def send(port, clip=b"sound", method="POST", path=ADDRESS, **headers):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    usual = {
        "Origin": f"http://127.0.0.1:{port}",
        "Content-Type": "audio/webm;codecs=opus",
    }
    changed = {name.replace("_", "-"): value for name, value in headers.items()}
    connection.request(method, path, clip, usual | changed)
    answer = connection.getresponse()
    return answer.status, answer.read().decode("utf-8")


def test_a_clip_comes_back_as_words(serve):
    sarvam = FakeSarvam()

    status, body = send(serve(QuestionDesk(sarvam, 5)))

    assert (status, json.loads(body)) == (200, {"text": "denominator फिर से बोलो"})
    [request] = sarvam.sent
    assert request["file"] == ("question.webm", b"sound", "audio/webm")
    assert request["request_options"]["max_retries"] == 0


def test_sarvam_is_told_the_language_of_the_page(serve):
    sarvam = FakeSarvam()
    port = serve(QuestionDesk(sarvam, 5))

    for path in (ADDRESS, f"{ADDRESS}/ta", f"{ADDRESS}/xx"):
        send(port, path=path)

    assert [request["language_code"] for request in sarvam.sent] == ["hi-IN", "ta-IN"]
    hindi, tamil = (request["keyterms"] for request in sarvam.sent)
    assert {"denominator", "हर", "क्या बदला"} <= set(hindi)
    assert {"denominator", "பகுதி எண்"} <= set(tamil)


def test_the_page_can_see_whether_voice_questions_are_on(serve):
    on = serve(QuestionDesk(FakeSarvam(), 5))
    off = serve(None)

    assert json.loads(send(on, method="GET")[1])["on"] is True
    assert send(off, method="GET")[0] == 404
    assert send(off)[0] == 404
    assert send(off, method="GET", path="/index.html") == (200, "page")


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"Origin": "https://example.com"}, 403),
        ({"Origin": "null"}, 403),
        ({"Host": "example.com", "Origin": "http://example.com"}, 403),
        ({"Content_Type": "text/plain"}, 415),
        ({"clip": b""}, 413),
        ({"Content_Length": str(MAX_BYTES + 1)}, 413),
        ({"Content_Length": "-1"}, 413),
        ({"path": "/other"}, 404),
    ],
)
def test_other_requests_are_refused_and_never_sent(serve, change, status):
    sarvam = FakeSarvam()

    assert send(serve(QuestionDesk(sarvam, 5)), **change)[0] == status
    assert sarvam.sent == []


def test_no_more_clips_are_sent_than_agreed(serve):
    sarvam = FakeSarvam()
    port = serve(QuestionDesk(sarvam, 2))

    assert [send(port)[0] for _ in range(3)] == [200, 200, 402]
    assert len(sarvam.sent) == 2


@pytest.mark.parametrize(
    ("problem", "told"),
    [
        (
            ApiError(status_code=402, headers={}, body={"key": SECRET}),
            (402, "no questions are left"),
        ),
        (
            ApiError(status_code=429, headers={"retry-after": "60"}, body=None),
            (502, "the question was not heard"),
        ),
        (httpx.ConnectError(SECRET), (502, "the question was not heard")),
    ],
)
def test_a_problem_at_sarvam_is_told_without_details(serve, capsys, problem, told):
    sarvam = FakeSarvam(problem)

    status, body = send(serve(QuestionDesk(sarvam, 5)))

    assert (status, json.loads(body)["error"]) == told
    assert len(sarvam.sent) == 1
    assert SECRET not in capsys.readouterr().err


def test_nothing_is_saved_on_disk(serve, tmp_path):
    before = sorted(tmp_path.rglob("*"))

    send(serve(QuestionDesk(FakeSarvam(), 5)))

    assert sorted(tmp_path.rglob("*")) == before


def test_cost_is_for_the_longest_clips():
    assert cost_in_rupees(60) == pytest.approx(4.9)
