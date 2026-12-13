"""Find speech and cut it into 2-20 s utterances.

Silero VAD is used when installed (`pip install tuner-asr[vad]`); otherwise a simple
energy-based detector. Both return speech regions in seconds, and `to_utterances` turns
regions into utterances of the allowed length.
"""

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal

import numpy as np

VadMethod = Literal["auto", "silero", "energy"]

FRAME_S = 0.03
MIN_DB = -100.0
ABSOLUTE_GATE_DB = -50.0


@dataclass(frozen=True)
class Region:
    start: float
    end: float

    @property
    def duration(self) -> float:
        return self.end - self.start


def frame_db(audio: np.ndarray, sr: int, frame_s: float = FRAME_S) -> np.ndarray:
    """RMS level in dBFS of consecutive non-overlapping frames."""
    n = int(sr * frame_s)
    count = len(audio) // n
    if count == 0:
        return np.array([], dtype=np.float64)
    frames = audio[: count * n].reshape(count, n).astype(np.float64)
    rms = np.sqrt(np.mean(frames**2, axis=1))
    return 20 * np.log10(np.maximum(rms, 10 ** (MIN_DB / 20)))


def energy_regions(
    audio: np.ndarray,
    sr: int,
    min_silence_s: float = 0.3,
    min_speech_s: float = 0.25,
    pad_s: float = 0.1,
) -> list[Region]:
    """Speech regions by frame energy against an adaptive threshold.

    The threshold sits above the noise floor (10th percentile level) but never above
    3 dB below the peak, so a recording with no pauses still counts as speech. Frames
    quieter than -50 dBFS are never speech.
    """
    db = frame_db(audio, sr)
    if db.size == 0:
        return []
    floor, peak = float(np.percentile(db, 10)), float(db.max())
    threshold = max(min(floor + max(6.0, 0.25 * (peak - floor)), peak - 3.0), ABSOLUTE_GATE_DB)
    speech = db > threshold

    runs: list[list[int]] = []  # [first_frame, end_frame)
    for i, is_speech in enumerate(speech):
        if not is_speech:
            continue
        if runs and i - runs[-1][1] < min_silence_s / FRAME_S:
            runs[-1][1] = i + 1
        else:
            runs.append([i, i + 1])

    duration = len(audio) / sr
    regions: list[Region] = []
    for first, end in runs:
        if (end - first) * FRAME_S < min_speech_s:
            continue
        start_s = max(0.0, first * FRAME_S - pad_s)
        end_s = min(duration, end * FRAME_S + pad_s)
        if regions and start_s <= regions[-1].end:
            regions[-1] = Region(regions[-1].start, end_s)
        else:
            regions.append(Region(start_s, end_s))
    return regions


@lru_cache(maxsize=1)
def _silero_model() -> Any:
    from silero_vad import load_silero_vad

    return load_silero_vad()


def silero_regions(audio: np.ndarray, sr: int) -> list[Region]:
    """Speech regions from Silero VAD. Raises ImportError if silero-vad is missing."""
    import torch
    from silero_vad import get_speech_timestamps

    stamps = get_speech_timestamps(torch.from_numpy(audio), _silero_model(), sampling_rate=sr)
    return [Region(s["start"] / sr, s["end"] / sr) for s in stamps]


def silero_available() -> bool:
    try:
        import silero_vad  # noqa: F401
        import torch  # noqa: F401
    except ImportError:
        return False
    return True


def speech_regions(
    audio: np.ndarray, sr: int, method: VadMethod = "auto"
) -> tuple[list[Region], Literal["silero", "energy"]]:
    """Speech regions plus the method actually used. "auto" prefers Silero."""
    if method == "silero" or (method == "auto" and silero_available()):
        if not silero_available():
            raise ImportError("Silero VAD is not installed: pip install 'tuner-asr[vad]'")
        return silero_regions(audio, sr), "silero"
    return energy_regions(audio, sr), "energy"


def _split_long(region: Region, max_s: float) -> list[Region]:
    pieces = math.ceil(region.duration / max_s - 1e-9)
    if pieces <= 1:
        return [region]
    step = region.duration / pieces
    return [Region(region.start + i * step, region.start + (i + 1) * step) for i in range(pieces)]


def to_utterances(
    regions: list[Region],
    min_s: float = 2.0,
    max_s: float = 20.0,
    join_gap_s: float = 0.5,
    short_join_gap_s: float = 1.5,
) -> list[Region]:
    """Merge and split speech regions into utterances between min_s and max_s.

    Neighbours merge when the result fits in max_s and either the pause between them is
    short (< join_gap_s), or one side is too short to stand alone and the pause is at most
    short_join_gap_s. Regions longer than max_s are cut into equal pieces. Anything still
    shorter than min_s is dropped.
    """
    merged: list[Region] = []
    for region in regions:
        for piece in _split_long(region, max_s):
            if merged:
                current = merged[-1]
                gap = piece.start - current.end
                too_short = current.duration < min_s or piece.duration < min_s
                fits = piece.end - current.start <= max_s
                if fits and (gap < join_gap_s or (too_short and gap <= short_join_gap_s)):
                    merged[-1] = Region(current.start, piece.end)
                    continue
            merged.append(piece)
    return [r for r in merged if r.duration >= min_s - 1e-9]
