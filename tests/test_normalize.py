"""Golden tests for the Indian-aware normalizer.

Every case is (input, expected). Reference and hypothesis both go through the same
normalizer, so what matters is that different ways of saying the same thing end up
identical. Canonical forms:

- numbers become digits ("ढाई लाख" -> "250000"), decimals keep a point ("2.5")
- phone numbers become 10 digits, no +91 or 0 prefix; PIN codes 6 digits
- dates become "<day> <english month> <year>" ("12/03/2024" -> "12 march 2024")
- English loanwords in Devanagari become Roman ("लोन" -> "loan"); Roman-script Hindi
  becomes Devanagari ("nahi" -> "नहीं"), from tuner/normalize/lexicon.tsv
- currency words and symbols, fillers and punctuation are dropped
"""

import pytest

from tuner.normalize import normalize

GOLDEN: list[tuple[str, str]] = [
    # --- basics: case, punctuation, whitespace ---
    ("Hello, World!", "hello world"),
    ("  multiple   spaces\there ", "multiple spaces here"),
    ("मेरा नाम राम है।", "मेरा नाम राम है"),
    ("क्या? हाँ! ठीक है...", "क्या हां ठीक है"),
    ("(नमस्ते) — 'जी'", "नमस्ते जी"),
    ("", ""),
    # --- Unicode: nukta, chandrabindu, joiners, Devanagari digits ---
    ("ज़रूरत", "जरूरत"),
    ("ड़", "ड"),  # precomposed ड़ -> ड
    ("पड़a", "पडa"),  # decomposed nukta is removed too
    ("क्‍ष", "क्ष"),
    ("१२३", "123"),
    # --- Hindi number words ---
    ("एक", "1"),
    ("दस", "10"),
    ("पच्चीस", "25"),
    ("निन्यानबे", "99"),
    ("निन्यानवे", "99"),
    ("पाँच", "5"),
    ("छः", "6"),
    ("सौ", "100"),
    ("दो सौ पचास", "250"),
    ("एक हज़ार", "1000"),
    ("दो हज़ार चौबीस", "2024"),
    ("तीन लाख", "300000"),
    ("एक करोड़ बीस लाख", "12000000"),
    ("दस हज़ार करोड़", "100000000000"),
    ("बीस पच्चीस लोग", "20 25 लोग"),
    # --- Hindi fractions ---
    ("ढाई", "2.5"),
    ("ढाई लाख", "250000"),
    ("डेढ़ सौ", "150"),
    ("साढ़े तीन लाख", "350000"),
    ("साढ़े सात", "7.5"),
    ("सवा सौ", "125"),
    ("पौने दो लाख", "175000"),
    # --- digits with Indian grouping and multipliers ---
    ("2.5 लाख", "250000"),
    ("2.5 lakh", "250000"),
    ("₹2,50,000", "250000"),
    ("2,50,000 रुपये", "250000"),
    ("Rs. 1.5 crore", "15000000"),
    ("50 हज़ार", "50000"),
    ("2 लाख 50 हज़ार", "250000"),
    ("3.5", "3.5"),
    # --- Roman-script Hindi numbers ---
    ("dhai lakh", "250000"),
    ("dedh sau", "150"),
    ("paanch hazaar", "5000"),
    ("do crore", "20000000"),
    ("sava lakh", "125000"),
    # --- English number words ---
    ("seven", "7"),
    ("twenty five", "25"),
    ("twenty thirty", "20 30"),
    ("one hundred and five", "105"),
    ("two thousand twenty four", "2024"),
    ("three lakh", "300000"),
    ("two lakh fifty thousand", "250000"),
    ("salt and pepper", "salt and pepper"),
    # --- currency words ---
    ("सौ रुपये", "100"),
    ("rupees five hundred", "500"),
    # --- phone numbers ---
    ("9876543210", "9876543210"),
    ("98765 43210", "9876543210"),
    ("+91 98765 43210", "9876543210"),
    ("+91-9876543210", "9876543210"),
    ("09876543210", "9876543210"),
    ("नौ आठ सात छह पांच चार तीन दो एक शून्य", "9876543210"),
    ("nine eight seven six five four three two one zero", "9876543210"),
    ("double nine eight seven six five four three two one", "9987654321"),
    ("98765 चार तीन दो एक शून्य", "9876543210"),
    # --- PIN codes ---
    ("400001", "400001"),
    ("400 001", "400001"),
    ("चार शून्य शून्य शून्य शून्य एक", "400001"),
    ("pin code 560 034", "pin code 560034"),
    ("pin code 110 016", "pin code 110016"),
    ("250 300 लोग", "250 300 लोग"),
    ("पिन कोड 400001", "pin code 400001"),
    # --- dates ---
    ("12/03/2024", "12 march 2024"),
    ("12-03-2024", "12 march 2024"),
    ("05/11/24", "5 november 2024"),
    ("12 March 2024", "12 march 2024"),
    ("12 मार्च 2024", "12 march 2024"),
    ("बारह मार्च दो हज़ार चौबीस", "12 march 2024"),
    ("March 12, 2024", "12 march 2024"),
    ("1st April", "1 april"),
    ("15 अगस्त", "15 august"),
    # --- Devanagari / Roman variants from the lexicon ---
    ("okay", "ok"),
    ("ओके", "ok"),
    ("लोन", "loan"),
    ("ईएमआई", "emi"),
    ("ई एम आई", "emi"),
    ("haan", "हां"),
    ("nahi", "नहीं"),
    ("नही", "नहीं"),
    ("मेरा अकाउंट नंबर", "मेरा account number"),
    ("थैंक यू", "thank you"),
    ("thanku", "thank you"),
    # --- fillers ---
    ("umm मुझे uh लोन चाहिए", "मुझे loan चाहिए"),
    ("हम्म ठीक है", "ठीक है"),
    ("हम जाएंगे", "हम जाएंगे"),
]


@pytest.mark.parametrize(("text", "expected"), GOLDEN, ids=[g[0] or "<empty>" for g in GOLDEN])
def test_golden(text: str, expected: str) -> None:
    assert normalize(text) == expected


@pytest.mark.parametrize(("text", "_"), GOLDEN, ids=[g[0] or "<empty>" for g in GOLDEN])
def test_idempotent(text: str, _: str) -> None:
    once = normalize(text)
    assert normalize(once) == once


EQUIVALENT = [
    [
        "₹2,50,000",
        "2.5 lakh",
        "dhai lakh",
        "ढाई लाख",
        "250000",
        "2,50,000 रुपये",
        "ढाई लाख रुपये",
        "two lakh fifty thousand",
        "2 लाख 50 हज़ार",
    ],
    ["9876543210", "+91 98765 43210", "नौ आठ सात छह पांच चार तीन दो एक शून्य", "098765-43210"],
    ["12/03/2024", "12 March 2024", "बारह मार्च दो हज़ार चौबीस", "March 12, 2024"],
]


@pytest.mark.parametrize("group", EQUIVALENT, ids=["amount", "phone", "date"])
def test_equivalent_forms_match(group: list[str]) -> None:
    assert len({normalize(text) for text in group}) == 1


def test_golden_suite_is_large_enough() -> None:
    assert len(GOLDEN) >= 60


def test_arab_is_a_word_not_a_number() -> None:
    assert normalize("अरब देशों में") == "अरब देशों में"
