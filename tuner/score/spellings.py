"""Spellings the entity scorer accepts, beyond what tuner.normalize already reads.

STRICT spellings are correct ways to write a word. SOUND-ALIKE spellings are common
misspellings, made from every strict spelling by the few rules below, never picked from any
system's output. All tables are in folded form (no nukta, chandrabindu as anusvara).
"""

import itertools
import re
from functools import lru_cache

from tuner.normalize.normalizer import fold_unicode
from tuner.normalize.numbers import _HINDI_1_TO_99, HUNDRED, MULTIPLIERS

# Roman-script Hindi, 1-99. The first spelling is what the docs call the word.
ROMAN_HINDI = """
ek|1 do|2 teen,tin|3 chaar,char|4 paanch,panch|5 chhah,chhe,chah,chhai|6 saat|7 aath|8
nau|9 das|10 gyarah,gyaarah|11 barah,baarah|12 terah|13 chaudah|14 pandrah|15 solah|16
satrah|17 atharah,athaarah,atthaarah|18 unnis,unees|19 bees|20 ikkis,ikkees|21
baais,bais|22 teis,teees,tees-teen|23 chaubis,chaubees|24 pachchees,pachchis,pachees,pachis|25
chhabbis,chhabbees|26 sattaais,sattais|27 atthaais,atthais,athais|28 untees,untis|29
tees|30 ikattis,ikatees|31 battis,battees|32 taintis,taintees|33 chauntis,chauntees|34
paintis,paintees|35 chhattis,chhattees|36 saintis,saintees|37 adtis,adtees|38
untaalis,untalis|39 chaalis,chalis,chalees,chaalees|40 iktaalis,iktalis|41
bayaalis,bayalis|42 taintaalis,taintalis|43 chavaalis,chauvaalis,chavalis|44
paintaalis,paintalis|45 chhiyaalis,chiyalis|46 saintaalis,saintalis|47 adtaalis,adtalis|48
unchaas,unchas|49 pachaas,pachas|50 ikyaavan,ikyavan|51 baavan,bavan|52 tirpan|53
chauvan|54 pachpan|55 chhappan|56 sattaavan,sattavan|57 atthaavan,atthavan|58 unsath|59
saath|60 iksath|61 baasath,basath|62 tirsath|63 chaunsath|64 painsath|65 chhiyaasath|66
sadsath,sarsath|67 adsath|68 unhattar|69 sattar|70 ikhattar|71 bahattar|72 tihattar|73
chauhattar|74 pachhattar,pachattar|75 chhihattar|76 satattar,sathattar|77 athhattar|78
unaasi,unasi|79 assi|80 ikyaasi,ikyasi|81 bayaasi,bayasi|82 tiraasi,tirasi|83
chauraasi,chaurasi|84 pachaasi,pachasi|85 chhiyaasi|86 sattaasi,sattasi|87
atthaasi,atthasi|88 navaasi,navasi|89 nabbe,nabbay|90 ikyaanve,ikyanve,ikyanbe|91
baanve,banve,baanbe|92 tiraanve,tiranve|93 chauraanve,chauranve|94 pachaanve,pachanve|95
chhiyaanve,chiyanve|96 sattaanve,sattanve|97 atthaanve,atthanve|98
ninyaanve,ninyanve,ninyaanbe,ninyanbe|99
"""

# English number words written in Devanagari (folded), and the English word each one is.
DEVANAGARI_ENGLISH = """
जीरो|zero वन|one टू|two थ्री|three फोर|four फाइव|five सिक्स|six सेवन,सेवेन|seven एट|eight
नाइन|nine टेन|ten इलेवन,इलेवेन|eleven ट्वेल्व|twelve थर्टीन|thirteen फोर्टीन|fourteen
फिफ्टीन|fifteen सिक्सटीन|sixteen सेवनटीन,सेवेंटीन|seventeen एटीन|eighteen
नाइनटीन,नाइंटीन|nineteen ट्वेंटी|twenty थर्टी|thirty फोर्टी|forty फिफ्टी|fifty
सिक्सटी|sixty सेवंटी,सेवेंटी,सेवनटी|seventy एटी|eighty नाइंटी,नाइनटी|ninety हंड्रेड|hundred
थाउजेंड,थाउसेंड,थाउजंड|thousand मिलियन|million बिलियन|billion एंड|and डबल|double
ट्रिपल|triple
"""

