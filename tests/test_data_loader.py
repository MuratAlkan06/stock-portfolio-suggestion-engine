import json

import pytest

import data_loader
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


def test_load_snapshot_with_the_old_dropped_field(tmp_path):
    # Snapshots written before the fetch script stopped dropping tickers have "dropped": {}.
    prices, metadata = load_snapshot(write_snapshot(tmp_path, dropped={}))
    assert list(prices.columns) == ["AAA", "BBB"] and metadata["dropped"] == {}


def test_missing_snapshot(tmp_path):
    with pytest.raises(SnapshotError, match="not found: prices.csv") as error:
        load_snapshot(tmp_path / "nowhere")
    assert str(tmp_path) not in str(error.value)


def test_missing_snapshot_in_the_repository_shows_a_relative_path(monkeypatch, tmp_path):
    monkeypatch.setattr(data_loader, "ROOT", tmp_path.resolve())
    with pytest.raises(SnapshotError, match="not found: data/snapshot/prices.csv") as error:
        load_snapshot(tmp_path / "data" / "snapshot")
    assert str(tmp_path.resolve()) not in str(error.value)


def test_unreadable_file(monkeypatch, tmp_path):
    def refuse(*args, **kwargs):
        raise PermissionError(13, "Permission denied", str(tmp_path / "prices.csv"))
    monkeypatch.setattr("data_loader.pd.read_csv", refuse)
    with pytest.raises(SnapshotError, match="could not be read: Permission denied") as error:
        load_snapshot(write_snapshot(tmp_path))
    assert str(tmp_path) not in str(error.value)


def test_too_deeply_nested_metadata(tmp_path):
    write_snapshot(tmp_path)
    (tmp_path / "metadata.json").write_text("[" * 1_000_000 + "]" * 1_000_000)  # json raises RecursionError
    with pytest.raises(SnapshotError):
        load_snapshot(tmp_path)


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
    "Date,AAA,BBB\n2025-10-31,True,20.0\n2025-11-03,True,19.0\n2025-11-04,True,21.0\n",
    "Date,AAA,BBB\n2025-10-31,10.0,20.0\n2025-11-03,inf,19.0\n2025-11-04,12.0,21.0\n",
    "Date,AAA,BBB\n2025-10-31,10.0,20.0\n2025-11-03,-1.5,19.0\n2025-11-04,12.0,21.0\n",
])
def test_invalid_prices(tmp_path, prices):
    with pytest.raises(SnapshotError):
        load_snapshot(write_snapshot(tmp_path, prices=prices))


@pytest.mark.parametrize("info", [
    {"name": "Aaa Inc.", "sector": None, "industry": "Software"},
    {"name": 42, "sector": "Technology", "industry": "Software"},
    {"name": "Aaa Inc.", "sector": ["Technology"], "industry": "Software"},
    {"name": "Aaa Inc.", "sector": "Technology"},
    {"name": "Aaa Inc.", "sector": "Technology", "industry": 7},
])
def test_ticker_without_text_name_sector_or_industry(tmp_path, info):
    tickers = {"AAA": info, "BBB": {"name": "Bbb Corp.", "sector": "Energy", "industry": "Oil & Gas"}}
    with pytest.raises(SnapshotError, match="AAA"):
        load_snapshot(write_snapshot(tmp_path, tickers=tickers))


@pytest.mark.parametrize("metadata_text", ["null", "[]", '"text"', "42"])
def test_metadata_that_is_not_an_object(tmp_path, metadata_text):
    write_snapshot(tmp_path)
    (tmp_path / "metadata.json").write_text(metadata_text)
    with pytest.raises(SnapshotError):
        load_snapshot(tmp_path)


@pytest.mark.parametrize("overrides", [
    {"tickers": ["AAA", "BBB"]},
    {"tickers": {"AAA": "Aaa Inc.", "BBB": {"name": "Bbb Corp.", "sector": "Energy"}}},
    {"tickers": None},
    {"window": "2025-10-31 to 2025-11-04"},
    {"window": None},
])
def test_metadata_of_the_wrong_shape(tmp_path, overrides):
    with pytest.raises(SnapshotError):
        load_snapshot(write_snapshot(tmp_path, **overrides))
