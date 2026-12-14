"""Which script an ASR output is written in."""

import pytest

from tuner.score.script import devanagari_share, mostly_devanagari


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


def test_mostly_means_more_than_half() -> None:
    assert mostly_devanagari("मुझे लोन चाहिए")
    assert not mostly_devanagari("ab कख")  # exactly half
    assert not mostly_devanagari("")
