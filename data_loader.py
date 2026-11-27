"""Load and validate the local snapshot written by scripts/fetch_snapshot.py."""
import json
from pathlib import Path

import pandas as pd

DEFAULT_SNAPSHOT_DIR = Path(__file__).resolve().parent / "data" / "snapshot"
REQUIRED_KEYS = ("download_date", "yfinance_version", "window", "adjustment",
                 "tickers", "splits", "dropped", "notes")


class SnapshotError(Exception):
    """The snapshot is missing or invalid."""


def load_snapshot(path=DEFAULT_SNAPSHOT_DIR):
    """Return (prices, metadata) from a snapshot directory.

    prices has an ISO-date index and one adjusted-close column per ticker.
    Raises SnapshotError with a readable message if anything is missing or invalid.
    """
    path = Path(path)
    prices_file, metadata_file = path / "prices.csv", path / "metadata.json"
    for file in (prices_file, metadata_file):
        if not file.is_file():
            raise SnapshotError(f"Snapshot file not found: {file}. "
                                "Run 'python scripts/fetch_snapshot.py' first.")
    try:
        metadata = json.loads(metadata_file.read_text())
        prices = pd.read_csv(prices_file, index_col="Date")
    except ValueError as error:
        raise SnapshotError(f"Snapshot could not be read: {error}") from error

    missing = [key for key in REQUIRED_KEYS if key not in metadata]
    if missing:
        raise SnapshotError(f"metadata.json is missing: {', '.join(missing)}")
    tickers = metadata["tickers"]
    if not tickers or sorted(prices.columns) != sorted(tickers):
        raise SnapshotError("prices.csv columns do not match the tickers in metadata.json")
    for ticker, info in tickers.items():
        if not info.get("name") or not info.get("sector"):
            raise SnapshotError(f"metadata.json has no company name or sector for {ticker}")

    if len(prices) < 2 or not prices.index.is_unique or not prices.index.is_monotonic_increasing:
        raise SnapshotError("prices.csv needs at least two unique dates in ascending order")
    window = metadata["window"]
    if (prices.index[0], prices.index[-1]) != (window.get("first_close"), window.get("last_close")):
        raise SnapshotError("prices.csv dates do not match the window in metadata.json")
    if not all(pd.api.types.is_numeric_dtype(dtype) for dtype in prices.dtypes):
        raise SnapshotError("prices.csv contains non-numeric prices")
    if prices.isna().any().any() or (prices <= 0).any().any():
        raise SnapshotError("prices.csv has missing or non-positive prices")
    return prices, metadata
