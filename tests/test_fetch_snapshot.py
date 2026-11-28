import importlib.util
import json
import logging
from pathlib import Path

import pandas as pd
import pytest
from yfinance.exceptions import YFRateLimitError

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


def fake_fetch(monkeypatch, tmp_path, info):
    monkeypatch.setattr(fetch, "download", download_frame)
    monkeypatch.setattr(fetch, "company_info", lambda ticker: info[ticker])
    monkeypatch.setattr(fetch, "SNAPSHOT_DIR", tmp_path / "snapshot")
    return tmp_path / "snapshot"


def test_main_exits_before_writing_when_company_info_is_missing(monkeypatch, tmp_path):
    info = full_info()
    info["KO"]["industry"] = None
    snapshot = fake_fetch(monkeypatch, tmp_path, info)
    snapshot.mkdir()
    (snapshot / "prices.csv").write_text("old prices")
    (snapshot / "metadata.json").write_text("old metadata")
    with pytest.raises(SystemExit) as exit_info:
        fetch.main()
    assert "KO: no industry" in str(exit_info.value.code)
    assert (snapshot / "prices.csv").read_text() == "old prices"
    assert (snapshot / "metadata.json").read_text() == "old metadata"


def test_main_keeps_a_different_sector_as_a_warning(monkeypatch, tmp_path, capsys):
    info = full_info()
    info["XOM"]["sector"] = "Industrials"
    snapshot = fake_fetch(monkeypatch, tmp_path, info)
    fetch.main()
    assert "WARNING: XOM sector on Yahoo is 'Industrials'" in capsys.readouterr().out
    metadata = json.loads((snapshot / "metadata.json").read_text())
    assert metadata["tickers"]["XOM"]["sector"] == "Industrials"
    assert (snapshot / "prices.csv").is_file()
