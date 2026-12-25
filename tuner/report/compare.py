"""Compare two benchmark runs of the same clips: per system, how much did WER change?

Typical use: the same models on clean audio (run A) and on a degraded copy of it (run B).
Clips are matched by utterance id. The two runs must hold exactly the same clips with the
same reference lengths, or the comparison is refused: nothing is dropped silently.

The paired bootstrap draws the same clips for both runs in each resample, so the interval
is for the difference B - A, not two separate intervals that happen to overlap.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tuner.score.bootstrap import RESAMPLES, SEED, paired_bootstrap

METRIC = "wer_norm"


@dataclass(frozen=True)
class Clip:
    errors: int
    length: int
    failed: bool


def load_run(run_dir: Path, metric: str = METRIC) -> dict[str, dict[str, Clip]]:
    """Read RUN/utterances.jsonl into {system: {utterance id: Clip}}."""
    path = run_dir / "utterances.jsonl"
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found; is {run_dir} a run folder from tuner bench?")
    systems: dict[str, dict[str, Clip]] = {}
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            if "strict" in row:
                raise ValueError(
                    f"{run_dir} is a hinglish-numbers run: it has no WER to compare; "
                    "see the pairwise differences in its report"
                )
            try:
                system, uid = row["system"], row["id"]
                clip = Clip(int(row[f"{metric}_errors"]), int(row[f"{metric}_len"]), row["failed"])
            except KeyError as e:
                raise ValueError(f"{path}:{line_no}: missing field {e}") from e
            clips = systems.setdefault(system, {})
            if uid in clips:
                raise ValueError(f"{path}:{line_no}: {system} has utterance {uid} twice")
            clips[uid] = clip
    return systems


def _preview(ids: set[str], n: int = 5) -> str:
    shown = sorted(ids)[:n]
    more = f" and {len(ids) - n} more" if len(ids) > n else ""
    return ", ".join(shown) + more


def compare_system(
    name: str,
    a: dict[str, Clip],
    b: dict[str, Clip],
    resamples: int = RESAMPLES,
    seed: int = SEED,
) -> dict[str, Any]:
    """Paired bootstrap of B - A for one system. Raises ValueError if the clips differ."""
    only_a, only_b = set(a) - set(b), set(b) - set(a)
    if only_a or only_b:
        parts = []
        if only_a:
            parts.append(f"{len(only_a)} only in A ({_preview(only_a)})")
        if only_b:
            parts.append(f"{len(only_b)} only in B ({_preview(only_b)})")
        raise ValueError(f"{name}: clip sets differ: " + "; ".join(parts))
    ids = sorted(a)
    if not ids:
        raise ValueError(f"{name}: no clips to compare")
    bad = [i for i in ids if a[i].length != b[i].length]
    if bad:
        raise ValueError(
            f"{name}: reference lengths differ for {len(bad)} clips ({_preview(set(bad))}); "
            "the runs were scored against different references"
        )
    lengths = [a[i].length for i in ids]
    # Order (A, B): the pair is A - B, and its a_better_share is the share of resamples
    # where A has the lower rate, that is where B is worse. Ties count as not worse.
    boot = paired_bootstrap(
        {"A": [a[i].errors for i in ids], "B": [b[i].errors for i in ids]},
        lengths,
        resamples,
        seed,
    )
    pair = boot.pairs[0]
    ra, rb = boot.systems["A"], boot.systems["B"]
    return {
        "system": name,
        "clips": len(ids),
        "failed_a": sum(a[i].failed for i in ids),
        "failed_b": sum(b[i].failed for i in ids),
        "a": {"rate": ra.estimate, "low": ra.low, "high": ra.high},
        "b": {"rate": rb.estimate, "low": rb.low, "high": rb.high},
        # Negating A - B gives B - A exactly (percentiles are symmetric under negation).
        "change": {"diff": -pair.diff.estimate, "low": -pair.diff.high, "high": -pair.diff.low},
        "b_worse_share": pair.a_better_share,
    }


def compare_runs(
    run_a: Path,
    run_b: Path,
    systems: list[str] | None = None,
    resamples: int = RESAMPLES,
    seed: int = SEED,
) -> dict[str, Any]:
    """Compare every system present in both runs, or only the ones named."""
    a, b = load_run(run_a), load_run(run_b)
    if systems:
        missing = [
            f"{s} (not in {'A' if s not in a else 'B'})"
            for s in systems
            if s not in a or s not in b
        ]
        if missing:
            raise ValueError("system not in both runs: " + ", ".join(missing))
        names = list(dict.fromkeys(systems))
    else:
        names = [s for s in a if s in b]
        if not names:
            raise ValueError(f"no system appears in both {run_a} and {run_b}")
    return {
        "metric": METRIC,
        "run_a": run_a.as_posix(),
        "run_b": run_b.as_posix(),
        "method": (
            f"Clips matched by id. Paired bootstrap over clips ({resamples} resamples, "
            f"seed {seed}, 95%): each resample draws the same clips for both runs. "
            "change = B - A in percentage points; b_worse_share = share of resamples "
            "where B's corpus WER is higher."
        ),
        "resamples": resamples,
        "seed": seed,
        "systems": [compare_system(n, a[n], b[n], resamples, seed) for n in names],
        "only_in_a": sorted(set(a) - set(b)) if not systems else [],
        "only_in_b": sorted(set(b) - set(a)) if not systems else [],
    }


def _pct(x: float) -> str:
    return f"{100 * x:.1f}"


def _signed(x: float) -> str:
    return f"{100 * x:+.1f}"


def render_markdown(result: dict[str, Any]) -> str:
    """The comparison as a Markdown table plus the method line."""
    lines = [
        f"Run A: `{result['run_a']}`. Run B: `{result['run_b']}`. Normalized WER.",
        "",
        "| System | Clips | WER A % | WER B % | Change, points | 95% CI of paired difference "
        "| Excludes 0 | Resamples where B is worse |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for s in result["systems"]:
        c = s["change"]
        excludes = "yes" if c["low"] > 0 or c["high"] < 0 else "no"
        lines.append(
            f"| {s['system']} | {s['clips']} | {_pct(s['a']['rate'])} | {_pct(s['b']['rate'])} "
            f"| {_signed(c['diff'])} | {_signed(c['low'])} to {_signed(c['high'])} | {excludes} "
            f"| {100 * s['b_worse_share']:.1f}% |"
        )
    lines += ["", result["method"]]
    failed = [s for s in result["systems"] if s["failed_a"] or s["failed_b"]]
    for s in failed:
        lines.append(
            f"- {s['system']}: {s['failed_a']} failed clips in A, {s['failed_b']} in B "
            "(kept, scored as the bench scored them)."
        )
    for key, label in (("only_in_a", "A"), ("only_in_b", "B")):
        if result[key]:
            lines.append(f"- Not compared, only in run {label}: {', '.join(result[key])}.")
    return "\n".join(lines) + "\n"


def write_comparison(result: dict[str, Any], out: Path) -> tuple[Path, Path]:
    """Write OUT (.json) and the same name with .md. Returns both paths."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    md = out.with_suffix(".md")
    md.write_text(render_markdown(result), encoding="utf-8", newline="\n")
    return out, md
