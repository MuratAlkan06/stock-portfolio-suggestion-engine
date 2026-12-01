# Calculation verification

## Purpose and method

This document checks the numbers the app shows against a separate calculation that does not use the project's code.

- Independent calculation: a separate script that uses only the Python standard library (csv, json, math, decimal, fractions, datetime). It reads the same snapshot files (data/snapshot/prices.csv and metadata.json) and applies the rules written in the README. It imports no project module and no pandas. The script is not kept in the repository.
- App numbers were collected in two ways: (1) by calling the project's functions in a separate process, and (2) from the page rendered by the running app. For (2) the app was started as a local server and driven by a headless browser for all three profiles, with all non-local network access blocked by the operating system for both the server and the browser; Streamlit's AppTest was used as a second reader of the page, also with the network blocked.
- Snapshot: downloaded on 2026-11-27; window 2025-10-31 to 2026-10-30; 251 trading days; 20 tickers; adjusted closes.
- Adjusted price levels depend on the download date: Yahoo rescales earlier adjusted closes whenever a later dividend or split is applied. The figures below belong to the snapshot downloaded on 2026-11-27; a snapshot downloaded on another date can give slightly different numbers.
- Verification date: 2026-11-27. On that date the whole document was verified again from the start, after two changes to the project: the fetch script now stops and writes nothing when the data for any ticker is incomplete, and the explanation gained the shared-sector sentence (section 3.5). Every figure in sections 1 to 3.4 was recomputed and none changed.
- Before and after the change: the previous version of the code (commit 7d26629) and the version verified on 2026-11-27 were both run on this snapshot. The three $10,000 portfolios are identical: the same four stocks in the same order, with the same weights, dollar amounts, returns and final values. The per-stock explanations are identical too, and each profile's summary is the previous text followed by the one new sentence. In that version app.py, metrics.py, portfolio.py and validation.py were byte-identical to the previous version; in strategies.py the only change was ten lines added to the function that writes the explanation.
- Note of 2026-11-30: since the 2026-11-27 verification, app.py has changed only by a fixed-text section, "How the strategy works and its limits", shown above the Disclaimer. The section contains no calculations. The offline check was re-run on 2026-11-30: the 171 automated tests pass with no snapshot present and the network blocked.

Formulas checked:

- Historical return = (last adjusted close - first adjusted close) / first adjusted close.
- Volatility = sample standard deviation (ddof = 1) of daily simple returns x sqrt(252).
- Bands: sort by volatility (ties by ticker); lowest ceil(20/3) = 7 Conservative, highest 7 Growth, middle 6 Balanced.
- Portfolio return = sum of weight x return. Estimated final value = amount x (1 + portfolio return).
- Dollar allocation = amount x weight rounded to cents (half up); the last holding takes the remainder.

Returns and volatilities are written as fractions (0.2794 = 27.94%). "Match" means equal after rounding to four decimal places. The page shows percentages with two decimals, which is the same four decimal places.

## 1. Hand check of historical return

Prices are shown to six decimals; the calculation used the full values in prices.csv.

| Ticker | First adj close (2025-10-31) | Last adj close (2026-10-30) | (last - first) / first | Independent | App | Page shows | Match (4 dp) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AAPL | 269.170410 | 344.368347 | (344.368347 - 269.170410) / 269.170410 = 75.197937 / 269.170410 | 0.279369 | 0.279369 | 27.94% | yes |
| XOM | 110.441795 | 186.075500 | (186.075500 - 110.441795) / 110.441795 = 75.633705 / 110.441795 | 0.684829 | 0.684829 | 68.48% | yes |
| TSLA | 456.559998 | 399.809998 | (399.809998 - 456.559998) / 456.559998 = -56.750000 / 456.559998 | -0.124299 | -0.124299 | -12.43% | yes |
| DUK | 119.072334 | 126.315125 | (126.315125 - 119.072334) / 119.072334 = 7.242790 / 119.072334 | 0.060827 | 0.060827 | 6.08% | yes |
| AMD | 256.119995 | 504.799988 | (504.799988 - 256.119995) / 256.119995 = 248.679993 / 256.119995 | 0.970951 | 0.970951 | 97.10% | yes |

## 2. All 20 stocks

Rank 1 is the lowest volatility. Ranks 1-7 are Conservative, 8-13 Balanced, 14-20 Growth.

