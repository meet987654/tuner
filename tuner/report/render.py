"""`tuner report`: turn a run folder into Markdown or a self-contained HTML page.

The report reads only the files `tuner bench` wrote (run.json, scores.json, worst.json),
so every number in it can be traced to a committed run.
"""

import html
import json
from pathlib import Path
from typing import Any

from tuner.bench.config import CONDITION_LABELS
from tuner.report import spoken

FORMATS = ("md", "html")


def latest_run(runs_dir: Path) -> Path:
    candidates = [p for p in runs_dir.iterdir() if (p / "scores.json").is_file()]
    if not candidates:
        raise FileNotFoundError(f"no runs with scores.json under {runs_dir}")
    return max(candidates, key=lambda p: (p / "scores.json").stat().st_mtime)


def load_run(run_dir: Path) -> dict[str, Any]:
    def read(name: str) -> Any:
        path = run_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"{path} not found; is this a tuner bench output folder?")
        return json.loads(path.read_text(encoding="utf-8"))

    worst = run_dir / "worst.json"
    return {
        "run": read("run.json"),
        "scores": read("scores.json"),
        "worst": json.loads(worst.read_text(encoding="utf-8")) if worst.is_file() else {},
    }


def pct(value: float | None, digits: int = 1) -> str:
    return "n/a" if value is None else f"{100 * value:.{digits}f}"


def ci(m: dict[str, float] | None) -> str:
    if not m:
        return "n/a"
    return f"{pct(m['estimate'])} ({pct(m['low'])}–{pct(m['high'])})"


def num(value: float | None, digits: int = 2) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def money(value: float | None) -> str:
    return "n/a (self-hosted)" if value is None else f"${value:,.2f}"


def devanagari_count(system: dict[str, Any]) -> str:
    """Outputs more than half in Devanagari, out of all; n/a for runs made before the count."""
    count = system.get("mostly_devanagari")
    return "n/a" if count is None else f"{count}/{system['utterances']}"


def spacing_count(system: dict[str, Any]) -> str:
    """Outputs that differ from the reference only in spacing; n/a for older runs."""
    count = system.get("spacing_only")
    return "n/a" if count is None else f"{count}/{system['utterances']}"


SPACING_NOTE = (
    "Spacing only: outputs that match the reference once spaces are removed (both "
    "normalized), but not before. WER counts each split or joined word as errors; CER "
    "counts only the space, so read the two together."
)


def _tables(data: dict[str, Any]) -> dict[str, tuple[list[str], list[list[str]]]]:
    """Every table in the report as (header, rows), shared by both formats."""
    scores = data["scores"]
    systems = scores["systems"]

    ranked = []
    for rank, s in enumerate(systems, start=1):
        lat = s["latency_s_per_audio_min"]
        ranked.append(
            [
                str(rank),
                s["name"],
                ci(s["wer_norm"]),
                ci(s["cer_norm"]),
                spacing_count(s),
                ci(s["wer_raw"]),
                ci(s["entity_accuracy"]) if s["entity_accuracy"] else "n/a (no entities)",
                f"{num(lat['p50'])} / {num(lat['p95'])}",
                money(s["cost_per_1000_min_usd"]),
                str(s["failures"]),
                devanagari_count(s),
            ]
        )

    pairs = []
    for p in scores["pairs"]:
        d = p["diff"]
        excludes_zero = d["low"] > 0 or d["high"] < 0
        if excludes_zero:
            better = p["a"] if d["estimate"] < 0 else p["b"]
            verdict = f"{better} better"
        else:
            verdict = "no clear difference"
        pairs.append(
            [
                f"{p['a']} − {p['b']}",
                f"{pct(d['estimate'])} ({pct(d['low'])} to {pct(d['high'])})",
                verdict,
            ]
        )

    names = [s["name"] for s in systems]
    per_tag = []
    for dimension, groups in scores["per_tag"].items():
        for value, row in groups.items():
            per_tag.append(
                [f"{dimension}={value}", str(row["utterances"])]
                + [pct(row["wer_norm"].get(n)) for n in names]
            )

    return {
        "ranked": (
            [
                "#",
                "System",
                "WER norm % (95% CI)",
                "CER norm % (95% CI)",
                "Spacing only",
                "WER raw %",
                "Entity acc. %",
                "Latency s/audio-min p50 / p95",
                "Cost / 1000 min",
                "Failures",
                "Mostly Devanagari",
            ],
            ranked,
        ),
        "pairs": (["Pair (normalized WER)", "Difference, points (95% CI)", "Verdict"], pairs),
        "per_tag": (["Tag", "Utterances", *names], per_tag),
    }


