"""Compare Roman and Devanagari spellings of letters and names, with plain tables.

Good for names spelled as they sound (Rohan Mehta, रोहन मेहता). Anglicised names that are
not (Delhi, दिल्ली) do not match; names are reported apart from the main score.
"""

import re
from functools import cache

from tuner.normalize.normalizer import fold_unicode

LETTER_NAMES = """
ए|a बी|b सी|c डी|d ई|e एफ|f जी|g एच|h आई|i जे|j के|k एल|l एम|m एन|n ओ|o पी|p क्यू|q आर|r
एस|s टी|t यू|u वी|v डब्ल्यू,डबल्यू|w एक्स|x वाई|y जेड|z
"""
_LETTERS = {
    fold_unicode(word): letter
    for words, letter in (item.split("|") for item in LETTER_NAMES.split())
    for word in words.split(",")
}

_CONSONANTS = dict(
    zip(
        "कखगघङचछजझञटठडढणतथदधनपफबभमयरलळवशषसह",
        "k|c|q kh g gh ng ch chh|ch j|z jh n t th d dh n t th d dh n p ph|f b bh m y r l l "
        "v|w sh sh s h".split(),
        strict=True,
    )
)
_VOWELS = {"अ": "a", "आ": "aa?", "इ": "i|ee", "ई": "i|ee", "उ": "u|oo", "ऊ": "u|oo"}
_VOWELS |= {"ए": "e", "ऐ": "ai|ae", "ओ": "o", "औ": "au|ou", "ऋ": "ri"}
_MATRAS = {"ा": "aa?", "ि": "i|ee|y", "ी": "i|ee|y", "ु": "u|oo", "ू": "u|oo", "े": "e|ay"}
_MATRAS |= {"ै": "ai|ae", "ो": "o", "ौ": "au|ou", "ृ": "ri", "ॉ": "o|au", "ॅ": "e|a"}
VIRAMA, ANUSVARA = "्", "ं"


def letters(token: str) -> set[str]:
    """The Latin strings a token can stand for when an ID is spelled out: "ओडी" is "od"."""
    if token.isascii():
        return {token}

    @cache
    def split(start: int) -> frozenset[str]:
        if start == len(token):
            return frozenset({""})
        return frozenset(
            letter + rest
            for name, letter in _LETTERS.items()
            if token.startswith(name, start)
            for rest in split(start + len(name))
        )

    return set(split(0))


@cache
def _pattern(word: str) -> re.Pattern[str]:
    """A regex for the Roman spellings of one Devanagari word (schwas may be left out)."""
    parts = []
    for i, char in enumerate(word):
        following = word[i + 1] if i + 1 < len(word) else ""
        if char in _CONSONANTS:
            parts.append(f"(?:{_CONSONANTS[char]})")
            if following and following not in _MATRAS and following != VIRAMA:
                parts.append("[ae]?")
            elif not following:
                parts.append("a?")
        elif char in _VOWELS:
            parts.append(f"(?:{_VOWELS[char]})")
        elif char in _MATRAS:
            parts.append(f"(?:{_MATRAS[char]})")
        elif char == ANUSVARA:
            parts.append("[nm]")
        elif char != VIRAMA:
            parts.append(re.escape(char))
    return re.compile("".join(parts))


def same_word(roman: str, other: str) -> bool:
    """Whether two folded, lowercase words are the same name in either script."""
    if roman == other:
        return True
    if roman.isascii() == other.isascii():
        return False
    latin, devanagari = (roman, other) if roman.isascii() else (other, roman)
    return _pattern(devanagari).fullmatch(latin) is not None
