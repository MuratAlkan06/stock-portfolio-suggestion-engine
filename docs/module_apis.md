# Module APIs

The app has three layers in a single process:

| Layer | Modules |
| --- | --- |
| UI | `app` |
| Logic | `metrics`, `strategies`, `portfolio`, `validation` |
| Data | `data_loader` (and the one-time `scripts/fetch_snapshot.py`, which is not part of the running app) |

Dependencies point downwards only: `app` uses the logic and data modules; `metrics` uses `strategies.assign_bands`;
`validation` uses the profile names from `strategies`. Money values are `decimal.Decimal` rounded to cents; returns
and volatilities are floats (0.05 means 5%).

## data_loader (data layer)

Loads and validates the local snapshot written by `scripts/fetch_snapshot.py`.

Constants: `ROOT` (the repository folder, where the module is), `DEFAULT_SNAPSHOT_DIR` (the `data/snapshot` folder
in `ROOT`), `REQUIRED_KEYS` (the keys `metadata.json` must have: `download_date`, `yfinance_version`, `window`,
`adjustment`, `tickers`, `splits`, `notes`; other keys are ignored, such as `dropped` in snapshots written by
earlier versions of the fetch script).

### `class SnapshotError(Exception)`

Raised when the snapshot is missing or invalid. The message says what is wrong and shows no absolute local path.

### `load_snapshot(path=DEFAULT_SNAPSHOT_DIR)`

- Input: `path`, a folder (str or Path) containing `prices.csv` and `metadata.json`.
- Output: a tuple `(prices, metadata)`. `prices` is a pandas DataFrame with an ISO-date string index (`Date`) and
  one adjusted-close column per ticker. `metadata` is the parsed `metadata.json` dict.
- Errors: only `SnapshotError`, never another exception, if: either file is missing (the message names the file
  relative to the repository, for example `data/snapshot/prices.csv`, or only its file name if the folder is outside
  the repository); a file cannot be read (`OSError`; the message gives the reason without the path), is too deeply
  nested to parse (`RecursionError`) or cannot be parsed; `metadata.json` is not a JSON object or lacks a required
  key; `tickers` or `window` is not a JSON object; the price columns do not match the tickers in the metadata; a
  ticker entry is not an object, or its `name`, `sector` or `industry` is not a non-empty string; there are fewer
  than two dates, or the dates are not unique and ascending; the first and last dates differ from
  `window.first_close` and `window.last_close`; any price is non-numeric or boolean, missing, infinite, or not
  greater than 0.

## metrics (logic layer)

Per-stock historical return and annualised volatility, and the analysis table.

Constant: `TRADING_DAYS_PER_YEAR = 252`.

### `historical_return(prices)`

- Input: `prices`, a DataFrame of adjusted closes (rows are dates in ascending order, one column per ticker).
- Output: a pandas Series, ticker -> (last close - first close) / first close.
- Errors: none raised on purpose; expects validated prices (see `load_snapshot`).

### `annualized_volatility(prices)`

- Input: `prices`, as above.
- Output: a pandas Series, ticker -> sample standard deviation (ddof=1) of the daily simple returns x sqrt(252).
- Errors: none raised on purpose.

### `build_metrics_table(prices, metadata)`

- Input: `prices` as above; `metadata` with `metadata["tickers"][ticker]["name"]` and `["sector"]` for every column.
- Output: a DataFrame with one row per ticker and columns `ticker`, `name`, `sector`, `return`, `volatility`,
  `band`, sorted by volatility then ticker. `band` comes from `strategies.assign_bands`.
- Errors: `KeyError` if a price column has no metadata entry (cannot happen after `load_snapshot`).

## strategies (logic layer)

Risk bands, and one selection strategy per risk profile behind a common interface (Strategy pattern), including
the explanation text.

Constants: `CONSERVATIVE`, `BALANCED`, `GROWTH` (the profile and band names), `BANDS` (the three names from lowest
to highest volatility), `PICKS = 4`, `MAX_PER_SECTOR = 2`.

### `assign_bands(volatility)`

