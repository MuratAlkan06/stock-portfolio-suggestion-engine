import importlib.util
import json
import logging
from pathlib import Path

import pandas as pd
import pytest
from yfinance.exceptions import YFRateLimitError

from data_loader import load_snapshot

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "fetch_snapshot.py"
spec = importlib.util.spec_from_file_location("fetch_snapshot", SCRIPT)
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)

DATES = ["2025-10-31", "2026-03-02", "2026-10-30"]


def download_frame(dates=DATES):
    """Same layout as yf.download(group_by="column"): columns (Price, Ticker)."""
    index = pd.DatetimeIndex(dates, name="Date")
    adjusted = pd.DataFrame(100.0, index=index, columns=fetch.TICKERS)
    splits = pd.DataFrame(0.0, index=index, columns=fetch.TICKERS)
    return pd.concat({"Adj Close": adjusted, "Stock Splits": splits}, axis=1, names=["Price", "Ticker"])


def test_adjusted_closes_have_iso_dates_and_universe_columns():
    prices = fetch.adjusted_closes(download_frame())
    assert list(prices.index) == DATES
    assert list(prices.columns) == fetch.TICKERS
    assert fetch.window_error(prices.index) is None


@pytest.mark.parametrize("dates", [["2025-11-03", "2026-10-30"], ["2025-10-31", "2026-10-29"], []])
def test_window_error(dates):
    assert fetch.window_error(pd.Index(dates)) is not None


def test_incomplete_tickers():
    data = download_frame()
    data.loc[pd.Timestamp("2026-03-02"), ("Adj Close", "PFE")] = float("nan")
    assert fetch.incomplete_tickers(fetch.adjusted_closes(data)) == {"PFE": 1}


def test_splits_in_window():
    data = download_frame()
    data.loc[pd.Timestamp("2026-03-02"), ("Stock Splits", "NVDA")] = 10.0
    assert fetch.splits_in_window(data) == {"NVDA": [{"date": "2026-03-02", "ratio": 10.0}]}


def test_sector_mismatches():
    info = {t: {"name": t, "sector": s, "industry": None} for t, s in fetch.EXPECTED_SECTORS.items()}
    info["XOM"]["sector"] = "Industrials"
    assert fetch.sector_mismatches(info) == [("XOM", "Energy", "Industrials")]


def test_with_retry_backs_off_then_succeeds(monkeypatch):
    delays, calls = [], []
    monkeypatch.setattr(fetch.time, "sleep", delays.append)

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise YFRateLimitError()
        return "ok"

    assert fetch.with_retry(flaky, "test") == "ok"
    assert delays == [15, 30]


def test_with_retry_exits_after_final_retry(monkeypatch):
    delays = []
    monkeypatch.setattr(fetch.time, "sleep", delays.append)

    def always_limited():
        raise YFRateLimitError()

    with pytest.raises(SystemExit) as exit_info:
        fetch.with_retry(always_limited, "price download")
    assert "rate-limited" in str(exit_info.value.code)
    assert len(delays) == fetch.MAX_RETRIES


def test_download_is_one_explicit_batched_call(monkeypatch):
    calls = []

    def fake(tickers, **options):
        calls.append((tickers, options))
        return download_frame()

    monkeypatch.setattr(fetch.yf, "download", fake)
    fetch.download()
    assert len(calls) == 1
    tickers, options = calls[0]
    assert tickers == fetch.TICKERS
    assert options["start"] == "2025-10-31" and options["end"] == "2026-10-31"
    assert options["auto_adjust"] is False and options["actions"] is True


def test_download_raises_when_yfinance_logs_a_rate_limit(monkeypatch):
    def fake(tickers, **options):
        logging.getLogger("yfinance").error(
            "['AAPL']: YFRateLimitError('Too Many Requests. Rate limited. Try after a while.')")
        return pd.DataFrame()

    monkeypatch.setattr(fetch.yf, "download", fake)
    with pytest.raises(YFRateLimitError):
        fetch.download()


def full_info():
    return {t: {"name": f"{t} Inc.", "sector": s, "industry": "Something"} for t, s in fetch.EXPECTED_SECTORS.items()}


