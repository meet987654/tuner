from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from typer.testing import CliRunner

from tests import audio_gen
from tuner.cli import app
from tuner.ingest.manifest import ManifestEntry
from tuner.ingest.pipeline import file_id, ingest_folder
from tuner.jsonl import read_jsonl

runner = CliRunner()

# Speech regions after VAD padding: 0.9-4.1 s and 5.4-9.6 s, a 1.3 s pause between them.
TWO_BURSTS = [("gap", 1.0), ("tone", 3.0), ("gap", 1.5), ("tone", 4.0), ("gap", 1.0)]


def make_calls(root: Path) -> Path:
    src = root / "calls"
    audio_gen.write(src / "a.wav", audio_gen.pattern(TWO_BURSTS, 8000), 8000, channels=2)
    audio_gen.write(src / "sub" / "b.mp3", audio_gen.tone(25.0, 16000), 16000, fmt="MP3")
    audio_gen.write(src / "c.wav", audio_gen.pattern([("gap", 0.5), ("tone", 4.0)], 16000), 16000)
    (src / "c.txt").write_text("mera number 9876543210 hai\n", encoding="utf-8")
    audio_gen.write(src / "short.wav", audio_gen.tone(1.0, 16000), 16000)
    (src / "short.txt").write_text("haan", encoding="utf-8")
    audio_gen.write(src / "long.wav", audio_gen.tone(25.0, 16000), 16000)
    (src / "long.txt").write_text("a long call", encoding="utf-8")
    audio_gen.write(src / "silent.wav", audio_gen.noise(3.0, 16000), 16000)
    (src / "broken.wav").write_bytes(b"not audio at all")
    return src


def manifest(out: Path) -> dict[str, ManifestEntry]:
    return {e.id: e for e in read_jsonl(out / "manifest.jsonl", ManifestEntry)}


