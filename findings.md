# Findings - NRB Forex Rates, 10 Nov to 10 Dec 2026

All numbers below were computed by `src/analyze.py` from the real NRB API
data in `data/nrb_forex_rates_2026-11-10_to_2026-12-10.csv`
(22 currencies x 31 days = 682 rows). Nothing here is estimated or invented.
Full per-currency table: `output/summary.csv`. Every number in this file is
also locked in by a regression test in `tests/test_analyze.py`, and the CSV
is checked row by row against the raw API response in
`tests/test_data_integrity.py`.

## 1. USD/NPR

| Measure | Value |
|---|---|
| Sell rate, 10 Nov 2026 | NPR 150.59 |
| Sell rate, 10 Dec 2026 | NPR 148.36 |
| Change over window | -2.23 NPR (-1.48%) |
| Highest sell rate in window | NPR 151.09 |
| Lowest sell rate in window | NPR 147.88 |
| Latest 7-day moving average (sell) | NPR 148.80 |
| Volatility (std dev of daily % change) | 0.318% |
| Largest single-day move | 0.74% |

The dollar weakened against the rupee through the window, with the fall
concentrated in mid-November (from about 151.1 around 14-16 Nov down to
about 148.6 by 21 Nov), then mostly flat around 148-149 for the rest of
the period.

## 2. USD/NPR buy-sell spread

The spread was **exactly NPR 0.60 on all 31 days** - mean, minimum and
maximum are all 0.60 NPR (0.403% of the buy rate). NRB's published USD
spread does not vary day to day in this window. (Other currencies' spreads
do vary slightly; e.g. KWD averages NPR 1.94, GBP NPR 0.79.)

## 3. Ranking by sell rate, 10 Dec 2026 (NPR per 1 unit)

| Rank | Currency | Sell rate (NPR) |
|---|---|---|
| 1 | KWD - Kuwaiti Dinar | 479.51 |
| 2 | BHD - Bahrain Dinar | 393.50 |
| 3 | OMR - Omani Rial | 385.34 |
| 4 | GBP - UK Pound Sterling | 193.23 |
| 5 | CHF - Swiss Franc | 173.58 |
| 6 | EUR - European Euro | 161.24 |
| 7 | USD - U.S. Dollar | 148.36 |
| 8 | SGD - Singapore Dollar | 114.68 |
| 9 | CAD - Canadian Dollar | 104.09 |
| 10 | AUD - Australian Dollar | 97.73 |

The three Gulf dinar/rial currencies are worth far more per unit than any
other currency in the set - KWD is worth about 3.2x the USD.

## 4. Change over the window (sell rate, %)

All 22 currencies, sorted by change. One currency gained, one was flat,
and 20 lost value against the NPR:

| Currency | Change |
|---|---|
| KRW - South Korean Won | +0.54% |
| INR - Indian Rupee | 0.00% |
| HKD - Hong Kong Dollar | -1.30% |
| QAR - Qatari Riyal | -1.40% |
| BHD - Bahrain Dinar | -1.44% |
| USD - U.S. Dollar | -1.48% |
| OMR - Omani Rial | -1.48% |
| AED - UAE Dirham | -1.49% |
| CNY - Chinese Yuan | -1.51% |
| SAR - Saudi Arabian Riyal | -1.52% |
| KWD - Kuwaiti Dinar | -1.85% |
| SGD - Singapore Dollar | -2.54% |
| CAD - Canadian Dollar | -2.67% |
| THB - Thai Baht | -2.67% |
| MYR - Malaysian Ringgit | -3.26% |
| JPY - Japanese Yen | -3.46% |
| EUR - European Euro | -4.34% |
| DKK - Danish Kroner | -4.35% |
| GBP - UK Pound Sterling | -4.37% |
| CHF - Swiss Franc | -5.70% |
| AUD - Australian Dollar | -6.01% |
| SEK - Swedish Kroner | -6.46% |

**Correction to the first version of this file:** v1 said "every currency
except INR lost value". That was wrong. The Korean won **gained 0.54%**
(sell rate NPR 0.1117 to NPR 0.1123 per KRW 1), and v1's table also left
out 7 currencies (SGD, KWD, CNY, OMR, BHD, HKD, KRW). The table above is
complete, and a regression test now fails if any of these numbers change.

**INR/NPR was completely flat** - NPR 1.6015 per INR 1 on every day
(quoted by NRB as 160.15 per INR 100). The Gulf currencies (QAR, AED, SAR)
fell almost exactly in line with the USD (-1.4% to -1.5%), as expected for
currencies tied to the dollar.

## 5. Volatility and biggest single-day movers

Volatility = standard deviation of daily % changes in the sell rate.

| Currency | Volatility | Largest single-day move |
|---|---|---|
| AUD | 0.692% | 1.63% |
| SEK | 0.560% | 1.56% |
| KRW | 0.511% | 1.45% |
| THB | 0.483% | 1.37% |
| GBP | 0.447% | 1.02% |
| EUR | 0.408% | 1.09% |
| USD | 0.318% | 0.74% |
| INR | 0.000% | 0.00% |

AUD and SEK were the most volatile in the window; USD was among the
calmest, and INR did not move at all.

## What this does not say

- These are NRB reference rates, not the rates a bank or money changer
  would actually offer you.
- A 31-day window is short. The falls above describe this month only;
  they say nothing about where rates go next.
- The fixed NPR 0.60 USD spread is a feature of how NRB publishes its
  rates, not a claim about market spreads.
- KRW's +0.54% gain is small (NPR 0.0006 per won) and within the range of
  its normal daily moves (volatility 0.511%); it is a fact about this
  window, not a trend.
