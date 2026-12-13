"""`tuner shadow report`: how often the candidate agrees with the primary, and where not.

Agreement is measured against the primary's output, not a reference: it says how much
switching would change what callers get, not which system is more accurate.
"""

from typing import Any

import numpy as np

from tuner.shadow.store import ShadowStore


def _percentiles(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"p50": None, "p95": None}
    arr = np.asarray(values, dtype=float)
    return {"p50": float(np.percentile(arr, 50)), "p95": float(np.percentile(arr, 95))}


def summarize(store: ShadowStore, top: int = 20) -> dict[str, Any]:
    rows = store.rows()
    ok = [r for r in rows if r["candidate_error"] is None and r["candidate_text"] is not None]
    errors = sum(int(r["word_errors"]) for r in ok)  # type: ignore[call-overload]
    words = sum(int(r["word_count"]) for r in ok)  # type: ignore[call-overload]
    disagreements = sorted(
        (r for r in ok if not r["agree"]),
        key=lambda r: (-int(r["word_errors"]), str(r["created_at"])),  # type: ignore[call-overload]
    )
    systems = {(r["primary_system"], r["candidate_system"]) for r in rows}
    return {
        "systems": sorted(f"{p} -> {c}" for p, c in systems),
        "requests": len(rows),
        "compared": len(ok),
        "candidate_failures": len(rows) - len(ok),
        "agreement_rate": sum(bool(r["agree"]) for r in ok) / len(ok) if ok else None,
        "word_difference_rate": errors / words if words else None,
        "latency_s": {
            "primary": _percentiles([float(r["primary_latency_s"]) for r in rows]),  # type: ignore[arg-type]
            "candidate": _percentiles([float(r["candidate_latency_s"]) for r in ok]),  # type: ignore[arg-type]
        },
        "top_disagreements": [
            {
                "request_id": r["request_id"],
                "word_errors": r["word_errors"],
                "primary": r["primary_text"],
                "candidate": r["candidate_text"],
                "diff": r["diff"],
            }
            for r in disagreements[:top]
        ],
    }


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{100 * value:.1f}%"


def _sec(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f} s"


def to_markdown(summary: dict[str, Any]) -> str:
    lat = summary["latency_s"]
    lines = [
        "# Shadow report",
        "",
        f"- Systems: {', '.join(summary['systems']) or 'none yet'}",
        f"- Requests: {summary['requests']} ({summary['compared']} compared, "
        f"{summary['candidate_failures']} candidate failures)",
        f"- Agreement (same words after normalization): {_pct(summary['agreement_rate'])}",
        f"- Word difference rate (candidate vs primary): {_pct(summary['word_difference_rate'])}",
        f"- Latency primary p50 / p95: {_sec(lat['primary']['p50'])} / "
        f"{_sec(lat['primary']['p95'])}",
        f"- Latency candidate p50 / p95: {_sec(lat['candidate']['p50'])} / "
        f"{_sec(lat['candidate']['p95'])}",
        "",
        "Agreement is against the primary's output, not a reference transcript.",
    ]
    if summary["top_disagreements"]:
        lines += ["", f"## Largest disagreements (top {len(summary['top_disagreements'])})", ""]
        lines += ["| Request | Word edits | Diff ([-primary-] {+candidate+}) |", "|---|---|---|"]
        for d in summary["top_disagreements"]:
            diff = str(d["diff"]).replace("|", "\\|")
            lines.append(f"| {d['request_id'][:8]} | {d['word_errors']} | {diff} |")
    return "\n".join(lines) + "\n"
