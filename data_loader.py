"""Load and validate the local snapshot written by scripts/fetch_snapshot.py."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
DEFAULT_SNAPSHOT_DIR = ROOT / "data" / "snapshot"
REQUIRED_KEYS = ("download_date", "yfinance_version", "window", "adjustment",
                 "tickers", "splits", "dropped", "notes")


class SnapshotError(Exception):
    """The snapshot is missing or invalid."""


def _shown(file):
    """The file's path relative to the repository (data/snapshot/...), or only its name if it is elsewhere."""
    resolved = file.resolve()
    return resolved.relative_to(ROOT).as_posix() if resolved.is_relative_to(ROOT) else file.name


def load_snapshot(path=DEFAULT_SNAPSHOT_DIR):
    """Return (prices, metadata) from a snapshot directory.

    prices has an ISO-date index and one adjusted-close column per ticker.
    Raises SnapshotError with a readable message if anything is missing or invalid.
    """
    path = Path(path)
    prices_file, metadata_file = path / "prices.csv", path / "metadata.json"
    for file in (prices_file, metadata_file):
        if not file.is_file():
            raise SnapshotError(f"Snapshot file not found: {_shown(file)}. "
                                "Run 'python scripts/fetch_snapshot.py' first.")
    try:
        metadata = json.loads(metadata_file.read_text())
        prices = pd.read_csv(prices_file, index_col="Date")
    except OSError as error:  # strerror only, so no local path is shown
        raise SnapshotError(f"Snapshot could not be read: {error.strerror or type(error).__name__}") from error
    except (RecursionError, ValueError) as error:
        raise SnapshotError(f"Snapshot could not be read: {error}") from error

    if not isinstance(metadata, dict):
        raise SnapshotError("metadata.json must contain a JSON object")
    missing = [key for key in REQUIRED_KEYS if key not in metadata]
    if missing:
        raise SnapshotError(f"metadata.json is missing: {', '.join(missing)}")
    tickers, window = metadata["tickers"], metadata["window"]
    if not isinstance(tickers, dict) or not isinstance(window, dict):
        raise SnapshotError("metadata.json 'tickers' and 'window' must be JSON objects")
    if not tickers or sorted(prices.columns) != sorted(tickers):
        raise SnapshotError("prices.csv columns do not match the tickers in metadata.json")
    for ticker, info in tickers.items():
        if not isinstance(info, dict) or not all(isinstance(info.get(key), str) and info[key]
                                                 for key in ("name", "sector", "industry")):
            raise SnapshotError(f"metadata.json needs a company name, sector and industry as text for {ticker}")

    if len(prices) < 2 or not prices.index.is_unique or not prices.index.is_monotonic_increasing:
        raise SnapshotError("prices.csv needs at least two unique dates in ascending order")
    if (prices.index[0], prices.index[-1]) != (window.get("first_close"), window.get("last_close")):
        raise SnapshotError("prices.csv dates do not match the window in metadata.json")
    if not all(pd.api.types.is_numeric_dtype(dtype) and not pd.api.types.is_bool_dtype(dtype)
               for dtype in prices.dtypes):
        raise SnapshotError("prices.csv contains non-numeric prices")
    if not ((prices > 0) & (prices < float("inf"))).all().all():
        raise SnapshotError("prices.csv has missing, non-finite or non-positive prices")
    return prices, metadata
