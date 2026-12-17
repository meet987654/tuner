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


MULAW_BIAS = 0x84
MULAW_CLIP = 8159  # largest 14-bit magnitude before the bias is added
_MULAW_SEG_END = np.array([0x3F, 0x7F, 0xFF, 0x1FF, 0x3FF, 0x7FF, 0xFFF, 0x1FFF])


def mulaw_encode(pcm16: np.ndarray) -> np.ndarray:
    """G.711 mu-law encode 16-bit linear PCM to 8-bit codes (ITU-T G.711, Sun g711.c)."""
    pcm = np.asarray(pcm16, dtype=np.int32) >> 2  # 16-bit to 14-bit, arithmetic shift
    negative = pcm < 0
    magnitude = np.minimum(np.where(negative, -pcm, pcm), MULAW_CLIP) + (MULAW_BIAS >> 2)
    segment = np.searchsorted(_MULAW_SEG_END, magnitude)  # first end >= magnitude; 0..8
    code = (segment << 4) | ((magnitude >> (segment + 1)) & 0xF)
    code = np.where(segment >= 8, 0x7F, code)  # past the last segment: full scale
    mask = np.where(negative, 0x7F, 0xFF)
    return (code ^ mask).astype(np.uint8)


def mulaw_decode(codes: np.ndarray) -> np.ndarray:
    """G.711 mu-law decode 8-bit codes to 16-bit linear PCM (as int16)."""
    u = ~np.asarray(codes, dtype=np.uint8).astype(np.int32) & 0xFF
    t = (((u & 0x0F) << 3) + MULAW_BIAS) << ((u & 0x70) >> 4)
    return np.where(u & 0x80, MULAW_BIAS - t, t - MULAW_BIAS).astype(np.int16)


def g711_mulaw(samples: np.ndarray) -> np.ndarray:
    """Float samples in [-1, 1] through a G.711 mu-law encode and decode (8 bits a sample)."""
    pcm = np.clip(np.round(np.asarray(samples, dtype=np.float64) * 32767), -32768, 32767)
    return (mulaw_decode(mulaw_encode(pcm.astype(np.int16))) / 32768).astype(np.float32)


def simulate_telephony(
    samples: np.ndarray, sr: int = TARGET_SR, codec: str | None = None
) -> np.ndarray:
    """Resample to 8 kHz and back, dropping everything above 4 kHz like a phone line.

    With codec="g711-mulaw", the 8 kHz signal also goes through a G.711 mu-law encode and
    decode, as on a PSTN or SIP leg, before it is resampled back.
    """
    narrow = soxr.resample(samples, sr, TELEPHONY_SR)
    if codec == "g711-mulaw":
        narrow = g711_mulaw(narrow)
    elif codec is not None:
        raise ValueError(f"unknown codec: {codec}")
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
