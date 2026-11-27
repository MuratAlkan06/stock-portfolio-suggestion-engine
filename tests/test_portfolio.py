from decimal import Decimal

import pytest

from portfolio import allocate
from strategies import BalancedStrategy, ConservativeStrategy, GrowthStrategy


def test_allocate_round_amount():
    assert allocate(10000, ConservativeStrategy.weights) == [
        Decimal("3000.00"), Decimal("2500.00"), Decimal("2500.00"), Decimal("2000.00")]


def test_allocate_last_holding_takes_remainder():
    # 35% of 333.33 = 116.6655 -> 116.67, 30% = 99.999 -> 100.00, 20% = 66.666 -> 66.67,
    # so the last holding gets 333.33 - 283.34 = 49.99 (not 15% rounded, which would be 50.00).
    parts = allocate(Decimal("333.33"), BalancedStrategy.weights)
    assert parts == [Decimal("116.67"), Decimal("100.00"), Decimal("66.67"), Decimal("49.99")]
    assert sum(parts) == Decimal("333.33")


@pytest.mark.parametrize("amount", ["100", "100.01", "1234567.89", "9999999.99", "10000000"])
def test_allocate_totals_exactly(amount):
    for strategy in (ConservativeStrategy, BalancedStrategy, GrowthStrategy):
        assert sum(allocate(Decimal(amount), strategy.weights)) == Decimal(amount)


def test_allocate_rejects_weights_not_summing_to_one():
    with pytest.raises(ValueError):
        allocate(100, [Decimal("0.5"), Decimal("0.4")])
