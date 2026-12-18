import json
from pathlib import Path

import jiwer
import numpy as np
import pytest

from tuner.gold.schema import Entity, EntityType
from tuner.score import (
    Counts,
    char_counts,
    corpus_rate,
    entity_hits,
    paired_bootstrap,
    score_utterance,
    spacing_only,
    word_counts,
)

FIXTURE = Path(__file__).parent / "fixtures" / "score_pairs.jsonl"
PAIRS = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]
REFS = [p["reference"] for p in PAIRS]
HYPS = [p["hypothesis"] for p in PAIRS]


def test_corpus_wer_matches_jiwer() -> None:
    counts = [word_counts(r, h) for r, h in zip(REFS, HYPS, strict=True)]
    assert corpus_rate(counts) == pytest.approx(jiwer.wer(REFS, HYPS))


def test_corpus_cer_matches_jiwer() -> None:
    counts = [char_counts(r, h) for r, h in zip(REFS, HYPS, strict=True)]
    assert corpus_rate(counts) == pytest.approx(jiwer.cer(REFS, HYPS))


@pytest.mark.parametrize(("ref", "hyp"), list(zip(REFS, HYPS, strict=True)))
def test_utterance_wer_matches_jiwer(ref: str, hyp: str) -> None:
    assert word_counts(ref, hyp).rate == pytest.approx(jiwer.wer(ref, hyp))
    assert char_counts(ref, hyp).rate == pytest.approx(jiwer.cer(ref, hyp))


def test_counts_breakdown() -> None:
    c = word_counts("a b c", "a x c d")
    assert (c.substitutions, c.deletions, c.insertions, c.ref_len) == (1, 0, 1, 3)
    assert c.errors == 2


def test_empty_sides() -> None:
    assert word_counts("a b c", "") == Counts(0, 3, 0, 3)
    assert word_counts("", "a b") == Counts(0, 0, 2, 0)
    assert word_counts("", "").rate == 0.0
    assert word_counts("", "a").rate == float("inf")
    assert np.isnan(corpus_rate([word_counts("", "")]))


def test_normalized_wer_forgives_format_differences() -> None:
    s = score_utterance("मुझे ढाई लाख रुपये चाहिए", "मुझे ₹2,50,000 चाहिए")
    assert s.wer_raw.errors > 0
    assert s.wer_norm.errors == 0
    assert s.cer_norm.errors == 0


def test_normalized_wer_on_fixture_is_lower_than_raw() -> None:
    scores = [score_utterance(r, h) for r, h in zip(REFS, HYPS, strict=True)]
    raw = corpus_rate([s.wer_raw for s in scores])
    norm = corpus_rate([s.wer_norm for s in scores])
    assert norm < raw
    # real word errors survive normalization: deletion of "बहुत", "morning" inserted,
    # and the "मेज पर" / "में जपर" split
    assert norm > 0


def test_spacing_only_differences() -> None:
    ref = "लालबहादुर शास्त्री भी थे"
    assert spacing_only(ref, "लाल बहादुर शास्त्री भी थे।")  # punctuation is normalized away
    assert spacing_only("लाल बहादुर", "लालबहादुर")
    assert not spacing_only(ref, ref)  # no difference at all
    assert not spacing_only(ref, "लाल बहादुर शास्त्री भी है")  # a wrong word as well
    assert not spacing_only(ref, "")


def test_entity_hits_use_value_and_normalization() -> None:
    amount = Entity(type=EntityType.amount, text="2.5 lakh", value="250000")
    phone = Entity(type=EntityType.phone, text="98765 43210")
    pin = Entity(type=EntityType.pin, text="400001")
    entities = [amount, phone, pin]
    assert entity_hits(entities, "ढाई लाख, नंबर +91 9876543210, पिन 400 001") == (3, 3)
    assert entity_hits(entities, "दो लाख, नंबर 9876543211, पिन 400001") == (1, 3)
    assert entity_hits([], "anything") == (0, 0)


def test_entity_must_match_whole_words() -> None:
    pin = Entity(type=EntityType.pin, text="400001")
    assert entity_hits([pin], "4000011") == (0, 1)


ERRORS = {"a": [1, 0, 2, 0, 1, 3, 0, 0, 1, 0], "b": [2, 1, 2, 1, 1, 3, 1, 0, 2, 1]}
LENGTHS = [5, 4, 6, 3, 5, 8, 4, 2, 5, 3]


def test_bootstrap_is_reproducible_with_a_seed() -> None:
    first = paired_bootstrap(ERRORS, LENGTHS, resamples=5000, seed=7)
    again = paired_bootstrap(ERRORS, LENGTHS, resamples=5000, seed=7)
    other = paired_bootstrap(ERRORS, LENGTHS, resamples=5000, seed=8)
    assert first == again
    assert first.systems["a"] != other.systems["a"]


def test_bootstrap_interval_contains_the_estimate() -> None:
    result = paired_bootstrap(ERRORS, LENGTHS)
    assert result.resamples == 5000
    for name, errors in ERRORS.items():
        ci = result.systems[name]
        assert ci.estimate == pytest.approx(sum(errors) / sum(LENGTHS))
        assert ci.low <= ci.estimate <= ci.high


def test_paired_difference_favours_the_better_system() -> None:
    result = paired_bootstrap(ERRORS, LENGTHS)
    (pair,) = result.pairs
    assert (pair.a, pair.b) == ("a", "b")
    assert pair.diff.estimate < 0
    assert pair.diff.high < 0  # "a" never makes more errors than "b"
    assert pair.a_better_share > 0.95


def test_bootstrap_rejects_mismatched_lengths() -> None:
    with pytest.raises(ValueError, match="expected 10"):
        paired_bootstrap({"a": [1, 2]}, LENGTHS)


def test_bootstrap_with_no_reference_words() -> None:
    result = paired_bootstrap({"a": [0, 0]}, [0, 0], resamples=10)
    assert np.isnan(result.systems["a"].estimate)