| Rank | Ticker | Return (independent) | Return (app) | Page | Volatility (independent) | Volatility (app) | Page | Band (independent) | Band (app) | Match |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | DUK | 0.060827 | 0.060827 | 6.08% | 0.166604 | 0.166604 | 16.66% | Conservative | Conservative | yes |
| 2 | SO | 0.029395 | 0.029395 | 2.94% | 0.178919 | 0.178919 | 17.89% | Conservative | Conservative | yes |
| 3 | KO | 0.401756 | 0.401756 | 40.18% | 0.189624 | 0.189624 | 18.96% | Conservative | Conservative | yes |
| 4 | COST | 0.117177 | 0.117177 | 11.72% | 0.199085 | 0.199085 | 19.91% | Conservative | Conservative | yes |
| 5 | JNJ | 0.479096 | 0.479096 | 47.91% | 0.207411 | 0.207411 | 20.74% | Conservative | Conservative | yes |
| 6 | PG | 0.105670 | 0.105670 | 10.57% | 0.209114 | 0.209114 | 20.91% | Conservative | Conservative | yes |
| 7 | PFE | 0.324967 | 0.324967 | 32.50% | 0.213279 | 0.213279 | 21.33% | Conservative | Conservative | yes |
| 8 | BAC | -0.044415 | -0.044415 | -4.44% | 0.218170 | 0.218170 | 21.82% | Balanced | Balanced | yes |
| 9 | JPM | 0.104176 | 0.104176 | 10.42% | 0.221450 | 0.221450 | 22.14% | Balanced | Balanced | yes |
| 10 | V | 0.223507 | 0.223507 | 22.35% | 0.223055 | 0.223055 | 22.31% | Balanced | Balanced | yes |
| 11 | AAPL | 0.279369 | 0.279369 | 27.94% | 0.241209 | 0.241209 | 24.12% | Balanced | Balanced | yes |
| 12 | CVX | 0.552121 | 0.552121 | 55.21% | 0.241535 | 0.241535 | 24.15% | Balanced | Balanced | yes |
| 13 | XOM | 0.684829 | 0.684829 | 68.48% | 0.263388 | 0.263388 | 26.34% | Balanced | Balanced | yes |
| 14 | HD | -0.108189 | -0.108189 | -10.82% | 0.268712 | 0.268712 | 26.87% | Growth | Growth | yes |
| 15 | MSFT | 0.016211 | 0.016211 | 1.62% | 0.328524 | 0.328524 | 32.85% | Growth | Growth | yes |
| 16 | AMZN | -0.015846 | -0.015846 | -1.58% | 0.336176 | 0.336176 | 33.62% | Growth | Growth | yes |
| 17 | LLY | 0.653200 | 0.653200 | 65.32% | 0.355392 | 0.355392 | 35.54% | Growth | Growth | yes |
| 18 | NVDA | 0.013039 | 0.013039 | 1.30% | 0.374426 | 0.374426 | 37.44% | Growth | Growth | yes |
| 19 | TSLA | -0.124299 | -0.124299 | -12.43% | 0.449203 | 0.449203 | 44.92% | Growth | Growth | yes |
| 20 | AMD | 0.970951 | 0.970951 | 97.10% | 0.691716 | 0.691716 | 69.17% | Growth | Growth | yes |

Result: all 20 rows match (rank order, return, volatility and band). The largest difference between the independent and the app return is 0 at full precision. Company names and sector labels on the page are identical to metadata.json for all 20 rows.

## 3. Portfolios for $10,000

Selection rule: inside the profile's band, take stocks by return, highest first; skip a stock if its sector already has two picks, or has one while another sector has two; stop at four. No band needed widening on this snapshot. Returns and products are shown to six decimals; sums use the full values, so a last digit can differ by one.

### 3.1 Conservative

Band in return order: JNJ, KO, PFE, COST, PG, DUK, SO. Walk: JNJ picked; KO picked; PFE picked; COST skipped (Consumer Defensive had one pick and Healthcare had two); PG skipped (Consumer Defensive had one pick and Healthcare had two); DUK picked. Sectors: 3. Weights 30/25/25/20 assigned lowest volatility first.

| Ticker | Sector | Weight | Dollars (independent) | Dollars (page) | Return r | Weight x r |
| --- | --- | --- | --- | --- | --- | --- |
| DUK | Utilities | 0.30 | $3,000.00 | $3,000.00 | 0.060827 | 0.018248 |
| KO | Consumer Defensive | 0.25 | $2,500.00 | $2,500.00 | 0.401756 | 0.100439 |
| JNJ | Healthcare | 0.25 | $2,500.00 | $2,500.00 | 0.479096 | 0.119774 |
| PFE | Healthcare | 0.20 | $2,000.00 | $2,000.00 | 0.324967 | 0.064993 |
| Total | | 1.00 | $10,000.00 | $10,000.00 | | 0.303454 |

