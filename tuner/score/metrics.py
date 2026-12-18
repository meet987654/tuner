"""Per-utterance error counts for WER and CER, raw and normalized, via jiwer.

Counts are kept per utterance (errors and reference length) so corpus rates and
bootstrap confidence intervals can be computed from them: corpus WER is the sum of
errors over the sum of reference words, as jiwer computes it for a list of pairs.

- raw: the text as written, only whitespace tidied. Case and punctuation count.
- normalized: both sides through tuner.normalize first.

CER counts Unicode code points, so a Devanagari vowel sign is one character. Spaces
between words count as characters too, as in jiwer.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import jiwer

from tuner.normalize import normalize


@dataclass(frozen=True)
class Counts:
    substitutions: int
    deletions: int
    insertions: int
    ref_len: int

    @property
    def errors(self) -> int:
        return self.substitutions + self.deletions + self.insertions

    @property
    def rate(self) -> float:
        """Error rate for this one item; insertions against an empty reference give inf."""
        if self.ref_len == 0:
            return 0.0 if self.errors == 0 else float("inf")
        return self.errors / self.ref_len


def _tidy(text: str) -> str:
    return " ".join(text.split())


def word_counts(reference: str, hypothesis: str) -> Counts:
    out = jiwer.process_words(_tidy(reference), _tidy(hypothesis))
    ref_len = out.hits + out.substitutions + out.deletions
    return Counts(out.substitutions, out.deletions, out.insertions, ref_len)


def char_counts(reference: str, hypothesis: str) -> Counts:
    out = jiwer.process_characters(_tidy(reference), _tidy(hypothesis))
    ref_len = out.hits + out.substitutions + out.deletions
    return Counts(out.substitutions, out.deletions, out.insertions, ref_len)


def spacing_only(reference: str, hypothesis: str) -> bool:
    """The normalized texts differ, but only in where the spaces are.

    "लालबहादुर" against "लाल बहादुर" is one name written two ways, yet WER counts two errors.
    """
    ref, hyp = normalize(reference), normalize(hypothesis)
    return ref != hyp and "".join(ref.split()) == "".join(hyp.split())


def corpus_rate(counts: Sequence[Counts]) -> float:
    """Sum of errors over sum of reference lengths. NaN when there is no reference text."""
    total = sum(c.ref_len for c in counts)
    return sum(c.errors for c in counts) / total if total else float("nan")


@dataclass(frozen=True)
class UtteranceScore:
    """Raw and normalized word and character counts for one utterance."""

    wer_raw: Counts
    wer_norm: Counts
    cer_raw: Counts
    cer_norm: Counts


def score_utterance(reference: str, hypothesis: str) -> UtteranceScore:
    ref_n, hyp_n = normalize(reference), normalize(hypothesis)
    return UtteranceScore(
        wer_raw=word_counts(reference, hypothesis),
        wer_norm=word_counts(ref_n, hyp_n),
        cer_raw=char_counts(reference, hypothesis),
        cer_norm=char_counts(ref_n, hyp_n),
    )
