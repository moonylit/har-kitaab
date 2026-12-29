import json
from types import SimpleNamespace
from urllib.error import URLError

import httpx
import pytest
from sarvamai.core.api_error import ApiError
from sarvamai.doc_ai.types.doc_ai_get_results_response import (
    DocAiGetResultsResponse_Digitise,
)

from sumjho import reader

RESULTS = DocAiGetResultsResponse_Digitise(
    job_id="job-1",
    status="completed",
    usage={"pages_total": 1},
    preview="https://example.com/secret-link",
    documents=[
        {
            "filename": "p4_clean.png",
            "pages": [
                {
                    "blocks": [
                        {"text": "दूसरा", "reading_order": 2},
                        {"text": "पहला", "reading_order": 1},
                    ]
                }
            ],
        }
    ],
)


class FakeDocAi:
    def __init__(self, statuses=("running", "completed"), parse_errors=()):
        self.statuses = list(statuses)
        self.parse_errors = list(parse_errors)
        self.parse_calls = []

    def parse(self, **request):
        self.parse_calls.append(request)
        if self.parse_errors:
            raise self.parse_errors.pop(0)
        return SimpleNamespace(job_id="job-1")

    def get_status(self, **_):
        return SimpleNamespace(status=self.statuses.pop(0))

    def get_results(self, **_):
        return RESULTS

    def get_download_url(self, **_):
        return SimpleNamespace(url="https://example.com/secret-link", headers=None)


@pytest.fixture
def waits(monkeypatch):
    seconds = []
    monkeypatch.setattr(reader.time, "sleep", seconds.append)
    monkeypatch.setattr(reader, "_download", lambda url, headers: b"zip")
    return seconds


@pytest.fixture
def pictures(tmp_path):
    paths = [tmp_path / "p4_clean.png", tmp_path / "p4_scan.jpg"]
    for path in paths:
        path.write_bytes(b"picture")
    return paths


def run(doc_ai, pictures, raw):
    reader.read_pages(SimpleNamespace(doc_ai=doc_ai), pictures, raw)


def test_run_sends_one_job_and_saves_results_without_links(waits, pictures, tmp_path):
    doc_ai, raw = FakeDocAi(), tmp_path / "raw"

    run(doc_ai, pictures, raw)

    assert [f[2] for f in doc_ai.parse_calls[0]["file"]] == ["image/png", "image/jpeg"]
    assert len(doc_ai.parse_calls) == 1
    assert reader.is_complete(raw)
    assert reader.page_texts(raw) == {"p4_clean": "पहला\nदूसरा"}
    saved = "".join(p.read_text(encoding="utf-8") for p in raw.glob("*.json"))
    assert "secret-link" not in saved
    assert waits == [5]


def test_sarvam_is_told_the_language_of_the_page(waits, pictures, tmp_path):
    doc_ai = FakeDocAi()

    reader.read_pages(
        SimpleNamespace(doc_ai=doc_ai), pictures, tmp_path / "raw", "ta-IN"
    )

    assert doc_ai.parse_calls[0]["language"] == "ta-IN"


def test_interrupted_run_continues_without_paying_again(waits, pictures, tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "job.json").write_text(json.dumps({"job_id": "job-1"}), encoding="utf-8")
    doc_ai = FakeDocAi(statuses=["completed"])

    run(doc_ai, pictures, raw)

    assert doc_ai.parse_calls == []


def test_busy_server_is_retried_after_its_wait_with_the_same_key(
    waits, pictures, tmp_path
):
    busy = ApiError(status_code=429, headers={"Retry-After": "90"})
    doc_ai = FakeDocAi(statuses=["completed"], parse_errors=[busy])

    run(doc_ai, pictures, tmp_path / "raw")

    first, second = doc_ai.parse_calls
    assert waits == [90]
    assert first["idempotency_key"] == second["idempotency_key"]


def test_empty_credits_are_explained(waits, pictures, tmp_path):
    doc_ai = FakeDocAi(parse_errors=[ApiError(status_code=402, headers={"a": "b"})])

    with pytest.raises(reader.ReadingError, match="credits are empty"):
        run(doc_ai, pictures, tmp_path / "raw")


def test_failed_job_is_reported(waits, pictures, tmp_path):
    with pytest.raises(reader.ReadingError, match="failed"):
        run(FakeDocAi(statuses=["failed"]), pictures, tmp_path / "raw")


def test_a_missing_network_is_told_apart_from_other_problems(monkeypatch):
    def fail(error):
        def ask(*_, **__):
            raise error

        return ask

    for error in (httpx.ConnectError("secret"), httpx.ReadTimeout("secret")):
        with pytest.raises(reader.NotReached) as told:
            reader.call(fail(error))
        assert "secret" not in str(told.value)
    monkeypatch.setattr(reader.urllib.request, "urlopen", fail(URLError("secret")))
    with pytest.raises(reader.NotReached):
        reader._download("https://example.com", None)
    with pytest.raises(reader.NoCredits):
        reader.call(fail(ApiError(status_code=402)))
