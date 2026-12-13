"""Entity accuracy: the share of tagged entities a system transcribed exactly.

An entity counts as correct when its normalized form appears, as a whole run of words,
in the normalized hypothesis. The normalized form comes from the entity's `value` when
set (e.g. "250000"), otherwise from its `text`. So "2.5 lakh", "ढाई लाख" and
"₹2,50,000" in the output all match an amount tagged "2.5 lakh".
"""

from collections.abc import Sequence

from tuner.gold.schema import Entity
from tuner.normalize import normalize_tokens


def _contains(haystack: list[str], needle: list[str]) -> bool:
    if not needle:
        return False
    n = len(needle)
    return any(haystack[i : i + n] == needle for i in range(len(haystack) - n + 1))


def entity_hits(entities: Sequence[Entity], hypothesis: str) -> tuple[int, int]:
    """(correct, total) for one utterance."""
    hyp = normalize_tokens(hypothesis)
    hits = sum(_contains(hyp, normalize_tokens(e.value or e.text)) for e in entities)
    return hits, len(entities)
