"""`tuner bench`: run every configured system on a gold set, score it, write a run folder.

A run folder (runs/<name>/) holds only numbers, plus the worst examples per system:

- run.json         when, where, which systems and versions, which were skipped and why
- scores.json      corpus metrics with paired bootstrap CIs, pairwise gaps, per-tag WER
- utterances.jsonl per-utterance error counts, spacing-only flag and latency (no text)
- worst.json       the worst N utterances per system, with reference and output text
- script_counts.json per system, how many outputs are mostly Devanagari, Latin, Urdu-script...

Transcripts themselves stay in the SQLite cache under data/ (gitignored).
"""

import gc
import json
import os
import platform
import subprocess
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

import tuner
from tuner.adapters import AdapterError, ASRAdapter, OutOfCreditsError, create_adapter
from tuner.bench.cache import ResultCache, audio_sha256, cache_key
from tuner.bench.config import BenchConfig
from tuner.bench.spoken import (
    main_score_pairs,
    missed,
    score_clip,
    summarize_types,
)
from tuner.gold.hinglish import PROFILE as HINGLISH_PROFILE
from tuner.gold.hinglish import check_hinglish_numbers
from tuner.gold.schema import GoldUtterance
from tuner.ingest.audio import TARGET_SR, load_audio, simulate_telephony
from tuner.jsonl import read_jsonl
from tuner.score import (
    Interval,
    UtteranceScore,
    entity_hits,
    paired_bootstrap,
    score_utterance,
    spacing_only,
)
from tuner.score.script import devanagari_share, mostly_devanagari, script_counts
from tuner.score.spoken import MODES

Log = Callable[[str], None]
AdapterFactory = Callable[..., ASRAdapter]
METRICS = ("wer_norm", "wer_raw", "cer_norm", "cer_raw")


@dataclass
class Item:
    utterance: GoldUtterance
    audio: Path
    duration_s: float
    audio_hash: str
    key: str = ""  # cache key: audio hash plus condition

    def __post_init__(self) -> None:
        self.key = self.key or self.audio_hash


@dataclass
class SystemRun:
    name: str
    adapter: str
    version: str
    price: dict[str, Any] | None
    hypotheses: list[str] = field(default_factory=list)
    latencies: list[float] = field(default_factory=list)
    costs: list[float | None] = field(default_factory=list)
    failed: list[bool] = field(default_factory=list)
    cached: int = 0
    scores: list[UtteranceScore] = field(default_factory=list)
    entities: list[tuple[int, int]] = field(default_factory=list)
    spacing_only: list[bool] = field(default_factory=list)
    revision: str | None = None
    spoken: list[dict[str, Any]] = field(default_factory=list)  # hinglish-numbers only


def _git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None


def load_items(gold_path: Path, limit: int | None = None, condition: str = "clean") -> list[Item]:
    utterances = read_jsonl(gold_path, GoldUtterance)
    if limit is not None:
        utterances = utterances[:limit]
    items = []
    for u in utterances:
        audio = (gold_path.parent / u.audio_path).resolve()
        digest = audio_sha256(audio)
        items.append(Item(u, audio, sf.info(audio).duration, digest, cache_key(digest, condition)))
    return items


def telephony_audio(item: Item, work_dir: Path, codec: str | None = None) -> Path:
    """The clip band-limited to 8 kHz (stored at 16 kHz), made once and kept in work_dir.

    With a codec (e.g. "g711-mulaw"), the 8 kHz signal also goes through it. Written as
    float wav, so 16-bit rounding adds no noise above 4 kHz.
    """
    path = work_dir / f"{item.audio_hash}.wav"
    if not path.is_file():
        samples, _ = load_audio(item.audio)
        path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(path, simulate_telephony(samples, codec=codec), TARGET_SR, subtype="FLOAT")
    return path


def audio_source(condition: str, work_dir: Path) -> Callable[[Item], Path]:
    """Which file to send to the model for an item under this condition."""
    if condition == "clean":
        return lambda item: item.audio
    if condition == "telephony":
        return lambda item: telephony_audio(item, work_dir / "telephony")
    if condition == "telephony-g711":
        return lambda item: telephony_audio(item, work_dir / "telephony-g711", "g711-mulaw")
    raise ValueError(f"unknown condition: {condition}")


