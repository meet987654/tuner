"""Gold-set format: human-checked reference transcripts with tags. See docs/gold-format.md."""

from enum import StrEnum
from typing import Any, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)

GOLD_NAME = "gold.jsonl"


class LanguageMix(StrEnum):
    hi = "hi"  # Hindi only
    en = "en"  # English only
    hi_en = "hi-en"  # Hindi-English code-mixed (Hinglish)
    other = "other"  # another language or mix
    unknown = "unknown"  # not yet tagged


class AudioQuality(StrEnum):
    good = "good"
    fair = "fair"
    poor = "poor"
    unknown = "unknown"


class EntityType(StrEnum):
    amount = "amount"
    phone = "phone"
    pin = "pin"
    date = "date"
    name = "name"
    id = "id"


class Entity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: EntityType
    text: str = Field(min_length=1, description="Exactly as written in reference_text.")
    value: str | None = Field(
        default=None, description='Optional canonical form, e.g. "250000" for "2.5 lakh".'
    )


class Tags(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language_mix: LanguageMix = LanguageMix.unknown
    audio_quality: AudioQuality = AudioQuality.unknown
    entities: list[Entity] = Field(default_factory=list)
    labels: list[str] = Field(
        default_factory=list, description='Flags from ingest, e.g. "short" (under 2 s).'
    )
    speaker: str | None = Field(default=None, description="Who is talking, if known.")

    @model_serializer(mode="wrap")
    def _omit_unset_speaker(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        data = handler(self)
        if data.get("speaker") is None:
            data.pop("speaker", None)
        return data


class GoldUtterance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    audio_path: str = Field(min_length=1, description="Relative to the gold.jsonl folder.")
    reference_text: str = ""
    tags: Tags = Field(default_factory=Tags)
    status: Literal["draft", "corrected"] = "draft"
    original_text: str | None = Field(
        default=None, description="reference_text before the first save in `tuner gold serve`."
    )
    corrected_at: AwareDatetime | None = Field(
        default=None, description="UTC time of the last save in `tuner gold serve`."
    )

    @model_serializer(mode="wrap")
    def _omit_unset_history(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """Leave the two history fields out until a correction sets them."""
        data = handler(self)
        for name in ("original_text", "corrected_at"):
            if data.get(name) is None:
                data.pop(name, None)
        return data

    @model_validator(mode="after")
    def _check(self) -> "GoldUtterance":
        for entity in self.tags.entities:
            if entity.text not in self.reference_text:
                raise ValueError(f"entity {entity.text!r} is not in reference_text")
        if self.status == "corrected" and not self.reference_text.strip():
            raise ValueError("a corrected utterance needs a reference_text")
        return self
