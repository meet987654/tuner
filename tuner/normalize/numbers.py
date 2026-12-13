"""Number words (Hindi, Roman-script Hindi, English) to digits, plus phone/PIN joining.

Words are looked up after Unicode folding (no nukta, chandrabindu as anusvara), so the
tables below are written in folded form: "हजार" not "हज़ार", "डेढ" not "डेढ़".

Indian place values: हजार/thousand 10^3, लाख/lakh 10^5, करोड/crore 10^7. "अरब" (10^9)
is left out because it also means "Arab".
"""

import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

_HINDI_1_TO_99 = """
एक|1 दो|2 तीन|3 चार|4 पांच|5 छह,छः,छे,छ|6 सात|7 आठ|8 नौ|9 दस|10
ग्यारह|11 बारह|12 तेरह|13 चौदह|14 पंद्रह,पन्द्रह|15 सोलह|16 सत्रह|17 अठारह,अट्ठारह|18
उन्नीस|19 बीस|20 इक्कीस|21 बाईस,बाइस|22 तेईस,तेइस|23 चौबीस|24 पच्चीस|25 छब्बीस|26
सत्ताईस,सत्ताइस|27 अट्ठाईस,अट्ठाइस,अठाईस|28 उनतीस,उन्तीस|29 तीस|30 इकतीस,इकत्तीस|31
बत्तीस|32 तैंतीस,तेंतीस|33 चौंतीस,चौतीस|34 पैंतीस|35 छत्तीस|36 सैंतीस|37 अडतीस|38
उनतालीस,उन्तालीस|39 चालीस|40 इकतालीस|41 बयालीस,बियालीस|42 तैंतालीस,तेंतालीस|43
चवालीस,चौवालीस|44 पैंतालीस|45 छियालीस|46 सैंतालीस|47 अडतालीस|48 उनचास,उनन्चास|49
पचास|50 इक्यावन,इकावन|51 बावन|52 तिरपन,तिरेपन|53 चौवन,चौंवन|54 पचपन|55 छप्पन|56
सत्तावन|57 अट्ठावन|58 उनसठ|59 साठ|60 इकसठ|61 बासठ|62 तिरसठ|63 चौंसठ|64 पैंसठ|65
छियासठ|66 सडसठ,सरसठ|67 अडसठ|68 उनहत्तर|69 सत्तर|70 इकहत्तर|71 बहत्तर|72 तिहत्तर|73
चौहत्तर|74 पचहत्तर|75 छिहत्तर|76 सतहत्तर|77 अठहत्तर|78 उन्यासी,उनासी,उनयासी|79 अस्सी|80
इक्यासी|81 बयासी|82 तिरासी|83 चौरासी|84 पचासी|85 छियासी|86 सत्तासी|87 अट्ठासी|88
नवासी,नव्वासी|89 नब्बे|90 इक्यानबे,इक्यानवे|91 बानबे,बानवे|92 तिरानबे,तिरानवे|93
चौरानबे,चौरानवे|94 पचानबे,पचानवे|95 छियानबे,छियानवे|96 सत्तानबे,सत्तानवे|97
अट्ठानबे,अट्ठानवे|98 निन्यानबे,निन्यानवे|99 शून्य,सुन्न|0
"""

# Roman-script Hindi: common forms only. "saath" (60) is left out: it also means "with".
_ROMAN_HINDI = """
shunya,shoonya|0 ek|1 do|2 teen|3 char,chaar|4 paanch,panch|5 chhah,chhe,chhai|6 saat|7
aath|8 nau|9 das|10 gyarah,gyaarah|11 barah,baarah|12 terah|13 chaudah|14 pandrah|15
solah|16 satrah|17 atharah,athaarah|18 unnis,unees|19 bees|20 pachees,pachchis,pachis|25
tees|30 chalis,chaalis|40 pachas,pachaas|50 sattar|70 assi|80 nabbe|90
"""