def transcribe_all(
    adapter: ASRAdapter,
    items: list[Item],
    cache: ResultCache,
    log: Log,
    audio_for: Callable[[Item], Path] = lambda item: item.audio,
) -> SystemRun:
    version = adapter.version()
    revision = adapter.revision()
    price = adapter.price
    run = SystemRun(
        adapter.name,
        adapter.kind,
        version,
        None
        if price is None
        else {
            "usd_per_minute": price.usd_per_minute,
            "source": price.source,
            "checked": price.checked,
        },
        revision=revision,
    )
    warmed = False
    for i, item in enumerate(items, start=1):
        hit = cache.get(adapter.name, item.key, version)
        failed = False
        if hit is not None:
            result, run.cached = hit, run.cached + 1
        else:
            if not warmed and hasattr(adapter, "warm_up"):
                adapter.warm_up()
            warmed = True
            try:
                result = adapter.transcribe(audio_for(item))
                cache.put(adapter.name, item.key, version, result)
            except OutOfCreditsError:
                raise  # every later call would fail too; finished clips stay in the cache
            except AdapterError as e:
                log(f"  {adapter.name}: {item.utterance.id}: {e}")
                result, failed = None, True
        run.hypotheses.append(result.text if result else "")
        run.latencies.append(result.latency_s if result else float("nan"))
        run.costs.append(result.cost_usd if result else None)
        run.failed.append(failed)
        if i % 25 == 0 or i == len(items):
            log(f"  {adapter.name}: {i}/{len(items)} ({run.cached} from cache)")
    return run


def _interval(ci: Interval) -> dict[str, float]:
    return {"estimate": ci.estimate, "low": ci.low, "high": ci.high}


def _accuracy(ci: Interval) -> dict[str, float]:
    """Entity accuracy from a miss-rate interval."""
    return {"estimate": 1 - ci.estimate, "low": 1 - ci.high, "high": 1 - ci.low}


def _counts(run: SystemRun, metric: str) -> tuple[list[int], list[int]]:
    errors = [getattr(s, metric).errors for s in run.scores]
    lengths = [getattr(s, metric).ref_len for s in run.scores]
    return errors, lengths


def _tag_values(u: GoldUtterance) -> dict[str, list[str]]:
    return {
        "language_mix": [u.tags.language_mix.value],
        "audio_quality": [u.tags.audio_quality.value],
        "labels": list(u.tags.labels) or ["(none)"],
    }


def _system_facts(run: SystemRun, items: list[Item]) -> dict[str, Any]:
    """What a run says about a system apart from how accurate it was."""
    durations = np.array([it.duration_s for it in items])
    lat = np.array(run.latencies) / durations * 60  # seconds per audio minute
    lat = lat[np.isfinite(lat)]
    price = run.price
    return {
        "name": run.name,
        "adapter": run.adapter,
        "version": run.version,
        "utterances": len(run.hypotheses),
        "failures": sum(run.failed),
        "mostly_devanagari": sum(mostly_devanagari(h) for h in run.hypotheses),
        "from_cache": run.cached,
        "latency_s_per_audio_min": {
            "p50": float(np.percentile(lat, 50)) if lat.size else None,
            "p95": float(np.percentile(lat, 95)) if lat.size else None,
        },
        "cost_per_1000_min_usd": price["usd_per_minute"] * 1000 if price else None,
        "price": price,
    }


def summarize_spoken(
    runs: list[SystemRun], items: list[Item], config: BenchConfig
) -> dict[str, Any]:
    """scores.json for the hinglish-numbers profile (tuner/bench/spoken.py): no WER."""
    systems = [
        _system_facts(r, items)
        | {mode: summarize_types([c[mode] for c in r.spoken]) for mode in MODES}
        for r in runs
    ]
    systems.sort(key=lambda s: -(s["strict"]["main"] or {}).get("estimate", 0.0))
    pairs = main_score_pairs(
        {r.name: [c["strict"] for c in r.spoken] for r in runs}, config.resamples, config.seed
    )
    return {
        "profile": HINGLISH_PROFILE,
        "ranking": [s["name"] for s in systems],
        "systems": systems,
        "pairs": pairs,
        "bootstrap": {"resamples": config.resamples, "seed": config.seed, "confidence": 0.95},
    }


def spoken_worst(run: SystemRun, items: list[Item], n: int) -> list[dict[str, Any]]:
    """Utterances with the most main-score entities missed."""
    misses = [
        missed(item.utterance.tags.entities, hyp)
        for item, hyp in zip(items, run.hypotheses, strict=True)
    ]
    order = sorted((i for i in range(len(items)) if misses[i]), key=lambda i: -len(misses[i]))
    return [
        {
            "id": items[i].utterance.id,
            "missed": misses[i],
            "reference": items[i].utterance.reference_text,
            "hypothesis": run.hypotheses[i],
        }
        for i in order[:n]
    ]


