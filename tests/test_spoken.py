import json
import re
from pathlib import Path
from typing import Any

import pytest

from tests import audio_gen
from tests.test_bench import FakeAdapter
from tuner.adapters.base import ASRAdapter
from tuner.bench.config import BenchConfig
from tuner.bench.runner import run_bench
from tuner.bench.spoken import accuracy
from tuner.gold.schema import Entity, EntityType, GoldUtterance, Tags
from tuner.jsonl import write_jsonl
from tuner.normalize import normalize
from tuner.report.compare import load_run
from tuner.report.render import render
from tuner.score.spellings import CONTEXT_STRICT, sound_alike_spellings, strict_spellings
from tuner.score.spoken import matches, tokens

AMOUNT = ("amount", "₹2,340", "2340")


def entity(kind: str, text: str, value: str | None) -> Entity:
    return Entity(type=EntityType(kind), text=text, value=value)


def both(tag: tuple[str, str, str | None], hypothesis: str) -> tuple[bool, bool]:
    e = entity(*tag)
    return matches(e, hypothesis, "strict"), matches(e, hypothesis, "sound_alike")


@pytest.mark.parametrize(
    "hypothesis",
    [
        "2340",
        "2,340",
        "do hazaar teen sau chalis",
        "teis sau chalis",
        "तेईस सौ चालीस",
        "टू थाउज़ेंड थ्री हंड्रेड फोर्टी",
        "total ₹2,340 diya",
    ],
)
def test_correct_spellings_of_an_amount(hypothesis: str) -> None:
    assert both(AMOUNT, hypothesis) == (True, True)


@pytest.mark.parametrize(
    ("value", "hypothesis"),
    [
        ("2340", "तेइस सो चालीस"),
        ("15000", "पंदरा हजार"),
        ("15000", "pandra hazaar"),
        ("499", "chaar so ninyanve"),
    ],
)
def test_misspellings_pass_only_as_sound_alike(value: str, hypothesis: str) -> None:
    assert both(("amount", value, value), hypothesis) == (False, True)


@pytest.mark.parametrize(
    ("value", "hypothesis"),
    [
        ("499", "chaar sau ninyanve"),
        ("499", "चार सौ निन्यानवे"),
        ("2300", "teis sau"),
        ("60000", "saath hazaar"),
    ],
)
def test_added_number_words(value: str, hypothesis: str) -> None:
    assert both(("amount", value, value), hypothesis) == (True, True)


def test_sava_and_saadhe() -> None:
    assert normalize("sava baarah sau") == "1225"
    assert normalize("saadhe baarah sau") == "1250"
    tag = ("amount", "₹1,250", "1250")
    assert both(tag, "sava baarah sau") == (False, False)
    assert both(tag, "saadhe baarah sau") == (True, True)


@pytest.mark.parametrize(
    "hypothesis",
    [
        "2341",
        "12340",
        "23400",
        "2340.5",
        "teis sau",
        "तेइस सो",
        "तेईस सौ पचास",
        "do hazaar teen sau chalis paanch",
        "5 2340",
    ],
)
def test_a_different_amount_never_passes(hypothesis: str) -> None:
    assert both(AMOUNT, hypothesis) == (False, False)


def test_an_unreadable_count_is_not_one() -> None:
    tag = ("amount", "ek lakh", "100000")
    assert both(tag, "ek lakh") == (True, True)
    assert both(tag, "xyz lakh") == (False, False)
    assert both(("amount", "hazaar", "1000"), "सिर्फ हजार") == (True, True)


def test_context_words_alone_are_not_numbers() -> None:
    assert both(("amount", "100", "100"), "so jao") == (False, False)
    assert both(("amount", "60", "60"), "mere saath") == (False, False)


