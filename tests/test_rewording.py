"""Own books in Hinglish and English, with a made-up chat model."""

import re
from types import SimpleNamespace

import httpx
import pytest
from sarvamai.core.api_error import ApiError

from sumjho.languages import LANGUAGES
from sumjho.rewording import BATCH_CHARACTERS, TASKS, WordDesk, is_faithful

HINDI, ENGLISH, MARATHI = LANGUAGES["hi"], LANGUAGES["en"], LANGUAGES["mr"]
SENTENCE = "यदि {1}, तो x का मान ज्ञात कीजिए।"
IN_HINGLISH = "अगर {1}, तो x की value find कीजिए।"
IN_ENGLISH = "If {1}, find the value of x."


class FakeChat:
    """Answers each line with what is written down for it, or with nothing."""

    def __init__(self, hinglish=(), english=(), hindi=()):
        self.words = {
            "hinglish": dict(hinglish),
            "english": dict(english),
            "hindi": dict(hindi),
        }
        self.sent, self.problem, self.finish = [], None, "stop"
        self.chat = self

    def completions(self, messages, **options):
        rules, lines = (message["content"] for message in messages)
        [style] = [style for style, task in TASKS.items() if task in rules]
        self.sent.append((style, lines, options))
        if self.problem:
            raise self.problem
        said = [
            f"{n}| {self.words[style].get(line, '')}"
            for n, line in re.findall(r"^(\d+)\| (.*)$", lines, re.MULTILINE)
        ]
        choice = SimpleNamespace(
            message=SimpleNamespace(content="\n".join(said)), finish_reason=self.finish
        )
        usage = SimpleNamespace(prompt_tokens=1000, completion_tokens=100)
        return SimpleNamespace(choices=[choice], usage=usage)


def desk(client, tmp_path, rupees=10):
    return WordDesk(client, tmp_path / "words", rupees)


def test_only_the_chosen_style_is_made_and_no_sentence_is_paid_twice(tmp_path):
    client = FakeChat({SENTENCE: IN_HINGLISH}, {SENTENCE: IN_ENGLISH})
    words = desk(client, tmp_path)

    assert words.missing(HINDI, [SENTENCE], "hinglish")
    assert words.fill(HINDI, [SENTENCE, SENTENCE], "hinglish")
    assert [style for style, *_ in client.sent] == ["hinglish"]
    assert words.fill(HINDI, [SENTENCE], "english")
    after_restart = desk(client, tmp_path)
    assert not after_restart.missing(HINDI, [SENTENCE], "hinglish")
    assert after_restart.fill(HINDI, [SENTENCE], "hinglish")

    assert [(style, lines) for style, lines, _ in client.sent] == [
        ("hinglish", f"1| {SENTENCE}"),
        ("english", f"1| {SENTENCE}"),
    ]
    assert after_restart.known(HINDI, [SENTENCE, "और"]) == {
        "hinglish": {SENTENCE: IN_HINGLISH},
        "english": {SENTENCE: IN_ENGLISH},
    }


def test_the_words_of_the_book_itself_are_never_sent(tmp_path):
    client = FakeChat()

    assert desk(client, tmp_path).fill(ENGLISH, [IN_ENGLISH], "english")
    assert desk(client, tmp_path).fill(HINDI, [SENTENCE], "hindi")

    assert client.sent == []


def test_an_english_book_can_be_read_in_hindi(tmp_path):
    client = FakeChat(hindi={IN_ENGLISH: SENTENCE})

    assert desk(client, tmp_path).fill(ENGLISH, [IN_ENGLISH], "hindi")

    known = desk(client, tmp_path).known(ENGLISH, [IN_ENGLISH])
    assert known == {"hindi": {IN_ENGLISH: SENTENCE}}


@pytest.mark.parametrize(
    ("printed", "new"),
    [
        (SENTENCE, "अगर {1}, तो value find कीजिए।"),  # x is lost.
        (SENTENCE, "अगर x की value find कीजिए।"),  # The equation is lost.
        ("यदि {1}, तो {2}।", "{2}, अगर {1}।"),  # What follows from what may turn round.
        ("5 सेब और 3 केले", "5 apple और 2 केले"),
        ("12 से विभाज्य हो, पर 5 से नहीं।", "12 से और 5 से divisible हो।"),
        ("{1} से बड़ा हो", "{1} से smaller हो"),
        ("रेखा AB और CD समांतर हैं।", "Line AB और BC parallel हैं।"),
        ("इस अध्याय में हम सीखेंगे कि क्या होता है।", "In this chapter we learn what happens."),
        ("हाँ", "हाँ, " * 40),
    ],
)
def test_words_that_changed_the_meaning_are_not_used(printed, new):
    assert not is_faithful(printed, new, "hinglish", HINDI)