def summarize(runs: list[SystemRun], items: list[Item], config: BenchConfig) -> dict[str, Any]:
    """Corpus metrics with paired bootstrap CIs, pairwise gaps and per-tag WER."""
    boot: dict[str, Any] = {}
    for metric in METRICS:
        lengths = _counts(runs[0], metric)[1] if runs else []
        errors = {r.name: _counts(r, metric)[0] for r in runs}
        boot[metric] = paired_bootstrap(errors, lengths, config.resamples, config.seed)
    entity_totals = [t for _, t in runs[0].entities] if runs else []
    has_entities = sum(entity_totals) > 0
    entity_boot = (
        paired_bootstrap(
            {r.name: [t - h for h, t in r.entities] for r in runs},
            entity_totals,
            config.resamples,
            config.seed,
        )
        if has_entities
        else None
    )

    systems = []
    for r in runs:
        systems.append(
            {
                **_system_facts(r, items),
                "spacing_only": sum(r.spacing_only),
                **{m: _interval(boot[m].systems[r.name]) for m in METRICS},
                "entity_accuracy": _accuracy(entity_boot.systems[r.name]) if entity_boot else None,
                "entities": int(sum(entity_totals)),
            }
        )
    ranking = sorted(systems, key=lambda s: s["wer_norm"]["estimate"])
    pairs = (
        [
            {"a": p.a, "b": p.b, "diff": _interval(p.diff), "a_better_share": p.a_better_share}
            for p in boot["wer_norm"].pairs
        ]
        if runs
        else []
    )

    per_tag: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for dimension in ("language_mix", "audio_quality", "labels"):
        groups: dict[str, list[int]] = defaultdict(list)
        for i, it in enumerate(items):
            for value in _tag_values(it.utterance)[dimension]:
                groups[value].append(i)
        for value, idx in sorted(groups.items()):
            row: dict[str, Any] = {"utterances": len(idx), "wer_norm": {}}
            for r in runs:
                err = sum(r.scores[i].wer_norm.errors for i in idx)
                n = sum(r.scores[i].wer_norm.ref_len for i in idx)
                row["wer_norm"][r.name] = err / n if n else None
            per_tag[dimension][value] = row

    return {
        "ranking": [s["name"] for s in ranking],
        "systems": ranking,
        "pairs": pairs,
        "per_tag": per_tag,
        "bootstrap": {"resamples": config.resamples, "seed": config.seed, "confidence": 0.95},
    }


def worst_examples(run: SystemRun, items: list[Item], n: int) -> list[dict[str, Any]]:
    order = sorted(
        range(len(items)),
        key=lambda i: (-run.scores[i].wer_norm.rate, -run.scores[i].wer_norm.errors, i),
    )
    return [
        {
            "id": items[i].utterance.id,
            "wer_norm": run.scores[i].wer_norm.rate,
            "errors": run.scores[i].wer_norm.errors,
            "reference": items[i].utterance.reference_text,
            "hypothesis": run.hypotheses[i],
        }
        for i in order[:n]
    ]


def _share(text: str) -> float | None:
    share = devanagari_share(text)
    return None if share is None else round(share, 4)


SCRIPT_COUNTS_NOTE = (
    "Each output is classed by the script with the most letters (Unicode ranges in "
    "tuner/score/script.py): devanagari, latin, arabic_urdu (Arabic-script blocks, as "
    "written for Urdu), other (any other script), empty (no letters, or a failed call)."
)


def write_script_counts(out: Path, hypotheses: dict[str, list[str]]) -> Path:
    """Write script_counts.json: per system, how many outputs fall in each script class."""
    data = {
        "method": SCRIPT_COUNTS_NOTE,
        "utterances": len(next(iter(hypotheses.values()), [])),
        "systems": {name: script_counts(texts) for name, texts in hypotheses.items()},
    }
    path = out / "script_counts.json"
    path.write_text(json.dumps(data, indent=2) + "\n", "utf-8")
    return path


def script_counts_from_cache(run_dir: Path, cache_path: Path) -> Path:
    """Rebuild script_counts.json for an existing run from the transcription cache.

    Uses the gold set, utterance limit and system versions recorded in run.json, so no
    model is loaded. Fails if any output of the run is missing from the cache.
    """
    meta = json.loads((run_dir / "run.json").read_text("utf-8"))
    items = load_items(Path(meta["gold"]), meta.get("limit"), meta.get("condition", "clean"))
    cache = ResultCache(cache_path)
    hypotheses: dict[str, list[str]] = {}
    for system in meta["systems"]:
        texts = []
        for item in items:
            hit = cache.get(system["name"], item.key, system["version"])
            if hit is None:
                raise ValueError(
                    f"{system['name']}: {item.utterance.id} is not in {cache_path}; "
                    "re-run tuner bench instead"
                )
            texts.append(hit.text)
        hypotheses[system["name"]] = texts
    return write_script_counts(run_dir, hypotheses)


