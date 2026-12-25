from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from tests.audio_gen import noise, pattern, write
from tuner.cli import app
from tuner.gold.correct import GoldStore
from tuner.gold.recordings import (
    find_span,
    import_recordings,
    measure,
    parse_script,
    read_recording,
    script_entities,
)
from tuner.gold.schema import EntityType, GoldUtterance, Tags
from tuner.jsonl import read_jsonl

SR = 48_000
SCRIPT = """# Script
- Speak normally.

## Amounts
1. Rent ₹4,600 diya tha. [amount: 4600]
2. Paanch lakh chahiye, Surat mein. [amount: 500000, name: Surat]
3. Ticket code ABC 12345 check karo. [id: ABC12345]
"""


@pytest.fixture
def script(tmp_path: Path) -> Path:
    path = tmp_path / "script.md"
    path.write_text(SCRIPT, encoding="utf-8")
    return path


def _clip(path: Path, seconds: float = 2.0) -> Path:
    return write(
        path, pattern([("gap", 0.4), ("tone", seconds), ("gap", 0.6)], SR), SR, 2, fmt="WAV"
    )


def test_parse_script(script: Path) -> None:
    lines = parse_script(script)
    assert sorted(lines) == [1, 2, 3]
    assert lines[2].text == "Paanch lakh chahiye, Surat mein."
    assert lines[2].tags == ((EntityType.amount, "500000"), (EntityType.name, "Surat"))


@pytest.mark.parametrize(
    "row",
    ["1. No tags here.", "1. A. [colour: red]", "1. A. [pin: ]", "1. A [id: A]\n1. A [id: A]"],
)
def test_parse_script_refuses_bad_lines(tmp_path: Path, row: str) -> None:
    path = tmp_path / "bad.md"
    path.write_text(row, encoding="utf-8")
    with pytest.raises(ValueError):
        parse_script(path)


@pytest.mark.parametrize(
    ("text", "kind", "value", "span"),
    [
        ("Rent ₹4,600 diya.", "amount", "4600", "₹4,600"),
        ("paanch lakh tak", "amount", "500000", "paanch lakh"),
        ("sirf 500 rupaye do", "amount", "500", "500"),
        ("nine eight seven six, five four, three two one zero.", "phone", "9876543210",
         "nine eight seven six, five four, three two one zero"),
        ("Code: X Y Z, one two three four five.", "id", "XYZ12345",
         "X Y Z, one two three four five"),
        ("Parso subah aana", "date", "parso subah", "Parso subah"),
        ("500 aur 500", "amount", "500", None),  # two places: don't guess
        ("Rent de diya.", "amount", "4600", None),
        ("सूरत में", "name", "Surat", None),
    ],
)  # fmt: skip
def test_find_span(text: str, kind: str, value: str, span: str | None) -> None:
    assert find_span(text, EntityType(kind), value) == span


def test_unmatched_tag_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "s.md"
    path.write_text("7. Paise bhejo. [name: Ravi]", encoding="utf-8")
    entities, unmatched = script_entities(parse_script(path)[7])
    assert entities == []
    assert "line 7: [name: Ravi]" in unmatched[0]


def test_import_adds_drafts_and_skips_missing_numbers(tmp_path: Path, script: Path) -> None:
    rec = tmp_path / "rec"
    one = _clip(rec / "01.wav")
    _clip(rec / "3.wav")
    _clip(rec / "9.wav")
    _clip(rec / "intro.wav")
    before = one.read_bytes()

    summary = import_recordings(rec, script, tmp_path / "gold", "s1")

    assert summary.added == ["h0001", "h0003"]
    assert {name for name, _ in summary.skipped} == {"9.wav", "intro.wav"}
    assert one.read_bytes() == before
    clips = read_jsonl(summary.gold_path, GoldUtterance)
    assert [c.status for c in clips] == ["draft", "draft"]
    assert clips[0].tags.language_mix == "hi-en"
    assert clips[0].tags.speaker == "s1"
    assert clips[0].tags.entities[0].text == "₹4,600"
    assert clips[0].tags.entities[0].value == "4600"
    samples, _, rate = read_recording(tmp_path / "gold" / clips[0].audio_path)
    assert (rate, samples.shape[0]) == (16_000, 1)


