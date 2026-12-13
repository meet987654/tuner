from collections import Counter
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tuner.cli import app
from tuner.gold.sample import allocate, init_gold, parse_stratify, stratified_sample
from tuner.gold.schema import AudioQuality, GoldUtterance, LanguageMix
from tuner.gold.tagging import guess_audio_quality, guess_language_mix
from tuner.ingest.manifest import ManifestEntry
from tuner.jsonl import read_jsonl, write_jsonl

runner = CliRunner()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (None, LanguageMix.unknown),
        ("", LanguageMix.unknown),
        ("मुझे लोन चाहिए", LanguageMix.hi),
        ("मेरा नंबर [PHONE] है", LanguageMix.hi),
        ("मुझे EMI के बारे में पूछना है", LanguageMix.hi_en),
        ("mujhe loan chahiye", LanguageMix.unknown),
        ("12345", LanguageMix.unknown),
    ],
)
def test_guess_language_mix(text: str | None, expected: LanguageMix) -> None:
    assert guess_language_mix(text) is expected


@pytest.mark.parametrize(
    ("snr", "sr", "expected"),
    [
        (40.0, 16000, AudioQuality.good),
        (25.0, 16000, AudioQuality.good),
        (40.0, 8000, AudioQuality.fair),
        (15.0, 16000, AudioQuality.fair),
        (5.0, 8000, AudioQuality.poor),
    ],
)
def test_guess_audio_quality(snr: float, sr: int, expected: AudioQuality) -> None:
    assert guess_audio_quality(snr, sr) is expected


def test_guess_audio_quality_caps_simulated_telephony() -> None:
    assert guess_audio_quality(40.0, 16000, telephony=True) is AudioQuality.fair
    assert guess_audio_quality(5.0, 16000, telephony=True) is AudioQuality.poor


@pytest.mark.parametrize(
    ("sizes", "n", "expected"),
    [
        ([50, 30, 20], 10, [5, 3, 2]),
        ([1, 1, 1], 2, [1, 1, 0]),
        ([10, 5], 100, [10, 5]),
        ([7, 7, 7], 10, [4, 3, 3]),
        ([90, 9, 1], 10, [9, 1, 0]),
    ],
)
def test_allocate(sizes: list[int], n: int, expected: list[int]) -> None:
    counts = allocate(sizes, n)
    assert counts == expected
    assert sum(counts) == min(n, sum(sizes))


def test_stratified_sample_keeps_proportions_and_is_seeded() -> None:
    items = [("a", i) for i in range(60)] + [("b", i) for i in range(30)] + [("c", 0)] * 10
    first = stratified_sample(items, 20, key=lambda x: x[0], seed=7)
    again = stratified_sample(items, 20, key=lambda x: x[0], seed=7)
    other = stratified_sample(items, 20, key=lambda x: x[0], seed=8)
    assert Counter(k for k, _ in first) == {"a": 12, "b": 6, "c": 2}
    assert first == again
    assert first != other


def entry(i: int, text: str | None, snr: float, sr: int = 16000) -> ManifestEntry:
    return ManifestEntry(
        id=f"call_{i:04d}",
        path=f"audio/call_{i:04d}.wav",
        duration=3.0,
        source_file="call.wav",
        start=0.0,
        end=3.0,
        source_sample_rate=sr,
        snr_db=snr,
        vad="none" if text else "energy",
        text=text,
    )


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    entries = (
        [entry(i, "मुझे लोन चाहिए", 40.0) for i in range(40)]  # hi / good
        + [entry(i, "मुझे EMI चाहिए", 40.0) for i in range(40, 60)]  # hi-en / good
        + [entry(i, None, 5.0, sr=8000) for i in range(60, 100)]  # unknown / poor
    )
    write_jsonl(tmp_path / "data" / "manifest.jsonl", entries)
    return tmp_path / "data"


def test_init_gold_writes_stratified_drafts(data_dir: Path) -> None:
    path, chosen = init_gold(data_dir, 10, ["lang", "quality"], seed=1)
    assert path == data_dir / "gold" / "gold.jsonl"
    stored = read_jsonl(path, GoldUtterance)
    assert stored == chosen
    assert [u.id for u in stored] == sorted(u.id for u in stored)
    mix = Counter((u.tags.language_mix.value, u.tags.audio_quality.value) for u in stored)
    assert mix == {("hi", "good"): 4, ("hi-en", "good"): 2, ("unknown", "poor"): 4}
    assert all(u.status == "draft" for u in stored)
    first = stored[0]
    assert first.audio_path == f"../audio/{first.id}.wav"
    assert (path.parent / first.audio_path).resolve() == (data_dir / "audio" / f"{first.id}.wav")


def test_init_gold_copies_text_and_leaves_missing_text_empty(data_dir: Path) -> None:
    _, chosen = init_gold(data_dir, 100, [])
    texts = {u.id: u.reference_text for u in chosen}
    assert texts["call_0000"] == "मुझे लोन चाहिए"
    assert texts["call_0099"] == ""


def test_init_gold_never_overwrites_without_force(data_dir: Path) -> None:
    init_gold(data_dir, 5, ["lang"])
    with pytest.raises(FileExistsError, match="human corrections"):
        init_gold(data_dir, 5, ["lang"])
    init_gold(data_dir, 5, ["lang"], force=True)


def test_init_gold_needs_a_manifest(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="tuner ingest"):
        init_gold(tmp_path, 5, [])


def test_parse_stratify() -> None:
    assert parse_stratify("lang,quality") == ["lang", "quality"]
    assert parse_stratify(" quality ") == ["quality"]
    assert parse_stratify("") == []
    with pytest.raises(ValueError, match="speaker"):
        parse_stratify("lang,speaker")


def test_cli_gold_init(data_dir: Path) -> None:
    args = ["gold", "init", str(data_dir), "--sample", "10", "--stratify", "lang,quality"]
    result = runner.invoke(app, [*args, "--seed", "1"])
    assert result.exit_code == 0, result.output
    assert "wrote 10 draft utterances" in result.output
    assert "hi/good: 4" in result.output

    again = runner.invoke(app, args)
    assert again.exit_code == 1
    assert "--force" in again.output


def test_cli_gold_init_more_than_available(data_dir: Path, tmp_path: Path) -> None:
    out = tmp_path / "g"
    result = runner.invoke(
        app, ["gold", "init", str(data_dir), "--sample", "500", "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    assert "only 100 utterances available" in result.output
    assert (out / "gold.jsonl").is_file()


def test_cli_gold_init_bad_stratify(data_dir: Path) -> None:
    result = runner.invoke(app, ["gold", "init", str(data_dir), "--stratify", "speaker"])
    assert result.exit_code == 1
    assert "unknown stratify key" in result.output


def test_init_gold_carries_ingest_tags_into_labels(tmp_path: Path) -> None:
    short = entry(0, "haan", 30.0).model_copy(update={"duration": 1.0, "tags": ["short"]})
    write_jsonl(tmp_path / "manifest.jsonl", [short, entry(1, "theek hai", 30.0)])
    _, chosen = init_gold(tmp_path, 2, [])
    assert {u.id: u.tags.labels for u in chosen} == {"call_0000": ["short"], "call_0001": []}