def run_bench(
    config: BenchConfig,
    *,
    limit: int | None = None,
    log: Log = print,
    factory: AdapterFactory = create_adapter,
    systems: list[str] | None = None,
    out_dir: Path | None = None,
) -> Path:
    """Run the configured systems (or only those named in `systems`) and write the run folder.

    `out_dir` overrides the config's, e.g. to keep a quick --limit try away from runs/.
    """
    selected = config.systems
    if systems:
        unknown = sorted(set(systems) - {s.name for s in config.systems})
        if unknown:
            raise ValueError(f"not in the config: {', '.join(unknown)}")
        selected = [s for s in config.systems if s.name in systems]
    items = load_items(config.gold, limit, config.condition)
    if not items:
        raise ValueError(f"{config.gold} has no utterances")
    if config.gold_profile == HINGLISH_PROFILE:
        log(check_hinglish_numbers([i.utterance for i in items]).line())
    log(
        f"{len(items)} utterances, {sum(i.duration_s for i in items) / 60:.1f} min of audio, "
        f"condition: {config.condition}"
    )
    cache = ResultCache(config.cache)
    audio_for = audio_source(config.condition, config.cache.parent)

    spoken = config.gold_profile == HINGLISH_PROFILE
    runs: list[SystemRun] = []
    skipped: list[dict[str, str]] = []
    for sc in selected:
        adapter = factory(sc.adapter, sc.name, **sc.options)
        try:
            reason = adapter.missing()
            if reason:
                log(f"{sc.name}: skipped: {reason}")
                skipped.append({"name": sc.name, "adapter": sc.adapter, "reason": reason})
                continue
            log(f"{sc.name}: {adapter.version()}")
            run = transcribe_all(adapter, items, cache, log, audio_for)
        finally:
            # One model in memory at a time: free this one before the next loads.
            adapter.close()
            del adapter
            gc.collect()
        for item, hyp in zip(items, run.hypotheses, strict=True):
            if spoken:
                run.spoken.append(score_clip(item.utterance.tags.entities, hyp))
                continue
            run.scores.append(score_utterance(item.utterance.reference_text, hyp))
            run.entities.append(entity_hits(item.utterance.tags.entities, hyp))
            run.spacing_only.append(spacing_only(item.utterance.reference_text, hyp))
        runs.append(run)

    out = (out_dir or config.out_dir) / config.name
    out.mkdir(parents=True, exist_ok=True)
    meta = {
        "name": config.name,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "tuner_version": tuner.__version__,
        "git_commit": _git_commit(),
        "machine": {
            "platform": platform.platform(),
            "processor": platform.processor(),
            "cpu_count": os.cpu_count(),
            "python": platform.python_version(),
        },
        "dataset": config.dataset,
        "reference_label": config.reference_label,
        "notes": config.notes,
        "gold": config.gold.as_posix(),
        "condition": config.condition,
        "gold_profile": config.gold_profile,
        "utterances": len(items),
        "audio_minutes": round(sum(i.duration_s for i in items) / 60, 2),
        "limit": limit,
        "systems": [
            {"name": r.name, "adapter": r.adapter, "version": r.version}
            | ({"revision": r.revision} if r.revision else {})
            for r in runs
        ],
        "skipped": skipped,
    }
    (out / "run.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", "utf-8")
    scores = (summarize_spoken if spoken else summarize)(runs, items, config)
    (out / "scores.json").write_text(json.dumps(scores, indent=2) + "\n", "utf-8")
    with (out / "utterances.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for r in runs:
            for i, item in enumerate(items):
                if spoken:
                    scored: dict[str, Any] = r.spoken[i]
                else:
                    s = r.scores[i]
                    scored = {
                        **{f"{m}_errors": getattr(s, m).errors for m in METRICS},
                        **{f"{m}_len": getattr(s, m).ref_len for m in METRICS},
                        "spacing_only": r.spacing_only[i],
                        "entity_hits": r.entities[i][0],
                        "entity_total": r.entities[i][1],
                    }
                row = {
                    "system": r.name,
                    "id": item.utterance.id,
                    "duration_s": round(item.duration_s, 3),
                    **scored,
                    "latency_s": None if r.failed[i] else round(r.latencies[i], 4),
                    "failed": r.failed[i],
                    "devanagari_share": _share(r.hypotheses[i]),
                }
                f.write(json.dumps(row) + "\n")
    pick = spoken_worst if spoken else worst_examples
    worst = {r.name: pick(r, items, config.worst_n) for r in runs}
    (out / "worst.json").write_text(json.dumps(worst, indent=2, ensure_ascii=False) + "\n", "utf-8")
    write_script_counts(out, {r.name: r.hypotheses for r in runs})
    return out