- Input: `volatility`, a mapping ticker -> volatility (dict or Series).
- Output: a dict ticker -> band name. The lowest ceil(N/3) volatilities are Conservative, the highest ceil(N/3)
  Growth, the rest Balanced; equal volatilities are ordered by ticker A-Z.
- Errors: none.

### `class Selection` (frozen dataclass)

Fields: `profile` (str); `tickers` (tuple of the four tickers in weight order); `weights` (tuple of four Decimals,
same order); `widened_with` (tuple of tickers added to the pool by widening, in the order they were added; empty if
the band was enough. A stock added by widening is not necessarily picked).

### `class Strategy` (abstract)

Class attributes: `profile` (band name), `weights` (four Decimals summing to 1), `weight_basis` (`(direction,
measure)` used in the explanation text, for example `("lowest", "volatility")`).

`select(self, table)`

- Input: `table`, a DataFrame with columns `ticker`, `sector`, `return`, `volatility`, `band` (for example from
  `build_metrics_table`).
- Output: a `Selection`. Inside the profile's band, stocks are taken by return, highest first (ties: lower
  volatility, then ticker); a stock is skipped if its sector already has two picks, or has one while another sector
  has two; stop at four. If the band cannot give four, the pool is widened one stock at a time with the nearest
  stock by volatility rank (lower volatility first, higher only when none is left) and the whole pool is walked
  again. The picks are then ordered by `weight_order`.
- Errors: `ValueError` if even the whole universe cannot give four stocks from at least three sectors.

`explain(self, table, selection)`

