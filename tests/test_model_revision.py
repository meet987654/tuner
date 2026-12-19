"""IndicConformer is pinned to a repository commit: in run.json and in the cache key."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tests.test_bench import factory, gold, make_config  # noqa: F401  (gold is a fixture)
from tuner.adapters import create_adapter
from tuner.adapters import indicconformer as ic
from tuner.bench.runner import run_bench

SHA_A = "a" * 40
SHA_B = "b" * 40


class CountingModel:
    """Stands in for the loaded IndicConformer; counts how often it transcribes."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, audio: object, language: str, decoding: str) -> str:
        self.calls += 1
        return "नमस्ते"


def indic_system(model: CountingModel, resolver: Any, name: str = "ic-ctc") -> dict[str, Any]:
    return {
        "name": name,
        "adapter": "indicconformer",
        "options": {"decoding": "ctc", "model": model, "resolver": resolver},
    }


def test_version_carries_the_commit_and_whisper_is_unchanged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # faster-whisper is an optional extra, so CI doesn't have it.
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(__version__="1.2.1"))
    adapter = create_adapter("indicconformer", "ic", model=object(), resolver=lambda _: SHA_A)
    assert adapter.revision() == SHA_A
    assert adapter.version() == (
        f"indicconformer ai4bharat/indic-conformer-600m-multilingual@{SHA_A} "
        "decoding=ctc language=hi"
    )
    # Whisper's version string (its cache key) is exactly what existing cache rows hold.
    whisper = create_adapter(
        "faster_whisper",
        "w",
        model="small",
        language="hi",
        compute_type="int8",
        beam_size=5,
        cpu_threads=6,
    )
    assert whisper.revision() is None
    assert whisper.version() == (
        "faster-whisper 1.2.1 model=small compute=int8 beam=5 language=hi cpu_threads=6"
    )


def test_resolver_runs_once_and_a_pinned_revision_skips_it() -> None:
    calls: list[str] = []

    def resolver(repo: str) -> str:
        calls.append(repo)
        return SHA_A

    adapter = create_adapter("indicconformer", "ic", model=object(), resolver=resolver)
    adapter.version()
    adapter.version()
    assert calls == ["ai4bharat/indic-conformer-600m-multilingual"]

    pinned = create_adapter("indicconformer", "ic", model=object(), revision=SHA_B)
    assert pinned.revision() == SHA_B  # the default resolver (network) is never called


def test_new_commit_misses_the_cache_and_run_json_records_it(
    tmp_path: Path,
    gold: Path,  # noqa: F811
) -> None:
    model = CountingModel()
    config = make_config(tmp_path, gold, systems=[indic_system(model, lambda _: SHA_A)])
    out = run_bench(config, log=lambda _: None)
    assert model.calls == 4
    run_bench(config, log=lambda _: None)
    assert model.calls == 4  # same commit: all from cache

    system = json.loads((out / "run.json").read_text("utf-8"))["systems"][0]
    assert system["revision"] == SHA_A
    assert f"@{SHA_A}" in system["version"]

    moved = make_config(tmp_path, gold, systems=[indic_system(model, lambda _: SHA_B)])
    out = run_bench(moved, log=lambda _: None)
    assert model.calls == 8  # the repository moved: nothing from the old commit is reused
    assert json.loads((out / "run.json").read_text("utf-8"))["systems"][0]["revision"] == SHA_B


def test_systems_without_a_revision_have_no_revision_field(
    tmp_path: Path,
    gold: Path,  # noqa: F811
) -> None:
    out = run_bench(make_config(tmp_path, gold), log=lambda _: None, factory=factory)
    for system in json.loads((out / "run.json").read_text("utf-8"))["systems"]:
        assert "revision" not in system


def test_unresolvable_commit_fails_the_run_and_caches_nothing(
    tmp_path: Path,
    gold: Path,  # noqa: F811
) -> None:
    def broken(repo: str) -> str:
        raise ic.RevisionError(f"can't resolve the commit hash of {repo}")

    model = CountingModel()
    config = make_config(tmp_path, gold, systems=[indic_system(model, broken)])
    with pytest.raises(ic.RevisionError, match="can't resolve"):
        run_bench(config, log=lambda _: None)
    assert model.calls == 0
    assert not (tmp_path / "runs" / "t").exists()


def test_resolve_commit_falls_back_to_the_local_snapshot(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    class Offline:
        def model_info(self, repo: str) -> Any:
            raise OSError("offline")

    def snapshot(repo: str, local_files_only: bool) -> str:
        return str(tmp_path / SHA_A)

    # huggingface_hub is an optional extra, so CI doesn't have it.
    hub = SimpleNamespace(HfApi=Offline, snapshot_download=snapshot)
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)
    assert ic.resolve_commit("org/model") == SHA_A


def test_resolve_commit_raises_when_nothing_works(monkeypatch: pytest.MonkeyPatch) -> None:
    class Offline:
        def model_info(self, repo: str) -> Any:
            raise OSError("offline")

    def no_cache(repo: str, local_files_only: bool) -> str:
        raise FileNotFoundError("not cached")

    hub = SimpleNamespace(HfApi=Offline, snapshot_download=no_cache)
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)
    with pytest.raises(ic.RevisionError, match="refusing to run unpinned.*offline.*not cached"):
        ic.resolve_commit("org/model")


def test_cli_reports_an_unresolvable_commit_as_an_error(
    tmp_path: Path,
    gold: Path,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from typer.testing import CliRunner

    from tuner.cli import app

    def broken(repo: str) -> str:
        raise ic.RevisionError("can't resolve the commit hash")

    monkeypatch.setattr(ic, "resolve_commit", broken)
    # Without torch installed the system would be skipped before resolving; not the point here.
    monkeypatch.setattr(ic.IndicConformerAdapter, "missing", lambda self: None)
    cfg = tmp_path / "bench.yaml"
    cfg.write_text(
        "name: t\n"
        f"gold: {gold.as_posix()}\n"
        f"out_dir: {(tmp_path / 'runs').as_posix()}\n"
        f"cache: {(tmp_path / 'cache.sqlite').as_posix()}\n"
        "systems:\n"
        "  - {name: ic, adapter: indicconformer, options: {decoding: ctc}}\n",
        encoding="utf-8",
    )
    result = CliRunner().invoke(app, ["bench", "--config", str(cfg)])
    assert result.exit_code == 1
    assert "can't resolve the commit hash" in result.output
