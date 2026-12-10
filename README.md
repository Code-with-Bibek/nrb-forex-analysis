# NRB Forex Analysis

Analysis of Nepal Rastra Bank (NRB) foreign-exchange rates against the
Nepali Rupee (NPR), using real data fetched live from the official NRB API.

**Author:** Bibek Lamichhane ([Code-with-Bibek](https://github.com/Code-with-Bibek)),
first-year Data Science student, Nepal.

## What it does

1. **Fetches** daily buy/sell rates for 22 currencies from the NRB API
   (`src/fetch_rates.py`) and saves the raw JSON plus a tidy CSV in `data/`.
2. **Analyses** the rates (`src/analyze.py`):
   - USD/NPR daily buy–sell spread (NPR and %)
   - currencies ranked by sell rate on the latest date
   - 7-day simple moving average of the USD/NPR sell rate
   - volatility (standard deviation of daily % changes) and biggest
     single-day movers
3. **Outputs** a summary table (`output/summary.csv`) and two charts
   (`output/usd_npr_trend.png`, `output/top_currencies.png`).

## Data source

- **Source:** Nepal Rastra Bank foreign exchange rates API —
  <https://www.nrb.org.np/api/forex/v1/rates>
- **Window in this repo:** 10 Nov 2026 – 10 Dec 2026 (31 days)
- **Coverage:** 22 currencies × 31 days = 682 rows. Rates are quoted by NRB
  per 1 unit, except INR (per 100) and JPY (per 10); the tidy CSV normalises
  everything to NPR per 1 unit.
- **Fetched:** 10 Dec 2026. Re-run the fetch script any time to get fresh data.

## How to run

```bash
pip install -r requirements.txt

# 1. Fetch the latest 31 days of rates
python src/fetch_rates.py

#    ... or a specific window:
python src/fetch_rates.py --from 2026-11-10 --to 2026-12-10

# 2. Analyse the latest CSV in data/ and build the charts
python src/analyze.py
```

Requires Python 3.10+.

## Findings (10 Nov – 10 Dec 2026)

Full numbers: see [findings.md](findings.md) and `output/summary.csv`.

- **USD/NPR fell 1.48%** — sell rate from NPR 150.59 (10 Nov) to NPR 148.36
  (10 Dec). High 151.09, low 147.88.
- **The USD buy–sell spread was exactly NPR 0.60 on every one of the
  31 days** (0.403% of the buy rate) — NRB holds a fixed spread.
- **INR/NPR did not move at all** — sell rate NPR 1.6015 per INR 1 on all
  31 days (the pegged rate, quoted as 160.15 per INR 100).
- **Every other currency weakened against the NPR** over the window.
  The largest falls: SEK −6.46%, AUD −6.01%, CHF −5.70%, GBP −4.37%,
  EUR −4.34%. The Gulf currencies moved least (QAR −1.40%, AED −1.49%,
  SAR −1.52%), tracking the dollar.
- **Most valuable per 1 unit on 10 Dec 2026:** KWD 479.51, BHD 393.50,
  OMR 385.34, GBP 193.23, CHF 173.58 NPR.
- **Most volatile:** AUD (daily % change std dev 0.692%), SEK (0.560%),
  THB (0.483%). USD was among the calmest (0.318%).

## Project structure

```
nrb-forex-analysis/
├── README.md
├── findings.md
├── LICENSE
├── requirements.txt
├── .gitignore
├── src/
│   ├── fetch_rates.py   # fetch NRB API -> data/ (raw JSON + tidy CSV)
│   └── analyze.py       # spreads, ranking, moving average, volatility, charts
├── data/
│   ├── nrb_forex_raw_2026-11-10_to_2026-12-10.json
│   └── nrb_forex_rates_2026-11-10_to_2026-12-10.csv
└── output/
    ├── summary.csv
    ├── usd_npr_trend.png
    └── top_currencies.png
```

## Notes and limitations

- Rates are NRB's published reference rates, not live market/trading rates.
- NRB publishes one rate per calendar day in this window (including
  weekends), so the 31-day window has no gaps.
- Volatility here is the standard deviation of daily percentage changes in
  the sell rate — a simple descriptive measure, not a forecast.
- This is a descriptive analysis only; it makes no prediction about where
  rates will go next.

## License

MIT — see [LICENSE](LICENSE).
