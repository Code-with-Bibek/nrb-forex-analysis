# Architecture

## Pipeline

```
NRB API (https://www.nrb.org.np/api/forex/v1/rates)
        |
        v
src/fetch_rates.py  -- fetch, paginate, retry, validate dates
        |           -- raw JSON saved unchanged (audit trail)
        |           -- tidy CSV: one row per currency per day,
        |              buy/sell normalised to NPR per 1 unit
        v
data/nrb_forex_raw_<from>_to_<to>.json
data/nrb_forex_rates_<from>_to_<to>.csv
        |
        v
src/analyze.py      -- validate CSV, compute spreads, ranking,
        |              moving average, volatility, window change
        |           -- summary.csv + 3 charts
        v
output/summary.csv, usd_npr_trend.png, top_currencies.png,
window_change.png
        |
        v
tests/              -- unittest: fetch parsing, analysis regressions,
                      CSV vs raw JSON integrity
```

## Design decisions

- **Raw data is never modified.** The API response is saved verbatim as
  JSON next to the tidy CSV. Any number in `findings.md` can be traced
  back to the exact API response it came from, and
  `tests/test_data_integrity.py` checks the CSV against the raw JSON
  row by row.
- **Standard library for fetching.** `fetch_rates.py` uses only
  `urllib`, so fetching works with no install beyond Python itself.
  `pandas` and `matplotlib` are needed only for analysis and charts.
- **No secrets, no config files.** The NRB API is free and needs no key,
  so there is nothing to store. Nothing in this repo reads environment
  variables, credentials, or files outside the project.
- **Dates are the contract.** File names carry the window
  (`<from>_to_<to>`), charts carry a "Source: Nepal Rastra Bank, <from>
  to <to>" note, and `analyze.py` picks the latest CSV by file name.
  A re-fetch of the same window must reproduce the same CSV; this was
  verified live on 10 Dec 2026 (byte-identical).
- **Rounding is display-only.** Statistics are computed from full
  precision values. Display rounding is adaptive: 4 decimals below
  NPR 10 (INR, KRW, JPY, THB), 2 decimals otherwise. Fixed 2-decimal
  rounding previously hid the INR peg value (1.6015 shown as 1.60) and
  KRW's window change (+0.0006 NPR shown as 0.00).
- **Errors fail loudly with a message, not a traceback.** Bad dates,
  reversed or future ranges, empty API responses, missing columns, and
  missing USD rows all exit with a one-line `Error: ...` message.
  Malformed rate rows are skipped with a warning count instead of
  crashing the whole fetch.
- **Pagination is followed.** The v1 fetcher requested page 1 only, so
  any range over 100 days was silently truncated. The v2 fetcher loops
  over all pages (verified live: a 101-day range returned 2 pages,
  2222 rows).

## What is deliberately not here

- No web app, dashboard, or database. The deliverable is a reproducible
  script pipeline plus a written report, which is what a research or
  portfolio project needs. A dashboard is listed in the roadmap, not
  built, because it would add hosting and upkeep for no new analysis.
- No forecasting. Volatility is a descriptive standard deviation, not a
  prediction, and the report says so.
- No live market rates. NRB reference rates are the only source; banks
  and money changers add their own margins, and the report says so.

## Running it

```bash
pip install -r requirements.txt
python src/fetch_rates.py --from 2026-11-10 --to 2026-12-10
python src/analyze.py
python -m unittest discover -s tests -v
```

Python 3.10 or newer. `pandas>=2.0`, `matplotlib>=3.6` (see
`requirements.txt`). Tests use only the standard library.
