#!/usr/bin/env python3
"""Fetch foreign-exchange rates from the Nepal Rastra Bank (NRB) API.

Source: https://www.nrb.org.np/api/forex/v1/rates
The API requires query parameters: ``from``, ``to`` (YYYY-MM-DD),
``per_page`` (1-100) and ``page``.

Outputs (in the project ``data/`` folder):
  * ``nrb_forex_raw_<from>_to_<to>.json`` -- the API response, unchanged
  * ``nrb_forex_rates_<from>_to_<to>.csv`` -- one row per currency per day,
    with buy/sell rates normalised to "per 1 unit of foreign currency"

Usage:
    python src/fetch_rates.py                 # last 31 days up to today
    python src/fetch_rates.py --from 2026-11-10 --to 2026-12-10
"""

import argparse
import csv
import json
import urllib.request
from datetime import date, timedelta
from pathlib import Path

API_URL = "https://www.nrb.org.np/api/forex/v1/rates"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def fetch_rates(from_date: str, to_date: str, per_page: int = 100) -> dict:
    """Call the NRB forex API for a date range and return the parsed JSON."""
    url = (
        f"{API_URL}?from={from_date}&to={to_date}"
        f"&per_page={per_page}&page=1"
    )
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def to_tidy_rows(payload: list[dict]) -> list[dict]:
    """Flatten the nested API payload into one row per currency per day.

    NRB quotes some currencies per 100 units (INR) or per 10 units (JPY);
    buy/sell are divided by ``unit`` so every row is "NPR per 1 unit".
    """
    rows = []
    for day in payload:
        for rate in day["rates"]:
            currency = rate["currency"]
            unit = int(currency["unit"])
            rows.append(
                {
                    "date": day["date"],
                    "currency": currency["iso3"],
                    "currency_name": currency["name"],
                    "unit": unit,
                    "buy_per_unit_npr": round(float(rate["buy"]) / unit, 4),
                    "sell_per_unit_npr": round(float(rate["sell"]) / unit, 4),
                }
            )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch NRB forex rates.")
    parser.add_argument("--from", dest="from_date", default=None,
                        help="Start date, YYYY-MM-DD (default: 30 days ago)")
    parser.add_argument("--to", dest="to_date", default=None,
                        help="End date, YYYY-MM-DD (default: today)")
    args = parser.parse_args()

    today = date.today()
    to_date = args.to_date or today.isoformat()
    from_date = args.from_date or (today - timedelta(days=30)).isoformat()

    print(f"Fetching NRB forex rates {from_date} to {to_date} ...")
    data = fetch_rates(from_date, to_date)
    if data.get("status", {}).get("code") != 200:
        raise SystemExit(f"API error: {data.get('errors', data.get('status'))}")

    payload = data["data"]["payload"]
    print(f"Received {len(payload)} days of rates.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = DATA_DIR / f"nrb_forex_raw_{from_date}_to_{to_date}.json"
    raw_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    rows = to_tidy_rows(payload)
    csv_path = DATA_DIR / f"nrb_forex_rates_{from_date}_to_{to_date}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Saved raw JSON: {raw_path} ({len(payload)} days)")
    print(f"Saved tidy CSV: {csv_path} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
