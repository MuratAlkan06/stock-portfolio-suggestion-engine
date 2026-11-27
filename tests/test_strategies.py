from collections import Counter
from decimal import Decimal

import pandas as pd
import pytest

from strategies import (BalancedStrategy, ConservativeStrategy, GrowthStrategy, assign_bands,
                        get_strategy)


def make_table(rows):
    """rows: (ticker, sector, return) listed from lowest to highest volatility."""
    vols = {ticker: 0.10 + 0.01 * rank for rank, (ticker, _, _) in enumerate(rows)}
    bands = assign_bands(vols)
    return pd.DataFrame({
        "ticker": [r[0] for r in rows],
        "sector": [r[1] for r in rows],
        "return": [r[2] for r in rows],
        "volatility": [vols[r[0]] for r in rows],
        "band": [bands[r[0]] for r in rows],
    })


def filler(start, count):
    return [(f"F{rank:02d}", f"Other{rank}", 0.0) for rank in range(start, start + count)]


# 12 stocks -> bands of 4 / 4 / 4; every pool can yield four without widening.
SPREAD = make_table([
    ("C0", "S1", 0.01), ("C1", "S2", 0.08), ("C2", "S3", 0.03), ("C3", "S1", 0.05),
    ("B0", "S2", 0.02), ("B1", "S3", 0.10), ("B2", "S4", -0.05), ("B3", "S1", 0.06),
    ("G0", "S4", 0.30), ("G1", "S5", 0.30), ("G2", "S1", -0.20), ("G3", "S2", 0.50),
])


def test_assign_bands_20_stocks_is_7_6_7():
    vols = {f"T{i:02d}": i / 100 for i in range(20)}
    bands = assign_bands(vols)
    assert Counter(bands.values()) == {"Conservative": 7, "Balanced": 6, "Growth": 7}
    assert [bands[f"T{i:02d}"] for i in (0, 6, 7, 12, 13, 19)] == [
        "Conservative", "Conservative", "Balanced", "Balanced", "Growth", "Growth"]


def test_assign_bands_ties_broken_by_ticker():
    assert assign_bands({"B": 0.1, "A": 0.1, "C": 0.2}) == {
        "A": "Conservative", "B": "Balanced", "C": "Growth"}


def test_conservative_weights_go_to_lowest_volatility_first():
    selection = ConservativeStrategy().select(SPREAD)
    assert selection.tickers == ("C0", "C1", "C2", "C3")
    assert selection.weights == (Decimal("0.30"), Decimal("0.25"), Decimal("0.25"), Decimal("0.20"))
    assert selection.widened_with == ()


def test_balanced_weights_go_to_highest_return_first_and_negative_returns_stay_eligible():
    selection = BalancedStrategy().select(SPREAD)
    assert selection.tickers == ("B1", "B3", "B0", "B2")
    assert selection.weights == (Decimal("0.35"), Decimal("0.30"), Decimal("0.20"), Decimal("0.15"))


def test_growth_return_tie_broken_by_lower_volatility():
    selection = GrowthStrategy().select(SPREAD)
    assert selection.tickers == ("G3", "G0", "G1", "G2")
    assert selection.weights == (Decimal("0.40"), Decimal("0.30"), Decimal("0.20"), Decimal("0.10"))


def test_profiles_select_different_portfolios():
    picks = {frozenset(get_strategy(p).select(SPREAD).tickers) for p in ("Conservative", "Balanced", "Growth")}
    assert len(picks) == 3


def test_sector_rule_skips_third_pick_and_second_pick_once_another_sector_has_two():
    # 18 stocks -> Conservative pool is the six lowest-volatility stocks.
    table = make_table([
        ("T1", "Tech", 0.50), ("T2", "Tech", 0.40), ("T3", "Tech", 0.30),
        ("H1", "Health", 0.20), ("H2", "Health", 0.10), ("E1", "Energy", 0.00),
    ] + filler(6, 12))
    assert set(ConservativeStrategy().select(table).tickers) == {"T1", "T2", "H1", "E1"}


def test_sector_rule_second_sector_can_take_two_when_none_has_two():
    table = make_table([
        ("A", "Tech", 0.50), ("B", "Health", 0.40), ("C", "Health", 0.30),
        ("D", "Tech", 0.20), ("E", "Energy", 0.10), ("F", "Utilities", 0.00),
    ] + filler(6, 12))
    assert set(ConservativeStrategy().select(table).tickers) == {"A", "B", "C", "E"}


def test_conservative_pool_widens_upward_one_stock_at_a_time():
    table = make_table([
        ("A0", "S1", 0.9), ("A1", "S1", 0.8), ("A2", "S2", 0.7), ("A3", "S2", 0.6),
        ("B0", "S1", 0.5), ("B1", "S3", 0.4),
    ] + filler(6, 6))
    selection = ConservativeStrategy().select(table)
    assert selection.widened_with == ("B0", "B1")
    assert selection.tickers == ("A0", "A1", "A2", "B1")


def test_balanced_pool_widens_toward_lower_volatility_first():
    table = make_table(filler(0, 3) + [
        ("L", "S3", 0.0),
        ("B0", "S1", 0.4), ("B1", "S1", 0.3), ("B2", "S2", 0.2), ("B3", "S2", 0.1),
        ("H", "S4", 0.9),
    ] + filler(9, 3))
    selection = BalancedStrategy().select(table)
    assert selection.widened_with == ("L",)
    assert selection.tickers == ("B0", "B1", "B2", "L")


def test_growth_pool_widens_toward_lower_volatility():
    table = make_table(filler(0, 7) + [
        ("L", "S3", 0.0),
        ("G0", "S1", 0.4), ("G1", "S1", 0.3), ("G2", "S2", 0.2), ("G3", "S2", 0.1),
    ])
    selection = GrowthStrategy().select(table)
    assert selection.widened_with == ("L",)
    assert selection.tickers == ("G0", "G1", "G2", "L")


def test_universe_with_two_sectors_cannot_yield_four():
    table = make_table([(f"T{i:02d}", "S1" if i % 2 else "S2", 0.0) for i in range(12)])
    with pytest.raises(ValueError):
        ConservativeStrategy().select(table)


def test_get_strategy():
    assert isinstance(get_strategy("Growth"), GrowthStrategy)
    with pytest.raises(ValueError):
        get_strategy("Aggressive")
