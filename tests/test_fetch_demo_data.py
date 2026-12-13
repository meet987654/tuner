"""Offline tests for scripts/fetch_demo_data.py. No network: only the pure helpers."""

import importlib.util
import io
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest
import soundfile as sf

from tests import audio_gen

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "fetch_demo_data.py"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("fetch_demo_data", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fetch = load_script()


def encoded(fmt: str, seconds: float = 1.5, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, audio_gen.tone(seconds, sr), sr, format=fmt)
    return buf.getvalue()


@pytest.mark.parametrize(
    ("total", "needed", "expected"),
    [(16, 3, [0, 8, 15]), (16, 1, [0]), (16, 16, list(range(16))), (4, 9, [0, 1, 2, 3])],
)
def test_pick_row_groups_spreads_evenly(total: int, needed: int, expected: list[int]) -> None:
    assert fetch.pick_row_groups(total, needed) == expected


def test_row_group_order_tops_up_after_the_spread() -> None:
    assert fetch.row_group_order(5, 2) == [0, 4, 1, 2, 3]
    assert fetch.row_group_order(3, 3) == [0, 1, 2]


def test_audio_kind() -> None:
    assert fetch.audio_kind(encoded("WAV")) == "wav"
    assert fetch.audio_kind(encoded("FLAC")) == "flac"
    assert fetch.audio_kind(encoded("MP3")) == "mp3"
    assert fetch.audio_kind(b"\x00\x00\x00\x20ftypM4A ") == "m4a"
    assert fetch.audio_kind(b"hello") == "unknown"


@pytest.mark.parametrize("fmt", ["WAV", "FLAC"])
def test_write_utterance(tmp_path: Path, fmt: str) -> None:
    seconds = fetch.write_utterance(tmp_path, "spk1_001", encoded(fmt), " नमस्ते दुनिया \n")
    assert seconds == pytest.approx(1.5, abs=0.01)
    samples, sr = sf.read(tmp_path / "spk1_001.wav", dtype="float32")
    assert sr == 16000
    assert np.abs(samples).max() > 0.1
    assert (tmp_path / "spk1_001.txt").read_text(encoding="utf-8") == "नमस्ते दुनिया\n"


def test_write_utterance_rejects_m4a(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="m4a"):
        fetch.write_utterance(tmp_path, "x", b"\x00\x00\x00\x20ftypM4A " + b"\x00" * 32, "t")


def test_safe_stem() -> None:
    assert fetch.safe_stem("844424931537866-594-f.m4a") == "844424931537866-594-f"
    assert fetch.safe_stem("a b/c.wav") == "c"


def test_round_robin_alternates_until_all_queues_empty() -> None:
    got = list(fetch.round_robin([[1, 2, 3], [10], [20, 21]]))
    assert got == [(0, 1), (1, 10), (2, 20), (0, 2), (2, 21), (0, 3)]
    assert list(fetch.round_robin([])) == []