- Input: the same `table` and the `Selection` returned by `select` on it.
- Output: a tuple `(reasons, summary)`. `reasons` is a list of four strings in weight order; each gives the stock's
  sector, band (marked when it is outside the profile's band and came in by widening), volatility, historical return
  and its rank within the pool, and its weight with the reason for that weight. `summary` is one paragraph: which
  volatility band the profile uses and its range, whether and how the pool was widened (naming the stocks added and
  the picks from outside the band), the sector rule, which higher-return stocks the sector rule skipped and why, and
  how the weights are assigned. When two picks share a sector, it ends with one sentence naming the sector and the
  two picks' combined weight; if the pool used for selection (the band plus any stocks added by widening) has exactly
  three sectors, that sentence also says the pool (the risk band, or the widened pool) contains only three sectors,
  so two of the four stocks must share one. All text comes from fixed templates.
- Errors: none for a `Selection` produced by `select` on the same table.

`weight_order(self, picks)` (abstract)

- Input: `picks`, the four selected rows of the table.
- Output: the same rows in the order the profile's weights are assigned.

### `class ConservativeStrategy(Strategy)`

`profile = "Conservative"`, `weights = (0.30, 0.25, 0.25, 0.20)`, `weight_order`: lowest volatility first.

### `class BalancedStrategy(Strategy)`

`profile = "Balanced"`, `weights = (0.35, 0.30, 0.20, 0.15)`, `weight_order`: highest return first.

### `class GrowthStrategy(Strategy)`

`profile = "Growth"`, `weights = (0.40, 0.30, 0.20, 0.10)`, `weight_order`: highest return first.

### `get_strategy(profile)`

- Input: `profile`, one of `"Conservative"`, `"Balanced"`, `"Growth"`.
- Output: a new instance of the matching strategy class.
- Errors: `ValueError` for any other name.

## portfolio (logic layer)

Dollar allocations, portfolio return, estimated final value, equal-weight comparison and the 10% scenario.

Constants: `CENT = Decimal("0.01")`, `SCENARIO_DROP = Decimal("0.10")`. Rounding is half up.

### `allocate(amount, weights)`

- Input: `amount` (number or Decimal), `weights` (sequence of numbers or Decimals).
- Output: a list of Decimals, one per weight: amount x weight rounded to cents, with the last holding taking the
  remainder so the list adds up to the amount (rounded to cents) exactly.
- Errors: `ValueError` if `weights` is empty or does not sum to exactly 1.

### `portfolio_return(weights, returns)`

- Input: `weights` and `returns`, sequences of the same length.
- Output: a float, the sum of weight x return.
- Errors: `ValueError` if the lengths differ.

### `final_value(amount, ret)`

- Input: `amount` (number or Decimal), `ret` (a return as a float).
- Output: a Decimal, amount x (1 + ret) rounded to cents.
- Errors: none for numeric input.

### `equal_weight_comparison(amount, returns)`

- Input: `amount`, and `returns` of the selected stocks.
- Output: a tuple `(ret, value)`: the portfolio return (float) with every stock at the same weight (25% each for
  four stocks), and its estimated final value (Decimal, via `final_value`).
- Errors: `ZeroDivisionError` (`decimal.DivisionByZero`) if `returns` is empty.

### `scenario_drop(allocations)`

- Input: `allocations`, the dollar amounts per holding (for example from `allocate`).
- Output: a tuple `(values, loss, remaining)`: `values` is a list of Decimals, each holding after a 10% fall rounded
  to cents, with the last holding taking the remainder; `loss` is 10% of the total rounded to cents; `remaining` is
  the total minus `loss`. `values` always adds up to `remaining`.
- Errors: none for numeric input.

## validation (logic layer)

Validates the user's inputs.

Constants: `PROFILES = ["Conservative", "Balanced", "Growth"]` (the select-box options), `MIN_AMOUNT =
Decimal("100")`, `MAX_AMOUNT = Decimal("10000000")`, `CENT`, `NUMBER` (the regular expression for an accepted
number: optional sign, ASCII digits with optional thousands commas, optional decimals).

### `parse_amount(text)`

- Input: `text`, the string typed by the user (None is treated as blank).
- Output: `(amount, None)` with `amount` a Decimal rounded to cents, or `(None, message)`. Surrounding spaces, a
  leading `$` (also after a minus sign) and thousands commas are accepted. The range check uses the value as typed,
  before rounding.
- Messages:
  - blank: "Please enter an investment amount."
  - not plain digits (including exponents such as 1e5, nan, inf, misplaced commas):
    "Enter the amount in plain digits, for example 10000 or $10,000.00."
  - zero: "The amount cannot be zero. The minimum is $100."
  - negative: "The amount cannot be negative. The minimum is $100."
  - below $100: "The amount is below the minimum of $100."
  - above $10,000,000: "The amount is above the maximum of $10,000,000."
- Errors: never raises.

## app (UI layer)

The single Streamlit page; run it with `streamlit run app.py`. It is a script, not imported by other modules. In
order it shows: title and description, the amount text field and the profile select box, the stock analysis table,
then (only for a valid amount) the suggestion (columns Ticker, Weight, Allocation, Historical return, Sector,
Company), why these stocks, how the profile affected the result, the equal-weight comparison and the 10% scenario,
then (for any amount) a fixed text on how the strategy works and its limits, and finally the disclaimer with data
source, window and download date. The title is the only level-1 heading; every section has a level-2 heading
(`st.header`). An invalid amount shows an inline error under the amount field. A missing or invalid snapshot raises
`SnapshotError`, the only exception the page catches for snapshot problems; it shows an error asking the user to run
`python scripts/fetch_snapshot.py` and stops the page.

Page functions:

| Function | Input | Output |
| --- | --- | --- |
| `load_universe(path)` | snapshot folder | `(metrics table, metadata)`; cached with `st.cache_data`; raises `SnapshotError` |
| `escape(body)` | text | the text with `$` escaped so Streamlit Markdown does not read it as maths |
| `money(value)` | number | text such as `$1,234.56` |
| `percent(value)` | fraction | text such as `12.34%` |
| `show_analysis(table)` | metrics table | draws the analysis table |
| `show_suggestion(table, amount, profile)` | metrics table, Decimal amount, profile name | draws the suggestion, why these stocks, how the profile affected the result, the comparison and the scenario; shows an error instead if `select` raises `ValueError` |
| `show_strategy_and_limits()` | none | draws the fixed text on how the strategy works and its limits |
| `show_disclaimer(metadata)` | snapshot metadata | draws the disclaimer and data details |
