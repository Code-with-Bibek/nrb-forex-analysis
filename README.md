# NRB Forex Analysis

Analysis of Nepal Rastra Bank (NRB) foreign-exchange rates against the
Nepali Rupee (NPR), using real data fetched live from the official NRB API.

**Author:** Bibek Lamichhane ([Code-with-Bibek](https://github.com/Code-with-Bibek)),
first-year Data Science student, Nepal.

## What it does

1. **Fetches** daily buy/sell rates for 22 currencies from the NRB API
   (`src/fetch_rates.py`) and saves the raw JSON plus a tidy CSV in `data/`.
   Pagination, retries, and date validation are built in, so ranges longer
   than 100 days work too.
2. **Analyses** the rates (`src/analyze.py`):
   - USD/NPR daily buy-sell spread (NPR and %)
   - currencies ranked by sell rate on the latest date
   - 7-day simple moving average of the USD/NPR sell rate
   - volatility (standard deviation of daily % changes) and biggest
     single-day movers
   - change over the window for every currency, gainers included
3. **Outputs** a summary table (`output/summary.csv`) and three charts
   (`output/usd_npr_trend.png`, `output/top_currencies.png`,
   `output/window_change.png`).
4. **Tests** (`tests/`, stdlib `unittest`, no extra install) check the
   fetch parsing, the analysis, and that the CSV matches the raw API
   response row by row. Published findings are locked in by regression
   tests, so a future change that alters a number fails loudly.

## Data source

- **Source:** Nepal Rastra Bank foreign exchange rates API -
  <https://www.nrb.org.np/api/forex/v1/rates>
- **Window in this repo:** 10 Nov 2026 - 10 Dec 2026 (31 days)
- **Coverage:** 22 currencies x 31 days = 682 rows. Rates are quoted by NRB
  per 1 unit, except INR (per 100) and JPY (per 10); the tidy CSV normalises
  everything to NPR per 1 unit.
- **Fetched:** 10 Dec 2026. Re-run the fetch script any time to get fresh data.
  A re-fetch of this exact window on 10 Dec 2026 returned byte-identical
  data, so the analysis is reproducible.

## How to run

```bash
pip install -r requirements.txt

# 1. Fetch the latest 31 days of rates
python src/fetch_rates.py

#    ... or a specific window:
python src/fetch_rates.py --from 2026-11-10 --to 2026-12-10

# 2. Analyse the latest CSV in data/ and build the charts
python src/analyze.py

# 3. Run the tests (stdlib unittest, no extra install)
python -m unittest discover -s tests -v
```

Requires Python 3.10+.

## Findings (10 Nov - 10 Dec 2026)

Full numbers: see [findings.md](findings.md) and `output/summary.csv`.

- **USD/NPR fell 1.48%** - sell rate from NPR 150.59 (10 Nov) to NPR 148.36
  (10 Dec). High 151.09, low 147.88.
- **The USD buy-sell spread was exactly NPR 0.60 on every one of the
  31 days** (0.403% of the buy rate) - NRB holds a fixed spread.
- **INR/NPR did not move at all** - sell rate NPR 1.6015 per INR 1 on all
  31 days (the pegged rate, quoted as 160.15 per INR 100).
- **20 of 22 currencies weakened against the NPR** over the window.
  The largest falls: SEK -6.46%, AUD -6.01%, CHF -5.70%, GBP -4.37%,
  EUR -4.34%. The Gulf currencies moved least (QAR -1.40%, AED -1.49%,
  SAR -1.52%), tracking the dollar. **KRW was the one gainer, +0.54%.**
- **Most valuable per 1 unit on 10 Dec 2026:** KWD 479.51, BHD 393.50,
  OMR 385.34, GBP 193.23, CHF 173.58 NPR.
- **Most volatile:** AUD (daily % change std dev 0.692%), SEK (0.560%),
  THB (0.483%). USD was among the calmest (0.318%).

## Project structure

```
nrb-forex-analysis/
├── README.md
├── findings.md
├── ARCHITECTURE.md
├── LICENSE
├── requirements.txt
├── .gitignore
├── src/
│   ├── fetch_rates.py   # fetch NRB API -> data/ (raw JSON + tidy CSV)
│   └── analyze.py       # spreads, ranking, moving average, volatility, charts
├── tests/
│   ├── test_fetch_rates.py    # parsing, validation, pagination, errors
│   ├── test_analyze.py        # rounding, validation, finding regressions
│   ├── test_data_integrity.py # CSV vs raw API response, row by row
│   └── test_audit.py        # December 2026 deep audit regressions
├── data/
│   ├── nrb_forex_raw_2026-11-10_to_2026-12-10.json
│   └── nrb_forex_rates_2026-11-10_to_2026-12-10.csv
└── output/
    ├── summary.csv
    ├── usd_npr_trend.png
    ├── top_currencies.png
    └── window_change.png
```

## Notes and limitations

- Rates are NRB's published reference rates, not live market/trading rates.
- NRB publishes one rate per business day (Sunday-Friday). In this window
  there happens to be a rate for every calendar day, so the 31-day window
  has no gaps; other windows may have fewer publication days, and the
  scripts warn about that instead of silently assuming daily data.
- Volatility here is the standard deviation of daily percentage changes in
  the sell rate - a simple descriptive measure, not a forecast.
- This is a descriptive analysis only; it makes no prediction about where
  rates will go next.

## December 2026 deep audit fixes

A line by line audit reproduced and fixed several ways bad data could
slip through, each pinned by a regression test in `tests/test_audit.py`.
Published findings and `output/summary.csv` are unchanged.

- NaN and infinite buy or sell rates passed tidy conversion, because
  NaN fails every comparison. They are now rejected as malformed,
  along with fractional units, empty currency codes, undated days,
  and duplicate rows for the same currency and day.
- The analyser now rejects zero or negative buy rates (which made the
  spread percentage infinite), duplicate currency days, and
  unparseable dates, instead of computing statistics from them.
- A currency seen on a single day reported NaN volatility in
  `summary.csv`; it now reports 0.0.
- Malformed API status or pagination blocks raised raw tracebacks or
  could send the fetcher through thousands of pages; both now fail
  with a clean error.
- The latest CSV is chosen by the window end date in its filename,
  and the matplotlib Agg backend is selected before pyplot loads, so
  chart generation works on headless machines.

## License

MIT - see [LICENSE](LICENSE).