@pytest.mark.parametrize(
    ("kind", "value", "right", "wrong"),
    [
        ("phone", "9876543210", "98765-43210", "98765 43211"),
        ("phone", "9876543210", "+91 98765 43210", "98765 4321"),
        ("phone", "9876543210", "nine eight seven six five four three two one zero", "98765432100"),
        ("phone", "9876543210", "098765 43210", "98765 43210 5"),
        ("pin", "123456", "123 456", "123457"),
        ("pin", "123456", "one two three four five six", "1234560"),
        ("id", "ABC12345", "ABC 12345", "ABC 12346"),
        ("id", "ABC12345", "abc-12345", "ABC 123455"),
        ("id", "ABC12345", "एबीसी 12345", "एबीटी 12345"),
        ("id", "ABC12345", "ए बी सी one two three four five", "X ABC12345"),
        ("id", "OD12345678", "ओडी 12345678", "OD1234567"),
        ("id", "TK-1234", "TK1234", "TK-1235"),
        ("id", "123456789012", "1234 5678 9012", "1234 5678 9013"),
    ],
)
def test_digit_strings_and_ids(kind: str, value: str, right: str, wrong: str) -> None:
    assert both((kind, value, value), right) == (True, True)
    assert both((kind, value, value), wrong) == (False, False)


@pytest.mark.parametrize(
    ("text", "right", "wrong"),
    [
        ("parso", "परसों", "कल"),
        ("kal", "कल", "परसों"),
        ("agle Monday", "अगले मंडे", "अगले संडे"),
        ("agle Monday", "अगले Monday", "Monday"),
        ("15 January", "पंद्रह जनवरी", "पंद्रह फरवरी"),
        ("9 June 2031", "9 जून twenty thirty one", "9 जून 2030"),
    ],
)
def test_dates_across_scripts(text: str, right: str, wrong: str) -> None:
    assert both(("date", text, None), right) == (True, True)
    assert both(("date", text, None), wrong) == (False, False)


@pytest.mark.parametrize(
    ("name", "right", "wrong"),
    [
        ("Rohan Mehta", "रोहन मेहता", "रोहित मेहता"),
        ("Surat", "सूरत", "सूरज"),
        ("Ahmedabad", "अहमदाबाद", "हैदराबाद"),
        ("Vadodara", "वडोदरा", "बड़ौदा"),
        ("Priya Sharma", "प्रिया शर्मा", "प्रिया वर्मा"),
    ],
)
def test_names_across_scripts(name: str, right: str, wrong: str) -> None:
    assert both(("name", name, None), right) == (True, True)
    assert both(("name", name, None), wrong) == (False, False)


def test_no_misspelling_is_another_number() -> None:
    sound = sound_alike_spellings()
    for variant, word in sound.items():
        assert variant not in strict_spellings(), variant
        assert normalize(variant) in (variant, normalize(word)), variant
    assert sound["सो"] == "सौ"
    assert sound["पंदरा"] == normalize_word("पंद्रह")
    assert not CONTEXT_STRICT & set(sound)


def normalize_word(word: str) -> str:
    from tuner.normalize.normalizer import fold_unicode

    return fold_unicode(word)


def test_docs_list_every_accepted_misspelling() -> None:
    doc = (Path(__file__).parents[1] / "docs" / "scoring.md").read_text("utf-8")
    table = doc.split("| Stands for | Accepted |")[1]
    listed = {
        (v.strip(), m[1])
        for m in re.finditer(r"^\| (\S+) \| (.+) \|$", table, re.MULTILINE)
        for v in m[2].split(",")
        if m[1] != "---"
    }
    assert listed == set(sound_alike_spellings().items())


def test_wilson_interval() -> None:
    assert accuracy(0, 0) is None
    all_right = accuracy(5, 5)
    assert all_right["estimate"] == all_right["high"] == 1.0
    assert all_right["low"] == pytest.approx(0.5655, abs=1e-3)


