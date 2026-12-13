import pytest
from typer.testing import CliRunner

from tuner.cli import NOT_IMPLEMENTED, app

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


@pytest.mark.parametrize(
    "args",
    [
        ["ingest", "./calls", "--out", "data/", "--redact"],
        ["gold", "init", "data/", "--sample", "300"],
        ["gold", "serve", "data/gold"],
        ["bench", "--config", "configs/bench.yaml"],
        ["report", "runs/latest", "--format", "html"],
    ],
)
def test_stubs_print_not_implemented_and_exit_zero(args: list[str]) -> None:
    result = runner.invoke(app, args)
    assert result.exit_code == 0
    assert NOT_IMPLEMENTED in result.output
