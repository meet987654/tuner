"""Bench, cache and report, end to end with fake adapters (no models, no network)."""

import json
from pathlib import Path
from typing import Any, ClassVar

import numpy as np
import pytest
import soundfile as sf
import yaml
from pydantic import ValidationError
from typer.testing import CliRunner

from tests import audio_gen
from tuner.adapters import AdapterError, ASRAdapter, OutOfCreditsError, create_adapter
from tuner.adapters.base import Price, Transcription
from tuner.bench.cache import ResultCache, audio_sha256, cache_key
from tuner.bench.config import BenchConfig, load_config
from tuner.bench.runner import Item, run_bench, telephony_audio
from tuner.cli import app
from tuner.gold.schema import Entity, EntityType, GoldUtterance, Tags
from tuner.jsonl import write_jsonl
from tuner.normalize import normalize_tokens
from tuner.report.render import latest_run, render

REFS = [
    "मुझे ढाई लाख का लोन चाहिए",
    "मेरा पिन कोड चार शून्य शून्य शून्य शून्य एक है",
    "कल सुबह दस बजे कॉल कीजिए",
    "खाता बंद करना है",
]


class FakeAdapter(ASRAdapter):
    """Returns canned text per file stem; counts calls so tests can check the cache."""

    kind = "fake"
    price: ClassVar[Price | None] = Price(0.01, "test", "2026-01-01")
    calls: ClassVar[dict[str, int]] = {}

    def __init__(self, name: str, **options: Any) -> None:
        super().__init__(name, **options)
        self.outputs: dict[str, str] = options.get("outputs", {})
        self.fail_on: set[str] = set(options.get("fail_on", []))
        self.key_missing = bool(options.get("key_missing", False))

    def missing(self) -> str | None:
        return "no API key (set FAKE_KEY)" if self.key_missing else None

    def version(self) -> str:
        return f"fake {self.options.get('v', 1)}"

    def _transcribe(self, audio_path: Path) -> str:
        FakeAdapter.calls[self.name] = FakeAdapter.calls.get(self.name, 0) + 1
        if audio_path.stem in self.fail_on:
            raise AdapterError("fake: boom")
        return self.outputs.get(audio_path.stem, "")


def factory(kind: str, name: str, **options: Any) -> ASRAdapter:
    return FakeAdapter(name, **options) if kind == "fake" else create_adapter(kind, name, **options)


@pytest.fixture(autouse=True)
def reset_calls() -> None:
    FakeAdapter.calls = {}


@pytest.fixture
def gold(tmp_path: Path) -> Path:
    gold_dir = tmp_path / "gold"
    (gold_dir / "audio").mkdir(parents=True)
    rows = []
    for i, ref in enumerate(REFS):
        # different lengths so every file has a different hash
        audio_gen.write(gold_dir / "audio" / f"u{i}.wav", audio_gen.tone(1.0 + i, 16000), 16000)
        entities = (
            [Entity(type=EntityType.amount, text="ढाई लाख", value="250000")] if i == 0 else []
        )
        rows.append(
            GoldUtterance(
                id=f"u{i}",
                audio_path=f"audio/u{i}.wav",
                reference_text=ref,
                tags=Tags(
                    language_mix="hi",
                    audio_quality="good" if i < 2 else "fair",
                    entities=entities,
                    labels=["short"] if i == 3 else [],
                ),
            )
        )
    path = gold_dir / "gold.jsonl"
    write_jsonl(path, rows)
    return path


def make_config(tmp_path: Path, gold: Path, **extra: Any) -> BenchConfig:
    perfect = {f"u{i}": ref for i, ref in enumerate(REFS)}
    # spoken-form variant that the normalizer should forgive, plus one wrong word
    sloppy = dict(perfect, u0="मुझे 2.5 लाख का लोन चाहिए", u2="कल शाम दस बजे कॉल कीजिए")
    data = {
        "name": "t",
        "gold": gold,
        "out_dir": tmp_path / "runs",
        "cache": tmp_path / "cache.sqlite",
        "resamples": 200,
        "worst_n": 2,
        "notes": ["test limit"],
        "reference_label": "made-up references",
        "systems": [
            {"name": "perfect", "adapter": "fake", "options": {"outputs": perfect}},
            {"name": "sloppy", "adapter": "fake", "options": {"outputs": sloppy}},
            {"name": "keyless", "adapter": "fake", "options": {"key_missing": True}},
        ],
    }
    data.update(extra)
    return BenchConfig.model_validate(data)