def test_bench_and_report_have_entity_scores_and_no_wer(tmp_path: Path) -> None:
    rows = [
        ("Rent ₹2,340 diya, Surat se", [entity(*AMOUNT), entity("name", "Surat", None)]),
        (
            "Code 123456 likho, kal",
            [entity("pin", "123456", "123456"), entity("date", "kal", None)],
        ),
    ]
    gold = tmp_path / "gold" / "gold.jsonl"
    clips = []
    for i, (text, entities) in enumerate(rows):
        audio_gen.write(gold.parent / f"h{i}.wav", audio_gen.tone(2.0 + i, 16000), 16000)
        clips.append(
            GoldUtterance(
                id=f"h{i}",
                audio_path=f"h{i}.wav",
                reference_text=text,
                tags=Tags(language_mix="hi-en", entities=entities),
                status="corrected",
            )
        )
    write_jsonl(gold, clips)
    outputs = {"h0": "बिल तेइस सो चालीस, सूरत से", "h1": "पिन 123457 कल"}
    config = BenchConfig.model_validate(
        {
            "name": "hn",
            "gold": gold,
            "gold_profile": "hinglish-numbers",
            "out_dir": tmp_path / "runs",
            "cache": tmp_path / "cache.sqlite",
            "resamples": 100,
            "systems": [{"name": "s", "adapter": "fake", "options": {"outputs": outputs}}],
        }
    )

    def fake(kind: str, name: str, **options: Any) -> ASRAdapter:
        return FakeAdapter(name, **options)

    out = run_bench(config, log=lambda _: None, factory=fake)

    text = (out / "scores.json").read_text("utf-8")
    assert "wer" not in text and "cer_" not in text
    system = json.loads(text)["systems"][0]
    assert (system["strict"]["main"]["hits"], system["strict"]["main"]["total"]) == (0, 2)
    assert system["sound_alike"]["main"]["hits"] == 1
    assert system["strict"]["names"]["hits"] == system["strict"]["dates"]["hits"] == 1
    assert "wer_norm" not in (out / "utterances.jsonl").read_text("utf-8")
    for fmt in ("md", "html"):
        report = render(out, fmt)
        assert "SOUND-ALIKE" in report and "WER norm" not in report
    with pytest.raises(ValueError, match="no WER"):
        load_run(out)


@pytest.mark.parametrize(
    ("value", "hypothesis"),
    [
        ("499", "four ninety nine"),
        ("499", "फोर नाइंटी नाइन"),
        ("499", "rupees four ninety-nine only"),
        ("299", "two ninety nine"),
        ("299", "टू नाइंटी नाइन"),
        ("1965", "nineteen sixty five"),
        ("1965", "नाइनटीन सिक्सटी फाइव"),
        ("2340", "twenty three forty"),
        ("2340", "ट्वेंटी थ्री फोर्टी"),
    ],
)
def test_price_style_amounts(value: str, hypothesis: str) -> None:
    assert both(("amount", value, value), hypothesis) == (True, True)


@pytest.mark.parametrize(
    ("value", "hypothesis"),
    [
        ("499", "four ninety eight"),
        ("499", "five ninety nine"),
        ("499", "forty nine nine"),
        ("499", "four, ninety nine"),
        ("499", "four aur ninety nine"),
        ("499", "one four ninety nine"),
        ("499", "5 four ninety nine"),
        ("499", "four ninety nine thousand"),
        ("299", "two ninety"),
        ("1965", "nineteen sixty"),
        ("1965", "nineteen fifty five"),
        ("2340", "twenty three fourteen"),
        ("2340", "twenty thirty forty"),
    ],
)  # fmt: skip
def test_price_style_wrong_numbers_fail(value: str, hypothesis: str) -> None:
    assert both(("amount", value, value), hypothesis) == (False, False)


def test_price_style_is_read_for_amounts_only() -> None:
    assert tokens("four ninety nine", "strict") == ["4", "99"]
    assert tokens("four ninety nine", "strict", price=True) == ["499"]
    # Digit strings join spoken groups as they always have, and nothing else.
    assert both(("pin", "1965", "1965"), "nineteen sixty five") == (True, True)
    assert both(("pin", "1965", "1965"), "nineteen sixty six") == (False, False)
