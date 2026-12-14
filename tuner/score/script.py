"""Which script an ASR output is written in.

A Hindi reference is in Devanagari, so an output in Roman script or English scores as nearly
every word wrong even when it sounds right. The share of Devanagari in each output shows
whether a high WER is a script problem or a recognition problem.
"""

import unicodedata

DEVANAGARI = range(0x0900, 0x0980)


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
