"""Portfolio calculations. Money is Decimal, quantized to cents."""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
SCENARIO_DROP = Decimal("0.10")


def allocate(amount, weights):
    """Dollar amount per weight: amount x weight rounded to cents; the last holding takes the remainder."""
    amount = Decimal(str(amount)).quantize(CENT, rounding=ROUND_HALF_UP)
    weights = [Decimal(str(w)) for w in weights]
    if not weights or sum(weights) != 1:
        raise ValueError("Weights must sum to 1.")
    parts = [(amount * w).quantize(CENT, rounding=ROUND_HALF_UP) for w in weights[:-1]]
    return parts + [amount - sum(parts, Decimal("0"))]


def portfolio_return(weights, returns):
    """Sum of weight x historical return, as a float. weights and returns must have the same length."""
    return sum(float(w) * float(r) for w, r in zip(weights, returns, strict=True))


def final_value(amount, ret):
    """Estimated final value: amount x (1 + ret), rounded to cents."""
    amount = Decimal(str(amount))
    return (amount * (1 + Decimal(str(float(ret))))).quantize(CENT, rounding=ROUND_HALF_UP)


def equal_weight_comparison(amount, returns):
    """The same stocks at equal weights (25% each for four): (portfolio return, estimated final value)."""
    weights = [Decimal(1) / len(returns)] * len(returns)
    ret = portfolio_return(weights, returns)
    return ret, final_value(amount, ret)


def scenario_drop(allocations):
    """Every holding falls 10% from its allocation: (holding values, total loss, remaining value).

    The loss is 10% of the total rounded to cents; the last holding takes the remainder so the
    holding values add up to the remaining value exactly.
    """
    allocations = [Decimal(str(a)) for a in allocations]
    amount = sum(allocations, Decimal("0"))
    loss = (amount * SCENARIO_DROP).quantize(CENT, rounding=ROUND_HALF_UP)
    remaining = amount - loss
    values = [(a * (1 - SCENARIO_DROP)).quantize(CENT, rounding=ROUND_HALF_UP) for a in allocations[:-1]]
    return values + [remaining - sum(values, Decimal("0"))], loss, remaining
