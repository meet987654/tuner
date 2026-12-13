"""Indian-aware normalizer: numbers, lakh/crore, phone numbers, PIN codes, dates, scripts."""

from tuner.normalize.normalizer import normalize, normalize_tokens

__all__ = ["normalize", "normalize_tokens"]
