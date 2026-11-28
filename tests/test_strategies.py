from collections import Counter
from decimal import Decimal

import pandas as pd
import pytest

from strategies import (BalancedStrategy, ConservativeStrategy, GrowthStrategy, _ordinal, assign_bands,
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


SECTOR_RULE = ("Stocks in the pool are taken by historical return, highest first, under a sector rule: at most "
               "two stocks from one sector, and a second stock from a sector only while no other sector has two, "
               "so the four picks come from at least three sectors.")


def test_explain_conservative_reason_and_summary():
    strategy = ConservativeStrategy()
    reasons, summary = strategy.explain(SPREAD, strategy.select(SPREAD))
    assert len(reasons) == 4 and [r.split()[0] for r in reasons] == ["C0", "C1", "C2", "C3"]
    assert reasons[0] == (
        "C0 (S1) is in the Conservative band. Its volatility is 10.00%. Its historical return of 1.00% ranks "
        "4th of 4 in the Conservative pool, and the sector rule allowed it. It gets 30.00% because "
        "Conservative weights are assigned lowest volatility first and it has the lowest volatility of the "
        "four picks.")
    assert summary == (
        "The Conservative profile starts from the Conservative band: the 4 lowest-volatility stocks of the 12 "
        "in the universe (volatility 10.00% to 13.00%). " + SECTOR_RULE + " No higher-return stock was skipped "
        "because of the sector rule. The weights 30/25/25/20 are then assigned lowest volatility first. The "
        "Conservative risk band contains only three sectors, so two of the four stocks must share one: the two S1 "
        "stocks together make up 50.00% of the portfolio.")


def test_explain_growth_weights_by_return():
    strategy = GrowthStrategy()
    reasons, summary = strategy.explain(SPREAD, strategy.select(SPREAD))
    assert reasons[3] == (
        "G2 (S1) is in the Growth band. Its volatility is 20.00%. Its historical return of -20.00% ranks "
        "4th of 4 in the Growth pool, and the sector rule allowed it. It gets 10.00% because Growth weights "
        "are assigned highest historical return first and it has the 4th-highest historical return of the "
        "four picks.")
    assert "the 4 highest-volatility stocks of the 12 in the universe (volatility 18.00% to 21.00%)" in summary
    assert summary.endswith("The weights 40/30/20/10 are then assigned highest historical return first.")


def test_explain_names_stocks_skipped_by_the_sector_rule():
    table = make_table([
        ("T1", "Tech", 0.50), ("T2", "Tech", 0.40), ("T3", "Tech", 0.30),
        ("H1", "Health", 0.20), ("H2", "Health", 0.10), ("E1", "Energy", 0.00),
    ] + filler(6, 12))
    strategy = ConservativeStrategy()
    _, summary = strategy.explain(table, strategy.select(table))
    assert ("Higher-return stocks skipped because of the sector rule: T3 (Tech, return 30.00%): Tech already "
            "had two picks; H2 (Health, return 10.00%): Health already had one pick and Tech already had two."
            ) in summary


def test_explain_widened_pool_names_added_stocks_and_marks_picks_from_outside_the_band():
    # B0 and B1 are added; B0 is skipped by the sector rule, B1 (Balanced band) is picked.
    table = make_table([
        ("A0", "S1", 0.9), ("A1", "S1", 0.8), ("A2", "S2", 0.7), ("A3", "S2", 0.6),
        ("B0", "S1", 0.5), ("B1", "S3", 0.4),
    ] + filler(6, 6))
    strategy = ConservativeStrategy()
    selection = strategy.select(table)
    reasons, summary = strategy.explain(table, selection)
    assert "B0 (Balanced band) and B1 (Balanced band) were added to the pool" in summary
    assert "Picked from outside the Conservative band: B1." in summary
    assert ("A3 (S2, return 60.00%): S2 already had one pick and S1 already had two; "
            "B0 (S1, return 50.00%): S1 already had two picks.") in summary
    assert reasons[3] == (
        "B1 (S3) is in the Balanced band, outside the Conservative band, and was added to the pool by "
        "widening. Its volatility is 15.00%. Its historical return of 40.00% ranks 6th of 6 in the widened "
        "Conservative pool, and the sector rule allowed it. It gets 20.00% because Conservative weights are "
        "assigned lowest volatility first and it has the 4th-lowest volatility of the four picks.")
    assert all("outside" not in reason for reason in reasons[:3])


def test_explain_widened_toward_lower_volatility():
    table = make_table(filler(0, 3) + [
        ("L", "S3", 0.0),
        ("B0", "S1", 0.4), ("B1", "S1", 0.3), ("B2", "S2", 0.2), ("B3", "S2", 0.1),
        ("H", "S4", 0.9),
    ] + filler(9, 3))
    strategy = BalancedStrategy()
    reasons, summary = strategy.explain(table, strategy.select(table))
    assert "lower volatility first" in summary
    assert "L (Conservative band) was added to the pool" in summary
    assert "Picked from outside the Balanced band: L." in summary
    assert reasons[3].startswith("L (S3) is in the Conservative band, outside the Balanced band")


def test_explain_without_widening_does_not_mention_it():
    for profile in ("Conservative", "Balanced", "Growth"):
        strategy = get_strategy(profile)
        reasons, summary = strategy.explain(SPREAD, strategy.select(SPREAD))
        assert "widen" not in summary and all("widen" not in r for r in reasons)


def test_explain_shared_sector_in_a_pool_with_four_sectors():
    # Growth pool is the six named stocks: sectors S1-S4. Picks A, B, C, D; A and C share S1 (40% + 20%).
    table = make_table(filler(0, 12) + [
        ("A", "S1", 0.5), ("B", "S2", 0.4), ("C", "S1", 0.3), ("D", "S3", 0.2), ("E", "S4", 0.1), ("F", "S4", 0.0),
    ])
    strategy = GrowthStrategy()
    selection = strategy.select(table)
    assert selection.tickers == ("A", "B", "C", "D")
    _, summary = strategy.explain(table, selection)
    assert summary.endswith(" Two of the four stocks share a sector: the two S1 stocks together make up 60.00% "
                            "of the portfolio.")
    assert "only three sectors" not in summary and "must" not in summary


@pytest.mark.parametrize("strategy, rows, sentence", [
    # Picks T1, T2, H1, E1: Tech gets 30% + 25%.
    (ConservativeStrategy(), [("T1", "Tech", 0.50), ("T2", "Tech", 0.40), ("T3", "Tech", 0.30),
                              ("H1", "Health", 0.20), ("H2", "Health", 0.10), ("E1", "Energy", 0.00)]
     + filler(6, 12),
     "The Conservative risk band contains only three sectors, so two of the four stocks must share one: the two "
     "Tech stocks together make up 55.00% of the portfolio."),
    # Picks B0, B1, B2, B3 by return: S1 gets 35% + 20%.
    (BalancedStrategy(), filler(0, 4) + [("B0", "S1", 0.4), ("B1", "S2", 0.3), ("B2", "S1", 0.2),
                                         ("B3", "S3", 0.1)] + filler(8, 4),
     "The Balanced risk band contains only three sectors, so two of the four stocks must share one: the two S1 "
     "stocks together make up 55.00% of the portfolio."),
])
def test_explain_shared_sector_in_a_band_with_three_sectors(strategy, rows, sentence):
    table = make_table(rows)
    selection = strategy.select(table)
    assert selection.widened_with == ()
    _, summary = strategy.explain(table, selection)
    assert summary.endswith(" " + sentence)


@pytest.mark.parametrize("strategy, rows, sentence", [
    # Band has S1 and S2 only; B0 (S1) and B1 (S3) are added. Picks A0, A1, A2, B1: S1 gets 30% + 25%.
    (ConservativeStrategy(), [("A0", "S1", 0.9), ("A1", "S1", 0.8), ("A2", "S2", 0.7), ("A3", "S2", 0.6),
                              ("B0", "S1", 0.5), ("B1", "S3", 0.4)] + filler(6, 6),
     "The widened Conservative pool contains only three sectors, so two of the four stocks must share one: the two "
     "S1 stocks together make up 55.00% of the portfolio."),
    # L (S3) is added. Picks B0, B1, B2, L: S1 gets 35% + 30%.
    (BalancedStrategy(), filler(0, 3) + [("L", "S3", 0.0), ("B0", "S1", 0.4), ("B1", "S1", 0.3), ("B2", "S2", 0.2),
                                         ("B3", "S2", 0.1), ("H", "S4", 0.9)] + filler(9, 3),
     "The widened Balanced pool contains only three sectors, so two of the four stocks must share one: the two S1 "
     "stocks together make up 65.00% of the portfolio."),
    # L (S3) is added. Picks G0, G1, G2, L: S1 gets 40% + 30%.
    (GrowthStrategy(), filler(0, 7) + [("L", "S3", 0.0), ("G0", "S1", 0.4), ("G1", "S1", 0.3), ("G2", "S2", 0.2),
                                       ("G3", "S2", 0.1)],
     "The widened Growth pool contains only three sectors, so two of the four stocks must share one: the two S1 "
     "stocks together make up 70.00% of the portfolio."),
])
def test_explain_shared_sector_in_a_widened_pool_with_three_sectors(strategy, rows, sentence):
    table = make_table(rows)
    selection = strategy.select(table)
    assert selection.widened_with
    _, summary = strategy.explain(table, selection)
    assert summary.endswith(" " + sentence)
    assert "risk band" not in summary


def test_explain_four_different_sectors_has_no_shared_sector_sentence():
    for strategy in (BalancedStrategy(), GrowthStrategy()):
        selection = strategy.select(SPREAD)
        assert len({SPREAD.set_index("ticker").at[t, "sector"] for t in selection.tickers}) == 4
        _, summary = strategy.explain(SPREAD, selection)
        assert "share" not in summary and "together make up" not in summary


@pytest.mark.parametrize("n, expected", [(1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"), (11, "11th"),
                                         (12, "12th"), (13, "13th"), (21, "21st"), (22, "22nd")])
def test_ordinal(n, expected):
    assert _ordinal(n) == expected
