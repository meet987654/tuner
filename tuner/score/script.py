"""Which script an ASR output is written in.

A Hindi reference is in Devanagari, so an output in Roman script or English scores as nearly
every word wrong even when it sounds right. The share of Devanagari in each output shows
whether a high WER is a script problem or a recognition problem.
"""

import unicodedata
from collections import Counter
from collections.abc import Iterable

DEVANAGARI = range(0x0900, 0x0980)

# Unicode blocks per script. Letters outside all of these count as "other".
SCRIPT_RANGES: dict[str, tuple[range, ...]] = {
    "devanagari": (DEVANAGARI, range(0xA8E0, 0xA900)),  # + Devanagari Extended
    "latin": (
        range(0x0041, 0x005B),
        range(0x0061, 0x007B),
        range(0x00C0, 0x0250),  # Latin-1 letters, Latin Extended-A and -B
        range(0x1E00, 0x1F00),  # Latin Extended Additional
    ),
    "arabic_urdu": (
        range(0x0600, 0x0700),
        range(0x0750, 0x0780),  # Arabic Supplement
        range(0x08A0, 0x0900),  # Arabic Extended-A
        range(0xFB50, 0xFE00),  # Presentation Forms-A
        range(0xFE70, 0xFF00),  # Presentation Forms-B
    ),
}
SCRIPT_CLASSES = ("devanagari", "latin", "arabic_urdu", "other", "empty")


def devanagari_share(text: str) -> float | None:
    """Share of letters (and vowel signs) that are Devanagari, or None if there are none.

    Letters and combining marks of any script count; digits, punctuation and spaces don't.
    """
    letters = [ch for ch in text if unicodedata.category(ch)[0] in "LM"]
    if not letters:
        return None
    return sum(ord(ch) in DEVANAGARI for ch in letters) / len(letters)


def mostly_devanagari(text: str) -> bool:
    """More than half of the output's letters are Devanagari."""
    share = devanagari_share(text)
    return share is not None and share > 0.5


def _script_of(ch: str) -> str:
    code = ord(ch)
    for script, ranges in SCRIPT_RANGES.items():
        if any(code in r for r in ranges):
            return script
    return "other"


def dominant_script(text: str) -> str:
    """The script with the most letters: devanagari, latin, arabic_urdu or other.

    "empty" when the text has no letters. Ties go to the earlier class in SCRIPT_CLASSES.
    """
    letters = [ch for ch in text if unicodedata.category(ch)[0] in "LM"]
    if not letters:
        return "empty"
    counts = Counter(_script_of(ch) for ch in letters)
    return max(SCRIPT_CLASSES[:4], key=lambda s: (counts[s], -SCRIPT_CLASSES.index(s)))


def script_counts(texts: Iterable[str]) -> dict[str, int]:
    """How many texts fall in each dominant-script class (every class present, maybe 0)."""
    counts = Counter(dominant_script(t) for t in texts)
    return {s: counts[s] for s in SCRIPT_CLASSES}
