from typer.testing import CliRunner

from tuner.cli import app

runner = CliRunner()


def test_help_lists_every_command() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("ingest", "gold", "bench", "report"):
        assert command in result.output


def test_gold_help_lists_subcommands() -> None:
    result = runner.invoke(app, ["gold", "--help"])
    assert result.exit_code == 0
    for command in ("init", "serve"):
        assert command in result.output
