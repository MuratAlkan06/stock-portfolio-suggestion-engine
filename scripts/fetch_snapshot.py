"""One-time fetch of the local price snapshot used by the app.

Downloads daily prices for the 20-stock universe from Yahoo Finance through yfinance
in one batched yf.download call, reads each company's name, sector and industry, and
writes data/snapshot/prices.csv and data/snapshot/metadata.json. If any ticker's prices or company
details are incomplete it stops with an error and writes nothing.

Run from the repository root:  python scripts/fetch_snapshot.py
"""
import json
import logging
import sys
import time
from datetime import date
from pathlib import Path

import yfinance as yf
from yfinance.exceptions import YFRateLimitError

EXPECTED_SECTORS = {
    "AAPL": "Technology", "MSFT": "Technology", "NVDA": "Technology", "AMD": "Technology",
    "JNJ": "Healthcare", "LLY": "Healthcare", "PFE": "Healthcare",
    "JPM": "Financial Services", "BAC": "Financial Services", "V": "Financial Services",
    "PG": "Consumer Defensive", "KO": "Consumer Defensive", "COST": "Consumer Defensive",
    "AMZN": "Consumer Cyclical", "TSLA": "Consumer Cyclical", "HD": "Consumer Cyclical",
    "XOM": "Energy", "CVX": "Energy",
    "DUK": "Utilities", "SO": "Utilities",
}
TICKERS = list(EXPECTED_SECTORS)

FIRST_CLOSE = "2025-10-31"
LAST_CLOSE = "2026-10-30"
REQUEST_END = "2026-10-31"  # yfinance treats end as exclusive

# With auto_adjust=False yfinance returns Yahoo's "Close" (split-adjusted, not raw) and
# "Adj Close" (split- and dividend-adjusted). The snapshot stores "Adj Close" only.
AUTO_ADJUST = False
PRICE_COLUMN = "Adj Close"
SPLIT_COLUMN = "Stock Splits"  # present because actions=True

MAX_RETRIES = 5
BASE_DELAY_SECONDS = 15  # doubled after every rate-limited attempt

SNAPSHOT_DIR = Path(__file__).resolve().parent.parent / "data" / "snapshot"

NOTES = [
    "XOM completed a holding-company reorganisation on 2026-07-01 "
    "(now ExxonMobil Holdings Corporation, ticker unchanged).",
    "Adjusted price levels depend on the download date: Yahoo rescales earlier adjusted "
    "closes whenever a later dividend or split is applied.",
]


# yf.download catches per-ticker failures (rate limits included) and only logs them,
# so the script reads yfinance's error log to notice a rate limit.
class _ErrorLog(logging.Handler):
    def __init__(self):
        super().__init__(logging.ERROR)
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