def test_rerun_adds_new_clips_and_keeps_corrections(tmp_path: Path, script: Path) -> None:
    rec, out = tmp_path / "rec", tmp_path / "gold"
    _clip(rec / "1.wav")
    gold = import_recordings(rec, script, out, "s1").gold_path
    GoldStore(gold).save("h0001", "Rent ₹4,600 diya.", base_text="Rent ₹4,600 diya tha.")
    corrected_line = gold.read_bytes()
    audio = (out / "audio" / "h0001.wav").read_bytes()

    _clip(rec / "1.wav", seconds=3.0)  # re-recorded
    _clip(rec / "2.wav")
    summary = import_recordings(rec, script, out, "s1")

    assert (summary.added, summary.kept) == (["h0002"], ["h0001"])
    assert gold.read_bytes().startswith(corrected_line)
    assert (out / "audio" / "h0001.wav").read_bytes() == audio


def test_two_files_for_one_line_are_skipped(tmp_path: Path, script: Path) -> None:
    rec = tmp_path / "rec"
    _clip(rec / "1.wav")
    _clip(rec / "01.wav")
    summary = import_recordings(rec, script, tmp_path / "gold", "s1")
    assert summary.added == []
    assert len(summary.skipped) == 2


def test_import_m4a(tmp_path: Path, script: Path) -> None:
    av = pytest.importorskip("av")
    rec = tmp_path / "rec"
    rec.mkdir()
    tone = pattern([("gap", 0.4), ("tone", 2.0), ("gap", 0.6)], SR)
    with av.open(str(rec / "1.m4a"), "w", format="mp4") as container:
        stream = container.add_stream("aac", rate=SR)
        stream.layout = "mono"
        frame = av.AudioFrame.from_ndarray(tone[np.newaxis], format="fltp", layout="mono")
        frame.sample_rate = SR
        for packet in [*stream.encode(frame), *stream.encode(None)]:
            container.mux(packet)

    summary = import_recordings(rec, script, tmp_path / "gold", "s1")

    assert summary.added == ["h0001"]
    assert summary.reports["h0001"].seconds == pytest.approx(3.0, abs=0.1)


def test_measure_flags_clipping_and_cut_edges() -> None:
    quiet = noise(1.0, 16_000)
    loud = np.ones(16_000, dtype=np.float32)
    mono = np.concatenate([loud, quiet])
    report = measure(mono[np.newaxis], mono, 16_000)
    assert report.clipped_samples == 16_000
    assert report.start_cut and not report.end_cut
    silent_pause = np.concatenate([np.zeros(8_000, dtype=np.float32), 0.3 * loud])
    report = measure(silent_pause[np.newaxis], silent_pause, 16_000)
    assert report.end_cut and not report.start_cut
    assert "not measurable" in report.line()


def test_speaker_is_left_out_when_unset() -> None:
    assert "speaker" not in Tags().model_dump()


def test_cli(tmp_path: Path, script: Path) -> None:
    rec = tmp_path / "rec"
    _clip(rec / "1.wav")
    result = CliRunner().invoke(
        app,
        ["gold", "import-recordings", str(rec), "--script", str(script), "--speaker", "s1",
         "--out", str(tmp_path / "gold")],
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    assert "added 1, kept 0" in result.output


def test_a_faint_click_after_digital_silence_is_not_a_cut_off_ending() -> None:
    speech = 0.25 * np.ones(16_000, dtype=np.float32)
    silence = np.zeros(8_000, dtype=np.float32)
    click = 0.002 * np.ones(480, dtype=np.float32)  # about -54 dBFS: a tap on "stop"
    mono = np.concatenate([silence, speech, silence, click])
    report = measure(mono[np.newaxis], mono, 16_000)
    assert not report.end_cut and report.tail_s > 0.4
