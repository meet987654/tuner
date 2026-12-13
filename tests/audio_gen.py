"""Generate tiny synthetic test audio in code, so no audio files are committed.

A "burst" is a sine tone standing in for speech; gaps are low-level noise.
"""

from pathlib import Path

import numpy as np
import soundfile as sf

TONE_AMPLITUDE = 0.3
NOISE_AMPLITUDE = 0.001


def tone(seconds: float, sr: int, freq: float = 220.0) -> np.ndarray:
    t = np.arange(int(round(seconds * sr))) / sr
    return (TONE_AMPLITUDE * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def noise(seconds: float, sr: int, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(round(seconds * sr))
    return (NOISE_AMPLITUDE * rng.standard_normal(n)).astype(np.float32)


def pattern(spec: list[tuple[str, float]], sr: int) -> np.ndarray:
    """Build audio from [("tone", 3.0), ("gap", 1.0), ...]."""
    parts = [
        tone(sec, sr) if kind == "tone" else noise(sec, sr, seed=i)
        for i, (kind, sec) in enumerate(spec)
    ]
    return np.concatenate(parts)


def write(
    path: Path, samples: np.ndarray, sr: int, channels: int = 1, fmt: str | None = None
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.stack([samples] * channels, axis=1) if channels > 1 else samples
    sf.write(path, data, sr, format=fmt)
    return path