def test_missing_info():
    info = full_info()
    info["KO"]["industry"] = None
    info["V"]["sector"] = ""
    info["V"]["name"] = None
    assert fetch.missing_info(info) == [("V", ["name", "sector"]), ("KO", ["industry"])]
    assert fetch.missing_info(full_info()) == []


def fake_fetch(monkeypatch, tmp_path, info, data=None):
    data = download_frame() if data is None else data
    monkeypatch.setattr(fetch, "download", lambda: data)
    monkeypatch.setattr(fetch, "company_info", lambda ticker: info[ticker])
    monkeypatch.setattr(fetch, "SNAPSHOT_DIR", tmp_path / "snapshot")
    return tmp_path / "snapshot"


def existing_snapshot(folder):
    """Write an older snapshot and return {file name: bytes} to compare with later."""
    folder.mkdir()
    (folder / "prices.csv").write_bytes(b"Date,AAPL\n2025-10-31,1.0\n2026-10-30,2.0\n")
    (folder / "metadata.json").write_bytes(b'{"download_date": "2026-11-27", "dropped": {}}\n')
    return {f.name: f.read_bytes() for f in folder.iterdir()}


def assert_exits_without_writing(snapshot, message):
    before = existing_snapshot(snapshot)
    with pytest.raises(SystemExit) as exit_info:
        fetch.main()
    code = exit_info.value.code
    assert isinstance(code, str) and code.startswith("ERROR:")  # sys.exit(text) exits with status 1
    assert message in code and "No snapshot written" in code
    assert {f.name: f.read_bytes() for f in snapshot.iterdir()} == before


def test_main_stops_when_a_ticker_failed_to_download(monkeypatch, tmp_path):
    data = download_frame()
    data[("Adj Close", "XOM")] = float("nan")  # yfinance leaves a failed ticker's column empty
    snapshot = fake_fetch(monkeypatch, tmp_path, full_info(), data)
    assert_exits_without_writing(snapshot, "XOM: download failed")


def test_main_stops_when_a_ticker_is_missing_from_the_download(monkeypatch, tmp_path):
    data = download_frame().drop(columns=[("Adj Close", "TSLA"), ("Stock Splits", "TSLA")])
    snapshot = fake_fetch(monkeypatch, tmp_path, full_info(), data)
    assert_exits_without_writing(snapshot, "TSLA: download failed")


def test_main_stops_when_a_ticker_misses_one_day(monkeypatch, tmp_path):
    data = download_frame()
    data.loc[pd.Timestamp("2026-03-02"), ("Adj Close", "PFE")] = float("nan")
    snapshot = fake_fetch(monkeypatch, tmp_path, full_info(), data)
    assert_exits_without_writing(snapshot, "PFE: no adjusted close on 1 of 3 trading days")


@pytest.mark.parametrize("field", ["name", "sector", "industry"])
def test_main_stops_when_company_info_is_missing(monkeypatch, tmp_path, field):
    info = full_info()
    info["KO"][field] = None
    snapshot = fake_fetch(monkeypatch, tmp_path, info)
    assert_exits_without_writing(snapshot, f"KO: no {field}")


def test_main_writes_all_tickers_and_the_loader_reads_them(monkeypatch, tmp_path):
    snapshot = fake_fetch(monkeypatch, tmp_path, full_info())
    existing_snapshot(snapshot)
    fetch.main()
    prices, metadata = load_snapshot(snapshot)
    assert list(prices.columns) == fetch.TICKERS and len(prices) == 3
    assert sorted(metadata["tickers"]) == sorted(fetch.TICKERS)
    assert metadata["splits"] == {} and "dropped" not in metadata


def test_main_keeps_a_different_sector_as_a_warning(monkeypatch, tmp_path, capsys):
    info = full_info()
    info["XOM"]["sector"] = "Industrials"
    snapshot = fake_fetch(monkeypatch, tmp_path, info)
    fetch.main()
    assert "WARNING: XOM sector on Yahoo is 'Industrials'" in capsys.readouterr().out
    metadata = json.loads((snapshot / "metadata.json").read_text())
    assert metadata["tickers"]["XOM"]["sector"] == "Industrials"
    assert (snapshot / "prices.csv").is_file()
