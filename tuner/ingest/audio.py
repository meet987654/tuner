"""Load audio as 16 kHz mono float32, and write 16-bit PCM wav."""

from pathlib import Path

import numpy as np
import soundfile as sf
import soxr

TARGET_SR = 16_000
TELEPHONY_SR = 8_000
AUDIO_EXTENSIONS = frozenset({".wav", ".mp3"})


def load_audio(path: Path, target_sr: int = TARGET_SR) -> tuple[np.ndarray, int]:
    """Read a wav or mp3 file, downmix to mono and resample.

    Returns (samples, original_sample_rate). Samples are float32 in [-1, 1] at target_sr.
    """
    data, sr = sf.read(path, dtype="float32", always_2d=True)
    mono = data.mean(axis=1)
    if sr != target_sr:
        mono = soxr.resample(mono, sr, target_sr)
    return np.ascontiguousarray(mono, dtype=np.float32), int(sr)


def simulate_telephony(samples: np.ndarray, sr: int = TARGET_SR) -> np.ndarray:
    """Resample to 8 kHz and back, dropping everything above 4 kHz like a phone line."""
    narrow = soxr.resample(samples, sr, TELEPHONY_SR)
    restored = soxr.resample(narrow, TELEPHONY_SR, sr)
    # Resampling can be off by a sample; keep the original length so timestamps line up.
    if len(restored) < len(samples):
        restored = np.pad(restored, (0, len(samples) - len(restored)))
    return np.ascontiguousarray(restored[: len(samples)], dtype=np.float32)


def write_wav(path: Path, samples: np.ndarray, sr: int = TARGET_SR) -> None:
    """Write mono samples as 16-bit PCM wav, creating parent folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, samples, sr, subtype="PCM_16")


def find_audio_files(folder: Path) -> list[Path]:
    """All wav/mp3 files under folder, recursively, in a stable order."""
    return sorted(
        p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS
    )
