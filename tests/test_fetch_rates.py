"""Tests for src/fetch_rates.py: parsing, validation, pagination, errors.

Run from the project root:  python -m unittest discover -s tests -v
No network is used except in the live-API test, which is skipped by
default (set NRB_LIVE_TEST=1 to run it).
"""
import os
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import load_module  # noqa: E402

fetch_rates = load_module("fetch_rates")


def day(date_str, rates):
    return {"date": date_str, "rates": rates}


def rate(iso3, name, unit, buy, sell):
    return {"currency": {"iso3": iso3, "name": name, "unit": unit},
            "buy": buy, "sell": sell}


class TestToTidyRows(unittest.TestCase):
    def test_unit_normalisation(self):
        """INR per 100 and JPY per 10 become per-1-unit rates."""
        payload = [day("2026-12-10", [
            rate("INR", "Indian Rupee", 100, "160.00", "160.15"),
            rate("JPY", "Japanese Yen", 10, "9.20", "9.24"),
            rate("USD", "U.S. Dollar", 1, "147.76", "148.36"),
        ])]
        rows = fetch_rates.to_tidy_rows(payload)
        by_code = {r["currency"]: r for r in rows}
        self.assertEqual(by_code["INR"]["buy_per_unit_npr"], 1.6)
        self.assertEqual(by_code["INR"]["sell_per_unit_npr"], 1.6015)
        self.assertEqual(by_code["JPY"]["sell_per_unit_npr"], 0.924)
        self.assertEqual(by_code["USD"]["sell_per_unit_npr"], 148.36)
        self.assertEqual(len(rows), 3)

    def test_malformed_rows_skipped_not_fatal(self):
        payload = [day("2026-12-10", [
            rate("USD", "U.S. Dollar", 1, "147.76", "148.36"),
            {"currency": {"iso3": "EUR", "name": "Euro", "unit": 1},
             "buy": "not-a-number", "sell": "161.24"},
            {"currency": {"iso3": "GBP", "name": "Pound"}, "buy": "192.45",
             "sell": "193.23"},  # missing unit
            rate("XXX", "Bad", 1, "10.00", "9.00"),  # sell below buy
            rate("YYY", "Bad", 0, "10.00", "11.00"),  # zero unit
        ])]
        rows = fetch_rates.to_tidy_rows(payload)
        self.assertEqual([r["currency"] for r in rows], ["USD"])

    def test_empty_payload_gives_no_rows(self):
        self.assertEqual(fetch_rates.to_tidy_rows([]), [])

    def test_null_rates_list(self):
        self.assertEqual(
            fetch_rates.to_tidy_rows([{"date": "2026-12-10", "rates": None}]),
            [])


class TestValidation(unittest.TestCase):
    def test_parse_date_rejects_bad_format(self):
        with self.assertRaises(fetch_rates.FetchError):
            fetch_rates.parse_date("10/12/2026", "start")
        with self.assertRaises(fetch_rates.FetchError):
            fetch_rates.parse_date("2026-13-01", "start")
        self.assertEqual(fetch_rates.parse_date("2026-11-10", "start"),
                         date(2026, 11, 10))

    def test_validate_range_reversed(self):
        with self.assertRaises(fetch_rates.FetchError):
            fetch_rates.validate_range(date(2026, 12, 10), date(2026, 11, 10))

    def test_validate_range_future(self):
        with self.assertRaises(fetch_rates.FetchError):
            fetch_rates.validate_range(date(2099, 1, 1), date(2099, 1, 31))

    def test_validate_range_too_long(self):
        with self.assertRaises(fetch_rates.FetchError):
            fetch_rates.validate_range(date(2025, 1, 1), date(2026, 6, 1))

    def test_validate_range_ok(self):
        fetch_rates.validate_range(date(2026, 11, 10), date(2026, 12, 10))

    def test_check_status_rejects_non_200(self):
        with self.assertRaises(fetch_rates.FetchError):
            fetch_rates._check_status({"status": {"code": 400},
                                       "errors": {"validation": "bad date"}})

    def test_payload_null_is_empty(self):
        self.assertEqual(fetch_rates._payload({"data": {"payload": None}}), [])

    def test_check_coverage_empty_raises(self):
        with self.assertRaises(fetch_rates.FetchError):
            fetch_rates.check_coverage([], date(2026, 11, 10),
                                       date(2026, 12, 10))


class TestPagination(unittest.TestCase):
    def test_fetch_rates_follows_all_pages(self):
        """A 3-page API response must return all 3 days, not just page 1."""
        page1 = {"status": {"code": 200},
                 "pagination": {"pages": 3, "page": 1},
                 "data": {"payload": [day("2026-12-08", [])]}}
        page2 = {"status": {"code": 200},
                 "pagination": {"pages": 3, "page": 2},
                 "data": {"payload": [day("2026-12-09", [])]}}
        page3 = {"status": {"code": 200},
                 "pagination": {"pages": 3, "page": 3},
                 "data": {"payload": [day("2026-12-10", [])]}}
        with mock.patch.object(fetch_rates, "_fetch_page",
                               side_effect=[page1, page2, page3]) as patched:
            result = fetch_rates.fetch_rates("2026-12-08", "2026-12-10")
        self.assertEqual(len(result["payload"]), 3)
        self.assertEqual(patched.call_count, 3)

    def test_fetch_page_retries_then_raises(self):
        import urllib.error
        with mock.patch("urllib.request.urlopen",
                         side_effect=urllib.error.URLError("boom")):
            with mock.patch.object(fetch_rates.time, "sleep"):
                with self.assertRaises(fetch_rates.FetchError):
                    fetch_rates._fetch_page("2026-11-10", "2026-12-10", 1)


@unittest.skipUnless(os.environ.get("NRB_LIVE_TEST") == "1",
                     "live API test; set NRB_LIVE_TEST=1 to run")
class TestLiveApi(unittest.TestCase):
    def test_live_fetch_reproduces_known_window(self):
        """The live API still returns the same 31 days for this window."""
        data = fetch_rates.fetch_rates("2026-11-10", "2026-12-10")
        self.assertEqual(len(data["payload"]), 31)
        rows = fetch_rates.to_tidy_rows(data["payload"])
        self.assertEqual(len(rows), 682)


if __name__ == "__main__":
    unittest.main()
