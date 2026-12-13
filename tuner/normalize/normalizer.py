"""Indian-aware text normalizer for scoring ASR output.

The same function is applied to the reference and to every system's output, so spelling,
script and number-format differences stop counting as errors. Steps, in order:

1. Unicode: NFC, drop nukta and zero-width joiners, chandrabindu -> anusvara,
   Devanagari digits -> ASCII, lowercase.
2. Dates "12/03/2024" -> "12 march 2024"; "2,50,000" -> "250000"; "12th" -> "12".
3. Punctuation and symbols (₹ included) -> spaces, keeping decimal points.
4. Spelling variants from lexicon.tsv (longest match first).
5. Drop currency words and fillers.
6. Number words -> digits; "double nine" -> "9 9".
7. "march 12" -> "12 march"; join digit-by-digit numbers, phone numbers and PIN codes.
"""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from tuner.normalize.numbers import (
    DIGITS_RE,
    expand_repeaters,
    join_digit_groups,
    words_to_numbers,
)

LEXICON_PATH = Path(__file__).with_name("lexicon.tsv")

NUKTA = "़"
CHANDRABINDU, ANUSVARA = "ँ", "ं"
ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍﻿"))
DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]
DATE_RE = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b")
DIGIT_COMMA_RE = re.compile(r"(?<=\d),(?=\d)")
ORDINAL_RE = re.compile(r"\b(\d+)(?:st|nd|rd|th)\b")

CURRENCY_WORDS = frozenset(
    {"rs", "inr", "rupee", "rupees", "rupaye", "rupaiye", "rupay"}
    | {"रुपये", "रुपए", "रुपया", "रूपये", "रूपए", "रुपयों", "रुपै"}
)
FILLERS = frozenset(
    {"um", "umm", "uh", "uhh", "uhm", "hmm", "hm", "er", "erm", "ah", "aah"}
    | {"अं", "आं", "ऊं", "उम", "उम्म", "हम्म", "हम्"}
)


def fold_unicode(text: str) -> str:
    text = unicodedata.normalize("NFD", text)  # splits precomposed nukta letters
    text = text.replace(NUKTA, "").replace(CHANDRABINDU, ANUSVARA)
    text = unicodedata.normalize("NFC", text.translate(ZERO_WIDTH))
    return text.translate(DEVANAGARI_DIGITS).lower()


def _date(match: re.Match[str]) -> str:
    day, month, year = int(match.group(1)), int(match.group(2)), match.group(3)
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return match.group(0)
    full_year = year if len(year) == 4 else f"20{year}"
    return f" {day} {MONTHS[month - 1]} {full_year} "


def strip_punctuation(text: str) -> str:
    out = []
    for i, ch in enumerate(text):
        if ch == "." and 0 < i < len(text) - 1 and text[i - 1].isdigit() and text[i + 1].isdigit():
            out.append(ch)
        elif unicodedata.category(ch)[0] in "PS":
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


@lru_cache(maxsize=1)
def load_lexicon() -> dict[tuple[str, ...], tuple[str, ...]]:
    """Variant word sequence -> canonical word sequence."""
    lexicon: dict[tuple[str, ...], tuple[str, ...]] = {}
    for line in LEXICON_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        canonical, variants = line.split("\t")
        target = tuple(fold_unicode(canonical).split())
        for variant in [canonical, *variants.split("|")]:
            key = tuple(fold_unicode(variant).split())
            if key in lexicon and lexicon[key] != target:
                raise ValueError(f"lexicon: {variant!r} maps to two words")
            lexicon[key] = target
    return lexicon


def apply_lexicon(tokens: list[str]) -> list[str]:
    lexicon = load_lexicon()
    longest = max((len(k) for k in lexicon), default=1)
    out: list[str] = []
    i = 0
    while i < len(tokens):
        for size in range(min(longest, len(tokens) - i), 0, -1):
            target = lexicon.get(tuple(tokens[i : i + size]))
            if target is not None:
                out.extend(target)
                i += size
                break
        else:
            out.append(tokens[i])
            i += 1
    return out


def month_first_to_day_first(tokens: list[str]) -> list[str]:
    """ "march 12 2024" -> "12 march 2024"."""
    out = list(tokens)
    for i in range(len(out) - 1):
        nxt = out[i + 1]
        prev_is_number = i > 0 and DIGITS_RE.fullmatch(out[i - 1]) is not None
        if out[i] in MONTHS and nxt.isdigit() and 1 <= int(nxt) <= 31 and not prev_is_number:
            out[i], out[i + 1] = nxt, out[i]
    return out


def normalize_tokens(text: str) -> list[str]:
    text = fold_unicode(text)
    text = DATE_RE.sub(_date, text)
    text = DIGIT_COMMA_RE.sub("", text)
    text = ORDINAL_RE.sub(r"\1", text)
    tokens = strip_punctuation(text).split()
    tokens = apply_lexicon(tokens)
    tokens = [t for t in tokens if t not in CURRENCY_WORDS and t not in FILLERS]
    tokens = words_to_numbers(expand_repeaters(tokens))
    tokens = month_first_to_day_first(tokens)
    return join_digit_groups(tokens)


def normalize(text: str) -> str:
    """Canonical form of text for scoring. See the module docstring for the steps."""
    return " ".join(normalize_tokens(text))
