"""Bench configuration, read from YAML. See configs/bench.yaml for an example."""

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

Condition = Literal["clean", "telephony", "telephony-g711"]
GoldProfile = Literal["any", "hinglish-numbers"]
CONDITION_LABELS: dict[str, str] = {
    "clean": "clean (audio as in the gold set)",
    "telephony": (
        "telephony: each clip resampled to 8 kHz mono and back to 16 kHz before "
        "transcription, so nothing above 4 kHz reaches the model (no codec or line noise)"
    ),
    "telephony-g711": (
        "telephony with G.711 mu-law: each clip resampled to 8 kHz mono, encoded and decoded "
        "with the G.711 mu-law codec (8 bits a sample), then resampled back to 16 kHz "
        "(no packet loss or line noise)"
    ),
}


class SystemConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, description="Name shown in reports and used as cache key.")
    adapter: str = Field(description="Adapter kind, e.g. faster_whisper, deepgram.")
    options: dict[str, Any] = Field(default_factory=dict)


class BenchConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, description="Run name; results go to <out_dir>/<name>/.")
    gold: Path = Field(description="gold.jsonl with the utterances and reference text.")
    out_dir: Path = Path("runs")
    cache: Path = Path("data/cache/asr_cache.sqlite")
    dataset: str = ""
    reference_label: str = "reference transcripts"
    notes: list[str] = Field(default_factory=list, description="Limits printed in the report.")
    resamples: int = Field(default=5000, ge=100)
    seed: int = 0
    worst_n: int = Field(default=20, ge=0)
    condition: Condition = Field(
        default="clean",
        description='"telephony" band-limits each clip to 8 kHz first; "telephony-g711" '
        "also passes it through the G.711 mu-law codec.",
    )
    gold_profile: GoldProfile = Field(
        default="any",
        description='"hinglish-numbers" checks the gold set first (tuner/gold/hinglish.py).',
    )
    systems: list[SystemConfig]

    @field_validator("systems")
    @classmethod
    def _unique_names(cls, systems: list[SystemConfig]) -> list[SystemConfig]:
        names = [s.name for s in systems]
        duplicates = sorted({n for n in names if names.count(n) > 1})
        if duplicates:
            raise ValueError(f"duplicate system names: {duplicates}")
        return systems


def load_config(path: Path) -> BenchConfig:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return BenchConfig.model_validate(data)
