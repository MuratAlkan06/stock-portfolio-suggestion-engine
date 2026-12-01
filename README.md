# Stock Portfolio Suggestion Engine

A small educational web app built with Streamlit for a university software-engineering group project.
The user enters an investment amount and picks a risk profile (Conservative, Balanced or Growth). The app
suggests four stocks from a fixed universe of 20 US stocks, using one year of historical prices, and explains
why each stock was chosen.

It is a teaching project: there is no trading, no login and no live data, and the numbers describe the past only.

## Team members

- Murat Alkan
- Vlad Kaplonskii

## Features

- Investment amount as a text field: $100 to $10,000,000; a leading `$`, thousands commas and cents are accepted.
- Risk profile chosen from a fixed list: Conservative, Balanced, Growth.
- Stock analysis table for the whole universe: ticker, company name, sector, historical return, volatility and risk band.
- Suggested portfolio of four stocks with percent and dollar allocations, the portfolio's historical return and an
  estimated final value.
- A rule-based explanation of why each stock was selected and how the risk profile affected the result.
- Equal-weight comparison: the same four stocks at 25% each.
- Scenario: every holding falls 10%, showing each holding's value, the total loss and the remaining value.
- A short fixed text on how the strategy works and its limits, shown above the disclaimer.
- Clear inline error messages for invalid amounts, and a clear message if the price snapshot is missing.
- Runs offline: the app makes no network calls at runtime; it reads a local snapshot.

## Setup

