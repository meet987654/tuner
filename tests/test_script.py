"""Which script an ASR output is written in."""

import pytest

from tuner.score.script import (
    devanagari_share,
    dominant_script,
    mostly_devanagari,
    script_counts,
)


@pytest.mark.parametrize(
    ("text", "share"),
    [
        ("मुझे लोन चाहिए", 1.0),
        ("mujhe loan chahiye", 0.0),
        ("मुझे loan चाहिए", 9 / 13),  # 9 Devanagari letters and signs, 4 Latin letters
        ("阿di Karik", 0.0),
        ("2.5 लाख", 1.0),  # digits and punctuation are not letters
    ],
)
def test_devanagari_share(text: str, share: float) -> None:
    assert devanagari_share(text) == pytest.approx(share)


def test_no_letters_has_no_share() -> None:
    assert devanagari_share("") is None
    assert devanagari_share("12 ... 34") is None


@pytest.mark.parametrize(
    ("text", "script"),
    [
        ("मुझे लोन चाहिए", "devanagari"),
        ("mujhe loan chahiye", "latin"),
        ("Café naïve", "latin"),
        ("اُن کے پیدا دیوان", "arabic_urdu"),
        ("Զրոն Զրոն", "other"),  # Armenian
        ("阿 Karik", "latin"),  # 1 Han letter, 5 Latin
        ("मुझे loan", "devanagari"),  # 4 Devanagari letters and signs beat 4 Latin on a tie
        ("", "empty"),
        ("12 ... 34", "empty"),
    ],
)
def test_dominant_script(text: str, script: str) -> None:
    assert dominant_script(text) == script


def test_script_counts_lists_every_class() -> None:
    counts = script_counts(["नमस्ते", "hello", "hello again", ""])
    assert counts == {"devanagari": 1, "latin": 2, "arabic_urdu": 0, "other": 0, "empty": 1}


def test_mostly_means_more_than_half() -> None:
    assert mostly_devanagari("मुझे लोन चाहिए")
    assert not mostly_devanagari("ab कख")  # exactly half
    assert not mostly_devanagari("")
