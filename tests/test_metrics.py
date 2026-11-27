import math

import pandas as pd
import pytest

from metrics import annualized_volatility, build_metrics_table, historical_return

# A: daily returns +10%, -10%  -> sample std sqrt(0.02)
# B: flat                     -> volatility 0
# C: daily returns +20%, +25% -> sample std sqrt(0.00125)
PRICES = pd.DataFrame(
    {"A": [100.0, 110.0, 99.0], "B": [50.0, 50.0, 50.0], "C": [10.0, 12.0, 15.0]},
    index=["2025-10-31", "2025-11-03", "2025-11-04"],
)
METADATA = {"tickers": {
    "A": {"name": "Alpha Inc.", "sector": "Technology"},
    "B": {"name": "Beta Corp.", "sector": "Utilities"},
    "C": {"name": "Gamma Ltd.", "sector": "Energy"},
}}


def test_historical_return():
    returns = historical_return(PRICES)
    assert returns["A"] == pytest.approx(-0.01)
    assert returns["B"] == 0
    assert returns["C"] == pytest.approx(0.5)


def test_annualized_volatility_uses_sample_std_of_simple_returns():
    vol = annualized_volatility(PRICES)
    assert vol["A"] == pytest.approx(math.sqrt(0.02 * 252))
    assert vol["B"] == 0
    assert vol["C"] == pytest.approx(math.sqrt(0.00125 * 252))


def test_build_metrics_table_sorted_by_volatility_with_bands():
    table = build_metrics_table(PRICES, METADATA)
    assert list(table.columns) == ["ticker", "name", "sector", "return", "volatility", "band"]
    assert list(table["ticker"]) == ["B", "C", "A"]
    assert list(table["band"]) == ["Conservative", "Balanced", "Growth"]
    row = table.set_index("ticker").loc["C"]
    assert (row["name"], row["sector"]) == ("Gamma Ltd.", "Energy")
    assert row["return"] == pytest.approx(0.5)
