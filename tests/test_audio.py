from pathlib import Path

import numpy as np
import soundfile as sf

from tests import audio_gen
from tuner.ingest.audio import TARGET_SR, find_audio_files, load_audio, write_wav


def test_load_resamples_8k_stereo_to_16k_mono(tmp_path: Path) -> None:
    path = audio_gen.write(tmp_path / "call.wav", audio_gen.tone(1.0, 8000), 8000, channels=2)
    samples, original_sr = load_audio(path)
    assert original_sr == 8000
    assert samples.ndim == 1
    assert samples.dtype == np.float32
    assert abs(len(samples) - TARGET_SR) <= 2


def test_load_mp3(tmp_path: Path) -> None:
    path = audio_gen.write(tmp_path / "call.mp3", audio_gen.tone(1.0, 16000), 16000, fmt="MP3")
    samples, original_sr = load_audio(path)
    assert original_sr == 16000
    # MP3 encoders add a little padding; duration should still be about 1 s.
    assert abs(len(samples) / TARGET_SR - 1.0) < 0.1
    assert np.abs(samples).max() > 0.1


def test_write_wav_is_16bit_pcm(tmp_path: Path) -> None:
    out = tmp_path / "nested" / "u.wav"
    write_wav(out, audio_gen.tone(0.5, TARGET_SR))
    info = sf.info(out)
    assert (info.samplerate, info.channels, info.subtype) == (TARGET_SR, 1, "PCM_16")


def test_find_audio_files_is_recursive_sorted_and_filtered(tmp_path: Path) -> None:
    for name in ["b.wav", "a/c.MP3", "notes.txt", "a/d.flac"]:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(b"")
    found = [p.relative_to(tmp_path).as_posix() for p in find_audio_files(tmp_path)]
    assert found == ["a/c.MP3", "b.wav"]
