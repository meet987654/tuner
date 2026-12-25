"""Entity matching for the hinglish-numbers profile, per entity type, across scripts.

Two modes: "strict" accepts correct spellings only; "sound_alike" also accepts the common
misspellings in tuner/score/spellings.py. See docs/scoring.md.
"""

import re
from typing import Literal

from tuner.gold.schema import Entity, EntityType
from tuner.normalize import normalize_tokens
from tuner.normalize.normalizer import fold_unicode
from tuner.normalize.numbers import (
    _ENGLISH_UNITS,
    DIGITS_RE,
    MODIFIERS,
    TENS,
    UNITS,
    _table,
)
from tuner.score.spellings import (
    CONTEXT_STRICT,
    SCALE_WORDS,
    sound_alike_spellings,
    strict_spellings,
)
from tuner.score.translit import letters, same_word

Mode = Literal["strict", "sound_alike"]
MODES: tuple[Mode, ...] = ("strict", "sound_alike")
MAIN_TYPES = (EntityType.amount, EntityType.phone, EntityType.pin, EntityType.id)

WORD_RE = re.compile(r"\d+(?:[.,]\d+)*|[^\s\d.,;:!?।()\[\]\"'/\-₹]+")

DATE_WORDS = """
parso,parson,parsu|परसों kal|कल agle,agla|अगले pehle,pahle|पहले din|दिन shaam,sham|शाम
subah|सुबह dopahar,dopaher|दोपहर raat|रात tareekh,tarikh|तारीख is|इस
मंडे|monday ट्यूजडे|tuesday वेडनेसडे,वेंसडे|wednesday थर्सडे|thursday फ्राइडे|friday
सैटरडे|saturday संडे|sunday फर्स्ट|1 सेकंड|2 थर्ड|3
"""
_DATE_WORDS = {
    fold_unicode(word): fold_unicode(target)
    for words, target in (item.split("|") for item in DATE_WORDS.split())
    for word in words.split(",")
}
# Appended to a word so that it is not read as a number.
NOT_A_NUMBER = "qq"
YEAR_CENTURY = "20"

# A price said in two halves, English words only: "four ninety nine" is 499.
_ENGLISH_ONES = _table(_ENGLISH_UNITS)
_ENGLISH_TEN_WORDS = {word: int(value) for word, value in TENS.items() if word.isascii()}


def _is_number_word(word: str) -> bool:
    return bool(
        DIGITS_RE.fullmatch(word.replace(",", ""))
        or word in UNITS
        or word in TENS
        or word in SCALE_WORDS
        or word in MODIFIERS
    )


def _two_digits(words: list[str]) -> tuple[int, int]:
    """(value, words used) of an English number from 1 to 99 at the start, else (0, 0)."""
    if not words:
        return 0, 0
    if tens := _ENGLISH_TEN_WORDS.get(words[0]):
        ones = _ENGLISH_ONES.get(words[1], 0) if len(words) > 1 else 0
        return (tens + ones, 2) if 1 <= ones <= 9 else (tens, 1)
    value = _ENGLISH_ONES.get(words[0], 0)
    return (value, 1) if value else (0, 0)


def _price(words: list[str]) -> int | None:
    """head x 100 + tail when the words are exactly those two halves, the tail 10 to 99."""
    head, used = _two_digits(words)
    tail, more = _two_digits(words[used:])
    if head and tail >= 10 and used + more == len(words):
        return head * 100 + tail
    return None


def _join_prices(text: str, matches: list[re.Match[str]], out: list[str]) -> None:
    """Rewrite each whole run of English number words that is a two-half price, in place.

    A run ends at punctuation or any other word; a scale word in it rules the reading out.
    """

    def english(word: str) -> bool:
        return word in _ENGLISH_ONES or word in _ENGLISH_TEN_WORDS or word in SCALE_WORDS

    def joined(i: int) -> bool:
        return not text[matches[i - 1].end() : matches[i].start()].strip(" \t-")

    start = 0
    while start < len(out):
        end = start
        while end < len(out) and english(out[end]) and (end == start or joined(end)):
            end += 1
        if (value := _price(out[start:end])) is not None:
            out[start:end] = [str(value)] + [""] * (end - start - 1)
        start = max(end, start + 1)


def _canonical_numbers(text: str, mode: Mode, allow_bare: bool, price: bool) -> str:
    """text with every accepted number spelling rewritten to one tuner.normalize reads."""
    text = fold_unicode(text)
    matches = list(WORD_RE.finditer(text))
    words = [m.group() for m in matches]
    strict = strict_spellings()
    sound = sound_alike_spellings() if mode == "sound_alike" else {}
    out = [strict.get(w, w) for w in words]
    for i, word in enumerate(words):
        # A scale word or number on either side makes an ambiguous word a number.
        near = [out[j] for j in (i - 1, i + 1) if 0 <= j < len(words)]
        beside_scale = any(w in SCALE_WORDS or sound.get(w) in SCALE_WORDS for w in near)
        if word in CONTEXT_STRICT and not beside_scale:
            out[i] = word + NOT_A_NUMBER
        elif word in sound:
            target = sound[word]
            if target in SCALE_WORDS:  # "so" is सौ only after a number: "teis so"
                if i and _is_number_word(out[i - 1]):
                    out[i] = target
            elif beside_scale:
                out[i] = target
    if not allow_bare:  # "<unreadable> hazaar" must not count as 1000
        for i, word in enumerate(out):
            if word in SCALE_WORDS and not (
                i and (_is_number_word(out[i - 1]) or out[i - 1] == "a")
            ):
                out[i] = word + NOT_A_NUMBER
    if price:
        _join_prices(text, matches, out)
    pieces, end = [], 0
    for match, word in zip(matches, out, strict=True):
        pieces += [text[end : match.start()], word]
        end = match.end()
    return "".join([*pieces, text[end:]])