Python 3.11 or newer (tested with 3.14.6). Run every command from the repository root.

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/fetch_snapshot.py
.venv/bin/streamlit run app.py
```

On Windows use `.venv\Scripts\` instead of `.venv/bin/`.

- `scripts/fetch_snapshot.py` downloads the price snapshot once (it needs internet access). It writes
  `data/snapshot/prices.csv` and `data/snapshot/metadata.json`.
- `streamlit run app.py` starts the app at http://localhost:8501. The app makes no network calls at runtime:
  `.streamlit/config.toml` binds the server to localhost and disables Streamlit's usage statistics. The only network
  use in the project is the one-time fetch script above.

Run the tests (they use small synthetic data and need neither the snapshot nor the network):

```
.venv/bin/python -m pytest -v
```

## Dependencies

Pinned in `requirements.txt`:

| Package | Version | Used for |
| --- | --- | --- |
| yfinance | 1.8.0 | the one-time download in `scripts/fetch_snapshot.py` |
| pandas | 3.1.1 | price tables and calculations |
| streamlit | 1.67.0 | the web page |
| pytest | 9.2.0 | tests |

Python version tested: 3.14.6. The tests also pass on Python 3.11.18; 3.11 is the minimum because pandas 3.1.1
needs it.

## Data source

- Source: Yahoo Finance, through the yfinance library (version 1.8.0), downloaded once by
  `scripts/fetch_snapshot.py` in a single batched request, with retry and exponential backoff if Yahoo rate-limits.
- Window: daily closes from 2025-10-31 (first close) to 2026-10-30 (last close). yfinance treats the end date as
  exclusive, so the script requests end 2026-10-31 and checks that the first and last rows are exactly those two
  dates.
- Prices: adjusted closes. The script calls `yf.download` with `auto_adjust=False`, which returns both `Close`
  (split-adjusted) and `Adj Close` (split- and dividend-adjusted). The snapshot stores `Adj Close` only.
- Sector, company name and industry: read from Yahoo through yfinance (`Ticker.info`) at fetch time and saved
  with the prices. The app shows the sector exactly as Yahoo returned it.

The universe (sector as expected from Yahoo):

| Sector | Tickers |
| --- | --- |
| Technology | AAPL, MSFT, NVDA, AMD |
| Healthcare | JNJ, LLY, PFE |
| Financial Services | JPM, BAC, V |
| Consumer Defensive | PG, KO, COST |
| Consumer Cyclical | AMZN, TSLA, HD |
| Energy | XOM, CVX |
| Utilities | DUK, SO |

Cleaning and checks in the fetch script:

1. Stop without writing anything if Yahoo still rate-limits after the retries, if the adjusted-close data is
   missing, or if the rows do not run exactly from 2025-10-31 to 2026-10-30.
2. Stop without writing anything if any ticker failed to download or lacks a complete daily series, that is, is
   missing an adjusted close on any trading day of the window.
3. Record any stock split inside the window in the metadata.
4. Stop without writing anything if Yahoo returns no company name, sector or industry for a ticker.
5. If a sector differs from the expected one above, print a warning and keep Yahoo's value.
6. Write `prices.csv` (ISO dates, one adjusted-close column per ticker) and `metadata.json` (download date,
   yfinance version, window, adjustment setting and column, per-ticker name, sector and industry, splits, notes).

When the script stops, it exits with an error message that names each affected ticker and the reason, and an
existing snapshot is left unchanged. No ticker is ever left out, so every snapshot has all 20 stocks with complete
prices and company details.

The app checks the snapshot again when it loads it and shows a message asking you to run the fetch script if it is
missing or invalid. In the snapshot downloaded on 2026-11-27 all 20 tickers had a complete series (251 trading
days), no split fell inside the window and every sector matched the expected one.

The snapshot is not in the repository (`data/snapshot/` is in `.gitignore`). The repository holds the fetch script
and these instructions instead, so it does not redistribute Yahoo Finance data, and anyone can recreate the data
with one command.

### Data notes

- XOM completed a holding-company reorganisation on 2026-07-01. The company is now ExxonMobil Holdings
  Corporation; the ticker is unchanged.
- Adjusted price levels depend on the download date: Yahoo rescales earlier adjusted closes whenever a later
  dividend or split is applied. Numbers can therefore differ slightly between downloads.

## How the calculations work

- Historical return = (last adjusted close - first adjusted close) / first adjusted close.
- Volatility = sample standard deviation (ddof=1) of daily simple returns x sqrt(252).
- Risk bands: the universe is sorted by volatility (ties by ticker). The lowest third (rounded up) is the
  Conservative band, the highest third (rounded up) the Growth band, the rest the Balanced band. For 20 stocks this
  gives 7 / 6 / 7.
- Selection: inside the profile's band, stocks are taken by historical return, highest first (ties: lower
  volatility, then ticker). A stock is skipped if its sector already has two picks, or if its sector has one pick
  and another sector already has two. The walk stops at four stocks, which always come from at least three sectors.
  Negative returns stay eligible. When two of the four stocks share a sector, the explanation names that sector and
  their combined weight, and says when the pool has only three sectors, so that two stocks had to share one.
- Widening: if the band cannot give four stocks this way, the pool grows one stock at a time with the nearest stock
  by volatility rank (towards lower volatility first, higher only when none is left) and the whole pool is walked
  again. The explanation says when this happens and names the added stocks.
- Weights: Conservative 30/25/25/20, assigned lowest volatility first. Balanced 35/30/20/15 and Growth
  40/30/20/10, assigned highest return first.
- Dollar allocation = amount x weight, rounded to cents; the last holding takes the remainder, so the allocations
  add up to the amount exactly. Fractional shares are assumed, so no share counts are shown.
- Portfolio return = sum of weight x historical return. Estimated final value = amount x (1 + portfolio return).
- Equal-weight comparison: the same four stocks at 25% each.
- Scenario: every holding falls 10%, so the loss is 10% of the amount whatever the weights are.

Money is handled as exact decimals rounded to cents. All selection, allocation and explanation text comes from
fixed rules and templates.

## Disclaimer

Educational only. This is not financial advice. Past performance does not predict future results.

## Project documents

- Report: [Stock_Portfolio_Suggestion_Engine_Report.pdf](docs/report/Stock_Portfolio_Suggestion_Engine_Report.pdf) ([.docx](docs/report/Stock_Portfolio_Suggestion_Engine_Report.docx))
- Presentation: [Stock_Portfolio_Presentation.pdf](docs/slides/Stock_Portfolio_Presentation.pdf)
- Loom video: [Project walkthrough](https://www.loom.com/share/e6e6ff1f380e4aba8482473e8e33de65)

See also `AI_USE.md`, `docs/module_apis.md`, `docs/test_results.md`, `docs/calculation_verification.md` and
`docs/screenshots/`.

## License

MIT, see `LICENSE`. The license covers the code only; the Yahoo Finance price data is not included in the repository.
