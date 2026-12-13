"""Paired bootstrap confidence intervals over utterances.

Each resample draws utterances with replacement, the same draw for every system (that is
what makes it paired), and recomputes each corpus error rate as sum(errors)/sum(length).
With a fixed seed the intervals are exactly reproducible.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

RESAMPLES = 5_000
SEED = 0


@dataclass(frozen=True)
class Interval:
    estimate: float
    low: float
    high: float


@dataclass(frozen=True)
class PairedDiff:
    """System a minus system b. Negative means a has fewer errors."""

    a: str
    b: str
    diff: Interval
    a_better_share: float  # share of resamples where a's rate is lower


@dataclass(frozen=True)
class BootstrapResult:
    systems: dict[str, Interval]
    pairs: list[PairedDiff]
    resamples: int
    seed: int


def _rates(errors: np.ndarray, lengths: np.ndarray, idx: np.ndarray) -> np.ndarray:
    total = lengths[idx].sum(axis=1).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(total > 0, errors[idx].sum(axis=1) / total, np.nan)


def _interval(point: float, samples: np.ndarray, alpha: float) -> Interval:
    finite = samples[np.isfinite(samples)]
    if finite.size == 0:
        return Interval(point, float("nan"), float("nan"))
    low, high = np.percentile(finite, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return Interval(point, float(low), float(high))


def paired_bootstrap(
    errors: Mapping[str, Sequence[int]],
    lengths: Sequence[int],
    resamples: int = RESAMPLES,
    seed: int = SEED,
    alpha: float = 0.05,
) -> BootstrapResult:
    """CIs for each system's corpus error rate, and for every pairwise difference.

    errors: per-utterance error counts for each system, all in the same utterance order.
    lengths: per-utterance reference lengths (words, characters or entities).
    """
    length_arr = np.asarray(lengths, dtype=np.int64)
    n = len(length_arr)
    names = list(errors)
    for name in names:
        if len(errors[name]) != n:
            raise ValueError(f"{name}: {len(errors[name])} utterances, expected {n}")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(resamples, n)) if n else np.zeros((resamples, 0), int)

    samples: dict[str, np.ndarray] = {}
    systems: dict[str, Interval] = {}
    total = int(length_arr.sum())
    for name in names:
        err = np.asarray(errors[name], dtype=np.int64)
        point = float(err.sum() / total) if total else float("nan")
        samples[name] = _rates(err, length_arr, idx)
        systems[name] = _interval(point, samples[name], alpha)

    pairs: list[PairedDiff] = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            diff = samples[a] - samples[b]
            point = systems[a].estimate - systems[b].estimate
            finite = diff[np.isfinite(diff)]
            share = float((finite < 0).mean()) if finite.size else float("nan")
            pairs.append(PairedDiff(a, b, _interval(point, diff, alpha), share))
    return BootstrapResult(systems, pairs, resamples, seed)
