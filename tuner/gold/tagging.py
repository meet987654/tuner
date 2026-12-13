"""First-guess tags for new gold utterances. Humans correct them afterwards.

Both guesses are deliberately simple and say "unknown" rather than guess wrong.
"""

import re

from tuner.gold.schema import AudioQuality, LanguageMix

DEVANAGARI_RE = re.compile(r"[ऀ-ॿ]")
LATIN_RE = re.compile(r"[A-Za-z]")
PLACEHOLDER_RE = re.compile(r"\[[A-Z]+\]")  # redaction tokens like [PHONE]

GOOD_SNR_DB = 25.0
FAIR_SNR_DB = 12.0
NARROWBAND_MAX_HZ = 8_000


def guess_language_mix(text: str | None) -> LanguageMix:
    """From the script alone: Devanagari only is "hi", both scripts is "hi-en".

    Roman-script text could be English or romanised Hindi, so it stays "unknown".
    """
    if not text:
        return LanguageMix.unknown
    text = PLACEHOLDER_RE.sub(" ", text)
    has_devanagari = bool(DEVANAGARI_RE.search(text))
    has_latin = bool(LATIN_RE.search(text))
    if has_devanagari and has_latin:
        return LanguageMix.hi_en
    if has_devanagari:
        return LanguageMix.hi
    return LanguageMix.unknown


def guess_audio_quality(
    snr_db: float, source_sample_rate: int, telephony: bool = False
) -> AudioQuality:
    """From the SNR estimate; 8 kHz phone audio (real or simulated) is capped at "fair"."""
    if snr_db >= GOOD_SNR_DB:
        quality = AudioQuality.good
    elif snr_db >= FAIR_SNR_DB:
        quality = AudioQuality.fair
    else:
        quality = AudioQuality.poor
    narrowband = telephony or source_sample_rate <= NARROWBAND_MAX_HZ
    if quality is AudioQuality.good and narrowband:
        return AudioQuality.fair
    return quality
