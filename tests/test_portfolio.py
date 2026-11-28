from decimal import Decimal

import pytest

from portfolio import (allocate, equal_weight_comparison, final_value, portfolio_return,
                       scenario_drop)
from strategies import BalancedStrategy, ConservativeStrategy, GrowthStrategy

RETURNS = [0.10, 0.20, -0.10, 0.0]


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


def test_portfolio_return_is_weighted_sum():
    # 0.30 x 0.10 + 0.25 x 0.20 + 0.25 x -0.10 + 0.20 x 0 = 0.055
    assert portfolio_return(ConservativeStrategy.weights, RETURNS) == pytest.approx(0.055)


def test_portfolio_return_needs_one_return_per_weight():
    with pytest.raises(ValueError):
        portfolio_return(ConservativeStrategy.weights, RETURNS[:3])


@pytest.mark.parametrize("amount, ret, expected", [
    (Decimal("10000"), 0.055, Decimal("10550.00")),
    (Decimal("333.33"), 0.1, Decimal("366.66")),     # 366.663
    (Decimal("100"), -0.12345, Decimal("87.66")),    # 87.655 rounds half up
    (Decimal("10000"), 0.0, Decimal("10000.00")),
])
def test_final_value(amount, ret, expected):
    assert final_value(amount, ret) == expected


def test_equal_weight_comparison_uses_25_percent_each():
    # (0.10 + 0.20 - 0.10 + 0) / 4 = 0.05
    ret, value = equal_weight_comparison(Decimal("10000"), RETURNS)
    assert ret == pytest.approx(0.05)
    assert value == Decimal("10500.00")


def test_scenario_drop_round_amount():
    values, loss, remaining = scenario_drop(allocate(10000, ConservativeStrategy.weights))
    assert values == [Decimal("2700.00"), Decimal("2250.00"), Decimal("2250.00"), Decimal("1800.00")]
    assert (loss, remaining) == (Decimal("1000.00"), Decimal("9000.00"))


def test_scenario_drop_last_holding_takes_remainder():
    # 333.33: loss 33.333 -> 33.33, remaining 300.00; 90% of the first three is 105.00, 90.00, 60.00,
    # so the last holding gets 300.00 - 255.00 = 45.00.
    values, loss, remaining = scenario_drop(allocate(Decimal("333.33"), BalancedStrategy.weights))
    assert values == [Decimal("105.00"), Decimal("90.00"), Decimal("60.00"), Decimal("45.00")]
    assert (loss, remaining) == (Decimal("33.33"), Decimal("300.00"))


@pytest.mark.parametrize("amount", ["100", "100.05", "1234567.89", "10000000"])
def test_scenario_drop_loses_ten_percent(amount):
    amount = Decimal(amount)
    for strategy in (ConservativeStrategy, BalancedStrategy, GrowthStrategy):
        values, loss, remaining = scenario_drop(allocate(amount, strategy.weights))
        assert abs(loss - amount * Decimal("0.10")) <= Decimal("0.005")
        assert loss + remaining == amount
        assert sum(values) == remaining