@pytest.mark.parametrize(
    ("printed", "new", "style", "language"),
    [
        (SENTENCE, IN_HINGLISH, "hinglish", HINDI),
        ("जाँचिए कि {1} है या नहीं।", "Check whether {1}.", "english", HINDI),
        ("If {1}, then {2}.", "{2} होगा अगर {1}।", "hinglish", ENGLISH),
        (
            "A triangle's side is 5 cm.",
            "एक triangle की side 5 cm है।",
            "hinglish",
            ENGLISH,
        ),
        ("S. No.", "S. No.", "hinglish", ENGLISH),
        ("There is no solution.", "कोई solution नहीं है।", "hinglish", ENGLISH),
        ("प्रश्नावली 4.2", "Exercise 4.2", "hinglish", HINDI),
        ("{1} से छोटा और {2} से बड़ा", "{1} से छोटा और {2} से greater", "hinglish", HINDI),
    ],
)
def test_words_with_the_same_meaning_are_used(printed, new, style, language):
    assert is_faithful(printed, new, style, language)


def test_a_sentence_that_never_comes_right_is_tried_twice_and_then_left(tmp_path):
    client = FakeChat({IN_ENGLISH: "अगर, तो x की value find कीजिए।"})
    words = desk(client, tmp_path)

    assert words.fill(ENGLISH, [IN_ENGLISH], "hinglish") and len(client.sent) == 2
    assert words.fill(ENGLISH, [IN_ENGLISH], "hinglish") and len(client.sent) == 2
    assert words.known(ENGLISH, [IN_ENGLISH]) == {}


def test_the_end_of_an_answer_that_was_cut_off_is_not_used(tmp_path):
    client = FakeChat({"One": "एक", "Two": "दो"})
    client.finish = "length"

    desk(client, tmp_path).fill(ENGLISH, ["One", "Two"], "hinglish")

    known = desk(client, tmp_path).known(ENGLISH, ["One", "Two"])
    assert known == {"hinglish": {"One": "एक"}}


@pytest.mark.parametrize(
    "problem", [ApiError(status_code=402), httpx.ReadTimeout("slow")]
)
def test_after_a_problem_the_sentences_can_be_asked_for_again(
    tmp_path, problem, capsys
):
    client = FakeChat({"One": "एक"})
    client.problem = problem
    words = desk(client, tmp_path)

    assert not words.fill(ENGLISH, ["One"], "hinglish")
    assert "stay as printed" in capsys.readouterr().err
    client.problem = None
    assert words.fill(ENGLISH, ["One"], "hinglish")
    assert words.known(ENGLISH, ["One"]) == {"hinglish": {"One": "एक"}}


def test_no_more_is_spent_than_agreed(tmp_path):
    client = FakeChat({"One": "एक"})

    assert not desk(client, tmp_path, rupees=0.01).fill(ENGLISH, ["One"], "hinglish")
    assert client.sent == []

    words = desk(client, tmp_path, rupees=1)
    assert words.fill(ENGLISH, ["One"], "hinglish")
    # 1000 tokens read and 100 written, at the highest price that is known.
    assert words.left == pytest.approx(1 - 0.0366)


def test_a_long_chapter_goes_in_short_batches(tmp_path):
    sentences = [f"Sentence {n} " + "word " * 60 for n in range(20)]
    client = FakeChat({s.strip(): f"वाक्य {n}" for n, s in enumerate(sentences)})

    desk(client, tmp_path).fill(ENGLISH, [s.strip() for s in sentences], "hinglish")

    assert len(client.sent) > 4
    assert all(len(lines) < BATCH_CHARACTERS + 100 for _, lines, _ in client.sent)
    assert len(desk(client, tmp_path).known(ENGLISH, map(str.strip, sentences))) == 1
