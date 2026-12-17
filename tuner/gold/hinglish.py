"""Loader and checks for a Hinglish-and-numbers test set.

A small gold set of code-mixed Hindi-English utterances, each carrying at least one
number-like entity (an amount, date, phone number, PIN code or ID). It uses the normal
gold format (docs/gold-format.md); this module only checks that a set is fit for this
purpose, so a bench run on it measures what it claims to. See the README section
"Hinglish and numbers test set".

Rules for every utterance:

- `status` is "corrected": a person checked the reference text and tags.
- `language_mix` is "hi-en", "hi" or "en" (a few monolingual controls are fine).
- At least one entity of type amount, date, phone, pin or id.
- Amount, phone and PIN entities have a digits-only `value` (e.g. "250000" for
  "dhai lakh"), so every spoken or written form scores the same.

And for the set: at least one "hi-en" utterance.
"""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from tuner.gold.schema import EntityType, GoldUtterance, LanguageMix
from tuner.jsonl import read_jsonl

PROFILE = "hinglish-numbers"
NUMBER_TYPES = frozenset(
    {EntityType.amount, EntityType.date, EntityType.phone, EntityType.pin, EntityType.id}
)
DIGIT_VALUE_TYPES = frozenset({EntityType.amount, EntityType.phone, EntityType.pin})
ALLOWED_MIX = frozenset({LanguageMix.hi_en, LanguageMix.hi, LanguageMix.en})
MAX_PROBLEMS_SHOWN = 20


@dataclass(frozen=True)
class SetSummary:
    utterances: int
    language_mix: dict[str, int]
    entities: dict[str, int]

    def line(self) -> str:
        mix = ", ".join(f"{n} {k}" for k, n in sorted(self.language_mix.items()))
        ents = ", ".join(f"{k} {n}" for k, n in sorted(self.entities.items()))
        return f"{PROFILE} set: {self.utterances} utterances ({mix}); entities: {ents}"


def utterance_problems(u: GoldUtterance) -> list[str]:
    """Why one utterance does not fit the set (empty when it fits)."""
    problems = []
    if u.status != "corrected":
        problems.append('status is not "corrected"')
    if u.tags.language_mix not in ALLOWED_MIX:
        problems.append(f"language_mix is {u.tags.language_mix.value!r}, not hi-en, hi or en")
    if not any(e.type in NUMBER_TYPES for e in u.tags.entities):
        problems.append("no amount, date, phone, pin or id entity")
    for e in u.tags.entities:
        if e.type in DIGIT_VALUE_TYPES and not (
            e.value and e.value.isascii() and e.value.isdigit()
        ):
            problems.append(f"{e.type.value} entity {e.text!r} needs a digits-only value")
    return [f"{u.id}: {p}" for p in problems]


def check_hinglish_numbers(utterances: list[GoldUtterance]) -> SetSummary:
    """Check a set against the rules above. Raises ValueError listing every problem."""
    problems = [p for u in utterances for p in utterance_problems(u)]
    if utterances and not any(u.tags.language_mix is LanguageMix.hi_en for u in utterances):
        problems.append('set: no utterance has language_mix "hi-en"')
    if problems:
        shown = problems[:MAX_PROBLEMS_SHOWN]
        more = len(problems) - len(shown)
        tail = f"\n  ... and {more} more" if more else ""
        raise ValueError(
            f"not a valid {PROFILE} set ({len(problems)} problems):\n  " + "\n  ".join(shown) + tail
        )
    return SetSummary(
        utterances=len(utterances),
        language_mix=dict(Counter(u.tags.language_mix.value for u in utterances)),
        entities=dict(Counter(e.type.value for u in utterances for e in u.tags.entities)),
    )


def load_hinglish_numbers(gold_path: Path) -> tuple[list[GoldUtterance], SetSummary]:
    """Read gold.jsonl, check every audio file exists and the set fits. Raises ValueError."""
    utterances = read_jsonl(gold_path, GoldUtterance)
    missing = [u.id for u in utterances if not (gold_path.parent / u.audio_path).is_file()]
    if missing:
        raise ValueError(f"{gold_path}: audio missing for {', '.join(missing[:10])}")
    return utterances, check_hinglish_numbers(utterances)
