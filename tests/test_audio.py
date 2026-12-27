import base64
from types import SimpleNamespace

import pytest
from sarvamai.core.api_error import ApiError

from sumjho.audio import cost_in_rupees, make_audio, missing_texts, saved_audio
from sumjho.reader import ReadingError


class FakeVoice:
    def __init__(self):
        self.requests = []

    def convert(self, **request):
        self.requests.append(request)
        sound = base64.b64encode(request["text"].encode("utf-8")).decode("ascii")
        return SimpleNamespace(audios=[sound])


@pytest.fixture
def voice():
    return FakeVoice()


@pytest.fixture
def client(voice):
    return SimpleNamespace(text_to_speech=voice)


def test_same_line_is_paid_for_only_once(client, voice, tmp_path):
    assert make_audio(client, ["एक", "दो", "एक"], tmp_path) == 2
    assert make_audio(client, ["एक", "दो", "तीन"], tmp_path) == 1

    # Several lines are made at the same time, so their order can change.
    assert sorted(r["text"] for r in voice.requests) == sorted(["एक", "दो", "तीन"])


def test_the_same_words_in_another_language_are_another_recording(
    client, voice, tmp_path
):
    make_audio(client, ["x"], tmp_path)

    assert missing_texts(["x"], tmp_path, "ta-IN") == ["x"]
    assert make_audio(client, ["x"], tmp_path, "ta-IN") == 1
    assert [request["language_code"] for request in voice.requests] == [
        "hi-IN",
        "ta-IN",
    ]
    assert saved_audio(["x"], tmp_path, "ta-IN") != saved_audio(["x"], tmp_path)


def test_audio_is_saved_decoded_and_linked_for_the_page(client, tmp_path):
    folder = tmp_path / "audio"
    make_audio(client, ["एक"], folder)

    links = saved_audio(["एक", "दो"], folder)

    assert list(links) == ["एक"]
    assert (tmp_path / links["एक"]).read_bytes() == "एक".encode()


def test_a_problem_stops_the_lines_that_are_not_sent_yet(client, voice, tmp_path):
    def refuse(**request):
        voice.requests.append(request)
        raise ApiError(status_code=402)

    voice.convert = refuse

    with pytest.raises(ReadingError, match="credits are empty"):
        make_audio(client, [str(number) for number in range(200)], tmp_path)

    assert len(voice.requests) < 200
    assert list(tmp_path.iterdir()) == []


def test_too_long_line_stops_before_anything_is_paid(client, voice, tmp_path):
    with pytest.raises(ReadingError, match="too long"):
        make_audio(client, ["एक", "क" * 2501], tmp_path)
    assert voice.requests == []


def test_cost_counts_only_missing_lines(client, tmp_path):
    make_audio(client, ["क" * 500], tmp_path)

    needed = missing_texts(["क" * 500, "ख" * 1000], tmp_path)

    assert cost_in_rupees(needed) == 3.0
