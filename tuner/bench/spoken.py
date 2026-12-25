"""Scores for the hinglish-numbers profile: entity accuracy by type, strict and sound-alike.

There is no WER or CER here: the references are Roman and most outputs are Devanagari, so
an error rate would mostly measure the script. The main score pools amounts, phones, PINs
and IDs. Dates and names are reported on their own and never enter it.
"""

import math
from typing import Any

from tuner.gold.schema import EntityType
from tuner.score import paired_bootstrap
from tuner.score.spoken import MAIN_TYPES, MODES, matches, type_hits

Counts = dict[str, tuple[int, int]]  # entity type -> (correct, total)
Z95 = 1.959964


def score_clip(entities: list[Any], hypothesis: str) -> dict[str, Counts]:
    return {mode: type_hits(entities, hypothesis, mode) for mode in MODES}


def accuracy(hits: int, total: int) -> dict[str, Any] | None:
    """Count, share and 95% Wilson interval. None when nothing of the type is tagged."""
    if not total:
        return None
    share = hits / total
    spread = Z95**2 / total
    centre = (share + spread / 2) / (1 + spread)
    half = Z95 * math.sqrt(share * (1 - share) / total + spread / (4 * total)) / (1 + spread)
    return {
        "hits": hits,
        "total": total,
        "estimate": share,
        "low": max(0.0, centre - half),
        "high": min(1.0, centre + half),
    }


def pooled(clips: list[Counts], types: list[str]) -> tuple[list[int], list[int]]:
    """Per clip (correct, total) over the given types."""
    pairs = [[c.get(t, (0, 0)) for t in types] for c in clips]
    return [sum(h for h, _ in p) for p in pairs], [sum(n for _, n in p) for p in pairs]


def summarize_types(clips: list[Counts]) -> dict[str, Any]:
    def total(*types: EntityType) -> dict[str, Any] | None:
        hits, totals = pooled(clips, [t.value for t in types])
        return accuracy(sum(hits), sum(totals))

    return {
        "main": total(*MAIN_TYPES),
        "by_type": {t.value: total(t) for t in MAIN_TYPES},
        "dates": total(EntityType.date),
        "names": total(EntityType.name),
    }


def main_score_pairs(
    clips: dict[str, list[Counts]], resamples: int, seed: int
) -> list[dict[str, Any]]:
    """Paired bootstrap over utterances on the difference in main score, a minus b."""
    types = [t.value for t in MAIN_TYPES]
    counts = {name: pooled(c, types) for name, c in clips.items()}
    if not counts:
        return []
    lengths = next(iter(counts.values()))[1]
    misses = {
        name: [n - h for h, n in zip(hits, totals, strict=True)]
        for name, (hits, totals) in counts.items()
    }
    boot = paired_bootstrap(misses, lengths, resamples, seed)
    return [
        {
            "a": p.a,
            "b": p.b,
            # Misses to accuracy: the sign flips.
            "diff": {"estimate": -p.diff.estimate, "low": -p.diff.high, "high": -p.diff.low},
            "a_better_share": p.a_better_share,
        }
        for p in boot.pairs
    ]


def missed(entities: list[Any], hypothesis: str) -> list[str]:
    """Main-score entities a system got wrong, strictly."""
    return [
        f"{e.type.value}: {e.text}"
        for e in entities
        if e.type in MAIN_TYPES and not matches(e, hypothesis, "strict")
    ]
