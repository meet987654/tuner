"""Hinglish-and-numbers set: loader, checks, and the bench profile.

All sentences here are made up; audio is synthetic tones.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tests import audio_gen
from tests.test_bench import FakeAdapter
from tuner.adapters import ASRAdapter, create_adapter
from tuner.bench.config import BenchConfig, load_config
from tuner.bench.runner import run_bench
from tuner.gold.hinglish import (
    check_hinglish_numbers,
    load_hinglish_numbers,
    utterance_problems,
)
from tuner.gold.schema import Entity, EntityType, GoldUtterance, Tags
from tuner.jsonl import write_jsonl

CONFIG = Path(__file__).parents[1] / "configs" / "bench-hinglish.yaml"

ROWS: list[dict[str, Any]] = [
    {
        "text": "मुझे 2.5 lakh का loan चाहिए",
        "mix": "hi-en",
        "entities": [Entity(type=EntityType.amount, text="2.5 lakh", value="250000")],
    },
    {
        "text": "EMI 15 March को due है",
        "mix": "hi-en",
        "entities": [Entity(type=EntityType.date, text="15 March")],
    },
    {
        "text": "मेरा pin code 400001 है",
        "mix": "hi-en",
        "entities": [Entity(type=EntityType.pin, text="400001", value="400001")],
    },
    {
        "text": "पाँच सौ रुपये भेज दीजिए",
        "mix": "hi",
        "entities": [Entity(type=EntityType.amount, text="पाँच सौ रुपये", value="500")],
    },
]


@pytest.fixture(autouse=True)
def reset_calls() -> None:
    FakeAdapter.calls = {}


def utterance(i: int, row: dict[str, Any], **changes: Any) -> GoldUtterance:
    data: dict[str, Any] = {
        "id": f"h{i}",
        "audio_path": f"audio/h{i}.wav",
        "reference_text": row["text"],
        "tags": Tags(language_mix=row["mix"], audio_quality="good", entities=row["entities"]),
        "status": "corrected",
    }
    data.update(changes)
    return GoldUtterance.model_validate(data)


@pytest.fixture
def hinglish_gold(tmp_path: Path) -> Path:
    gold_dir = tmp_path / "hinglish" / "gold"
    for i in range(len(ROWS)):
        audio_gen.write(gold_dir / "audio" / f"h{i}.wav", audio_gen.tone(2.0 + i, 16000), 16000)
    path = gold_dir / "gold.jsonl"
    write_jsonl(path, [utterance(i, row) for i, row in enumerate(ROWS)])
    return path


def test_valid_set_loads_with_a_summary(hinglish_gold: Path) -> None:
    utterances, summary = load_hinglish_numbers(hinglish_gold)
    assert len(utterances) == 4
    assert summary.language_mix == {"hi-en": 3, "hi": 1}
    assert summary.entities == {"amount": 2, "date": 1, "pin": 1}
    assert summary.line() == (
        "hinglish-numbers set: 4 utterances (1 hi, 3 hi-en); entities: amount 2, date 1, pin 1"
    )


def test_each_rule_is_reported() -> None:
    row = ROWS[0]
    assert utterance_problems(utterance(0, row)) == []
    assert utterance_problems(utterance(0, row, status="draft")) == [
        'h0: status is not "corrected"'
    ]
    other = utterance(0, row, tags=Tags(language_mix="other", entities=row["entities"]))
    assert utterance_problems(other) == ["h0: language_mix is 'other', not hi-en, hi or en"]
    untagged = Tags(language_mix="hi-en", entities=[])
    assert utterance_problems(utterance(0, row, tags=untagged)) == [
        "h0: no amount, date, phone, pin, id or name entity"
    ]
    for value in (None, "2.5 lakh", "२५००००"):  # missing, not digits, non-ASCII digits
        bad = Tags(
            language_mix="hi-en",
            entities=[Entity(type=EntityType.amount, text="2.5 lakh", value=value)],
        )
        assert utterance_problems(utterance(0, row, tags=bad)) == [
            "h0: amount entity '2.5 lakh' needs a digits-only value"
        ]


def test_a_clip_with_only_names_fits() -> None:
    names = Tags(language_mix="hi-en", entities=[Entity(type=EntityType.name, text="loan")])
    assert utterance_problems(utterance(0, ROWS[0], tags=names)) == []


def test_dates_and_ids_need_no_value() -> None:
    assert utterance_problems(utterance(1, ROWS[1])) == []
    ticket = Tags(language_mix="en", entities=[Entity(type=EntityType.id, text="due")])
    assert utterance_problems(utterance(1, ROWS[1], tags=ticket)) == []


def test_set_needs_some_code_mixing() -> None:
    hindi_only = [utterance(3, ROWS[3])]
    with pytest.raises(ValueError, match='no utterance has language_mix "hi-en"'):
        check_hinglish_numbers(hindi_only)


def test_all_problems_listed_and_capped() -> None:
    drafts = [utterance(i, ROWS[i % 4], id=f"d{i}", status="draft") for i in range(25)]
    with pytest.raises(ValueError) as e:
        check_hinglish_numbers(drafts)
    message = str(e.value)
    assert "(25 problems)" in message
    assert "d0: status" in message and "... and 5 more" in message


def test_missing_audio_is_an_error(hinglish_gold: Path) -> None:
    (hinglish_gold.parent / "audio" / "h2.wav").unlink()
    with pytest.raises(ValueError, match="audio missing for h2"):
        load_hinglish_numbers(hinglish_gold)


def _config(tmp_path: Path, gold: Path, profile: str) -> BenchConfig:
    outputs = {f"h{i}": row["text"] for i, row in enumerate(ROWS)}
    return BenchConfig.model_validate(
        {
            "name": "hn",
            "gold": gold,
            "gold_profile": profile,
            "out_dir": tmp_path / "runs",
            "cache": tmp_path / "cache.sqlite",
            "resamples": 100,
            "systems": [{"name": "perfect", "adapter": "fake", "options": {"outputs": outputs}}],
        }
    )


def _fake(kind: str, name: str, **options: Any) -> ASRAdapter:
    return FakeAdapter(name, **options)


def test_bench_checks_the_set_and_records_the_profile(tmp_path: Path, hinglish_gold: Path) -> None:
    lines: list[str] = []
    out = run_bench(
        _config(tmp_path, hinglish_gold, "hinglish-numbers"), log=lines.append, factory=_fake
    )
    assert lines[0].startswith("hinglish-numbers set: 4 utterances")
    run = json.loads((out / "run.json").read_text("utf-8"))
    assert run["gold_profile"] == "hinglish-numbers"
    scores = json.loads((out / "scores.json").read_text("utf-8"))
    assert scores["systems"][0]["name"] == "perfect"


def test_bench_refuses_an_unfit_set_before_any_system_runs(
    tmp_path: Path, hinglish_gold: Path
) -> None:
    rows = [utterance(i, row, status="draft") for i, row in enumerate(ROWS)]
    write_jsonl(hinglish_gold, rows)
    config = _config(tmp_path, hinglish_gold, "hinglish-numbers")
    with pytest.raises(ValueError, match="not a valid hinglish-numbers set"):
        run_bench(config, log=lambda _: None, factory=_fake)
    assert FakeAdapter.calls == {}
    assert not (tmp_path / "runs").exists()
    # The default profile runs the same set without the checks.
    run_bench(_config(tmp_path, hinglish_gold, "any"), log=lambda _: None, factory=_fake)


def test_shipped_hinglish_config_is_valid() -> None:
    config = load_config(CONFIG)
    assert config.gold_profile == "hinglish-numbers"
    assert config.condition == "clean"
    assert config.gold == Path("data/hinglish/gold/gold.jsonl")  # gitignored, never shipped
    for system in config.systems:
        create_adapter(system.adapter, system.name, **system.options)
    modes = {s.options.get("mode") for s in config.systems if s.adapter == "sarvam"}
    assert modes == {"transcribe", "codemix"}