def _md_table(header: list[str], rows: list[list[str]]) -> str:
    def esc(cell: str) -> str:
        return cell.replace("|", "\\|").replace("\n", " ")

    lines = ["| " + " | ".join(esc(h) for h in header) + " |"]
    lines.append("|" + "|".join("---" for _ in header) + "|")
    lines += ["| " + " | ".join(esc(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def _about(run: dict[str, Any], scores: dict[str, Any]) -> list[str]:
    boot = scores["bootstrap"]
    machine = run.get("machine", {})
    lines = [
        f"Run `{run['name']}`, {run['created_at']}, tuner {run['tuner_version']}"
        + (f" (commit {run['git_commit']})" if run.get("git_commit") else ""),
        f"Data: {run.get('dataset') or run['gold']}: {run['utterances']} utterances, "
        f"{run['audio_minutes']} min of audio. References: {run['reference_label']}.",
        f"Confidence intervals: paired bootstrap over utterances, {boot['resamples']} "
        f"resamples, seed {boot['seed']}, 95%.",
        f"Machine: {machine.get('platform', '?')}, {machine.get('cpu_count', '?')} CPUs. "
        "Latency is wall-clock seconds per minute of audio, one file at a time.",
    ]
    if run.get("condition", "clean") != "clean":
        lines.append(f"Audio condition: {CONDITION_LABELS.get(run['condition'], run['condition'])}")
    return lines


def to_markdown(data: dict[str, Any]) -> str:
    run, scores, worst = data["run"], data["scores"], data["worst"]
    tables = _tables(data)
    out = [f"# ASR benchmark: {run['name']}", ""]
    out += [f"- {line}" for line in _about(run, scores)]
    out += ["", "## Ranking", "", "Ranked by normalized WER. Lower is better.", ""]
    out += [_md_table(*tables["ranked"]), "", SPACING_NOTE]
    if run.get("skipped"):
        out += ["", "Skipped systems:", ""]
        out += [f"- {s['name']} ({s['adapter']}): skipped: {s['reason']}" for s in run["skipped"]]
    if run.get("notes"):
        out += ["", "## Limits", ""] + [f"- {n}" for n in run["notes"]]
    if tables["pairs"][1]:
        out += ["", "## Pairwise differences", ""]
        out += ["A gap counts as clear only when its 95% interval excludes zero.", ""]
        out.append(_md_table(*tables["pairs"]))
    out += ["", "## Normalized WER % by tag", "", _md_table(*tables["per_tag"])]
    out += ["", "## Versions", ""]
    out += [f"- {s['name']}: {s['version']}" for s in scores["systems"]]
    for name, examples in worst.items():
        if not examples:
            continue
        out += ["", f"## Worst {len(examples)}: {name}", ""]
        rows = [
            [e["id"], pct(e["wer_norm"], 0), e["reference"], e["hypothesis"] or "(empty)"]
            for e in examples
        ]
        out.append(_md_table(["Utterance", "WER %", "Reference", "Output"], rows))
    return "\n".join(out) + "\n"


CSS = """
body{font:15px/1.5 system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;
color:#1a1a1a}
h1{font-size:1.6rem}h2{font-size:1.2rem;margin-top:2rem}
table{border-collapse:collapse;width:100%;margin:.5rem 0;font-size:14px}
th,td{border-bottom:1px solid #ddd;padding:.35rem .5rem;text-align:left;vertical-align:top}
th{background:#f4f4f4}td.n{font-variant-numeric:tabular-nums;white-space:nowrap}
details{margin:.5rem 0}summary{cursor:pointer;font-weight:600}
@media (prefers-color-scheme:dark){body{background:#151515;color:#e8e8e8}
th{background:#262626}th,td{border-color:#333}}
"""


def _html_table(header: list[str], rows: list[list[str]], numeric_from: int = 99) -> str:
    head = "".join(f"<th>{html.escape(h)}</th>" for h in header)
    body = "".join(
        "<tr>"
        + "".join(
            f"<td{' class=n' if i >= numeric_from else ''}>{html.escape(c)}</td>"
            for i, c in enumerate(row)
        )
        + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def to_html(data: dict[str, Any]) -> str:
    run, scores, worst = data["run"], data["scores"], data["worst"]
    tables = _tables(data)
    e = html.escape
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>ASR benchmark: {e(run['name'])}</title><style>{CSS}</style></head><body>",
        f"<h1>ASR benchmark: {e(run['name'])}</h1><ul>",
        *[f"<li>{e(line)}</li>" for line in _about(run, scores)],
        "</ul><h2>Ranking</h2><p>Ranked by normalized WER. Lower is better.</p>",
        _html_table(*tables["ranked"], numeric_from=2),
        f"<p>{e(SPACING_NOTE)}</p>",
    ]
    if run.get("skipped"):
        parts.append("<p>Skipped systems:</p><ul>")
        parts += [
            f"<li>{e(s['name'])} ({e(s['adapter'])}): skipped: {e(s['reason'])}</li>"
            for s in run["skipped"]
        ]
        parts.append("</ul>")
    if run.get("notes"):
        parts.append("<h2>Limits</h2><ul>")
        parts += [f"<li>{e(n)}</li>" for n in run["notes"]]
        parts.append("</ul>")
    if tables["pairs"][1]:
        parts.append("<h2>Pairwise differences</h2>")
        parts.append("<p>A gap counts as clear only when its 95% interval excludes zero.</p>")
        parts.append(_html_table(*tables["pairs"], numeric_from=1))
    parts.append("<h2>Normalized WER % by tag</h2>")
    parts.append(_html_table(*tables["per_tag"], numeric_from=1))
    parts.append("<h2>Versions</h2><ul>")
    parts += [f"<li>{e(s['name'])}: {e(s['version'])}</li>" for s in scores["systems"]]
    parts.append("</ul>")
    for name, examples in worst.items():
        if not examples:
            continue
        rows = [
            [x["id"], pct(x["wer_norm"], 0), x["reference"], x["hypothesis"] or "(empty)"]
            for x in examples
        ]
        parts.append(f"<details><summary>Worst {len(examples)}: {e(name)}</summary>")
        parts.append(_html_table(["Utterance", "WER %", "Reference", "Output"], rows, 1))
        parts.append("</details>")
    parts.append("</body></html>")
    return "\n".join(parts) + "\n"


def _spoken_report(data: dict[str, Any], fmt: str) -> str:
    """The hinglish-numbers report: entity scores only."""
    run, scores, worst = data["run"], data["scores"], data["worst"]
    title = f"ASR benchmark: {run['name']}"
    about = _about(run, scores)
    versions = [f"{s['name']}: {s['version']}" for s in scores["systems"]]
    skipped = [f"{s['name']}: skipped: {s['reason']}" for s in run.get("skipped", [])]
    lists = [("Skipped systems", skipped), ("Limits", run.get("notes", [])), ("Versions", versions)]
    header = ["Utterance", "Missed", "Reference", "Output"]
    examples = {
        name: [
            [e["id"], "; ".join(e["missed"]), e["reference"], e["hypothesis"] or "(empty)"]
            for e in rows
        ]
        for name, rows in worst.items()
        if rows
    }
    if fmt == "md":
        out = [f"# {title}", "", *[f"- {line}" for line in about]]
        for heading, note, head, rows in spoken.tables(scores):
            out += ["", f"## {heading}", "", note, "", _md_table(head, rows)]
        for heading, items in lists:
            if items:
                out += ["", f"## {heading}", "", *[f"- {i}" for i in items]]
        for name, rows in examples.items():
            out += ["", f"## Misses: {name}", "", _md_table(header, rows)]
        return "\n".join(out) + "\n"
    e = html.escape
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{e(title)}</title><style>{CSS}</style></head><body>",
        f"<h1>{e(title)}</h1><ul>",
        *[f"<li>{e(line)}</li>" for line in about],
        "</ul>",
    ]
    for heading, note, head, rows in spoken.tables(scores):
        parts += [f"<h2>{e(heading)}</h2><p>{e(note)}</p>", _html_table(head, rows, 2)]
    for heading, items in lists:
        if items:
            parts.append(f"<h2>{e(heading)}</h2><ul>")
            parts += [f"<li>{e(i)}</li>" for i in items]
            parts.append("</ul>")
    for name, rows in examples.items():
        parts.append(f"<details><summary>Misses: {e(name)}</summary>")
        parts += [_html_table(header, rows), "</details>"]
    parts.append("</body></html>")
    return "\n".join(parts) + "\n"


def render(run_dir: Path, fmt: str) -> str:
    if fmt not in FORMATS:
        raise ValueError(f"format must be one of {FORMATS}")
    data = load_run(run_dir)
    if data["scores"].get("profile") == "hinglish-numbers":
        return _spoken_report(data, fmt)
    return to_markdown(data) if fmt == "md" else to_html(data)