- Portfolio return = 0.30 x 0.060827 + 0.25 x 0.401756 + 0.25 x 0.479096 + 0.20 x 0.324967 = 0.303454. App function: 0.303454. Page: 30.35%.
- Estimated final value = 10,000 x (1 + 0.303454) = $13,034.54. App function: $13,034.54. Page: $13,034.54.
- Equal weight (25% each): (0.060827 + 0.401756 + 0.479096 + 0.324967) / 4 = 0.316661; final value 10,000 x (1 + 0.316661) = $13,166.61. App function: 0.316661 and $13,166.61. Page: 31.67% and $13,166.61.
- Scenario, every holding x 0.90: DUK $2,700.00, KO $2,250.00, JNJ $2,250.00, PFE $1,800.00. Loss = 10% of 10,000 = $1,000.00; remaining = $9,000.00. Page: DUK $2,700.00, KO $2,250.00, JNJ $2,250.00, PFE $1,800.00; total loss $1,000.00; remaining value $9,000.00.
- Result: independent, app functions and page all match.

### 3.2 Balanced

Band in return order: XOM, CVX, AAPL, V, JPM, BAC. Walk: XOM picked; CVX picked; AAPL picked; V picked. Sectors: 3. Weights 35/30/20/15 assigned highest return first.

| Ticker | Sector | Weight | Dollars (independent) | Dollars (page) | Return r | Weight x r |
| --- | --- | --- | --- | --- | --- | --- |
| XOM | Energy | 0.35 | $3,500.00 | $3,500.00 | 0.684829 | 0.239690 |
| CVX | Energy | 0.30 | $3,000.00 | $3,000.00 | 0.552121 | 0.165636 |
| AAPL | Technology | 0.20 | $2,000.00 | $2,000.00 | 0.279369 | 0.055874 |
| V | Financial Services | 0.15 | $1,500.00 | $1,500.00 | 0.223507 | 0.033526 |
| Total | | 1.00 | $10,000.00 | $10,000.00 | | 0.494726 |

- Portfolio return = 0.35 x 0.684829 + 0.30 x 0.552121 + 0.20 x 0.279369 + 0.15 x 0.223507 = 0.494726. App function: 0.494726. Page: 49.47%.
- Estimated final value = 10,000 x (1 + 0.494726) = $14,947.26. App function: $14,947.26. Page: $14,947.26.
- Equal weight (25% each): (0.684829 + 0.552121 + 0.279369 + 0.223507) / 4 = 0.434957; final value 10,000 x (1 + 0.434957) = $14,349.57. App function: 0.434957 and $14,349.57. Page: 43.50% and $14,349.57.
- Scenario, every holding x 0.90: XOM $3,150.00, CVX $2,700.00, AAPL $1,800.00, V $1,350.00. Loss = 10% of 10,000 = $1,000.00; remaining = $9,000.00. Page: XOM $3,150.00, CVX $2,700.00, AAPL $1,800.00, V $1,350.00; total loss $1,000.00; remaining value $9,000.00.
- Result: independent, app functions and page all match.

### 3.3 Growth

Band in return order: AMD, LLY, MSFT, NVDA, AMZN, HD, TSLA. Walk: AMD picked; LLY picked; MSFT picked; NVDA skipped (Technology already had two picks); AMZN picked. Sectors: 3. Weights 40/30/20/10 assigned highest return first.

| Ticker | Sector | Weight | Dollars (independent) | Dollars (page) | Return r | Weight x r |
| --- | --- | --- | --- | --- | --- | --- |
| AMD | Technology | 0.40 | $4,000.00 | $4,000.00 | 0.970951 | 0.388380 |
| LLY | Healthcare | 0.30 | $3,000.00 | $3,000.00 | 0.653200 | 0.195960 |
| MSFT | Technology | 0.20 | $2,000.00 | $2,000.00 | 0.016211 | 0.003242 |
| AMZN | Consumer Cyclical | 0.10 | $1,000.00 | $1,000.00 | -0.015846 | -0.001585 |
| Total | | 1.00 | $10,000.00 | $10,000.00 | | 0.585998 |

- Portfolio return = 0.40 x 0.970951 + 0.30 x 0.653200 + 0.20 x 0.016211 + 0.10 x (-0.015846) = 0.585998. App function: 0.585998. Page: 58.60%.
- Estimated final value = 10,000 x (1 + 0.585998) = $15,859.98. App function: $15,859.98. Page: $15,859.98.
- Equal weight (25% each): (0.970951 + 0.653200 + 0.016211 + (-0.015846)) / 4 = 0.406129; final value 10,000 x (1 + 0.406129) = $14,061.29. App function: 0.406129 and $14,061.29. Page: 40.61% and $14,061.29.
- Scenario, every holding x 0.90: AMD $3,600.00, LLY $2,700.00, MSFT $1,800.00, AMZN $900.00. Loss = 10% of 10,000 = $1,000.00; remaining = $9,000.00. Page: AMD $3,600.00, LLY $2,700.00, MSFT $1,800.00, AMZN $900.00; total loss $1,000.00; remaining value $9,000.00.
- Result: independent, app functions and page all match.

