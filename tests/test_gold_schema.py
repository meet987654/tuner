from pathlib import Path

import pytest
from pydantic import ValidationError

from tuner.gold.schema import (
    AudioQuality,
    Entity,
    EntityType,
    GoldUtterance,
    LanguageMix,
    Tags,
)
from tuner.jsonl import read_jsonl, write_jsonl


def make(**overrides: object) -> GoldUtterance:
    fields: dict[str, object] = {
        "id": "call1_0001",
        "audio_path": "../audio/call1_0001.wav",
        "reference_text": "mujhe 2.5 lakh ka loan chahiye, pin 400001",
        "tags": {
            "language_mix": "hi-en",
            "audio_quality": "fair",
            "entities": [
                {"type": "amount", "text": "2.5 lakh", "value": "250000"},
                {"type": "pin", "text": "400001"},
            ],
        },
    }
    fields.update(overrides)
    return GoldUtterance.model_validate(fields)


def test_valid_utterance_parses_with_defaults() -> None:
    u = make()
    assert u.status == "draft"
    assert u.tags.language_mix is LanguageMix.hi_en
    assert u.tags.entities[0] == Entity(type=EntityType.amount, text="2.5 lakh", value="250000")


def test_minimal_utterance_has_unknown_tags() -> None:
    u = GoldUtterance(id="x", audio_path="x.wav")
    assert u.reference_text == ""
    assert u.tags == Tags()
    assert u.tags.audio_quality is AudioQuality.unknown


def test_round_trip_jsonl_keeps_devanagari(tmp_path: Path) -> None:
    items = [make(), make(id="call1_0002", reference_text="मेरा पिन 400001 है", tags={})]
    path = tmp_path / "gold.jsonl"
    write_jsonl(path, items)
    assert "मेरा" in path.read_text(encoding="utf-8")
    assert read_jsonl(path, GoldUtterance) == items


@pytest.mark.parametrize(
    "overrides",
    [
        {"tags": {"language_mix": "tamil"}},
        {"tags": {"audio_quality": "great"}},
        {"tags": {"entities": [{"type": "email", "text": "x"}]}},
        {"tags": {"entities": [{"type": "amount", "text": "5 crore"}]}},
        {"status": "done"},
        {"status": "corrected", "reference_text": " "},
        {"id": ""},
        {"speaker": "agent"},
    ],
)
def test_invalid_utterances_are_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        make(**overrides)


def test_read_jsonl_reports_line_number(tmp_path: Path) -> None:
    path = tmp_path / "gold.jsonl"
    path.write_text(make().model_dump_json() + "\n" + '{"id": "bad"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="gold.jsonl:2"):
        read_jsonl(path, GoldUtterance)
