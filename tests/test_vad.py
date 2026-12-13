import sys
import types

import numpy as np
import pytest

from tests import audio_gen
from tuner.ingest import vad
from tuner.ingest.vad import Region, energy_regions, speech_regions, to_utterances

SR = 16_000


def approx_regions(regions: list[Region], tol: float = 0.15) -> list[tuple[float, float]]:
    return [(round(r.start / tol) * tol, round(r.end / tol) * tol) for r in regions]


def test_energy_finds_tone_bursts_between_gaps() -> None:
    audio = audio_gen.pattern(
        [("gap", 1.0), ("tone", 3.0), ("gap", 1.0), ("tone", 4.0), ("gap", 1.0)], SR
    )
    regions = energy_regions(audio, SR)
    assert len(regions) == 2
    assert regions[0].start == pytest.approx(0.9, abs=0.05)
    assert regions[0].end == pytest.approx(4.1, abs=0.05)
    assert regions[1].start == pytest.approx(4.9, abs=0.05)
    assert regions[1].end == pytest.approx(9.1, abs=0.05)


def test_energy_silence_and_noise_only_have_no_speech() -> None:
    assert energy_regions(np.zeros(SR * 3, dtype=np.float32), SR) == []
    assert energy_regions(audio_gen.noise(3.0, SR), SR) == []


def test_energy_continuous_speech_is_one_region() -> None:
    regions = energy_regions(audio_gen.tone(5.0, SR), SR)
    assert len(regions) == 1
    assert regions[0].duration == pytest.approx(5.0, abs=0.05)


def test_energy_ignores_clicks_and_bridges_short_pauses() -> None:
    audio = audio_gen.pattern(
        [("gap", 1.0), ("tone", 0.05), ("gap", 1.0), ("tone", 2.0), ("gap", 0.2), ("tone", 2.0)],
        SR,
    )
    regions = energy_regions(audio, SR)
    assert len(regions) == 1
    assert regions[0].start == pytest.approx(1.95, abs=0.05)


def test_energy_empty_audio() -> None:
    assert energy_regions(np.zeros(10, dtype=np.float32), SR) == []


def test_utterances_split_long_region_into_equal_pieces() -> None:
    pieces = to_utterances([Region(0.0, 45.0)], max_s=20.0)
    assert [(p.start, p.end) for p in pieces] == [(0.0, 15.0), (15.0, 30.0), (30.0, 45.0)]


def test_utterances_keep_well_separated_regions_apart() -> None:
    pieces = to_utterances([Region(0.0, 3.0), Region(4.0, 8.0)])
    assert pieces == [Region(0.0, 3.0), Region(4.0, 8.0)]


def test_utterances_merge_short_pause() -> None:
    assert to_utterances([Region(0.0, 3.0), Region(3.3, 6.0)]) == [Region(0.0, 6.0)]


def test_utterances_attach_short_region_to_neighbour() -> None:
    assert to_utterances([Region(0.0, 3.0), Region(4.0, 4.8)]) == [Region(0.0, 4.8)]


def test_utterances_drop_isolated_short_region() -> None:
    assert to_utterances([Region(0.0, 3.0), Region(10.0, 11.0)]) == [Region(0.0, 3.0)]


def test_utterances_never_merge_past_max() -> None:
    pieces = to_utterances([Region(0.0, 15.0), Region(15.2, 25.0)], max_s=20.0)
    assert pieces == [Region(0.0, 15.0), Region(15.2, 25.0)]


def test_utterances_stay_within_bounds() -> None:
    rng = np.random.default_rng(1)
    t, regions = 0.0, []
    for _ in range(200):
        t += float(rng.uniform(0.05, 3.0))
        length = float(rng.uniform(0.1, 30.0))
        regions.append(Region(t, t + length))
        t += length
    for u in to_utterances(regions):
        assert 2.0 - 1e-9 <= u.duration <= 20.0 + 1e-9


def test_auto_falls_back_to_energy_without_silero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vad, "silero_available", lambda: False)
    regions, used = speech_regions(audio_gen.tone(3.0, SR), SR, method="auto")
    assert used == "energy"
    assert len(regions) == 1


def test_forcing_silero_without_it_installed_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vad, "silero_available", lambda: False)
    with pytest.raises(ImportError, match="tuner-asr\\[vad\\]"):
        speech_regions(audio_gen.tone(3.0, SR), SR, method="silero")


def test_silero_timestamps_are_converted_to_seconds(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, object] = {}

    def get_speech_timestamps(audio: object, model: object, sampling_rate: int) -> list[dict]:
        calls["sampling_rate"] = sampling_rate
        return [{"start": 8000, "end": 40000}]

    fake_silero = types.SimpleNamespace(
        load_silero_vad=lambda: "model", get_speech_timestamps=get_speech_timestamps
    )
    fake_torch = types.SimpleNamespace(from_numpy=lambda a: a)
    monkeypatch.setitem(sys.modules, "silero_vad", fake_silero)
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    vad._silero_model.cache_clear()

    regions, used = speech_regions(audio_gen.tone(3.0, SR), SR, method="auto")
    vad._silero_model.cache_clear()
    assert used == "silero"
    assert regions == [Region(0.5, 2.5)]
    assert calls["sampling_rate"] == SR
