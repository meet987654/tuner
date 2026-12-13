"""Tuner command-line interface. P0: every command is a stub."""

import typer

NOT_IMPLEMENTED = "not implemented yet"

# Stubs accept and ignore any arguments, so documented invocations like
# `tuner ingest ./calls --out data/` already run and exit 0.
STUB_SETTINGS = {"allow_extra_args": True, "ignore_unknown_options": True}

app = typer.Typer(
    help="Benchmark ASR vendors on your own Indian call audio.",
    no_args_is_help=True,
)
gold_app = typer.Typer(help="Build and correct the gold reference set.", no_args_is_help=True)
app.add_typer(gold_app, name="gold")


@app.command(context_settings=STUB_SETTINGS)
def ingest(ctx: typer.Context) -> None:
    """Resample recordings, split into utterances, optionally redact."""
    typer.echo(NOT_IMPLEMENTED)


@gold_app.command("init", context_settings=STUB_SETTINGS)
def gold_init(ctx: typer.Context) -> None:
    """Sample utterances into a new gold set."""
    typer.echo(NOT_IMPLEMENTED)


@gold_app.command("serve", context_settings=STUB_SETTINGS)
def gold_serve(ctx: typer.Context) -> None:
    """Serve the gold-set correction page."""
    typer.echo(NOT_IMPLEMENTED)


@app.command(context_settings=STUB_SETTINGS)
def bench(ctx: typer.Context) -> None:
    """Run every configured system on the gold set and score it."""
    typer.echo(NOT_IMPLEMENTED)


@app.command(context_settings=STUB_SETTINGS)
def report(ctx: typer.Context) -> None:
    """Render a benchmark run as HTML or Markdown."""
    typer.echo(NOT_IMPLEMENTED)


if __name__ == "__main__":
    app()
