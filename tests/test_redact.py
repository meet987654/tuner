import pytest

from tuner.ingest.redact import redact

# All numbers, emails and names below are made up.


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Emails
        ("mail me at ravi.k+test@example.co.in please", "mail me at [EMAIL] please"),
        ("मेरा ईमेल test_1@mail.com है", "मेरा ईमेल [EMAIL] है"),
        # Phone numbers
        ("call 9876543210 now", "call [PHONE] now"),
        ("call 98765 43210 now", "call [PHONE] now"),
        ("call 987-654-3210", "call [PHONE]"),
        ("call +91 98765 43210", "call [PHONE]"),
        ("call +919876543210", "call [PHONE]"),
        ("call 09876543210", "call [PHONE]"),
        ("call 919876543210", "call [PHONE]"),
        ("मेरा नंबर ९८७६५४३२१० है", "मेरा नंबर [PHONE] है"),
        ("number 9876543210, and 8123456789.", "number [PHONE], and [PHONE]."),
        # Account and card numbers
        ("account 123456789012", "account [ACCOUNT]"),
        ("card 1234 5678 9012 3456", "card [ACCOUNT]"),
        ("a/c 50100123456789 hai", "a/c [ACCOUNT] hai"),
        ("खाता १२३४५६७८९०१२", "खाता [ACCOUNT]"),
        # Ten digits not starting 6-9 is not a mobile number, but long enough for an account
        ("ref 1234567890", "ref [ACCOUNT]"),
        # Kept: amounts, PIN codes, short numbers, dates
        ("pay ₹250000 today", "pay ₹250000 today"),
        ("₹2,50,000 bhejo", "₹2,50,000 bhejo"),
        ("Rs. 150000000 loan", "Rs. 150000000 loan"),
        ("rupees 1000000000", "rupees 1000000000"),
        ("pin code 400001", "pin code 400001"),
        ("2.5 lakh EMI", "2.5 lakh EMI"),
        ("date 12/03/2024", "date 12/03/2024"),
        ("otp 4821", "otp 4821"),
        ("12 34 56 78 90", "12 34 56 78 90"),
        ("", ""),
    ],
)
def test_redact(text: str, expected: str) -> None:
    assert redact(text) == expected


def test_redact_is_idempotent() -> None:
    once = redact("call 9876543210 or a@b.com, acct 123456789012")
    assert redact(once) == once
