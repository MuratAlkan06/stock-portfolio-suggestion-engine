from decimal import Decimal

import pytest

from strategies import get_strategy
from validation import PROFILES, parse_amount


@pytest.mark.parametrize("text, expected", [
    ("10000", "10000.00"),
    ("$10,000", "10000.00"),
    ("  $1,234.56  ", "1234.56"),
    ("$ 500", "500.00"),
    ("+250", "250.00"),
    ("100", "100.00"),
    ("10,000,000", "10000000.00"),
    ("10000000.00", "10000000.00"),
    ("1234.567", "1234.57"),
    ("100.004", "100.00"),
])
def test_valid_amounts_are_rounded_to_cents(text, expected):
    amount, error = parse_amount(text)
    assert error is None
    assert amount == Decimal(expected)
    assert amount.as_tuple().exponent == -2


@pytest.mark.parametrize("text, phrase", [
    ("", "Please enter an investment amount"),
    ("   ", "Please enter an investment amount"),
    (None, "Please enter an investment amount"),
    ("abc", "plain digits"),
    ("12abc", "plain digits"),
    ("1e5", "plain digits"),
    ("1E3", "plain digits"),
    ("nan", "plain digits"),
    ("NaN", "plain digits"),
    ("inf", "plain digits"),
    ("-Infinity", "plain digits"),
    ("1,00", "plain digits"),
    ("1,0000", "plain digits"),
    ("1.2.3", "plain digits"),
    ("$$100", "plain digits"),
    ("0x10", "plain digits"),
    ("1_000", "plain digits"),
    ("10 000", "plain digits"),
    ("١٠٠", "plain digits"),  # Arabic-Indic digits
    ("$", "plain digits"),
    ("-", "plain digits"),
    ("0", "cannot be zero"),
    ("0.00", "cannot be zero"),
    ("$0", "cannot be zero"),
    ("-0", "cannot be zero"),
    ("-100", "cannot be negative"),
    ("-$100", "cannot be negative"),
    ("$-100", "cannot be negative"),
    ("-0.01", "cannot be negative"),
    ("99.99", "below the minimum of $100"),
    ("1", "below the minimum of $100"),
    ("0.001", "below the minimum of $100"),
    ("10000000.01", "above the maximum of $10,000,000"),
    ("$10,000,001", "above the maximum of $10,000,000"),
    ("99999999999", "above the maximum of $10,000,000"),
])
def test_invalid_amounts_return_a_specific_error(text, phrase):
    amount, error = parse_amount(text)
    assert amount is None
    assert phrase in error


def test_profiles_are_the_three_strategies():
    assert PROFILES == ["Conservative", "Balanced", "Growth"]
    assert [get_strategy(p).profile for p in PROFILES] == PROFILES
