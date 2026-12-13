from pathlib import Path

import pytest
import soundfile as sf
from typer.testing import CliRunner

from tests import audio_gen
from tuner.cli import app
from tuner.ingest.manifest import ManifestEntry
from tuner.ingest.pipeline import file_id, ingest_folder
from tuner.jsonl import read_jsonl

runner = CliRunner()

TWO_BURSTS = [("gap", 1.0), ("tone", 3.0), ("gap", 1.0), ("tone", 4.0), ("gap", 1.0)]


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


def by_id(entries: list[ManifestEntry]) -> dict[str, ManifestEntry]:
    return {e.id: e for e in entries}


def test_ingest_end_to_end(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    summary = ingest_folder(src, out, vad_method="energy")
    entries = read_jsonl(out / "manifest.jsonl", ManifestEntry)
    found = by_id(entries)

    assert sorted(found) == [
        "a_0001",
        "a_0002",
        "c_0001",
        "long_0001",
        "long_0002",
        "sub__b_0001",
        "sub__b_0002",
    ]
    assert summary.utterances == len(entries)
    assert dict(summary.skipped).keys() == {"broken.wav", "short.wav", "silent.wav"}
    assert summary.unaligned_transcripts == ["long.wav"]

    a1, a2 = found["a_0001"], found["a_0002"]
    assert (a1.start, a1.end) == pytest.approx((0.9, 4.1), abs=0.05)
    assert (a2.start, a2.end) == pytest.approx((4.9, 9.1), abs=0.05)
    assert a1.source_sample_rate == 8000
    assert a1.source_file == "a.wav"
    assert a1.vad == "energy"
    assert a1.text is None

    b1 = found["sub__b_0001"]
    assert b1.source_file == "sub/b.mp3"
    assert 2.0 <= b1.duration <= 20.0

    c1 = found["c_0001"]
    assert c1.vad == "none"
    assert c1.text == "mera number 9876543210 hai"
    assert (c1.start, c1.end) == (0.0, 4.5)

    assert found["long_0001"].text is None

    for e in entries:
        info = sf.info(out / e.path)
        assert (info.samplerate, info.channels) == (16000, 1)
        assert info.duration == pytest.approx(e.duration, abs=0.002)
        assert e.end - e.start == pytest.approx(e.duration, abs=0.002)
        assert 0.0 <= e.snr_db <= 60.0


def test_ingest_redacts_transcripts(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    ingest_folder(src, out, vad_method="energy", redact_text=True)
    found = by_id(read_jsonl(out / "manifest.jsonl", ManifestEntry))
    assert found["c_0001"].text == "mera number [PHONE] hai"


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


def test_cli_ingest(tmp_path: Path) -> None:
    src, out = make_calls(tmp_path), tmp_path / "data"
    result = runner.invoke(
        app, ["ingest", str(src), "--out", str(out), "--redact", "--vad", "energy"]
    )
    assert result.exit_code == 0, result.output
    assert "7 utterances" in result.output
    assert (out / "manifest.jsonl").is_file()

    again = runner.invoke(app, ["ingest", str(src), "--out", str(out), "--vad", "energy"])
    assert again.exit_code == 1
    assert "--force" in again.output


def test_cli_ingest_rejects_bad_lengths(tmp_path: Path) -> None:
    src = make_calls(tmp_path)
    result = runner.invoke(
        app,
        [
            "ingest",
            str(src),
            "--out",
            str(tmp_path / "d"),
            "--min-seconds",
            "5",
            "--max-seconds",
            "3",
        ],
    )
    assert result.exit_code != 0