def test_bench_writes_numbers_and_ranks(tmp_path: Path, gold: Path) -> None:
    logs: list[str] = []
    out = run_bench(make_config(tmp_path, gold), log=logs.append, factory=factory)

    run = json.loads((out / "run.json").read_text("utf-8"))
    assert [s["name"] for s in run["systems"]] == ["perfect", "sloppy"]
    assert run["skipped"] == [
        {"name": "keyless", "adapter": "fake", "reason": "no API key (set FAKE_KEY)"}
    ]
    assert "keyless: skipped: no API key (set FAKE_KEY)" in logs
    assert run["reference_label"] == "made-up references"

    scores = json.loads((out / "scores.json").read_text("utf-8"))
    assert scores["ranking"] == ["perfect", "sloppy"]
    perfect, sloppy = scores["systems"]
    assert perfect["wer_norm"]["estimate"] == 0
    assert perfect["entity_accuracy"]["estimate"] == 1
    assert sloppy["entity_accuracy"]["estimate"] == 1  # "2.5 लाख" normalizes to ढाई लाख
    total_words = sum(len(normalize_tokens(r)) for r in REFS)  # 20, not 26 raw words
    assert sloppy["wer_norm"]["estimate"] == pytest.approx(1 / total_words)
    assert sloppy["wer_raw"]["estimate"] > sloppy["wer_norm"]["estimate"]
    assert perfect["cost_per_1000_min_usd"] == pytest.approx(10.0)
    assert perfect["latency_s_per_audio_min"]["p50"] is not None
    assert scores["pairs"][0]["a"] == "perfect" and scores["pairs"][0]["b"] == "sloppy"
    assert scores["per_tag"]["audio_quality"]["fair"]["wer_norm"]["perfect"] == 0
    assert scores["per_tag"]["labels"]["short"]["utterances"] == 1
    assert scores["bootstrap"]["resamples"] == 200

    rows = [json.loads(line) for line in (out / "utterances.jsonl").read_text("utf-8").splitlines()]
    assert len(rows) == 2 * len(REFS)
    # utterances.jsonl carries no text
    for row in rows:
        assert not any(
            isinstance(v, str) and v not in ("perfect", "sloppy") and not v.startswith("u")
            for v in row.values()
        )
    worst = json.loads((out / "worst.json").read_text("utf-8"))
    assert worst["sloppy"][0]["id"] == "u2"
    assert len(worst["perfect"]) == 2


def test_cache_skips_repeat_work_and_reruns_on_version_change(tmp_path: Path, gold: Path) -> None:
    config = make_config(tmp_path, gold)
    run_bench(config, log=lambda _: None, factory=factory)
    assert FakeAdapter.calls == {"perfect": 4, "sloppy": 4}
    run_bench(config, log=lambda _: None, factory=factory)
    assert FakeAdapter.calls == {"perfect": 4, "sloppy": 4}  # all from cache

    changed = config.model_copy(deep=True)
    changed.systems[0].options["v"] = 2
    run_bench(changed, log=lambda _: None, factory=factory)
    assert FakeAdapter.calls == {"perfect": 8, "sloppy": 4}


def test_failures_are_counted_not_fatal(tmp_path: Path, gold: Path) -> None:
    config = make_config(tmp_path, gold)
    config.systems[0].options["fail_on"] = ["u1"]
    logs: list[str] = []
    out = run_bench(config, log=logs.append, factory=factory)
    scores = json.loads((out / "scores.json").read_text("utf-8"))
    perfect = next(s for s in scores["systems"] if s["name"] == "perfect")
    assert perfect["failures"] == 1
    assert perfect["wer_norm"]["estimate"] > 0  # the failed file counts as all deletions
    assert any("fake: boom" in line for line in logs)


