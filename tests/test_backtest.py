"""Back-testing framework tests. The reference numbers here are SYNTHETIC test
values written to a temporary folder - they are not DGCA data."""

import os
import unittest

import pandas as pd

from helpers import TempDataTestCase, observation_rows

import config
import storage
import update_project
from analysis import backtest


class BacktestTests(TempDataTestCase):

    def setUp(self):

        super().setUp()
        level = {"2026-09-27": 5000, "2026-10-04": 5500, "2026-11-01": 6000}
        rows = observation_rows(list(level), windows=[1, 7, 15, 30],
                                fares=lambda d, r, w, i: level[d])
        storage.atomic_write_csv(pd.DataFrame(rows), config.RAW_FILE)
        update_project.run_pipeline(skip_collection=True, logger=config.get_logger("bt-test"))

    def test_pending_without_reference_files(self):

        report = backtest.run()

        self.assertEqual(report["backtesting"]["status"], "pending")
        self.assertEqual(report["route_selection"]["status"], "pending")
        self.assertTrue(os.path.exists(os.path.join(config.DGCA_DIR, "dgca_reference_fares.template.csv")))

    def test_reference_without_source_is_rejected(self):

        os.makedirs(config.DGCA_DIR, exist_ok=True)
        pd.DataFrame([{"period": "2026-09", "route": "DEL-BOM", "value_type": "average_fare_inr",
                       "reference_value": 5000, "unit": "INR", "source_name": "",
                       "source_url": "", "publication_date": "", "notes": ""}]).to_csv(
            config.DGCA_REFERENCE_FILE, index=False)

        with self.assertRaises(backtest.BacktestError):
            backtest.run()

    def test_comparison_only_on_overlapping_periods(self):

        os.makedirs(config.DGCA_DIR, exist_ok=True)
        common = {"route": "DEL-BOM", "value_type": "average_fare_inr", "unit": "INR",
                  "source_name": "SYNTHETIC TEST", "source_url": "https://example.invalid",
                  "publication_date": "2026-12-01", "notes": "test only"}
        pd.DataFrame([
            dict(common, period="2026-09", reference_value=4000),
            dict(common, period="2026-10", reference_value=4200),
            dict(common, period="2026-12", reference_value=9999),     # no prototype data
        ]).to_csv(config.DGCA_REFERENCE_FILE, index=False)

        report = backtest.run()
        metric = report["backtesting"]["metrics"][0]

        self.assertEqual(report["backtesting"]["status"], "compared")
        self.assertEqual(metric["periods_compared"], 2)
        # prototype Oct = 5500/5000 = 110; reference Oct = 4200/4000 = 105
        self.assertAlmostEqual(metric["mean_absolute_difference"], 5.0)

    def test_traffic_shares_and_weighted_index(self):

        os.makedirs(config.DGCA_DIR, exist_ok=True)
        cities = {"DEL": "DELHI", "BOM": "MUMBAI", "BLR": "BENGALURU", "CCU": "KOLKATA", "HYD": "HYDERABAD"}
        pd.DataFrame([{"year": 2026, "month": 8, "city_1": cities[o], "city_2": cities[d],
                       "passengers_city1_to_city2": 1000 * (i + 1), "passengers_city2_to_city1": 1,
                       "source_name": "SYNTHETIC TEST", "source_url": "https://example.invalid",
                       "publication_date": "2026-09-30"}
                      for i, (o, d) in enumerate(config.ROUTES)]).to_csv(config.DGCA_TRAFFIC_FILE, index=False)

        report = backtest.run()
        shares = {r["route"]: r["basket_share"] for r in report["route_selection"]["routes"]}

        self.assertAlmostEqual(sum(shares.values()), 1.0, places=3)
        self.assertAlmostEqual(shares["DEL-BOM"], 1000 / 15000, places=3)
        self.assertEqual(report["weighted_prototype_index"]["status"], "available")
        self.assertIn("comparison_with_unweighted", report["weighted_prototype_index"])
        comp = report["weighted_prototype_index"]["comparison_with_unweighted"]
        self.assertIsNotNone(comp)
        self.assertEqual(comp["periods_compared"], 3)

        weighted_df = pd.read_csv(backtest.weighted_index_file())
        self.assertIn("change_from_base_pct", weighted_df.columns)
        self.assertIn("change_from_previous_pct", weighted_df.columns)

        base_row = weighted_df[weighted_df["period"] == "2026-09-27"].iloc[0]
        self.assertEqual(base_row["price_index"], 100.0)
        self.assertEqual(base_row["change_from_base_pct"], 0.0)

        next_row = weighted_df[weighted_df["period"] == "2026-10-04"].iloc[0]
        self.assertAlmostEqual(next_row["price_index"], 110.0)
        self.assertAlmostEqual(next_row["change_from_base_pct"], 10.0)
        self.assertAlmostEqual(next_row["change_from_previous_pct"], 10.0)


if __name__ == "__main__":
    unittest.main()