_ENGLISH_UNITS = """
zero|0 one|1 two|2 three|3 four|4 five|5 six|6 seven|7 eight|8 nine|9 ten|10 eleven|11
twelve|12 thirteen|13 fourteen|14 fifteen|15 sixteen|16 seventeen|17 eighteen|18
nineteen|19
"""
_ENGLISH_TENS = "twenty|20 thirty|30 forty|40 fifty|50 sixty|60 seventy|70 eighty|80 ninety|90"


def _table(spec: str) -> dict[str, int]:
    table: dict[str, int] = {}
    for item in spec.split():
        words, value = item.split("|")
        for word in words.split(","):
            table[word] = int(value)
    return table


UNITS: dict[str, Fraction] = {
    w: Fraction(v) for w, v in {**_table(_HINDI_1_TO_99), **_table(_ROMAN_HINDI)}.items()
}
UNITS.update({w: Fraction(v) for w, v in _table(_ENGLISH_UNITS).items()})
UNITS.update(
    {w: Fraction(5, 2) for w in ("ढाई", "dhai", "dhaai")}
    | {w: Fraction(3, 2) for w in ("डेढ", "dedh", "derh")}
)
TENS: dict[str, Fraction] = {w: Fraction(v) for w, v in _table(_ENGLISH_TENS).items()}
HUNDRED = frozenset({"सौ", "sau", "hundred"})
MULTIPLIERS: dict[str, int] = {
    **dict.fromkeys(("हजार", "hazaar", "hazar", "hajar", "hajaar", "thousand"), 10**3),
    **dict.fromkeys(("लाख", "lakh", "lakhs", "lac", "laakh"), 10**5),
    "million": 10**6,
    **dict.fromkeys(("करोड", "crore", "crores", "karod", "karor"), 10**7),
    "billion": 10**9,  # not "अरब": it also means "Arab"
}
MODIFIERS: dict[str, Fraction] = {
    **dict.fromkeys(("साढे", "sadhe", "saade", "saadhe", "sade"), Fraction(1, 2)),
    **dict.fromkeys(("सवा", "sava", "sawa"), Fraction(1, 4)),
    **dict.fromkeys(("पौने", "paune"), Fraction(-1, 4)),
}
REPEATERS: dict[str, int] = {"double": 2, "डबल": 2, "triple": 3, "ट्रिपल": 3}
DIGITS_RE = re.compile(r"\d+(?:\.\d+)?")

Kind = Literal["unit", "tens", "hundred", "mult", "mod", "and"]


def _kind(token: str) -> Kind | None:
    if token in UNITS or DIGITS_RE.fullmatch(token):
        return "unit"
    if token in TENS:
        return "tens"
    if token in HUNDRED:
        return "hundred"
    if token in MULTIPLIERS:
        return "mult"
    if token in MODIFIERS:
        return "mod"
    return None


def _value(token: str) -> Fraction:
    return UNITS[token] if token in UNITS else (TENS.get(token) or Fraction(token))


def format_number(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator)
    return f"{float(value):.4f}".rstrip("0").rstrip(".")


@dataclass
class _Phrase:
    total: Fraction = Fraction(0)
    current: Fraction | None = None
    max_mult: int = 0
    modifier: Fraction = Fraction(0)
    last: Kind | None = None
    parts: int = 0  # number tokens consumed, excluding a lone modifier

    def value(self) -> Fraction:
        return self.total + (self.current or 0)