def test_segmented_ingest_end_to_end(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    summary = ingest_folder(src, out, vad_method="energy")
    found = manifest(out)

    assert sorted(found) == [
        "a_0001",
        "a_0002",
        "c_0001",
        "long_0001",
        "long_0002",
        "short_0001",
        "sub__b_0001",
        "sub__b_0002",
    ]
    assert summary.utterances == len(found)
    assert dict(summary.skipped).keys() == {"broken.wav", "silent.wav"}
    assert summary.unaligned_transcripts == ["c.wav", "long.wav", "short.wav"]

    a1, a2 = found["a_0001"], found["a_0002"]
    assert (a1.start, a1.end) == pytest.approx((0.9, 4.1), abs=0.05)
    assert (a2.start, a2.end) == pytest.approx((5.4, 9.6), abs=0.05)
    assert a1.source_sample_rate == 8000
    assert a1.source_file == "a.wav"
    assert a1.vad == "energy"
    assert a1.tags == []

    assert found["sub__b_0001"].source_file == "sub/b.mp3"
    assert all(e.text is None for e in found.values())
    assert found["short_0001"].tags == ["short"]

    for e in found.values():
        info = sf.info(out / e.path)
        assert (info.samplerate, info.channels) == (16000, 1)
        assert info.duration == pytest.approx(e.duration, abs=0.002)
        assert e.end - e.start == pytest.approx(e.duration, abs=0.002)
        assert 0.8 <= e.duration <= 20.0
        assert 0.0 <= e.snr_db <= 60.0
        assert ("short" in e.tags) == (e.duration < 2.0)


def test_no_segment_keeps_files_whole_with_transcripts(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    summary = ingest_folder(src, out, segment=False)
    found = manifest(out)

    assert sorted(found) == ["a_0001", "c_0001", "short_0001", "silent_0001"]
    skipped = dict(summary.skipped)
    assert skipped.keys() == {"broken.wav", "long.wav", "sub/b.mp3"}
    assert "longer than 20 s" in skipped["long.wav"]
    assert summary.unaligned_transcripts == []

    c1 = found["c_0001"]
    assert (c1.vad, c1.start, c1.end) == ("none", 0.0, 4.5)
    assert c1.text == "mera number 9876543210 hai"
    assert found["a_0001"].text is None
    assert found["a_0001"].duration == pytest.approx(10.5, abs=0.002)
    assert found["short_0001"].text == "haan"
    assert found["short_0001"].tags == ["short"]


def test_no_segment_respects_min_sec(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    summary = ingest_folder(src, out, segment=False, min_s=2.0)
    assert "short_0001" not in manifest(out)
    assert dict(summary.skipped)["short.wav"] == "shorter than 2 s"


def test_redact_applies_to_kept_transcripts(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    ingest_folder(src, out, segment=False, redact_text=True)
    assert manifest(out)["c_0001"].text == "mera number [PHONE] hai"


def test_split_pause_controls_where_utterances_break(tmp_path: Path) -> None:
    src = make_calls(tmp_path)
    ingest_folder(src, tmp_path / "split", vad_method="energy", split_pause_s=0.8)
    ingest_folder(src, tmp_path / "joined", vad_method="energy", split_pause_s=1.5)
    assert {"a_0001", "a_0002"} <= manifest(tmp_path / "split").keys()
    joined = manifest(tmp_path / "joined")
    assert "a_0002" not in joined
    assert (joined["a_0001"].start, joined["a_0001"].end) == pytest.approx((0.9, 9.6), abs=0.05)


def test_min_and_max_sec_bound_segmented_utterances(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    ingest_folder(src, out, vad_method="energy", min_s=2.0, max_s=10.0)
    found = manifest(out)
    assert "short_0001" not in found
    assert sorted(k for k in found if k.startswith("sub__b")) == [
        "sub__b_0001",
        "sub__b_0002",
        "sub__b_0003",
    ]
    assert all(2.0 <= e.duration <= 10.0 for e in found.values())


def test_ingest_refuses_to_overwrite_without_force(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    ingest_folder(src, out, vad_method="energy")
    with pytest.raises(FileExistsError):
        ingest_folder(src, out, vad_method="energy")
    ingest_folder(src, out, vad_method="energy", force=True)


def test_ingest_rejects_colliding_ids(tmp_path: Path) -> None:
    src = tmp_path / "calls"
    audio_gen.write(src / "x.wav", audio_gen.tone(3.0, 16000), 16000)
    audio_gen.write(src / "x.mp3", audio_gen.tone(3.0, 16000), 16000, fmt="MP3")
    with pytest.raises(ValueError, match="same id"):
        ingest_folder(src, tmp_path / "data", vad_method="energy")


def test_ingest_skips_its_own_output_inside_input(tmp_path: Path) -> None:
    src = tmp_path / "calls"
    audio_gen.write(src / "x.wav", audio_gen.tone(3.0, 16000), 16000)
    ingest_folder(src, src / "out", vad_method="energy")
    summary = ingest_folder(src, src / "out", vad_method="energy", force=True)
    assert summary.files == 1


@pytest.mark.parametrize(
    ("relative", "expected"),
    [("a.wav", "a"), ("sub/b.mp3", "sub__b"), ("my call (1).wav", "my_call_1_")],
)
def test_file_id(relative: str, expected: str) -> None:
    assert file_id(Path(relative)) == expected


def test_cli_ingest_segmented(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    result = runner.invoke(app, ["ingest", str(src), "--out", str(out), "--vad", "energy"])
    assert result.exit_code == 0, result.output
    assert "8 utterances" in result.output
    assert "use --no-segment" in result.output

    again = runner.invoke(app, ["ingest", str(src), "--out", str(out), "--vad", "energy"])
    assert again.exit_code == 1
    assert "--force" in again.output


def test_cli_ingest_options(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    args = ["ingest", str(src), "--out", str(out), "--no-segment", "--redact"]
    args += ["--min-sec", "2", "--max-sec", "30", "--split-pause", "1.0"]
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    found = manifest(out)
    assert sorted(found) == ["a_0001", "c_0001", "long_0001", "silent_0001", "sub__b_0001"]
    assert found["c_0001"].text == "mera number [PHONE] hai"


def test_cli_ingest_rejects_bad_lengths(tmp_path: Path) -> None:
    src = make_calls(tmp_path)
    args = ["ingest", str(src), "--out", str(tmp_path / "d"), "--min-sec", "5", "--max-sec", "3"]
    result = runner.invoke(app, args)
    assert result.exit_code != 0


def test_telephony_tags_and_band_limits_utterances(tmp_path: Path) -> None:
    src = tmp_path / "calls"
    wide = audio_gen.tone(3.0, 16000, freq=1000) + audio_gen.tone(3.0, 16000, freq=6000)
    audio_gen.write(src / "w.wav", wide, 16000)
    out = tmp_path / "data"
    result = runner.invoke(
        app, ["ingest", str(src), "--out", str(out), "--no-segment", "--telephony"]
    )
    assert result.exit_code == 0, result.output
    entry = manifest(out)["w_0001"]
    assert entry.tags == ["telephony"]
    assert entry.source_sample_rate == 16000
    samples, _ = sf.read(out / entry.path, dtype="float32")
    spectrum = np.abs(np.fft.rfft(samples)) ** 2
    freqs = np.fft.rfftfreq(len(samples), 1 / 16000)
    assert spectrum[freqs > 4000].sum() < spectrum[freqs <= 4000].sum() * 1e-3


def test_without_telephony_high_frequencies_survive(tmp_path: Path) -> None:
    src = tmp_path / "calls"
    audio_gen.write(src / "w.wav", audio_gen.tone(3.0, 16000, freq=6000), 16000)
    ingest_folder(src, tmp_path / "data", segment=False)
    entry = manifest(tmp_path / "data")["w_0001"]
    assert entry.tags == []
    samples, _ = sf.read(tmp_path / "data" / entry.path, dtype="float32")
    assert np.abs(samples).max() > 0.25