def test_limit_takes_first_utterances(tmp_path: Path, gold: Path) -> None:
    out = run_bench(make_config(tmp_path, gold), limit=2, log=lambda _: None, factory=factory)
    assert json.loads((out / "run.json").read_text("utf-8"))["utterances"] == 2


def test_cache_roundtrip(tmp_path: Path) -> None:
    wav = audio_gen.write(tmp_path / "a.wav", audio_gen.tone(1.0, 16000), 16000)
    h = audio_sha256(wav)
    assert len(h) == 64
    cache = ResultCache(tmp_path / "c" / "cache.sqlite")
    assert cache.get("s", h, "v1") is None
    cache.put("s", h, "v1", Transcription("नमस्ते", 0.5, None))
    assert cache.get("s", h, "v1") == Transcription("नमस्ते", 0.5, None)
    assert cache.get("s", h, "v2") is None
    assert cache.get("other", h, "v1") is None
    (tmp_path / "c" / "cache.sqlite").unlink()  # connection closed, so Windows can delete it


def test_config_validation(tmp_path: Path, gold: Path) -> None:
    with pytest.raises(ValidationError, match="duplicate system names"):
        make_config(tmp_path, gold, systems=[{"name": "a", "adapter": "fake"}] * 2)
    with pytest.raises(ValidationError):
        make_config(tmp_path, gold, surprise=True)
    path = tmp_path / "bench.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "name": "x",
                "gold": str(gold),
                "systems": [{"name": "w", "adapter": "faster_whisper"}],
            }
        ),
        encoding="utf-8",
    )
    config = load_config(path)
    assert config.resamples == 5000 and config.worst_n == 20


@pytest.mark.parametrize(
    ("file", "condition"),
    [
        ("bench.yaml", "clean"),
        ("bench-telephony.yaml", "telephony"),
        ("bench-telephony-g711.yaml", "telephony-g711"),
    ],
)
def test_shipped_configs_are_valid(file: str, condition: str) -> None:
    config = load_config(Path(__file__).parents[1] / "configs" / file)
    assert config.reference_label == "Kathbath reference transcripts, not hand-corrected"
    assert config.condition == condition
    for system in config.systems:
        create_adapter(system.adapter, system.name, **system.options)
    sarvam = {s.options["model"]: s.options for s in config.systems if s.adapter == "sarvam"}
    assert set(sarvam) == {"saaras:v4", "saarika:v2.5"}
    assert all(options["max_attempts"] > 1 for options in sarvam.values())


