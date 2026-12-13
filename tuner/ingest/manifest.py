"""manifest.jsonl: one line per utterance written by `tuner ingest`."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MANIFEST_NAME = "manifest.jsonl"


class ManifestEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Unique utterance id: source path plus a 4-digit index.")
    path: str = Field(description="Utterance wav, relative to the manifest's folder.")
    duration: float = Field(gt=0, description="Seconds.")
    source_file: str = Field(description="Original recording, relative to the input folder.")
    start: float = Field(ge=0, description="Start time in the source recording, seconds.")
    end: float = Field(gt=0, description="End time in the source recording, seconds.")
    source_sample_rate: int = Field(gt=0, description="Sample rate of the original file.")
    snr_db: float = Field(description="Rough signal-to-noise estimate, 0-60 dB.")
    vad: Literal["silero", "energy", "none"] = Field(
        description='How it was segmented; "none" means the whole file was kept.'
    )
    text: str | None = Field(
        default=None, description="Transcript, if one was provided and could be aligned."
    )
    tags: list[str] = Field(
        default_factory=list, description='Flags set at ingest: "short" (under 2 s), "telephony".'
    )
