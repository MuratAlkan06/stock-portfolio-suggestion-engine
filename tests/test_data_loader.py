import json

import pytest

from data_loader import SnapshotError, load_snapshot

PRICES_CSV = "Date,AAA,BBB\n2025-10-31,10.0,20.0\n2025-11-03,11.0,19.0\n2025-11-04,12.0,21.0\n"


def write_snapshot(folder, prices=PRICES_CSV, **overrides):
    metadata = {
        "download_date": "2026-11-27",
        "yfinance_version": "1.8.0",
        "window": {"first_close": "2025-10-31", "last_close": "2025-11-04"},
        "adjustment": {"auto_adjust": False, "column": "Adj Close"},
        "tickers": {"AAA": {"name": "Aaa Inc.", "sector": "Technology", "industry": "Software"},
                    "BBB": {"name": "Bbb Corp.", "sector": "Energy", "industry": "Oil & Gas"}},
        "splits": {},
        "dropped": {},
        "notes": [],
    }
    metadata.update(overrides)
    (folder / "prices.csv").write_text(prices)
    (folder / "metadata.json").write_text(json.dumps(metadata))
    return folder


def test_load_valid_snapshot(tmp_path):
    prices, metadata = load_snapshot(write_snapshot(tmp_path))
    assert list(prices.columns) == ["AAA", "BBB"]
    assert list(prices.index) == ["2025-10-31", "2025-11-03", "2025-11-04"]
    assert prices.loc["2025-11-03", "AAA"] == 11.0
    assert metadata["tickers"]["BBB"]["sector"] == "Energy"


def test_missing_snapshot(tmp_path):
    with pytest.raises(SnapshotError, match="not found"):
        load_snapshot(tmp_path / "nowhere")


def test_invalid_json(tmp_path):
    write_snapshot(tmp_path)
    (tmp_path / "metadata.json").write_text("{not json")
    with pytest.raises(SnapshotError, match="could not be read"):
        load_snapshot(tmp_path)


def test_missing_metadata_key(tmp_path):
    write_snapshot(tmp_path)
    metadata = json.loads((tmp_path / "metadata.json").read_text())
    del metadata["download_date"]
    (tmp_path / "metadata.json").write_text(json.dumps(metadata))
    with pytest.raises(SnapshotError, match="download_date"):
        load_snapshot(tmp_path)


@pytest.mark.parametrize("prices", [
    "Date,AAA,BBB\n2025-10-31,10.0,20.0\n2025-11-03,,19.0\n2025-11-04,12.0,21.0\n",
    "Date,AAA,BBB\n2025-10-31,10.0,20.0\n2025-11-03,abc,19.0\n2025-11-04,12.0,21.0\n",
    "Date,AAA,BBB\n2025-10-31,10.0,20.0\n2025-11-03,0,19.0\n2025-11-04,12.0,21.0\n",
    "Date,AAA,CCC\n2025-10-31,10.0,20.0\n2025-11-03,11.0,19.0\n2025-11-04,12.0,21.0\n",
    "Date,AAA,BBB\n2025-10-31,10.0,20.0\n2025-11-03,11.0,19.0\n",
])
def test_invalid_prices(tmp_path, prices):
    with pytest.raises(SnapshotError):
        load_snapshot(write_snapshot(tmp_path, prices=prices))


def test_ticker_without_sector(tmp_path):
    tickers = {"AAA": {"name": "Aaa Inc.", "sector": None}, "BBB": {"name": "Bbb Corp.", "sector": "Energy"}}
    with pytest.raises(SnapshotError, match="AAA"):
        load_snapshot(write_snapshot(tmp_path, tickers=tickers))