### 3.4 An awkward amount: $12,345.67

| Profile | Dollars (independent = page) | Total | Final value | Equal-weight final value | Loss | Remaining | Match |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Conservative | $3,703.70 + $3,086.42 + $3,086.42 + $2,469.13 | $12,345.67 | $16,092.02 | $16,255.07 | $1,234.57 | $11,111.10 | yes |
| Balanced | $4,320.98 + $3,703.70 + $2,469.13 + $1,851.86 | $12,345.67 | $18,453.40 | $17,715.50 | $1,234.57 | $11,111.10 | yes |
| Growth | $4,938.27 + $3,703.70 + $2,469.13 + $1,234.57 | $12,345.67 | $19,580.21 | $17,359.60 | $1,234.57 | $11,111.10 | yes |

The dollar allocations add up to the amount exactly. The same was true on the page for $100, $100.01, $100.05, $333.33, $777.77, $1,234.57, $10,000.50, $1,234,567.89, $9,999,999.99 and $10,000,000 with every profile, and in 450,015 generated cases run through the same functions the page uses.

Note on cents in the scenario: the loss is 10% of the amount rounded to cents, and the last holding takes the remainder so that the holding values add up to the remaining value. For amounts that are not round, the last holding can therefore differ by one or two cents from its own allocation x 0.90 (Conservative at $12,345.67: the page shows $2,222.21, and $2,469.13 x 0.90 = $2,222.22). The total loss and the remaining value are not affected.

### 3.5 Shared-sector sentence

When two of the four picks share a sector, the profile's explanation ends with one sentence that names the sector and the combined weight of the two stocks. If the pool the stocks were chosen from (the band, plus any stocks added by widening) has exactly three sectors, the sentence also says so, because four stocks from three sectors must share one. The independent script counted the sectors in each pool, found the two picks that share a sector and added their weights. No band was widened on this snapshot, so each pool is the band.

| Profile | Sectors in the band (stocks) | Sectors | Picks that share a sector | Their weights | Sum (independent) | Page | Match |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Conservative | Utilities (DUK, SO); Consumer Defensive (KO, COST, PG); Healthcare (JNJ, PFE) | 3 | JNJ and PFE (Healthcare) | 25.00% + 20.00% | 45.00% | 45.00% | yes |
| Balanced | Financial Services (BAC, JPM, V); Technology (AAPL); Energy (CVX, XOM) | 3 | XOM and CVX (Energy) | 35.00% + 30.00% | 65.00% | 65.00% | yes |
| Growth | Consumer Cyclical (HD, AMZN, TSLA); Technology (MSFT, NVDA, AMD); Healthcare (LLY) | 3 | AMD and MSFT (Technology) | 40.00% + 20.00% | 60.00% | 60.00% | yes |

Sentence shown by the app, the last sentence under "How the ... profile affected the result":

- Conservative: "The Conservative risk band contains only three sectors, so two of the four stocks must share one: the two Healthcare stocks together make up 45.00% of the portfolio."
- Balanced: "The Balanced risk band contains only three sectors, so two of the four stocks must share one: the two Energy stocks together make up 65.00% of the portfolio."
- Growth: "The Growth risk band contains only three sectors, so two of the four stocks must share one: the two Technology stocks together make up 60.00% of the portfolio."

- Result: for all three profiles the sentence expected from the independent numbers is word for word the sentence on the page, in the browser and in AppTest. It appears once per page, and it is the same for every amount tested, because the weights do not depend on the amount.
- The other wordings do not occur on this snapshot. They were checked on synthetic universes run through the project's code and compared with a separate implementation of the rule. A band with four or more sectors and one repeated gives "Two of the four stocks share a sector: the two Alpha stocks together make up 60.00% of the portfolio." A band with exactly three sectors gives "The Growth risk band contains only three sectors, so two of the four stocks must share one: the two Alpha stocks together make up 60.00% of the portfolio." A widened pool with three sectors gives "The widened Growth pool contains only three sectors, so two of the four stocks must share one: the two Alpha stocks together make up 70.00% of the portfolio." Four picks from four different sectors, with or without widening, give no sentence.
- In 6,007 synthetic universes (6,000 generated and 7 written by hand), three profiles each, 5,220 runs could not supply four stocks from three sectors, and the previous and the current version refused them alike. In the other 12,801 the result agreed with the separate implementation every time: no sentence 2,202 times, the "risk band" wording 3,661 times, the "widened pool" wording 4,719 times and the wording without "must share" 2,219 times. The percentage always equalled the sum of the two weights.
- A widened pool never has a repeated sector together with four or more sectors: widening stops as soon as four stocks can be chosen, which is either at three sectors with one repeated or at four stocks from four sectors. This combination occurred 0 times in the 5,458 widened runs.
- Nothing in the sentence is fixed in the code: strategies.py contains no sector name, ticker or percentage for it.