# Words that are numbers only next to सौ, हजार, lakh...: on their own they mean other things.
CONTEXT_STRICT = frozenset({"saath"})

_DEVANAGARI_RULES: tuple[tuple[str, str, str], ...] = (
    ("औ written as ओ", "ौ", "ो"),
    ("औ written as ओ", "औ", "ओ"),
    ("ऐ written as ए", "ै", "े"),
    ("ऐ written as ए", "ऐ", "ए"),
    ("anusvara left out", "ं", ""),
    ("final ह written as ा", r"(?<=..)ह$", "ा"),
    ("र conjunct written in full", "्र", "र"),
    ("doubled consonant written once", r"([कचटतनलव])्(?=\1)", ""),
    ("doubled consonant written once", r"ट्(?=ठ)|त्(?=थ)|च्(?=छ)", ""),
    ("long vowel written short", "ी", "ि"),
    ("long vowel written short", "ू", "ु"),
)
_ROMAN_RULES: tuple[tuple[str, str, str], ...] = (
    ("au written as o", "au", "o"),
    ("final ah written as a", r"(?<=..)ah$", "a"),
    ("doubled consonant written once", r"([bcdklnprstvz])\1", r"\1"),
    ("aa written as a", "aa", "a"),
)

SCALE_WORDS = HUNDRED | frozenset(MULTIPLIERS)


def _pairs(spec: str) -> list[tuple[str, str]]:
    """(spelling, what it stands for) from "a,b|x" items."""
    return [
        (fold_unicode(word), target)
        for words, target in (item.split("|") for item in spec.split())
        for word in words.split(",")
        if "-" not in word
    ]


def _hindi_canonical() -> dict[str, str]:
    """Value -> the normalizer's first Devanagari spelling."""
    out = {}
    for item in _HINDI_1_TO_99.split():
        words, value = item.split("|")
        out[value] = fold_unicode(words.split(",")[0])
    return out


@lru_cache(maxsize=1)
def strict_spellings() -> dict[str, str]:
    """Spelling -> a word tuner.normalize reads, for correct spellings it doesn't list."""
    hindi = _hindi_canonical()
    table = {word: hindi[value] for word, value in _pairs(ROMAN_HINDI) if word != "do"}
    table |= dict(_pairs(DEVANAGARI_ENGLISH))
    return table


def _known_words() -> dict[str, str]:
    """Every strict number spelling -> the word it stands for."""
    words = {}
    for item in _HINDI_1_TO_99.split():
        spellings, _ = item.split("|")
        first = fold_unicode(spellings.split(",")[0])
        words |= {fold_unicode(w): first for w in spellings.split(",")}
    words |= {w: w for w in SCALE_WORDS}
    words |= strict_spellings()
    words["do"] = _hindi_canonical()["2"]
    return words


def _variants(word: str) -> set[str]:
    """word under every combination of the rules for its script."""
    rules = _ROMAN_RULES if word.isascii() else _DEVANAGARI_RULES
    out = {word}
    for _, pattern, replacement in rules:
        out |= {re.sub(pattern, replacement, w) for w in out}
    return out - {word}


@lru_cache(maxsize=1)
def sound_alike_spellings() -> dict[str, str]:
    """Misspelling -> the word it stands for.

    A form that is a correct spelling of any number, or that two different numbers would
    both produce, is left out: a different number must never pass.
    """
    known = _known_words()
    values = {word: _value_of(target) for word, target in known.items()}
    made: dict[str, set[str]] = {}
    targets: dict[str, str] = {}
    for word, target in sorted(known.items()):
        if word in strict_spellings() and target.isascii() and not word.isascii():
            continue  # misspellings of English-in-Devanagari are not guessed
        for variant in _variants(word):
            if len(variant) > 1 and variant not in known:
                made.setdefault(variant, set()).add(values[word])
                targets[variant] = target
    return {v: targets[v] for v in sorted(made) if len(made[v]) == 1}


def _value_of(word: str) -> str:
    from tuner.normalize import normalize

    return normalize(word)


def rule_names() -> list[str]:
    return list(
        dict.fromkeys(name for name, _, _ in itertools.chain(_DEVANAGARI_RULES, _ROMAN_RULES))
    )
