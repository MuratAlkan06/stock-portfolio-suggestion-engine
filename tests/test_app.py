import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import data_loader

APP = str(Path(__file__).resolve().parent.parent / "app.py")
TICKERS = [f"T{i:02d}" for i in range(12)]
SECTORS = ["Tech", "Health", "Energy", "Utilities"]


def write_snapshot(folder):
    """12 stocks over three days. Stock i rises (i + 1)% and then gives back half of it, so its historical
    return is (i + 1) / 200 and its volatility grows with i: bands are T00-T03, T04-T07, T08-T11, and every
    band has one stock per sector, so each profile picks its whole band."""
    folder.mkdir(exist_ok=True)
    rows = ["Date," + ",".join(TICKERS)]
    for day, step in (("2025-10-31", 0), ("2025-11-03", 1), ("2025-11-04", 0.5)):
        rows.append(day + "," + ",".join(str(100 + (i + 1) * step) for i in range(12)))
    (folder / "prices.csv").write_text("\n".join(rows) + "\n")
    metadata = {
        "download_date": "2026-11-27",
        "yfinance_version": "1.8.0",
        "window": {"first_close": "2025-10-31", "last_close": "2025-11-04"},
        "adjustment": {"auto_adjust": False, "column": "Adj Close"},
        "tickers": {t: {"name": f"{t} Inc.", "sector": SECTORS[i % 4], "industry": "Test"}
                    for i, t in enumerate(TICKERS)},
        "splits": {},
        "notes": [],
    }
    (folder / "metadata.json").write_text(json.dumps(metadata))
    return folder


def run_app(monkeypatch, snapshot, amount=None, profile=None):
    monkeypatch.setattr(data_loader, "DEFAULT_SNAPSHOT_DIR", snapshot)
    at = AppTest.from_file(APP, default_timeout=30).run()
    if amount is not None:
        at.text_input[0].set_value(amount).run()
    if profile is not None:
        at.selectbox[0].set_value(profile).run()
    assert not at.exception
    return at


def headers(at):
    return [h.value for h in at.header]


def markdown(at):
    return "\n".join(m.value for m in at.markdown)


def test_valid_amount_shows_analysis_suggestion_comparison_and_scenario(monkeypatch, tmp_path):
    at = run_app(monkeypatch, write_snapshot(tmp_path / "snapshot"), amount="$10,000")
    assert not at.error
    analysis, suggestion, comparison, scenario = (t.value for t in at.table)
    assert sorted(analysis["Ticker"]) == TICKERS
    assert analysis.set_index("Ticker").loc["T03", "Historical return"] == "2.00%"
    assert "Suggested portfolio: Conservative, \\$10,000.00" in headers(at)
    assert list(suggestion.columns) == ["Ticker", "Weight", "Allocation", "Historical return", "Sector", "Company"]
    assert list(suggestion["Ticker"]) == ["T00", "T01", "T02", "T03", "Total"]
    assert list(suggestion["Weight"]) == ["30.00%", "25.00%", "25.00%", "20.00%", "100.00%"]
    assert list(suggestion["Allocation"]) == ["$3,000.00", "$2,500.00", "$2,500.00", "$2,000.00", "$10,000.00"]
    # 0.30 x 0.5% + 0.25 x 1.0% + 0.25 x 1.5% + 0.20 x 2.0% = 1.175%; equal weights give 1.25%.
    assert "Estimated final value: **\\$10,117.50**" in markdown(at)
    assert "Estimated final value = amount × (1 + portfolio historical return)" in markdown(at)
    assert "the last holding takes any leftover cents" in markdown(at)
    assert list(comparison["Estimated final value"]) == ["$10,117.50", "$10,125.00"]
    assert list(comparison["Historical return"])[1] == "1.25%"
    assert list(scenario["Value after a 10% fall"]) == ["$2,700.00", "$2,250.00", "$2,250.00", "$1,800.00",
                                                        "$9,000.00"]
    assert "Total loss: **\\$1,000.00**" in markdown(at)
    assert "Why these stocks" in headers(at)
    assert "T00 (Tech) is in the Conservative band." in markdown(at)
    assert "How the Conservative profile affected the result" in headers(at)
    assert not at.subheader and not at.caption


