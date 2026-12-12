"""Regression tests from the December 2026 deep audit.

Each test pins a bug reproduced against the v2 code before the fix:
NaN and infinite rates passing tidy conversion (NaN fails every
comparison), duplicate currency days corrupting volatility, a zero
buy rate producing an infinite spread, and NaN leaking into the
summary for a currency seen on a single day.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import load_module  # noqa: E402

fetch_rates = load_module("fetch_rates")
analyze = load_module("analyze")


def rate(iso3="USD", name="US Dollar", unit=1, buy=140.0, sell=141.0):
    return {"currency": {"iso3": iso3, "name": name, "unit": unit},
            "buy": buy, "sell": sell}


class TestTidyRowValidation(unittest.TestCase):
    def test_nan_and_inf_rates_skipped(self):
        payload = [{"date": "2026-12-10", "rates": [
            rate(buy="nan", sell="inf"), rate(iso3="EUR", name="Euro")]}]
        rows = fetch_rates.to_tidy_rows(payload)
        self.assertEqual([r["currency"] for r in rows], ["EUR"])

    def test_bad_unit_and_iso_skipped(self):
        payload = [{"date": "2026-12-10", "rates": [
            rate(unit=1.9), rate(iso3="", name="X"), rate(iso3="US")]}]
        self.assertEqual(fetch_rates.to_tidy_rows(payload), [])

    def test_duplicate_currency_day_kept_once(self):
        payload = [{"date": "2026-12-10", "rates": [rate(), rate(sell=142.0)]}]
        rows = fetch_rates.to_tidy_rows(payload)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["sell_per_unit_npr"], 141.0)

    def test_undated_and_malformed_days_skipped(self):
        payload = [{"date": None, "rates": [rate()]}, "junk",
                   {"date": "2026-13-40", "rates": [rate()]}]
        self.assertEqual(fetch_rates.to_tidy_rows(payload), [])


class TestStatusAndPagination(unittest.TestCase):
    def test_non_dict_status_raises_fetch_error_not_attribute_error(self):
        with self.assertRaises(fetch_rates.FetchError):
            fetch_rates._check_status({"status": "ok"})

    def test_implausible_page_count_refused(self):
        page = {"status": {"code": 200}, "pagination": {"pages": 9999},
                "data": {"payload": []}}
        with mock.patch.object(fetch_rates, "_fetch_page", return_value=page):
            with self.assertRaises(fetch_rates.FetchError):
                fetch_rates.fetch_rates("2026-11-10", "2026-12-10")


def frame(rows):
    return pd.DataFrame(rows)


def row(date="2026-12-10", currency="USD", buy=140.0, sell=141.0):
    return {"date": pd.Timestamp(date), "currency": currency,
            "currency_name": currency, "unit": 1,
            "buy_per_unit_npr": buy, "sell_per_unit_npr": sell}


class TestValidateFrame(unittest.TestCase):
    def test_zero_buy_rate_rejected(self):
        with self.assertRaises(SystemExit):
            analyze.validate_frame(frame([row(buy=0.0)]), Path("x.csv"))

    def test_duplicate_currency_day_rejected(self):
        with self.assertRaises(SystemExit):
            analyze.validate_frame(frame([row(), row(sell=142.0)]), Path("x.csv"))

    def test_single_day_currency_summary_has_no_nan(self):
        summary = analyze.currency_summary(frame([row()]))
        self.assertEqual(summary.iloc[0]["volatility_pct"], 0.0)
        self.assertEqual(summary.iloc[0]["max_daily_move_pct"], 0.0)
        self.assertFalse(summary.isna().any().any())


if __name__ == "__main__":
    unittest.main()
