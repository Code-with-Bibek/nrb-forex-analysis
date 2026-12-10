"""Data-integrity tests: the tidy CSV must match the raw NRB JSON exactly.

This catches any future change to the fetch step that silently alters the
stored data (wrong unit division, dropped days, rounding drift).

Run from the project root:  python -m unittest discover -s tests -v
"""
import json
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import PROJECT_ROOT  # noqa: E402

DATA = PROJECT_ROOT / "data"
CSV = DATA / "nrb_forex_rates_2026-11-10_to_2026-12-10.csv"
RAW = DATA / "nrb_forex_raw_2026-11-10_to_2026-12-10.json"


class TestCsvMatchesRawJson(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = pd.read_csv(CSV)
        cls.raw = json.loads(RAW.read_text(encoding="utf-8"))
        cls.expected = {}
        for day in cls.raw["data"]["payload"]:
            for rate in day["rates"]:
                unit = int(rate["currency"]["unit"])
                cls.expected[(day["date"], rate["currency"]["iso3"])] = (
                    round(float(rate["buy"]) / unit, 4),
                    round(float(rate["sell"]) / unit, 4),
                )

    def test_row_count_matches_raw(self):
        self.assertEqual(len(self.df), len(self.expected))
        self.assertEqual(len(self.df), 682)

    def test_every_value_matches_raw_json(self):
        mismatches = []
        for _, row in self.df.iterrows():
            key = (row["date"], row["currency"])
            buy, sell = self.expected[key]
            if row["buy_per_unit_npr"] != buy or row["sell_per_unit_npr"] != sell:
                mismatches.append(key)
        self.assertEqual(mismatches, [])

    def test_no_duplicate_date_currency_rows(self):
        self.assertFalse(self.df.duplicated(["date", "currency"]).any())

    def test_no_missing_days_or_currencies(self):
        self.assertEqual(self.df.groupby("date").size().nunique(), 1)
        self.assertEqual(self.df.groupby("date").size().iloc[0], 22)
        self.assertEqual(self.df.groupby("currency").size().nunique(), 1)
        self.assertEqual(self.df.groupby("currency").size().iloc[0], 31)

    def test_sell_always_above_buy(self):
        self.assertTrue(
            (self.df["sell_per_unit_npr"] > self.df["buy_per_unit_npr"]).all())

    def test_raw_json_is_the_published_api_response(self):
        self.assertEqual(self.raw["status"]["code"], 200)
        self.assertEqual(self.raw["params"]["from"], "2026-11-10")
        self.assertEqual(self.raw["params"]["to"], "2026-12-10")
        self.assertEqual(len(self.raw["data"]["payload"]), 31)


if __name__ == "__main__":
    unittest.main()