def with_retry(fetch, what):
    """Call fetch(), retrying with exponential backoff while Yahoo rate-limits; exit after the last retry."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            return fetch()
        except YFRateLimitError:
            if attempt == MAX_RETRIES:
                break
            delay = BASE_DELAY_SECONDS * 2 ** attempt
            print(f"Rate limited during {what}; retry {attempt + 1}/{MAX_RETRIES} in {delay}s")
            time.sleep(delay)
    sys.exit(f"ERROR: Yahoo still rate-limited the {what} after {MAX_RETRIES} retries. "
             "No snapshot written; try again later.")


def download():
    """One batched yf.download for the whole universe; raises YFRateLimitError if any ticker was rate-limited."""
    errors = _ErrorLog()
    logger = logging.getLogger("yfinance")
    logger.addHandler(errors)
    try:
        data = yf.download(TICKERS, start=FIRST_CLOSE, end=REQUEST_END, auto_adjust=AUTO_ADJUST,
                           actions=True, group_by="column", threads=False, progress=False)
    finally:
        logger.removeHandler(errors)
    for message in errors.messages:
        print(f"yfinance: {message}")
    if any("YFRateLimitError" in m or "Rate limited" in m for m in errors.messages):
        raise YFRateLimitError()
    return data


def adjusted_closes(data):
    """Adjusted-close table from the download: ISO-date index, one column per ticker in universe order."""
    prices = data[PRICE_COLUMN].reindex(columns=TICKERS)
    prices.index = prices.index.strftime("%Y-%m-%d")
    prices.index.name = "Date"
    prices.columns.name = None
    return prices


def window_error(dates):
    """Return an error message unless the rows run exactly from FIRST_CLOSE to LAST_CLOSE."""
    if len(dates) == 0:
        return "the download returned no rows."
    if (dates[0], dates[-1]) != (FIRST_CLOSE, LAST_CLOSE):
        return f"expected rows from {FIRST_CLOSE} to {LAST_CLOSE}, got {dates[0]} to {dates[-1]}."
    return None


def incomplete_tickers(prices):
    """Tickers missing an adjusted close on any trading day, with the number of missing days."""
    missing = prices.isna().sum()
    return {ticker: int(n) for ticker, n in missing.items() if n > 0}


def splits_in_window(data):
    """Splits inside the window as {ticker: [{"date", "ratio"}]}, only for tickers that split."""
    splits = data[SPLIT_COLUMN].reindex(columns=TICKERS).fillna(0)
    found = {}
    for ticker in TICKERS:
        events = splits[ticker][splits[ticker] != 0]
        if len(events):
            found[ticker] = [{"date": day.strftime("%Y-%m-%d"), "ratio": float(ratio)}
                             for day, ratio in events.items()]
    return found


def company_info(ticker):
    """Name, sector and industry exactly as Yahoo returns them."""
    info = with_retry(lambda: yf.Ticker(ticker).info, f"info lookup for {ticker}")
    return {"name": info.get("longName") or info.get("shortName"),
            "sector": info.get("sector"),
            "industry": info.get("industry")}


def missing_info(info):
    """(ticker, [missing fields]) for every ticker whose name, sector or industry Yahoo did not return."""
    found = []
    for ticker, fields in info.items():
        absent = [field for field in ("name", "sector", "industry") if not fields.get(field)]
        if absent:
            found.append((ticker, absent))
    return found


def sector_mismatches(info):
    """(ticker, expected, fetched) for every fetched sector that differs from EXPECTED_SECTORS."""
    return [(ticker, EXPECTED_SECTORS[ticker], fields["sector"])
            for ticker, fields in info.items() if fields["sector"] != EXPECTED_SECTORS[ticker]]


def main():
    data = with_retry(download, "price download")
    present = set(data.columns.get_level_values(0)) if len(data.columns) else set()
    if not {PRICE_COLUMN, SPLIT_COLUMN} <= present:
        sys.exit(f"ERROR: the download has no '{PRICE_COLUMN}' or '{SPLIT_COLUMN}' data. No snapshot written.")

    prices = adjusted_closes(data)
    problem = window_error(prices.index)
    if problem:
        sys.exit(f"ERROR: {problem} No snapshot written.")

    incomplete = incomplete_tickers(prices)
    if incomplete:
        details = "; ".join(f"{ticker}: download failed" if days == len(prices)
                            else f"{ticker}: no adjusted close on {days} of {len(prices)} trading days"
                            for ticker, days in incomplete.items())
        sys.exit(f"ERROR: Yahoo returned incomplete prices ({details}). "
                 "Every ticker needs an adjusted close on every trading day. No snapshot written.")

    splits = splits_in_window(data)
    for ticker, events in splits.items():
        for event in events:
            print(f"SPLIT {ticker}: ratio {event['ratio']} on {event['date']}")

    info = {ticker: company_info(ticker) for ticker in prices.columns}
    absent = missing_info(info)
    if absent:
        details = "; ".join(f"{ticker}: no {', '.join(fields)}" for ticker, fields in absent)
        sys.exit(f"ERROR: Yahoo returned incomplete company info ({details}). No snapshot written.")
    for ticker, expected, fetched in sector_mismatches(info):
        print(f"WARNING: {ticker} sector on Yahoo is {fetched!r}, expected {expected!r}. Saving Yahoo's value.")

    metadata = {
        "source": "Yahoo Finance via yfinance",
        "download_date": date.today().isoformat(),
        "yfinance_version": yf.__version__,
        "window": {"first_close": FIRST_CLOSE, "last_close": LAST_CLOSE,
                   "request_end_exclusive": REQUEST_END, "trading_days": len(prices)},
        "adjustment": {"auto_adjust": AUTO_ADJUST, "column": PRICE_COLUMN,
                       "meaning": "Yahoo adjusted close, adjusted for splits and dividends"},
        "tickers": info,
        "splits": splits,
        "notes": NOTES,
    }
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    prices.to_csv(SNAPSHOT_DIR / "prices.csv")
    (SNAPSHOT_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Wrote {len(prices.columns)} tickers x {len(prices)} trading days to {SNAPSHOT_DIR}")


if __name__ == "__main__":
    main()
