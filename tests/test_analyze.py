"""Tests for src/analyze.py: rounding, validation, and regression values.

The regression tests lock in the independently recomputed findings for the
10 Nov - 10 Dec 2026 window (682 rows), so a future code change that
silently changes a published number fails loudly here. The KRW test is
the regression for the v1 bug: v1 claimed every currency except INR lost
value, but KRW actually gained +0.54%.

Run from the project root:  python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import PROJECT_ROOT, load_module  # noqa: E402

analyze = load_module("analyze")

CSV = PROJECT_ROOT / "data" / "nrb_forex_rates_2026-11-10_to_2026-12-10.csv"


class TestRoundRate(unittest.TestCase):
    def test_small_values_keep_4dp(self):
        self.assertEqual(analyze.round_rate(1.6015), 1.6015)
        self.assertEqual(analyze.round_rate(0.1123), 0.1123)
        self.assertEqual(analyze.round_rate(0.0006), 0.0006)

    def test_large_values_use_2dp(self):
        self.assertEqual(analyze.round_rate(148.36), 148.36)
        self.assertEqual(analyze.round_rate(479.51), 479.51)

    def test_boundary_is_10(self):
        self.assertEqual(analyze.round_rate(9.9999), 9.9999)
        self.assertEqual(analyze.round_rate(10.004), 10.0)


class TestValidation(unittest.TestCase):
    def test_empty_frame_rejected(self):
        with self.assertRaises(SystemExit):
            analyze.validate_frame(pd.DataFrame(), CSV)

    def test_missing_columns_rejected(self):
        df = pd.DataFrame({"date": ["2026-12-10"], "currency": ["USD"]})
        with self.assertRaises(SystemExit):
            analyze.validate_frame(df, CSV)

    def test_missing_values_rejected(self):
        df = pd.DataFrame({
            "date": pd.to_datetime(["2026-12-10"]),
            "currency": ["USD"], "currency_name": ["U.S. Dollar"],
            "unit": [1], "buy_per_unit_npr": [None],
            "sell_per_unit_npr": [148.36],
        })
        with self.assertRaises(SystemExit):
            analyze.validate_frame(df, CSV)

    def test_no_usd_rows_rejected(self):
        df = pd.read_csv(CSV, parse_dates=["date"])
        df = df[df["currency"] != "USD"]
        with self.assertRaises(SystemExit):
            analyze.usd_spread(df)

    def test_missing_csv_file_rejected(self):
        with self.assertRaises(SystemExit):
            analyze.load_latest_csv(str(PROJECT_ROOT / "data" / "nope.csv"))


class TestRegressionFindings(unittest.TestCase):
    """Numbers recomputed independently from the CSV on 2026-12-10."""

    @classmethod
    def setUpClass(cls):
        cls.df = analyze.load_latest_csv(str(CSV))
        cls.summary = analyze.currency_summary(cls.df)
        cls.usd = analyze.usd_spread(cls.df)
        cls.by_code = {r["currency"]: r
                       for _, r in cls.summary.iterrows()}

    def test_window_shape(self):
        self.assertEqual(len(self.df), 682)
        self.assertEqual(self.df["date"].nunique(), 31)
        self.assertEqual(self.df["currency"].nunique(), 22)

    def test_usd_fell_1_48_pct(self):
        usd = self.by_code["USD"]
        self.assertEqual(usd["first_sell_npr"], 150.59)
        self.assertEqual(usd["latest_sell_npr"], 148.36)
        self.assertEqual(usd["change_npr"], -2.23)
        self.assertAlmostEqual(usd["change_pct"], -1.48, places=2)

    def test_usd_spread_exactly_0_60_every_day(self):
        spreads = self.usd["spread_npr"].round(4)
        self.assertTrue((spreads == 0.60).all())
        self.assertEqual(len(spreads), 31)

    def test_usd_high_low_and_volatility(self):
        self.assertEqual(self.usd["sell_per_unit_npr"].max(), 151.09)
        self.assertEqual(self.usd["sell_per_unit_npr"].min(), 147.88)
        self.assertAlmostEqual(self.by_code["USD"]["volatility_pct"],
                               0.318, places=3)

    def test_inr_flat_at_peg(self):
        inr = self.by_code["INR"]
        self.assertEqual(inr["change_pct"], 0.0)
        # The 4-dp rule must preserve the peg value, not round it to 1.60.
        self.assertEqual(inr["latest_sell_npr"], 1.6015)
        self.assertEqual(inr["latest_buy_npr"], 1.6)

    def test_sek_and_aud_biggest_falls(self):
        self.assertAlmostEqual(self.by_code["SEK"]["change_pct"], -6.46,
                               places=2)
        self.assertAlmostEqual(self.by_code["AUD"]["change_pct"], -6.01,
                               places=2)

    def test_krw_gained_not_lost(self):
        """v1 wrongly said every currency except INR lost value."""
        krw = self.by_code["KRW"]
        self.assertAlmostEqual(krw["change_pct"], 0.54, places=2)
        self.assertEqual(krw["change_npr"], 0.0006)
        self.assertEqual(krw["latest_sell_npr"], 0.1123)

    def test_kwd_highest_sell_on_latest_date(self):
        top = self.summary.iloc[0]
        self.assertEqual(top["currency"], "KWD")
        self.assertEqual(top["latest_sell_npr"], 479.51)

    def test_all_22_currencies_present_in_summary(self):
        self.assertEqual(len(self.summary), 22)
        self.assertEqual(set(self.by_code),
                         set(self.df["currency"].unique()))

    def test_only_krw_gained_and_inr_flat(self):
        gainers = [c for c, r in self.by_code.items()
                   if r["change_pct"] > 0]
        self.assertEqual(gainers, ["KRW"])
        flat = [c for c, r in self.by_code.items()
                if r["change_pct"] == 0]
        self.assertEqual(flat, ["INR"])


if __name__ == "__main__":
    unittest.main()
