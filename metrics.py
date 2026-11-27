"""Per-stock historical return and annualised volatility."""
import math

import pandas as pd

from strategies import assign_bands

TRADING_DAYS_PER_YEAR = 252


def historical_return(prices):
    """(last - first) / first adjusted close, per column."""
    return (prices.iloc[-1] - prices.iloc[0]) / prices.iloc[0]


def annualized_volatility(prices):
    """Sample standard deviation (ddof=1) of daily simple returns times sqrt(252), per column."""
    daily_returns = prices.pct_change().iloc[1:]
    return daily_returns.std(ddof=1) * math.sqrt(TRADING_DAYS_PER_YEAR)


def build_metrics_table(prices, metadata):
    """One row per ticker (ticker, name, sector, return, volatility, band), sorted by volatility then ticker."""
    tickers = list(prices.columns)
    volatility = annualized_volatility(prices)
    bands = assign_bands(volatility)
    table = pd.DataFrame({
        "ticker": tickers,
        "name": [metadata["tickers"][t]["name"] for t in tickers],
        "sector": [metadata["tickers"][t]["sector"] for t in tickers],
        "return": historical_return(prices)[tickers].to_numpy(),
        "volatility": volatility[tickers].to_numpy(),
        "band": [bands[t] for t in tickers],
    })
    return table.sort_values(["volatility", "ticker"], kind="mergesort").reset_index(drop=True)
