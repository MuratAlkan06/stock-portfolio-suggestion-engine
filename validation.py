"""Validation of the user's inputs."""
import re
from decimal import ROUND_HALF_UP, Decimal

from strategies import BALANCED, CONSERVATIVE, GROWTH

PROFILES = [CONSERVATIVE, BALANCED, GROWTH]
MIN_AMOUNT = Decimal("100")
MAX_AMOUNT = Decimal("10000000")
CENT = Decimal("0.01")

# Optional sign, ASCII digits with optional thousands commas, optional decimals. No exponents, nan or inf.
NUMBER = re.compile(r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?")


def parse_amount(text):
    """Parse the amount typed by the user. Returns (amount, None) or (None, error message); never raises.

    Accepts surrounding spaces, a leading "$" (also after a minus sign) and thousands commas.
    The amount must be from $100 to $10,000,000 inclusive and is rounded to cents.
    """
    cleaned = "" if text is None else str(text).strip()
    if not cleaned:
        return None, "Please enter an investment amount."
    cleaned = re.sub(r"^([+-]?)\$\s*", r"\1", cleaned)
    if not NUMBER.fullmatch(cleaned):
        return None, "Enter the amount in plain digits, for example 10000 or $10,000.00."
    value = Decimal(cleaned.replace(",", ""))
    if value == 0:
        return None, "The amount cannot be zero. The minimum is $100."
    if value < 0:
        return None, "The amount cannot be negative. The minimum is $100."
    if value < MIN_AMOUNT:
        return None, "The amount is below the minimum of $100."
    if value > MAX_AMOUNT:
        return None, "The amount is above the maximum of $10,000,000."
    return value.quantize(CENT, rounding=ROUND_HALF_UP), None
