"""Tuner command-line interface."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer


class VadChoice(StrEnum):
    auto = "auto"
    silero = "silero"
    energy = "energy"


app = typer.Typer(
    help="Benchmark ASR vendors on your own Indian call audio.",
    no_args_is_help=True,
)
gold_app = typer.Typer(help="Build and correct the gold reference set.", no_args_is_help=True)
app.add_typer(gold_app, name="gold")
shadow_app = typer.Typer(
    help="Shadow-route live audio to a candidate system and compare.", no_args_is_help=True
)
app.add_typer(shadow_app, name="shadow")


@app.command()
def ingest(
    folder: Annotated[
        Path,
        typer.Argument(exists=True, file_okay=False, help="Folder of wav/mp3 recordings."),
    ],
    out: Annotated[Path, typer.Option("--out", "-o", help="Output folder.")],
    redact: Annotated[
        bool, typer.Option(help="Mask phone numbers, account numbers and emails.")
    ] = False,
    vad: Annotated[VadChoice, typer.Option(help="Speech detector.")] = VadChoice.auto,
    min_sec: Annotated[
        float, typer.Option("--min-sec", min=0.1, help="Shortest utterance, seconds.")
    ] = 0.8,
    max_sec: Annotated[
        float, typer.Option("--max-sec", min=1.0, help="Longest utterance, seconds.")
    ] = 20.0,
    split_pause: Annotated[
        float,
        typer.Option("--split-pause", min=0.05, help="Start a new utterance at pauses this long."),
    ] = 0.8,
    no_segment: Annotated[
        bool,
        typer.Option(
            "--no-segment",
            help="Keep each file as one utterance with its same-name .txt transcript.",
        ),
    ] = False,
    telephony: Annotated[
        bool, typer.Option(help="Pass audio through 8 kHz to simulate a phone line.")
    ] = False,
    force: Annotated[bool, typer.Option(help="Overwrite an existing manifest.")] = False,
) -> None:
    """Resample recordings to 16 kHz mono, split into utterances, write manifest.jsonl.

    For datasets that are already clipped, --no-segment keeps each file whole along with
    its same-name .txt transcript. Utterances under 2 s are tagged "short".
    """
    from tuner.ingest.pipeline import ingest_folder

    if min_sec >= max_sec:
        raise typer.BadParameter("--min-sec must be less than --max-sec")
    try:
        summary = ingest_folder(
            folder,
            out,
            redact_text=redact,
            vad_method=vad.value,
            min_s=min_sec,
            max_s=max_sec,
            split_pause_s=split_pause,
            segment=not no_segment,
            telephony=telephony,
            force=force,
        )
    except (FileExistsError, ImportError, ValueError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e

    for name, reason in summary.skipped:
        typer.echo(f"skipped {name}: {reason}", err=True)
    for name in summary.unaligned_transcripts:
        typer.echo(f"transcript not kept for {name}: use --no-segment to keep it", err=True)
    methods = ", ".join(sorted(summary.vad_used)) or "-"
    typer.echo(
        f"{summary.files} files -> {summary.utterances} utterances "
        f"({summary.seconds / 60:.1f} min, vad: {methods}) in {out}"
    )


@gold_app.command("init")
def gold_init(
    data_dir: Annotated[
        Path,
        typer.Argument(exists=True, file_okay=False, help="Folder with manifest.jsonl."),
    ],
    sample: Annotated[int, typer.Option(min=1, help="Number of utterances to pick.")] = 300,
    stratify: Annotated[
        str, typer.Option(help='Keep the mix of these tags: "lang", "quality", or both.')
    ] = "lang,quality",
    out: Annotated[
        Path | None, typer.Option("--out", "-o", help="Gold folder (default: DATA_DIR/gold).")
    ] = None,
    seed: Annotated[int, typer.Option(help="Random seed; same seed, same sample.")] = 0,
    force: Annotated[bool, typer.Option(help="Replace an existing gold.jsonl.")] = False,
) -> None:
    """Sample utterances from an ingested folder into a new draft gold set."""
    from tuner.gold.sample import init_gold, parse_stratify, strata_counts

    try:
        keys = parse_stratify(stratify)
        path, chosen = init_gold(data_dir, sample, keys, out_dir=out, seed=seed, force=force)
    except (FileExistsError, FileNotFoundError, ValueError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e

    if len(chosen) < sample:
        typer.echo(f"only {len(chosen)} utterances available; took all of them", err=True)
    typer.echo(f"wrote {len(chosen)} draft utterances to {path}")
    for stratum, count in sorted(strata_counts(chosen, keys).items()):
        typer.echo(f"  {stratum}: {count}")


@gold_app.command("import-recordings")
def gold_import_recordings(
    folder: Annotated[
        Path,
        typer.Argument(exists=True, file_okay=False, help="Folder of 1.m4a, 2.wav, ..."),
    ],
    script: Annotated[
        Path,
        typer.Option(exists=True, dir_okay=False, help="Numbered script with [type: value] tags."),
    ],
    speaker: Annotated[str, typer.Option(help="Who is talking in these recordings.")],
    out: Annotated[Path, typer.Option("--out", "-o", help="Gold folder.")] = Path(
        "data/hinglish/gold"
    ),
) -> None:
    """Add your recordings of a numbered script to a gold set as drafts.

    File 4 (or 04) is line 4. Clips already in the set are left as they are, so it is safe
    to run again after recording more. The recordings themselves are only read.
    """
    from tuner.gold.recordings import import_recordings

    try:
        summary = import_recordings(folder, script, out, speaker)
    except (ImportError, OSError, ValueError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e

    for name, reason in summary.skipped:
        typer.echo(f"skipped {name}: {reason}", err=True)
    for clip_id, audio in summary.reports.items():
        typer.echo(f"{clip_id}: {audio.line()}")
    for message in summary.unmatched:
        typer.echo(f"unmatched tag, {message}", err=True)
    typer.echo(
        f"added {len(summary.added)}, kept {len(summary.kept)} already there, "
        f"{len(summary.unmatched)} unmatched tags -> {summary.gold_path}"
    )


@gold_app.command("serve")
def gold_serve(
    gold: Annotated[
        Path, typer.Argument(exists=True, help="gold.jsonl, or the folder that holds it.")
    ],
    port: Annotated[int, typer.Option(min=0, max=65535, help="Port; 0 picks a free one.")] = 8765,
    run: Annotated[
        Path | None,
        typer.Option(exists=True, file_okay=False, help="Run folder to show one system from."),
    ] = None,
    system: Annotated[
        str | None, typer.Option("--system", "-s", help="System in --run whose output to show.")
    ] = None,
    cache: Annotated[Path, typer.Option(help="Transcription cache the run used.")] = Path(
        "data/cache/asr_cache.sqlite"
    ),
) -> None:
    """Serve the gold-set correction page on 127.0.0.1: listen, fix the text, save.

    With --run and --system, one system's output is shown next to the reference. Run
    folders keep only the worst examples; the rest is looked up in the cache.
    """
    from tuner.gold.correct import GoldStore, load_hypotheses
    from tuner.gold.serve import make_server

    if (run is None) != (system is None):
        raise typer.BadParameter("--run and --system go together")
    try:
        store = GoldStore(gold)
        clips = store.load()
        hypotheses = None
        if run is not None and system is not None:
            hypotheses = load_hypotheses(run, system, clips, store.audio_path, cache)
            typer.echo(f"{system}: output found for {len(hypotheses)} of {len(clips)} clips")
        server = make_server(store, port, system=system, hypotheses=hypotheses)
    except (OSError, ValueError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"{len(clips)} clips from {store.path}")
    typer.echo(f"open http://127.0.0.1:{server.server_port}/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        typer.echo("stopped")
    finally:
        server.server_close()


class ReportFormat(StrEnum):
    html = "html"
    md = "md"


@app.command()
def bench(
    config: Annotated[
        Path, typer.Option("--config", "-c", exists=True, dir_okay=False, help="Bench YAML.")
    ],
    limit: Annotated[
        int | None, typer.Option(min=1, help="Only the first N utterances (for a quick try).")
    ] = None,
    system: Annotated[
        list[str] | None,
        typer.Option("--system", "-s", help="Only this system from the config; repeatable."),
    ] = None,
    out_dir: Annotated[
        Path | None,
        typer.Option(help="Write the run folder here instead of the config's out_dir."),
    ] = None,
) -> None:
    """Run every configured system on the gold set and score it.

    Systems whose API key or package is missing are skipped with a reason. Results are
    cached by (system, audio hash, condition), so re-running only transcribes what is new.
    """
    from pydantic import ValidationError

    from tuner.adapters import OutOfCreditsError
    from tuner.bench.config import load_config
    from tuner.bench.runner import run_bench

    try:
        cfg = load_config(config)
        out = run_bench(cfg, limit=limit, log=typer.echo, systems=system, out_dir=out_dir)
    except OutOfCreditsError as e:
        typer.echo(f"error: out of credits, run stopped, no run folder written: {e}", err=True)
        raise typer.Exit(1) from e
    except (FileNotFoundError, ValueError, ValidationError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"wrote {out}")


@app.command()
def report(
    run: Annotated[
        Path,
        typer.Argument(help='Run folder from `tuner bench`, or "latest" for the newest in runs/.'),
    ],
    fmt: Annotated[ReportFormat, typer.Option("--format", "-f", help="html or md.")] = (
        ReportFormat.html
    ),
    out: Annotated[
        Path | None, typer.Option("--out", "-o", help="Output file (default: RUN/report.<fmt>).")
    ] = None,
    runs_dir: Annotated[Path, typer.Option(help='Where "latest" looks.')] = Path("runs"),
) -> None:
    """Render a benchmark run as HTML or Markdown: ranking with CIs, per-tag WER, worst 20."""
    from tuner.report.render import latest_run, render

    try:
        run_dir = latest_run(runs_dir) if str(run) in ("latest", "runs/latest") else run
        text = render(run_dir, fmt.value)
    except (FileNotFoundError, ValueError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e
    target = out or run_dir / f"report.{fmt.value}"
    target.write_text(text, encoding="utf-8", newline="\n")
    typer.echo(f"wrote {target}")


@app.command("script-counts")
def script_counts_cmd(
    run: Annotated[
        Path, typer.Argument(exists=True, file_okay=False, help="Run folder from `tuner bench`.")
    ],
    cache: Annotated[Path, typer.Option(help="Transcription cache the run used.")] = Path(
        "data/cache/asr_cache.sqlite"
    ),
) -> None:
    """Rebuild RUN/script_counts.json from the cache: outputs per dominant script.

    `tuner bench` writes this file itself; use this for runs made before it did.
    """
    from tuner.bench.runner import script_counts_from_cache

    try:
        path = script_counts_from_cache(run, cache)
    except (FileNotFoundError, KeyError, ValueError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"wrote {path}")


@app.command()
def compare(
    run_a: Annotated[
        Path, typer.Argument(exists=True, file_okay=False, help="Baseline run folder (A).")
    ],
    run_b: Annotated[
        Path, typer.Argument(exists=True, file_okay=False, help="Run folder to compare (B).")
    ],
    system: Annotated[
        list[str] | None,
        typer.Option("--system", "-s", help="Only this system; repeat for more. Default: all."),
    ] = None,
    out: Annotated[
        Path | None,
        typer.Option(
            "--out", "-o", help="JSON output (default: RUN_B/compare_vs_<RUN_A name>.json)."
        ),
    ] = None,
) -> None:
    """Paired comparison of two runs on the same clips: WER change B - A with a 95% CI.

    Clips are matched by id; differing clip sets or reference lengths are an error.
    Writes the JSON and a Markdown table next to it (.md), and prints the table.
    """
    from tuner.report.compare import compare_runs, render_markdown, write_comparison

    try:
        result = compare_runs(run_a, run_b, system)
    except (FileNotFoundError, ValueError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e
    target = out or run_b / f"compare_vs_{run_a.name}.json"
    json_path, md_path = write_comparison(result, target)
    typer.echo(render_markdown(result))
    typer.echo(f"wrote {json_path}")
    typer.echo(f"wrote {md_path}")


@shadow_app.command("serve")
def shadow_serve(
    config: Annotated[
        Path, typer.Option("--config", "-c", exists=True, dir_okay=False, help="Shadow YAML.")
    ],
    host: Annotated[str, typer.Option(help="Address to listen on.")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Port.")] = 8000,
) -> None:
    """Serve POST /transcribe: primary result now, candidate in the background."""
    from pydantic import ValidationError

    try:
        import uvicorn

        from tuner.adapters import create_adapter
        from tuner.shadow.app import create_app
        from tuner.shadow.config import load_shadow_config
        from tuner.shadow.store import ShadowStore
    except ImportError as e:
        typer.echo(f'error: {e.name} is not installed (pip install "tuner-asr[shadow]")', err=True)
        raise typer.Exit(1) from e
    try:
        cfg = load_shadow_config(config)
    except (ValueError, ValidationError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(1) from e
    adapters = []
    for sc in (cfg.primary, cfg.candidate):
        adapter = create_adapter(sc.adapter, sc.name, **sc.options)
        reason = adapter.missing()
        if reason:
            typer.echo(f"error: {sc.name}: {reason}", err=True)
            raise typer.Exit(1)
        adapters.append(adapter)
    app_ = create_app(
        adapters[0],
        adapters[1],
        ShadowStore(cfg.db),
        workers=cfg.workers,
        max_pending=cfg.max_pending,
    )
    uvicorn.run(app_, host=host, port=port)


@shadow_app.command("report")
def shadow_report(
    db: Annotated[Path, typer.Option(help="Shadow log written by the proxy.")] = Path(
        "data/shadow/shadow.sqlite"
    ),
    top: Annotated[int, typer.Option(min=0, help="Largest disagreements to list.")] = 20,
    out: Annotated[Path | None, typer.Option("--out", "-o", help="Write Markdown here.")] = None,
) -> None:
    """Agreement rate, latency and the largest disagreements between primary and candidate."""
    from tuner.shadow.report import summarize, to_markdown
    from tuner.shadow.store import ShadowStore

    if not db.is_file():
        typer.echo(f"error: {db} not found; run tuner shadow serve first", err=True)
        raise typer.Exit(1)
    text = to_markdown(summarize(ShadowStore(db), top=top))
    if out:
        out.write_text(text, encoding="utf-8", newline="\n")
        typer.echo(f"wrote {out}")
    else:
        typer.echo(text)


if __name__ == "__main__":
    app()
