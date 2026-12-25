import pytest

from har_kitaab.scoring import (
    key_hash,
    key_is_confirmed,
    load_marks,
    review_html,
    save_marks,
    score,
    verdict,
)


def status(latex, text):
    key = [{"page": "p1", "number": 1, "latex": latex}]
    return score(key, {"p1_clean": text}, {})[0]["status"]


@pytest.mark.parametrize(
    ("latex", "text"),
    [
        ("3/5", r"$\frac{3}{5}$"),
        (r"\frac{x+1}{x-1}", "(x + 1)/(x − 1)"),
        ("x^2+1", "x² + 1"),
        ("x^2+1", "यह x<sup>2</sup> + 1 है।"),
        (r"118\times 123=14514", "118 × 123 = 14514"),
        (r"118\times 123=14514", "118 × 123 = 14 514"),
        (r"118\times 123=14514", r"$118 \times 123 = 14\ 514$"),
        ("4(x-8)=4x-32", r"\[4\left(x-8\right)=4x-32\]"),
        ("5x/6", "<table><tr><td>3/5</td><td>5x/6</td></tr></table>"),
        (r"a_n=a+(n-1)d", "aₙ = a + (n – 1)d."),
        (r"\cos 60^\circ=\frac{1}{2}", "cos 60° = 1/2"),
        (r"\sin\theta=\frac{\text{लम्ब}}{\text{कर्ण}}", None),
    ],
)
def test_same_equation_in_another_form_is_right(latex, text):
    assert status(latex, text or f"सूत्र ${latex}$ है") == "right"


@pytest.mark.parametrize(
    ("latex", "text"),
    [
        ("3/5", "13/5"),
        ("3/5", "3/52"),
        (r"\frac{x+1}{x-1}", "x+1/x-1"),
        (r"\frac{4}{3}\pi r^3", r"\frac{4}{3\pi r^3}"),
        (r"\sqrt{2}+\sqrt{3}", r"\sqrt{2+\sqrt{3}}"),
        ("x^2-2", "x2-2"),
        ("4(x-8)=4x-32", "4(x-8)=4x-30"),
        ("2x-3y=8", "2x+3y=8"),
        ("3/5", ""),
    ],
)
def test_anything_else_stays_unsure(latex, text):
    assert status(latex, text) == "unsure"


def test_unsure_row_shows_the_whole_line_when_hindi_is_part_of_it():
    key = [
        {
            "page": "p1",
            "number": 1,
            "latex": r"\sin\theta=\frac{\text{लम्ब}}{\text{कर्ण}}",
        }
    ]
    text = "अनुपात यह है\nsinθ = लम्ब/कर्ण\n$\\tan 30^\\circ = \\frac{1}{\\sqrt{3}}$"

    row = score(key, {"p1_clean": text}, {})[0]

    assert (row["status"], row["seen"]) == ("unsure", "sinθ = लम्ब/कर्ण")


def fifty_scans(right, unsure=0):
    wrong = 50 - right - unsure
    results = ["right"] * right + ["wrong"] * wrong + ["unsure"] * unsure
    pages = ["p4"] * 24 + ["p1"] * 26
    return [
        {"page": page, "kind": "scan", "status": result}
        for page, result in zip(pages, results, strict=True)
    ]


def test_forty_right_scans_is_go_and_thirty_nine_is_stop():
    assert verdict(fifty_scans(40), True) == ["GO: 40 of 50 scan rows right"]
    assert verdict(fifty_scans(39), True) == ["STOP: 39 of 50 scan rows right"]


def test_weak_result_on_our_pages_gives_a_warning():
    assert "only 16 of 24" in verdict(fifty_scans(16), True)[1]


def test_no_verdict_while_rows_are_unsure_or_key_is_unconfirmed():
    assert verdict(fifty_scans(45, unsure=1), True) == [
        "not finished: 1 rows are unsure"
    ]
    assert verdict(fifty_scans(50), False)[0].startswith("not finished")


def test_key_change_after_confirmation_stops_scoring(tmp_path):
    key, lock = tmp_path / "key.json", tmp_path / "key.sha256"
    key.write_text("[]", encoding="utf-8")
    assert not key_is_confirmed(key, lock)

    lock.write_text(key_hash(key), encoding="utf-8")
    assert key_is_confirmed(key, lock)

    key.write_text("[1]", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        key_is_confirmed(key, lock)


def test_marks_count_only_for_the_run_they_were_made_on(tmp_path):
    path = tmp_path / "marks.json"
    save_marks(path, "job-1", {"p1_clean_1": "wrong"})
    key = [{"page": "p1", "number": 1, "latex": "x"}]

    assert score(key, {}, load_marks(path, "job-1"))[0]["status"] == "wrong"
    assert load_marks(path, "job-2") == {}


def test_review_page_escapes_text_from_sarvam():
    key = [{"page": "p1", "number": 1, "latex": "x"}]
    rows = score(key, {"p1_clean": "5 &lt;script&gt;"}, {})

    assert "<script" not in review_html(rows, ["not finished"])