def _parse_phrase(tokens: list[str], start: int) -> tuple[_Phrase, int]:
    """Read one number starting at tokens[start]. Returns the phrase and the end index."""
    p = _Phrase()
    i = start
    while i < len(tokens):
        tok = tokens[i]
        kind = _kind(tok)
        if kind is None:
            break
        if kind == "unit" or kind == "tens":
            v = _value(tok)
            if p.current is None:
                p.current = v + p.modifier
                p.modifier = Fraction(0)
            elif (p.last == "tens" and kind == "unit" and v < 10 and tok in UNITS) or (
                p.last in ("hundred", "and") and v < 100
            ):
                p.current += v
            else:
                break
            p.last = kind
        elif kind == "hundred":
            if p.last == "hundred":
                break
            base = p.current if p.current is not None else 1 + p.modifier
            p.current, p.modifier, p.last = base * 100, Fraction(0), "hundred"
        elif kind == "mult":
            m = MULTIPLIERS[tok]
            if p.current is None and p.total and m > p.max_mult:
                p.total *= m
            elif p.current is not None and m > p.max_mult:
                p.total = (p.total + p.current) * m
            else:
                p.total += (p.current if p.current is not None else 1 + p.modifier) * m
            p.current, p.modifier, p.last = None, Fraction(0), "mult"
            p.max_mult = max(p.max_mult, m)
        elif kind == "mod":
            if p.parts:
                break
            p.modifier, p.last = MODIFIERS[tok], "mod"
            i += 1
            continue
        p.parts += 1
        i += 1
        # "and" joins only "hundred and five"-style English numbers
        if i + 1 < len(tokens) and tokens[i] == "and" and p.last == "hundred":
            if _kind(tokens[i + 1]) in ("unit", "tens"):
                p.last = "and"
                i += 1
    return p, i


def expand_repeaters(tokens: list[str]) -> list[str]:
    """ "double nine" -> "nine nine"."""
    out: list[str] = []
    i = 0
    while i < len(tokens):
        times = REPEATERS.get(tokens[i])
        if times and i + 1 < len(tokens) and _kind(tokens[i + 1]) == "unit":
            out.extend([tokens[i + 1]] * times)
            i += 2
            continue
        out.append(tokens[i])
        i += 1
    return out


def words_to_numbers(tokens: list[str]) -> list[str]:
    """Replace each run of number words/digits with its value as digits."""
    out: list[str] = []
    i = 0
    while i < len(tokens):
        if _kind(tokens[i]) is None:
            out.append(tokens[i])
            i += 1
            continue
        phrase, end = _parse_phrase(tokens, i)
        if phrase.parts == 0:
            out.append(tokens[i])
            i += 1
            continue
        if end - i == 1 and DIGITS_RE.fullmatch(tokens[i]):
            out.append(tokens[i])  # keep digits as written, e.g. leading zeros in "001"
        else:
            out.append(format_number(phrase.value()))
        i = end
    return out


def _is_phone(digits: str) -> str | None:
    """The 10-digit mobile number if digits is one (with optional 91 or 0 prefix)."""
    for prefix in ("", "0", "91"):
        rest = digits[len(prefix) :]
        if digits.startswith(prefix) and len(rest) == 10 and rest[0] in "6789":
            return rest
    return None


PIN_CONTEXT = frozenset({"pin", "code", "pincode"})


def join_digit_groups(tokens: list[str]) -> list[str]:
    """Join digits spoken one by one, phone numbers and PIN codes split into groups."""
    # 1. three or more single digits in a row are one number: "9 8 7" -> "987"
    out: list[str] = []
    i = 0
    while i < len(tokens):
        j = i
        while j < len(tokens) and len(tokens[j]) == 1 and tokens[j].isdigit():
            j += 1
        if j - i >= 3:
            out.append("".join(tokens[i:j]))
            i = j
        else:
            out.append(tokens[i])
            i += 1

    # 2. groups that together form a phone number, or a 3+3 digit PIN code
    result: list[str] = []
    i = 0
    while i < len(out):
        joined = False
        for j in range(min(len(out), i + 4), i, -1):
            group = out[i:j]
            if not all(t.isdigit() for t in group):
                continue
            phone = _is_phone("".join(group))
            if phone:
                result.append(phone)
                i, joined = j, True
                break
        if joined:
            continue
        if (
            i + 1 < len(out)
            and len(out[i]) == 3
            and len(out[i + 1]) == 3
            and out[i].isdigit()
            and out[i + 1].isdigit()
            and (out[i + 1][0] == "0" or (result and result[-1] in PIN_CONTEXT))
        ):
            result.append(out[i] + out[i + 1])
            i += 2
            continue
        result.append(out[i])
        i += 1
    return result
