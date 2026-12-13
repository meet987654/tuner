"""Mask personal data in transcripts: emails, phone numbers and account numbers.

Digits may be ASCII or Devanagari (०-९). Rupee amounts and 6-digit PIN codes are kept,
because they are entities the benchmark scores. Spelled-out numbers ("nine eight seven
...") and names are not detected.
"""

import re
import unicodedata

EMAIL_TOKEN = "[EMAIL]"
PHONE_TOKEN = "[PHONE]"
ACCOUNT_TOKEN = "[ACCOUNT]"

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# A run of digits, optionally starting with "+", where any later groups are joined by a
# single space or hyphen and have at least 3 digits ("98765 43210", "1234-5678-9012").
# Requiring 3+ digits per later group keeps lists of small numbers ("12 34 56") apart.
NUMBER_RE = re.compile(r"(?<![\w+])\+?\d+(?:[ -]\d{3,})*(?!\w)")
CURRENCY_BEFORE_RE = re.compile(r"(?:₹|\brs\.?|\binr|\brupees?)\s*$", re.IGNORECASE)

ACCOUNT_MIN_DIGITS = 9
ACCOUNT_MAX_DIGITS = 18


def _digits(text: str) -> str:
    """ASCII digits of every decimal digit in text (Devanagari included)."""
    return "".join(str(unicodedata.digit(ch)) for ch in text if ch.isdecimal())


def _is_indian_phone(digits: str, has_plus: bool) -> bool:
    if has_plus:
        return digits.startswith("91") and len(digits) == 12 and digits[2] in "6789"
    for prefix in ("", "0", "91"):
        rest = digits[len(prefix) :]
        if digits.startswith(prefix) and len(rest) == 10 and rest[0] in "6789":
            return True
    return False


def _mask_number(match: re.Match[str]) -> str:
    raw = match.group(0)
    digits = _digits(raw)
    if _is_indian_phone(digits, raw.startswith("+")):
        return PHONE_TOKEN
    if ACCOUNT_MIN_DIGITS <= len(digits) <= ACCOUNT_MAX_DIGITS:
        if CURRENCY_BEFORE_RE.search(match.string[: match.start()]):
            return raw
        return ACCOUNT_TOKEN
    return raw


def redact(text: str) -> str:
    """Replace emails, phone numbers and account numbers with placeholder tokens."""
    text = EMAIL_RE.sub(EMAIL_TOKEN, text)
    return NUMBER_RE.sub(_mask_number, text)
