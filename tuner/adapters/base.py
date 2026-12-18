"""The interface every speech-to-text system implements.

One adapter class per vendor or model, in its own file. An adapter takes an audio file and
returns the text, how long the call took, and an estimated cost. Hosted adapters read
their keys from environment variables only.
"""

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar

import soundfile as sf


class AdapterError(RuntimeError):
    """A system failed to transcribe a file (bad response, HTTP error, model error)."""


class OutOfCreditsError(AdapterError):
    """The vendor account has no credit left (HTTP 402). The bench stops on this one."""


@dataclass(frozen=True)
class Price:
    """List price per audio minute, where it came from, and when it was checked."""

    usd_per_minute: float
    source: str
    checked: str  # ISO date


@dataclass(frozen=True)
class Transcription:
    text: str
    latency_s: float
    cost_usd: float | None  # None for self-hosted systems


class ASRAdapter(ABC):
    """Base class. Subclasses set `kind`, implement `_transcribe` and `version`."""

    kind: ClassVar[str]
    price: ClassVar[Price | None] = None

    def __init__(self, name: str, **options: Any) -> None:
        self.name = name
        self.options = options

    def missing(self) -> str | None:
        """Why this system can't run here (e.g. no API key), or None if it can."""
        return None

    @abstractmethod
    def version(self) -> str:
        """Model and version string recorded in every report."""

    def revision(self) -> str | None:
        """Exact model revision (e.g. a repository commit), if the adapter pins one.

        Recorded in run.json. Adapters that return one also put it in `version()`, so
        cached results from another revision never count as hits.
        """
        return None

    @abstractmethod
    def _transcribe(self, audio_path: Path) -> str:
        """Return the transcript text for one file."""

    def retry_overhead_s(self) -> float:
        """Seconds the last call spent on failed attempts and waits between them."""
        return 0.0

    def close(self) -> None:
        """Free any loaded model. The bench calls this before the next system loads."""
        return None

    def transcribe(self, audio_path: Path) -> Transcription:
        start = time.perf_counter()
        text = self._transcribe(audio_path)
        latency = time.perf_counter() - start - self.retry_overhead_s()
        return Transcription(text=text.strip(), latency_s=latency, cost_usd=self.cost(audio_path))

    def cost(self, audio_path: Path) -> float | None:
        if self.price is None:
            return None
        return sf.info(audio_path).duration / 60 * self.price.usd_per_minute