def tokens(text: str, mode: Mode, *, allow_bare: bool = True, price: bool = False) -> list[str]:
    """price=True also reads "four ninety nine" as 499: for amounts only."""
    return normalize_tokens(_canonical_numbers(text, mode, allow_bare, price))


def _says_bare_scale(text: str) -> bool:
    words = WORD_RE.findall(fold_unicode(text))
    return bool(words) and strict_spellings().get(words[0], words[0]) in SCALE_WORDS


def _digits_at(hay: list[str], i: int) -> bool:
    return 0 <= i < len(hay) and DIGITS_RE.fullmatch(hay[i]) is not None


def _amount(hay: list[str], target: str) -> bool:
    """The same number, with no other number run into it."""
    return any(
        tok == target and not _digits_at(hay, i - 1) and not _digits_at(hay, i + 1)
        for i, tok in enumerate(hay)
    )


def _digit_string(hay: list[str], target: str, prefixes: tuple[str, ...]) -> bool:
    """A whole run of digit groups that spells the target, nothing more or less."""
    accepted = {prefix + target for prefix in prefixes}
    run = ""
    for tok in [*hay, ""]:
        if tok.isascii() and tok.isdigit():
            run += tok
            continue
        if run in accepted:
            return True
        run = ""
    return False


def _identifier(hay: list[str], target: str) -> bool:
    """Consecutive tokens that spell the ID once spaces, hyphens and case are ignored."""

    def cuts_into(edge: str, neighbour: str) -> bool:
        if edge.isdigit():
            return neighbour.isdigit()
        return len(neighbour) == 1 and neighbour.isascii() and neighbour.isalpha()

    for start in range(len(hay)):
        reached = {0}
        for end in range(start, len(hay)):
            reached = {
                pos + len(part)
                for pos in reached
                for part in letters(hay[end])
                if part and target.startswith(part, pos)
            }
            if not reached:
                break
            if (
                len(target) in reached
                and not (start and cuts_into(target[0], hay[start - 1]))
                and not (end + 1 < len(hay) and cuts_into(target[-1], hay[end + 1]))
            ):
                return True
    return False


def _date_tokens(text: str, mode: Mode) -> list[str]:
    words = [_DATE_WORDS.get(t, t) for t in tokens(text, mode)]
    out: list[str] = []
    for word in words:
        # "twenty twenty seven" reads as 20 27: one year
        if out and out[-1] == YEAR_CENTURY and len(out) > 1 and len(word) == 2 and word.isdigit():
            out[-1] += word
        else:
            out.append(word)
    return out


def _contains(hay: list[str], needle: list[str]) -> bool:
    n = len(needle)
    return bool(n) and any(hay[i : i + n] == needle for i in range(len(hay) - n + 1))


def _name(hypothesis: str, name: str) -> bool:
    def words(text: str) -> list[str]:
        return WORD_RE.findall(fold_unicode(text))

    hay, needle = words(hypothesis), words(name)
    n = len(needle)
    return bool(n) and any(
        all(same_word(a, b) for a, b in zip(needle, hay[i : i + n], strict=True))
        for i in range(len(hay) - n + 1)
    )


def matches(entity: Entity, hypothesis: str, mode: Mode) -> bool:
    """Whether the hypothesis says this entity."""
    kind, said = entity.type, entity.value or entity.text
    if kind is EntityType.name:
        return _name(hypothesis, entity.text)
    if kind is EntityType.date:
        return _contains(_date_tokens(hypothesis, mode), _date_tokens(said, mode))
    target = "".join(tokens(said, mode))
    hay = tokens(
        hypothesis,
        mode,
        allow_bare=_says_bare_scale(entity.text),
        price=kind is EntityType.amount,
    )
    if not target:
        return False
    if kind is EntityType.amount:
        return _amount(hay, target)
    if kind is EntityType.id:
        return _identifier(hay, target)
    return _digit_string(hay, target, ("", "0", "91") if kind is EntityType.phone else ("",))


def type_hits(entities: list[Entity], hypothesis: str, mode: Mode) -> dict[str, tuple[int, int]]:
    """(correct, total) per entity type present."""
    out: dict[str, tuple[int, int]] = {}
    for entity in entities:
        hit, total = out.get(entity.type.value, (0, 0))
        out[entity.type.value] = (hit + matches(entity, hypothesis, mode), total + 1)
    return out
