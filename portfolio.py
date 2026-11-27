"""Portfolio calculations. Money is Decimal, quantized to cents."""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def allocate(amount, weights):
    """Dollar amount per weight: amount x weight rounded to cents; the last holding takes the remainder."""
    amount = Decimal(str(amount)).quantize(CENT, rounding=ROUND_HALF_UP)
    weights = [Decimal(str(w)) for w in weights]
    if not weights or sum(weights) != 1:
        raise ValueError("Weights must sum to 1.")
    parts = [(amount * w).quantize(CENT, rounding=ROUND_HALF_UP) for w in weights[:-1]]
    return parts + [amount - sum(parts, Decimal("0"))]