@pytest.mark.parametrize("profile, tickers, dollars", [
    ("Balanced", ["T07", "T06", "T05", "T04"], ["$3,500.00", "$3,000.00", "$2,000.00", "$1,500.00"]),
    ("Growth", ["T11", "T10", "T09", "T08"], ["$4,000.00", "$3,000.00", "$2,000.00", "$1,000.00"]),
])
def test_other_profiles(monkeypatch, tmp_path, profile, tickers, dollars):
    at = run_app(monkeypatch, write_snapshot(tmp_path / "snapshot"), amount="10000", profile=profile)
    suggestion = at.table[1].value
    assert list(suggestion["Ticker"]) == tickers + ["Total"]
    assert list(suggestion["Allocation"]) == dollars + ["$10,000.00"]


@pytest.mark.parametrize("amount, phrase", [
    ("", "Please enter an investment amount"),
    ("abc", "plain digits"),
    ("1e5", "plain digits"),
    ("nan", "plain digits"),
    ("0", "cannot be zero"),
    ("-500", "cannot be negative"),
    ("99.99", "below the minimum"),
    ("10,000,000.01", "above the maximum"),
])
def test_invalid_amount_shows_error_and_no_suggestion(monkeypatch, tmp_path, amount, phrase):
    at = run_app(monkeypatch, write_snapshot(tmp_path / "snapshot"), amount=amount)
    assert len(at.error) == 1 and phrase in at.error[0].value
    assert len(at.table) == 1  # the analysis table only
    assert not any(s.startswith("Suggested portfolio") for s in headers(at))
    assert "Stock analysis" in headers(at) and "Disclaimer" in headers(at)


def test_disclaimer_shows_source_window_and_download_date(monkeypatch, tmp_path):
    text = markdown(run_app(monkeypatch, write_snapshot(tmp_path / "snapshot")))
    for phrase in ("Educational only", "not financial advice", "Past performance does not predict future results",
                   "Yahoo Finance via yfinance", "from 2025-10-31 to 2025-11-04", "Downloaded on 2026-11-27"):
        assert phrase in text


@pytest.mark.parametrize("amount", ["10000", "abc"])
def test_strategy_and_limits_show_directly_above_the_disclaimer(monkeypatch, tmp_path, amount):
    at = run_app(monkeypatch, write_snapshot(tmp_path / "snapshot"), amount=amount)
    titles = headers(at)
    assert titles.index("How the strategy works and its limits") == titles.index("Disclaimer") - 1
    text = markdown(at)
    for phrase in ("three risk bands by volatility", "at most two from one sector", "at least three sectors",
                   "fixed weights", "one year of prices", "past results do not predict future ones",
                   "chosen and measured on the same year, which flatters the results", "successful today",
                   "limited diversification", "Volatility is the only risk measure",
                   "Fees, taxes and how stocks move together are ignored"):
        assert phrase in text
    assert text.index("Volatility is the only risk measure") < text.index("Educational only")


def test_missing_snapshot_shows_fetch_instructions(monkeypatch, tmp_path):
    at = run_app(monkeypatch, tmp_path / "missing")
    assert len(at.error) == 1 and "python scripts/fetch_snapshot.py" in at.error[0].value
    assert not at.table and not at.text_input


def test_invalid_snapshot_shows_fetch_instructions(monkeypatch, tmp_path):
    snapshot = write_snapshot(tmp_path / "snapshot")
    (snapshot / "metadata.json").write_text("null")
    at = run_app(monkeypatch, snapshot)
    assert len(at.error) == 1 and "python scripts/fetch_snapshot.py" in at.error[0].value
    assert not at.table