## 4. Acceptance criteria

| # | Criterion | Result | Evidence |
| --- | --- | --- | --- |
| 1 | A valid amount and profile give a suggestion; each invalid input shows an error and no suggestion | PASS | Page read with AppTest: 17 valid inputs (including $10,000, 10,000.50, 100 and 10000000) gave a suggestion with every profile; 44 invalid inputs (blank, text, zero, negative, 99.99, 10000000.01 and others) each gave one inline error, only the analysis table and no stack trace, with every profile. The browser gave the same result for 11 valid inputs and 6 invalid ones (blank, text, zero, negative, 99.99 and 10000000.01). |
| 2 | The analysis table lists every stock with ticker, name, sector and a return matching an independent calculation to 4 dp | PASS | Section 2: 20 of 20 rows match; names and sectors are identical to metadata.json. |
| 3 | Four distinct stocks from at least three sectors, all from the profile's band unless widening is reported | PASS | Section 3: each profile has four distinct stocks from three sectors, all inside its band. On synthetic universes (section 3.5), all 12,801 selections had four distinct stocks from at least three sectors and equalled a separate implementation of the rule; in the 5,458 that needed widening the explanation said so and named the added stocks, and in the other 7,343 every pick was inside the band (0 failures). |
| 4 | Percent allocations total 100% and dollar allocations total exactly the amount | PASS | Weights total 100.00% and dollars equal the amount on the page for twelve amounts x three profiles; 450,015 generated cases, 0 mismatches. |
| 5 | Portfolio return = weighted sum of the four returns; final value = amount x (1 + portfolio return) | PASS | Section 3: 0.303454, 0.494726 and 0.585998 give $13,034.54, $14,947.26 and $15,859.98; independent, app functions and page agree. |
| 6 | Equal-weight comparison shows return and final value for the same four stocks at 25% each | PASS | Section 3: 31.67% / $13,166.61, 43.50% / $14,349.57 and 40.61% / $14,061.29 on the page, equal to the independent figures. |
| 7 | The scenario shows a loss of 10% of the amount and a remaining value of 90% | PASS | For $10,000 the page shows each holding's value, total loss $1,000.00 and remaining value $9,000.00, with the sentence that the loss is 10% whatever the weights are. |
| 8 | Three different portfolios, each with a rule-based explanation; the app runs with the network disabled | PASS | The three profiles give three different sets of four stocks; every fact stated in the explanations (ranks, skipped stocks, band ranges, and the shared sector with its combined weight, section 3.5) was recomputed and is true; with non-local network access blocked the page rendered all three profiles; the server listened on 127.0.0.1 only and the page requested nothing from any other host. On 2026-11-27 the 169 automated tests passed with no snapshot present and the network blocked; on 2026-11-30, after the app.py change noted above, the 171 automated tests passed the same way. |

## 5. Scope and limits

- The snapshot was taken as given: it was not downloaded again or compared with Yahoo. Its calendar was checked: 251 rows, no weekend rows, and the only weekdays without a row are the ten US market holidays in the window.
- The results apply to this snapshot only (see the note on the download date above).
- Pool widening does not occur on this snapshot, so it was checked on synthetic data only. The same holds for the wordings of the shared-sector sentence other than the one in section 3.5.
- The fetch script was not run against Yahoo for this verification. Its change (stop with an error and write nothing if any ticker fails to download, lacks an adjusted close on any trading day, or has no name, sector or industry) was checked by running the unchanged script with the installed yfinance 1.8.0 against prepared responses, with the network blocked. In 20 failure situations, each tried with and without an existing snapshot, it exited with a non-zero status and wrote nothing, and an existing snapshot stayed byte-identical. Successful runs wrote all 20 tickers and the loader read the result. The script has no path left that leaves a ticker out.
- The snapshot used here was written before that change. Its metadata still carries the old `dropped` entry, which is empty and which the loader now ignores. No ticker was missing from it, and the snapshot files were not changed by this verification.
