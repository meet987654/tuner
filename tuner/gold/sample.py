"""`tuner gold init`: pick a stratified sample of utterances to become the gold set."""

import os
import random
from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Sequence
from pathlib import Path
from typing import TypeVar

from tuner.gold.schema import GOLD_NAME, GoldUtterance, Tags
from tuner.gold.tagging import guess_audio_quality, guess_language_mix
from tuner.ingest.manifest import MANIFEST_NAME, ManifestEntry
from tuner.jsonl import read_jsonl, write_jsonl

T = TypeVar("T")

STRATA: dict[str, Callable[[GoldUtterance], str]] = {
    "lang": lambda u: u.tags.language_mix.value,
    "quality": lambda u: u.tags.audio_quality.value,
}


def parse_stratify(value: str) -> list[str]:
    """ "lang,quality" -> ["lang", "quality"]; "" -> no stratification."""
    keys = [k.strip() for k in value.split(",") if k.strip()]
    unknown = [k for k in keys if k not in STRATA]
    if unknown:
        raise ValueError(f"unknown stratify key(s) {unknown}; choose from {sorted(STRATA)}")
    return keys


def allocate(sizes: Sequence[int], n: int) -> list[int]:
    """Split n across groups in proportion to their sizes (largest remainder method)."""
    total = sum(sizes)
    if n >= total:
        return list(sizes)
    exact = [n * s / total for s in sizes]
    counts = [int(x) for x in exact]
    by_remainder = sorted(range(len(sizes)), key=lambda i: (-(exact[i] - counts[i]), i))
    for i in by_remainder[: n - sum(counts)]:
        counts[i] += 1
    return counts


def stratified_sample(
    items: Sequence[T], n: int, key: Callable[[T], Hashable], seed: int = 0
) -> list[T]:
    """Sample n items so each stratum keeps its share. Same seed, same sample."""
    groups: dict[Hashable, list[T]] = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    keys = sorted(groups, key=repr)
    counts = allocate([len(groups[k]) for k in keys], n)
    rng = random.Random(seed)
    chosen: list[T] = []
    for k, count in zip(keys, counts, strict=True):
        chosen.extend(rng.sample(groups[k], count))
    return chosen


def to_gold(entry: ManifestEntry, data_dir: Path, gold_dir: Path) -> GoldUtterance:
    audio = os.path.relpath((data_dir / entry.path).resolve(), gold_dir.resolve())
    return GoldUtterance(
        id=entry.id,
        audio_path=Path(audio).as_posix(),
        reference_text=entry.text or "",
        tags=Tags(
            language_mix=guess_language_mix(entry.text),
            audio_quality=guess_audio_quality(
                entry.snr_db, entry.source_sample_rate, telephony="telephony" in entry.tags
            ),
            labels=list(entry.tags),
        ),
    )


def init_gold(
    data_dir: Path,
    n: int,
    stratify: list[str],
    *,
    out_dir: Path | None = None,
    seed: int = 0,
    force: bool = False,
) -> tuple[Path, list[GoldUtterance]]:
    """Read data_dir/manifest.jsonl, sample n utterances, write <out_dir>/gold.jsonl."""
    if n < 1:
        raise ValueError("sample size must be at least 1")
    manifest_path = data_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        raise FileNotFoundError(f"{manifest_path} not found; run `tuner ingest` first")
    gold_dir = out_dir if out_dir is not None else data_dir / "gold"
    gold_path = gold_dir / GOLD_NAME
    if gold_path.exists() and not force:
        raise FileExistsError(
            f"{gold_path} exists and may hold human corrections; pass --force to replace it"
        )

    candidates = [to_gold(e, data_dir, gold_dir) for e in read_jsonl(manifest_path, ManifestEntry)]

    def key(u: GoldUtterance) -> tuple[str, ...]:
        return tuple(STRATA[k](u) for k in stratify)

    chosen = sorted(stratified_sample(candidates, n, key, seed=seed), key=lambda u: u.id)
    write_jsonl(gold_path, chosen)
    return gold_path, chosen


def strata_counts(items: Sequence[GoldUtterance], stratify: list[str]) -> Counter[str]:
    return Counter("/".join(STRATA[k](u) for k in stratify) or "all" for u in items)