def test_out_of_credits_stops_the_run_and_keeps_finished_clips(
    tmp_path: Path, gold: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Broke(FakeAdapter):
        def _transcribe(self, audio_path: Path) -> str:
            text = super()._transcribe(audio_path)
            if self.name == "sloppy" and audio_path.stem == "u1":
                raise OutOfCreditsError("fake: HTTP 402")
            return text

    config = make_config(tmp_path, gold)
    with pytest.raises(OutOfCreditsError):
        run_bench(config, log=lambda _: None, factory=lambda kind, name, **o: Broke(name, **o))
    assert FakeAdapter.calls == {"perfect": 4, "sloppy": 2}  # nothing sent after the 402
    assert not (tmp_path / "runs" / "t").exists()
    run_bench(config, log=lambda _: None, factory=factory)
    assert FakeAdapter.calls == {"perfect": 4, "sloppy": 5}  # u0 came from the cache


def test_spacing_only_outputs_are_counted_and_reported(tmp_path: Path, gold: Path) -> None:
    config = make_config(tmp_path, gold)
    config.systems[0].options["outputs"]["u3"] = "खा ता बंद करना है"
    out = run_bench(config, log=lambda _: None, factory=factory)
    systems = json.loads((out / "scores.json").read_text("utf-8"))["systems"]
    assert {s["name"]: s["spacing_only"] for s in systems} == {"perfect": 1, "sloppy": 0}
    rows = [json.loads(line) for line in (out / "utterances.jsonl").read_text("utf-8").splitlines()]
    assert [r["id"] for r in rows if r["spacing_only"]] == ["u3"]
    md = render(out, "md")
    assert "| WER norm % (95% CI) | CER norm % (95% CI) | Spacing only |" in md
    assert "| 1/4 |" in md and "once spaces are removed" in md
    assert "once spaces are removed" in render(out, "html")


def test_report_markdown_and_html(tmp_path: Path, gold: Path) -> None:
    out = run_bench(make_config(tmp_path, gold), log=lambda _: None, factory=factory)
    md = render(out, "md")
    assert "| 1 | perfect | 0.0 (0.0–0.0)" in md
    assert "keyless (fake): skipped: no API key (set FAKE_KEY)" in md
    assert "made-up references" in md and "- test limit" in md
    assert "## Worst 2: sloppy" in md and "कल शाम दस बजे" in md
    assert "audio_quality=fair" in md
    html = render(out, "html")
    assert html.startswith("<!DOCTYPE html>") and "<table>" in html
    assert "Worst 2: sloppy" in html
    with pytest.raises(ValueError):
        render(out, "pdf")


def test_report_escapes_html(tmp_path: Path, gold: Path) -> None:
    config = make_config(tmp_path, gold)
    config.systems[1].options["outputs"] = {"u2": "<script>alert(1)</script>"}
    out = run_bench(config, log=lambda _: None, factory=factory)
    html = render(out, "html")
    assert "<script>alert" not in html and "&lt;script&gt;" in html


def test_latest_run(tmp_path: Path, gold: Path) -> None:
    out = run_bench(make_config(tmp_path, gold), log=lambda _: None, factory=factory)
    assert latest_run(tmp_path / "runs") == out
    with pytest.raises(FileNotFoundError):
        latest_run(tmp_path)


def test_cli_bench_and_report(tmp_path: Path, gold: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("DEEPGRAM_API_KEY", "SARVAM_API_KEY", "GOOGLE_ACCESS_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    config = tmp_path / "bench.yaml"
    config.write_text(
        yaml.safe_dump(
            {
                "name": "cli",
                "gold": str(gold),
                "out_dir": str(tmp_path / "runs"),
                "cache": str(tmp_path / "cache.sqlite"),
                "resamples": 100,
                "systems": [{"name": "dg", "adapter": "deepgram"}],
            }
        ),
        encoding="utf-8",
    )
    runner = CliRunner()
    result = runner.invoke(app, ["bench", "--config", str(config)])
    assert result.exit_code == 0, result.output
    assert "dg: skipped: no API key (set DEEPGRAM_API_KEY)" in result.output
    run_dir = tmp_path / "runs" / "cli"
    result = runner.invoke(app, ["report", str(run_dir), "--format", "md"])
    assert result.exit_code == 0, result.output
    assert (run_dir / "report.md").is_file()
    result = runner.invoke(app, ["report", "latest", "--runs-dir", str(tmp_path / "runs")])
    assert result.exit_code == 0 and (run_dir / "report.html").is_file()


def test_cli_errors_cleanly(tmp_path: Path) -> None:
    runner = CliRunner()
    bad = tmp_path / "bad.yaml"
    bad.write_text("name: x\n", encoding="utf-8")
    result = runner.invoke(app, ["bench", "--config", str(bad)])
    assert result.exit_code == 1 and "error:" in result.output
    result = runner.invoke(app, ["report", str(tmp_path)])
    assert result.exit_code == 1 and "error:" in result.output


def test_bench_releases_each_model_before_the_next(tmp_path: Path, gold: Path) -> None:
    """One model in memory at a time: close() runs before the next system is created."""
    events: list[str] = []

    class Tracked(FakeAdapter):
        def close(self) -> None:
            events.append(f"close {self.name}")

    def tracked(kind: str, name: str, **options: Any) -> ASRAdapter:
        events.append(f"create {name}")
        return Tracked(name, **options)

    run_bench(make_config(tmp_path, gold), log=lambda _: None, factory=tracked)
    assert events == [
        "create perfect",
        "close perfect",
        "create sloppy",
        "close sloppy",
        "create keyless",
        "close keyless",
    ]


def test_faster_whisper_close_drops_the_model() -> None:
    from tuner.adapters.faster_whisper import FasterWhisperAdapter

    adapter = FasterWhisperAdapter("w", model="tiny")
    adapter._model = object()
    adapter.close()
    assert adapter._model is None


def test_bench_counts_outputs_mostly_in_devanagari(tmp_path: Path, gold: Path) -> None:
    roman = {"u0": "mujhe dhai lakh ka loan chahiye", "u1": "मेरा पिन कोड", "u2": "", "u3": "ok"}
    config = make_config(tmp_path, gold)
    config.systems[1].options["outputs"] = roman
    out = run_bench(config, log=lambda _: None, factory=factory)

    systems = {
        s["name"]: s for s in json.loads((out / "scores.json").read_text("utf-8"))["systems"]
    }
    assert systems["perfect"]["mostly_devanagari"] == 4
    assert systems["sloppy"]["mostly_devanagari"] == 1

    rows = [json.loads(line) for line in (out / "utterances.jsonl").read_text("utf-8").splitlines()]
    shares = {r["id"]: r["devanagari_share"] for r in rows if r["system"] == "sloppy"}
    assert shares == {"u0": 0.0, "u1": 1.0, "u2": None, "u3": 0.0}

    md = render(out, "md")
    assert "Mostly Devanagari" in md
    assert "| 4/4 |" in md and "| 1/4 |" in md


def test_bench_writes_script_counts(tmp_path: Path, gold: Path) -> None:
    config = make_config(tmp_path, gold)
    config.systems[1].options["outputs"] = {"u0": "mujhe loan", "u1": "اُن کے", "u2": "Զրոն"}
    config.systems[1].options["fail_on"] = ["u3"]
    out = run_bench(config, log=lambda _: None, factory=factory)
    data = json.loads((out / "script_counts.json").read_text("utf-8"))
    assert data["utterances"] == 4
    assert data["systems"]["perfect"] == {
        "devanagari": 4,
        "latin": 0,
        "arabic_urdu": 0,
        "other": 0,
        "empty": 0,
    }
    assert data["systems"]["sloppy"] == {
        "devanagari": 0,
        "latin": 1,
        "arabic_urdu": 1,
        "other": 1,
        "empty": 1,  # the failed call
    }


def test_cli_script_counts_rebuilds_from_cache(tmp_path: Path, gold: Path) -> None:
    config = make_config(tmp_path, gold)
    config.systems[1].options["outputs"] = {"u0": "mujhe loan", "u1": "اُن کے"}
    out = run_bench(config, limit=3, log=lambda _: None, factory=factory)
    written = (out / "script_counts.json").read_text("utf-8")
    (out / "script_counts.json").unlink()

    runner = CliRunner()
    args = ["script-counts", str(out), "--cache", str(tmp_path / "cache.sqlite")]
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    assert (out / "script_counts.json").read_text("utf-8") == written
    assert json.loads(written)["utterances"] == 3  # the run's limit is respected

    empty_cache = ["script-counts", str(out), "--cache", str(tmp_path / "other.sqlite")]
    result = runner.invoke(app, empty_cache)
    assert result.exit_code == 1 and "not in" in result.output


def _high_band_share(samples: np.ndarray, sr: int, cutoff: float = 4000.0) -> float:
    # Hann window: without it, the clip's hard edges leak energy into every bin.
    spectrum = np.abs(np.fft.rfft(samples * np.hanning(len(samples)))) ** 2
    freqs = np.fft.rfftfreq(len(samples), 1 / sr)
    return float(spectrum[freqs > cutoff].sum() / spectrum.sum())


def test_telephony_audio_has_no_content_above_4khz(tmp_path: Path) -> None:
    rng = np.random.default_rng(0)
    noise = (rng.standard_normal(3 * 16000) * 0.1).astype(np.float32)  # energy at every frequency
    wav = audio_gen.write(tmp_path / "noise.wav", noise, 16000)
    assert _high_band_share(sf.read(wav, dtype="float32")[0], 16000) > 0.4  # before: ~half
    item = Item(None, wav, 3.0, audio_sha256(wav))  # type: ignore[arg-type]

    path = telephony_audio(item, tmp_path / "work")
    samples, sr = sf.read(path, dtype="float32")
    assert sr == 16000 and len(samples) == len(noise)
    assert _high_band_share(samples, sr) < 1e-9  # below -90 dB
    assert telephony_audio(item, tmp_path / "work") == path  # made once, then reused


def test_telephony_condition_has_its_own_cache_keys(tmp_path: Path, gold: Path) -> None:
    seen: list[Path] = []

    class Recording(FakeAdapter):
        def _transcribe(self, audio_path: Path) -> str:
            seen.append(audio_path)
            return super()._transcribe(audio_path)

    def recording(kind: str, name: str, **options: Any) -> ASRAdapter:
        return Recording(name, **options)

    clean = make_config(tmp_path, gold)
    phone = make_config(tmp_path, gold, condition="telephony", name="phone")
    run_bench(clean, log=lambda _: None, factory=recording)
    assert all(p.parent.name == "audio" for p in seen)  # clean: the gold files themselves
    seen.clear()

    out = run_bench(phone, log=lambda _: None, factory=recording)
    assert len(seen) == 8  # a clean cache hit is not reused for telephony
    assert all(p.parent == tmp_path / "telephony" for p in seen)
    assert json.loads((out / "run.json").read_text("utf-8"))["condition"] == "telephony"
    assert "Audio condition: telephony" in render(out, "md")
    seen.clear()

    run_bench(phone, log=lambda _: None, factory=recording)
    run_bench(clean, log=lambda _: None, factory=recording)
    assert seen == []  # both conditions now come from the cache, side by side
    assert "Audio condition" not in render(tmp_path / "runs" / "t", "md")
    assert cache_key("abc") == "abc" and cache_key("abc", "telephony") == "abc:telephony"


def test_bench_system_filter_and_out_dir(tmp_path: Path, gold: Path) -> None:
    config = make_config(tmp_path, gold)
    out = run_bench(
        config,
        log=lambda _: None,
        factory=factory,
        systems=["sloppy"],
        out_dir=tmp_path / "try",
    )
    assert out == tmp_path / "try" / "t"
    assert not (tmp_path / "runs").exists()
    run = json.loads((out / "run.json").read_text("utf-8"))
    assert [s["name"] for s in run["systems"]] == ["sloppy"] and run["skipped"] == []
    with pytest.raises(ValueError, match="not in the config: nope"):
        run_bench(config, log=lambda _: None, factory=factory, systems=["nope"])


def test_cli_bench_system_and_out_dir(
    tmp_path: Path, gold: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    config = tmp_path / "bench.yaml"
    config.write_text(
        yaml.safe_dump(
            {
                "name": "cli",
                "gold": str(gold),
                "cache": str(tmp_path / "cache.sqlite"),
                "resamples": 100,
                "systems": [
                    {"name": "dg", "adapter": "deepgram"},
                    {"name": "sv", "adapter": "sarvam"},
                ],
            }
        ),
        encoding="utf-8",
    )
    args = ["bench", "-c", str(config), "--system", "sv", "--out-dir", str(tmp_path / "o")]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    run = json.loads((tmp_path / "o" / "cli" / "run.json").read_text("utf-8"))
    assert [s["name"] for s in run["skipped"]] == ["sv"]


def test_report_of_an_older_run_without_script_counts(tmp_path: Path, gold: Path) -> None:
    out = run_bench(make_config(tmp_path, gold), log=lambda _: None, factory=factory)
    scores = json.loads((out / "scores.json").read_text("utf-8"))
    for s in scores["systems"]:
        del s["mostly_devanagari"]
    (out / "scores.json").write_text(json.dumps(scores), "utf-8")
    assert "| n/a |" in render(out, "md")
