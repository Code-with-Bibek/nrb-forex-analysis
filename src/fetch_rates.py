#!/usr/bin/env python3
"""Fetch foreign-exchange rates from the Nepal Rastra Bank (NRB) API.

Source: https://www.nrb.org.np/api/forex/v1/rates
The API is free and needs no key. It takes query parameters ``from`` and
``to`` (YYYY-MM-DD), ``per_page`` (1-100) and ``page``. One record in the
payload is one publication day; NRB publishes one rate per business day
(Sunday-Friday), and weekends/holidays carry the previous day's rate, so a
31-day window can return fewer than 31 publication days.

Outputs (in the project ``data/`` folder):
  * ``nrb_forex_raw_<from>_to_<to>.json`` -- the API response, unchanged
  * ``nrb_forex_rates_<from>_to_<to>.csv`` -- one row per currency per day,
    with buy/sell rates normalised to "per 1 unit of foreign currency"

Usage:
    python src/fetch_rates.py                 # last 31 days up to today
    python src/fetch_rates.py --from 2026-11-10 --to 2026-12-10
    python src/fetch_rates.py --from 2026-01-01 --to 2026-12-10  # paginated
"""

import argparse
import csv
import math
import re
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

API_URL = "https://www.nrb.org.np/api/forex/v1/rates"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"

MAX_PER_PAGE = 100
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 2
MAX_RANGE_DAYS = 366


class FetchError(Exception):
    """Raised when the NRB API cannot be used (network, HTTP, bad data)."""


def parse_date(value: str, label: str) -> date:
    """Parse a YYYY-MM-DD date or raise a clear FetchError."""
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise FetchError(
            f"Invalid {label} date {value!r}: expected YYYY-MM-DD, "
            "for example 2026-11-10."
        )


def validate_range(from_date: date, to_date: date) -> None:
    """Reject reversed, future, or over-long date ranges before any call."""
    if from_date > to_date:
        raise FetchError(
            f"Start date {from_date} is after end date {to_date}."
        )
    today = date.today()
    if to_date > today:
        raise FetchError(
            f"End date {to_date} is in the future (today is {today}). "
            "NRB publishes rates for past days only."
        )
    if (to_date - from_date).days > MAX_RANGE_DAYS:
        raise FetchError(
            f"Date range is longer than {MAX_RANGE_DAYS} days. Split it into "
            "smaller windows; the NRB API paginates and very long ranges "
            "are slow."
        )


def _fetch_page(from_date: str, to_date: str, page: int,
                per_page: int = MAX_PER_PAGE) -> dict:
    """Fetch one page of the NRB API, retrying transient failures."""
    url = (
        f"{API_URL}?from={from_date}&to={to_date}"
        f"&per_page={per_page}&page={page}"
    )
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)
    raise FetchError(
        f"Could not reach the NRB API after {MAX_RETRIES} attempts "
        f"({url}): {last_error}. Check your connection and try again."
    )


def fetch_rates(from_date: str, to_date: str) -> dict:
    """Call the NRB forex API for a date range and return the parsed JSON.

    Follows pagination until every page is collected, so ranges longer
    than ``MAX_PER_PAGE`` days are complete instead of silently truncated.
    """
    first = _fetch_page(from_date, to_date, page=1)
    _check_status(first)
    payload = _payload(first)
    pagination = first.get("pagination") or {}
    if not isinstance(pagination, dict):
        raise FetchError(f"Unexpected NRB pagination block: {pagination!r}")
    try:
        total_pages = int(pagination.get("pages") or 1)
    except (TypeError, ValueError):
        raise FetchError(
            f"Unexpected NRB page count: {pagination.get('pages')!r}") from None
    # A year of daily rates at 100 per page needs at most 4 pages. A
    # larger claim is a broken or hostile response, not a fetch plan.
    if not 1 <= total_pages <= 20:
        raise FetchError(f"Refusing implausible NRB page count: {total_pages}")
    for page in range(2, total_pages + 1):
        page_data = _fetch_page(from_date, to_date, page=page)
        _check_status(page_data)
        payload.extend(_payload(page_data))
    return {"status": first.get("status"), "pagination": pagination,
            "params": first.get("params"), "payload": payload}


def _check_status(data: dict) -> None:
    """Raise FetchError unless the API reports success."""
    status = data.get("status") if isinstance(data, dict) else None
    code = status.get("code") if isinstance(status, dict) else None
    if code != 200:
        detail = data.get("errors", status) if isinstance(data, dict) else data
        raise FetchError(f"NRB API error: {detail}")


def _payload(data: dict) -> list:
    """Return the payload list, treating a null payload as an empty list."""
    payload = (data.get("data") or {}).get("payload")
    if payload is None:
        return []
    if not isinstance(payload, list):
        raise FetchError(f"Unexpected NRB API payload: {payload!r}")
    return payload


