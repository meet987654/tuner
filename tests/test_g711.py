"""G.711 mu-law codec and the telephony-g711 bench condition. Synthetic audio only."""

import json
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile as sf

from tests import audio_gen
from tests.test_bench import FakeAdapter, _high_band_share, make_config
from tests.test_bench import gold as gold  # noqa: F401  (pytest fixture)
from tuner.adapters import ASRAdapter, create_adapter
from tuner.bench.cache import audio_sha256, cache_key
from tuner.bench.config import CONDITION_LABELS, load_config
from tuner.bench.runner import Item, run_bench, telephony_audio
from tuner.ingest.audio import g711_mulaw, mulaw_decode, mulaw_encode, simulate_telephony
from tuner.report.render import render

CONFIGS = Path(__file__).parents[1] / "configs"

# Reference decode values from the standard G.711 mu-law table (ITU-T G.711; Sun g711.c).
DECODE_TABLE = {
    0x00: -32124,
    0x01: -31100,
    0x0F: -16764,
    0x10: -15996,
    0x70: -120,
    0x7E: -8,
    0x7F: 0,
    0x80: 32124,
    0x8F: 16764,
    0xF0: 120,
    0xFE: 8,
    0xFF: 0,
}


@pytest.fixture(autouse=True)
def reset_calls() -> None:
    FakeAdapter.calls = {}


def test_decode_matches_the_standard_table() -> None:
    codes = np.array(list(DECODE_TABLE), dtype=np.uint8)
    assert mulaw_decode(codes).tolist() == list(DECODE_TABLE.values())


def test_every_code_survives_decode_then_encode() -> None:
    codes = np.arange(256, dtype=np.uint8)
    again = mulaw_encode(mulaw_decode(codes))
    # 0x7F is "negative zero"; it decodes to 0, which encodes as 0xFF.
    expected = codes.copy()
    expected[0x7F] = 0xFF
    assert again.tolist() == expected.tolist()


def test_encode_edges_and_monotonic() -> None:
    assert mulaw_encode(np.array([0, 32767, -32768], dtype=np.int16)).tolist() == [
        0xFF,
        0x80,
        0x00,
    ]
    pcm = np.arange(-32768, 32768, dtype=np.int32).astype(np.int16)
    decoded = mulaw_decode(mulaw_encode(pcm)).astype(np.int32)
    assert np.all(np.diff(decoded) >= 0)  # louder input never decodes quieter
    # Quantisation error grows with level but stays within half a step of the top segment.
    assert np.max(np.abs(decoded - pcm.astype(np.int32))) <= 1024


def test_matches_audioop_where_available() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        audioop = pytest.importorskip("audioop")  # stdlib up to Python 3.12 (CI)
    pcm = np.arange(-32768, 32768, dtype=np.int32).astype("<i2")
    assert mulaw_encode(pcm).tobytes() == audioop.lin2ulaw(pcm.tobytes(), 2)
    codes = np.arange(256, dtype=np.uint8)
    reference = np.frombuffer(audioop.ulaw2lin(codes.tobytes(), 2), dtype="<i2")
    assert mulaw_decode(codes).tolist() == reference.tolist()


def test_g711_on_a_tone_has_codec_level_snr() -> None:
    t = np.arange(8000) / 8000
    tone = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    out = g711_mulaw(tone)
    assert out.dtype == np.float32 and len(out) == len(tone)
    snr = 10 * np.log10(np.sum(tone**2) / np.sum((out - tone) ** 2))
    assert 30 < snr < 45  # mu-law gives roughly 35-38 dB on a loud tone


def test_simulate_telephony_codec_option() -> None:
    rng = np.random.default_rng(1)
    speechlike = (rng.standard_normal(16000) * 0.1).astype(np.float32)
    plain = simulate_telephony(speechlike)
    coded = simulate_telephony(speechlike, codec="g711-mulaw")
    assert len(coded) == len(speechlike) and coded.dtype == np.float32
    assert not np.array_equal(plain, coded)  # the codec adds its own noise
    assert np.allclose(plain, simulate_telephony(speechlike, codec=None))  # default unchanged
    with pytest.raises(ValueError, match="unknown codec"):
        simulate_telephony(speechlike, codec="amr")


def test_g711_audio_is_band_limited_and_made_once(tmp_path: Path) -> None:
    rng = np.random.default_rng(0)
    noise = (rng.standard_normal(3 * 16000) * 0.1).astype(np.float32)
    wav = audio_gen.write(tmp_path / "noise.wav", noise, 16000)
    item = Item(None, wav, 3.0, audio_sha256(wav))  # type: ignore[arg-type]
    path = telephony_audio(item, tmp_path / "work", "g711-mulaw")
    samples, sr = sf.read(path, dtype="float32")
    assert sr == 16000 and len(samples) == len(noise)
    # Codec noise is added at 8 kHz, so the upsampled clip still has nothing above 4 kHz.
    assert _high_band_share(samples, sr) < 1e-9
    assert telephony_audio(item, tmp_path / "work", "g711-mulaw") == path


def test_g711_condition_runs_on_its_own_audio_and_cache_keys(tmp_path: Path, gold: Path) -> None:
    seen: list[Path] = []

    class Recording(FakeAdapter):
        def _transcribe(self, audio_path: Path) -> str:
            seen.append(audio_path)
            return super()._transcribe(audio_path)

    def recording(kind: str, name: str, **options: Any) -> ASRAdapter:
        return Recording(name, **options)

    phone = make_config(tmp_path, gold, condition="telephony", name="phone")
    g711 = make_config(tmp_path, gold, condition="telephony-g711", name="g711")
    run_bench(phone, log=lambda _: None, factory=recording)
    seen.clear()

    out = run_bench(g711, log=lambda _: None, factory=recording)
    assert len(seen) == 8  # telephony cache hits are not reused for the codec run
    assert all(p.parent == tmp_path / "telephony-g711" for p in seen)
    assert json.loads((out / "run.json").read_text("utf-8"))["condition"] == "telephony-g711"
    assert "Audio condition: telephony with G.711 mu-law" in render(out, "md")
    seen.clear()
    run_bench(g711, log=lambda _: None, factory=recording)
    assert seen == []
    assert cache_key("abc", "telephony-g711") == "abc:telephony-g711"
    assert "telephony-g711" in CONDITION_LABELS


def test_shipped_g711_config_mirrors_the_telephony_one() -> None:
    g711 = load_config(CONFIGS / "bench-telephony-g711.yaml")
    phone = load_config(CONFIGS / "bench-telephony.yaml")
    assert g711.condition == "telephony-g711"
    assert g711.name != phone.name  # its own run folder
    assert g711.gold == phone.gold and g711.cache == phone.cache
    assert [s.model_dump() for s in g711.systems] == [s.model_dump() for s in phone.systems]
    for system in g711.systems:
        create_adapter(system.adapter, system.name, **system.options)