def to_tidy_rows(payload: list[dict]) -> list[dict]:
    """Flatten the nested API payload into one row per currency per day.

    NRB quotes some currencies per 100 units (INR) or per 10 units (JPY);
    buy/sell are divided by ``unit`` so every row is "NPR per 1 unit".
    Rows with missing or non-numeric rates are skipped and reported,
    instead of crashing the whole fetch.
    """
    rows = []
    skipped = 0
    seen = set()
    for day in payload:
        if not isinstance(day, dict):
            skipped += 1
            continue
        day_date = day.get("date")
        if not isinstance(day_date, str) or not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}", day_date):
            skipped += len(day.get("rates") or [])
            continue
        try:
            date.fromisoformat(day_date)
        except ValueError:
            skipped += len(day.get("rates") or [])
            continue
        for rate in day.get("rates") or []:
            if not isinstance(rate, dict):
                skipped += 1
                continue
            currency = rate.get("currency") or {}
            if not isinstance(currency, dict):
                skipped += 1
                continue
            try:
                raw_unit = currency["unit"]
                if isinstance(raw_unit, bool) or (
                        isinstance(raw_unit, float)
                        and not raw_unit.is_integer()):
                    raise ValueError("unit is not a whole number")
                unit = int(raw_unit)
                buy = float(rate["buy"])
                sell = float(rate["sell"])
                iso3 = str(currency["iso3"]).strip().upper()
                name = str(currency["name"]).strip()
            except (KeyError, TypeError, ValueError):
                skipped += 1
                continue
            # NaN fails every comparison below, so without isfinite a
            # "nan" buy or "inf" sell sailed through into the CSV and
            # poisoned every statistic computed from it.
            if (unit <= 0 or not math.isfinite(buy) or not math.isfinite(sell)
                    or buy <= 0 or sell <= 0 or sell < buy
                    or not re.fullmatch(r"[A-Z]{3}", iso3) or not name):
                skipped += 1
                continue
            key = (day_date, iso3)
            if key in seen:
                # Same currency twice for one day (e.g. overlapping
                # pages) would corrupt daily % changes and volatility.
                skipped += 1
                continue
            seen.add(key)
            rows.append(
                {
                    "date": day_date,
                    "currency": iso3,
                    "currency_name": name,
                    "unit": unit,
                    "buy_per_unit_npr": round(buy / unit, 4),
                    "sell_per_unit_npr": round(sell / unit, 4),
                }
            )
    if skipped:
        print(f"Warning: skipped {skipped} malformed rate row(s).", file=sys.stderr)
    return rows


def check_coverage(payload: list[dict], from_date: date, to_date: date) -> None:
    """Warn when the API returned no days, or days outside the request."""
    if not payload:
        raise FetchError(
            f"NRB returned no rates for {from_date} to {to_date}. "
            "The range may fall on holidays, or NRB may not have published "
            "rates for those dates yet."
        )
    dates = [d.get("date") for d in payload
             if isinstance(d, dict) and isinstance(d.get("date"), str)
             and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d["date"])]
    if not dates:
        raise FetchError("NRB returned no dated rate days in its payload.")
    if min(dates) < from_date.isoformat() or max(dates) > to_date.isoformat():
        print(
            "Warning: NRB returned dates outside the requested range "
            f"({min(dates)} to {max(dates)}).",
            file=sys.stderr,
        )
    calendar_days = (to_date - from_date).days + 1
    if len(payload) < calendar_days:
        print(
            f"Note: {len(payload)} publication days in a {calendar_days}-day "
            "window. NRB publishes on business days only; weekends and "
            "holidays carry the previous day's rate.",
            file=sys.stderr,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch NRB forex rates.")
    parser.add_argument("--from", dest="from_date", default=None,
                        help="Start date, YYYY-MM-DD (default: 30 days ago)")
    parser.add_argument("--to", dest="to_date", default=None,
                        help="End date, YYYY-MM-DD (default: today)")
    args = parser.parse_args()

    today = date.today()
    try:
        to_date = parse_date(args.to_date, "end") if args.to_date else today
        from_date = (
            parse_date(args.from_date, "start")
            if args.from_date else today - timedelta(days=30)
        )
        validate_range(from_date, to_date)
    except FetchError as exc:
        raise SystemExit(f"Error: {exc}")

    from_str, to_str = from_date.isoformat(), to_date.isoformat()
    print(f"Fetching NRB forex rates {from_str} to {to_str} ...")
    try:
        data = fetch_rates(from_str, to_str)
    except FetchError as exc:
        raise SystemExit(f"Error: {exc}")

    payload = data["payload"]
    try:
        check_coverage(payload, from_date, to_date)
    except FetchError as exc:
        raise SystemExit(f"Error: {exc}")
    print(f"Received {len(payload)} days of rates.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = DATA_DIR / f"nrb_forex_raw_{from_str}_to_{to_str}.json"
    raw_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    rows = to_tidy_rows(payload)
    if not rows:
        raise SystemExit(
            "Error: no usable rate rows in the NRB response, nothing to save."
        )
    csv_path = DATA_DIR / f"nrb_forex_rates_{from_str}_to_{to_str}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Saved raw JSON: {raw_path} ({len(payload)} days)")
    print(f"Saved tidy CSV: {csv_path} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
