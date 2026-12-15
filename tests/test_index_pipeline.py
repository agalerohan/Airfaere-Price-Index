"""Index formula, aggregation, coverage rules and pipeline failure handling."""

import os
import unittest
from unittest import mock

import pandas as pd

from helpers import TempDataTestCase, observation_rows

import config
import storage
import update_project
from analysis import calculate_index, clean_data
from collectors import serpapi_collector

TWO_ROUTES = [("DEL", "BOM"), ("DEL", "BLR")]


class IndexTests(TempDataTestCase):

    def setUp(self):

        super().setUp()
        for patch in (
            mock.patch.object(config, "ROUTES", TWO_ROUTES),
            mock.patch.object(config, "BOOKING_WINDOWS", [1, 7]),
            mock.patch.object(config, "BASE_DATE", "2026-09-28"),
        ):
            patch.start()
            self.patches.append(patch)

    def build(self, rows):

        storage.atomic_write_csv(pd.DataFrame(rows), config.RAW_FILE)
        clean_data.clean()
        return calculate_index.calculate()

    def row(self, frame, period, index_type="overall", route="ALL", window="ALL", series="real"):

        hit = frame[(frame["series"] == series) & (frame["period"] == period) & (frame["index_type"] == index_type)
                    & (frame["route"] == route) & (frame["booking_window"] == window)]
        self.assertEqual(len(hit), 1, (period, index_type, route, window))
        return hit.iloc[0]

    def test_formula_and_base_equals_100(self):

        # every fare 5000 on the base day, 6000 one day later -> index 120
        fares = lambda day, route, window, i: 5000 if day == "2026-09-28" else 6000
        result = self.build(observation_rows(["2026-09-28", "2026-09-29"], routes=TWO_ROUTES, fares=fares))
        daily = result["daily"]

        base = self.row(daily, "2026-09-28")
        self.assertEqual(base["price_index"], 100.0)
        self.assertEqual(base["representative_fare"], 5000.0)

        current = self.row(daily, "2026-09-29")
        self.assertAlmostEqual(current["price_index"], 120.0)
        self.assertAlmostEqual(current["change_from_base_pct"], 20.0)
        self.assertAlmostEqual(current["change_from_previous_pct"], 20.0)
        self.assertEqual(current["status"], "ok")
        self.assertEqual(current["weighting"], "unweighted")

        for index_type, route, window in (("route", "DEL-BOM", "ALL"), ("advance_window", "ALL", "T+7"),
                                          ("route_advance", "DEL-BLR", "T+1")):
            self.assertEqual(self.row(daily, "2026-09-28", index_type, route, window)["price_index"], 100.0)
            self.assertAlmostEqual(self.row(daily, "2026-09-29", index_type, route, window)["price_index"], 120.0)

    def test_median_is_used_for_cells(self):

        fares = lambda day, route, window, i: [5000, 5100, 99000][i]   # outlier
        result = self.build(observation_rows(["2026-09-28"], routes=TWO_ROUTES, fares=fares))

        cell = self.row(result["daily"], "2026-09-28", "route_advance", "DEL-BOM", "T+1")
        self.assertEqual(cell["representative_fare"], 5100.0)

    def test_geometric_mean_aggregation(self):

        # base all 5000; next day DEL-BOM cells x2, DEL-BLR cells x0.5 -> overall 100
        def fares(day, route, window, i):
            if day == "2026-09-28":
                return 5000
            return 10000 if route == ("DEL", "BOM") else 2500

        result = self.build(observation_rows(["2026-09-28", "2026-09-29"], routes=TWO_ROUTES, fares=fares))
        overall = self.row(result["daily"], "2026-09-29")
        self.assertAlmostEqual(overall["price_index"], 100.0)
        self.assertAlmostEqual(self.row(result["daily"], "2026-09-29", "route", "DEL-BOM")["price_index"], 200.0)

    def test_weekly_and_monthly_aggregation(self):

        days = ["2026-09-28", "2026-09-30", "2026-10-05", "2026-10-07"]   # Mon/Wed W40, Mon/Wed W41
        level = {"2026-09-28": 5000, "2026-09-30": 5000, "2026-10-05": 5500, "2026-10-07": 6500}
        result = self.build(observation_rows(days, routes=TWO_ROUTES, fares=lambda d, r, w, i: level[d]))

        weekly = result["weekly"]
        self.assertEqual(self.row(weekly, "2026-W40")["price_index"], 100.0)
        week41 = self.row(weekly, "2026-W41")
        self.assertAlmostEqual(week41["price_index"], 120.0)          # median(5500, 6500) = 6000
        self.assertEqual(week41["period_start"], "2026-10-05")
        self.assertEqual(week41["days_with_data"], 2)

        monthly = result["monthly"]
        self.assertEqual(self.row(monthly, "2026-09")["price_index"], 100.0)
        self.assertAlmostEqual(self.row(monthly, "2026-10")["price_index"], 120.0)

        self.assertTrue(os.path.exists(config.WEEKLY_INDEX_FILE))
        combined = pd.read_csv(config.INDEX_FILE)
        self.assertEqual(set(combined["frequency"]), {"daily", "weekly", "monthly"})

    def test_incomplete_coverage_is_flagged(self):

        rows = observation_rows(["2026-09-28"], routes=TWO_ROUTES)
        # next day: 3 of 4 cells (DEL-BLR T+7 missing) -> 75 % = partial
        rows += [r for r in observation_rows(["2026-09-29"], routes=TWO_ROUTES)
                 if not (r["destination"] == "BLR" and r["advance_days"] == "7")]
        # third day: only 1 of 4 cells -> insufficient, no value
        rows += observation_rows(["2026-09-30"], routes=[("DEL", "BOM")], windows=[1])

        daily = self.build(rows)["daily"]

        partial = self.row(daily, "2026-09-29")
        self.assertEqual(partial["status"], "partial_coverage")
        self.assertEqual((partial["cells_covered"], partial["cells_in_basket"]), (3, 4))
        self.assertFalse(pd.isna(partial["price_index"]))

        sparse = self.row(daily, "2026-09-30")
        self.assertEqual(sparse["status"], "insufficient_data")
        self.assertTrue(pd.isna(sparse["price_index"]))

        missing = self.row(daily, "2026-09-29", "route_advance", "DEL-BLR", "T+7")
        self.assertEqual(missing["status"], "missing")
        self.assertTrue(pd.isna(missing["price_index"]))

    def test_too_few_observations_in_cell(self):

        rows = observation_rows(["2026-09-28"], routes=TWO_ROUTES, per_cell=3)
        rows += observation_rows(["2026-09-29"], routes=TWO_ROUTES, per_cell=2)

        daily = self.build(rows)["daily"]
        self.assertNotIn("2026-09-29", set(daily["period"]))

    def test_window_without_base_data_is_outside_basket(self):

        with mock.patch.object(config, "BOOKING_WINDOWS", [1, 7, 45]):
            rows = observation_rows(["2026-09-28"], routes=TWO_ROUTES)
            rows += observation_rows(["2026-09-29"], routes=TWO_ROUTES, windows=[1, 7, 45])
            result = self.build(rows)

        daily = result["daily"]
        cell = self.row(daily, "2026-09-29", "route_advance", "DEL-BOM", "T+45")
        self.assertEqual(cell["status"], "no_base_data")
        self.assertTrue(pd.isna(cell["price_index"]))
        self.assertEqual(self.row(daily, "2026-09-29")["cells_in_basket"], 4)
        self.assertIn("DEL-BOM T+45", result["metadata"]["cells_without_base_data"])

    def test_missing_base_period_data(self):

        with mock.patch.object(config, "BASE_DATE", "2026-01-01"):
            storage.atomic_write_csv(pd.DataFrame(observation_rows(["2026-09-28"], routes=TWO_ROUTES)),
                                     config.RAW_FILE)
            clean_data.clean()
            with self.assertRaises(calculate_index.IndexError_):
                calculate_index.calculate()

        self.assertFalse(os.path.exists(config.INDEX_FILE))

    def test_automatic_base_date(self):

        rows = observation_rows(["2026-09-27"], routes=[("DEL", "BOM")])          # incomplete
        rows += observation_rows(["2026-09-28", "2026-09-29"], routes=TWO_ROUTES)
        with mock.patch.object(config, "BASE_DATE", None):
            result = self.build(rows)

        self.assertEqual(result["metadata"]["base_date"], "2026-09-28")

    def test_empty_dataset(self):

        storage.atomic_write_csv(pd.DataFrame(columns=["collection_date", "origin", "destination",
                                                       "advance_days", "total_fare", "currency"]),
                                 config.CLEANED_FILE)
        with self.assertRaises(calculate_index.IndexError_):
            calculate_index.calculate()


class PipelineTests(TempDataTestCase):

    def setUp(self):

        super().setUp()
        rows = observation_rows(["2026-09-27", "2026-10-04"], windows=[1, 7, 15, 30])
        storage.atomic_write_csv(pd.DataFrame(rows), config.RAW_FILE)
        self.logger = config.get_logger("pipeline-test")

    def snapshot(self):

        result = {}
        for name in ("RAW_FILE", "CLEANED_FILE", "INDEX_FILE"):
            path = getattr(config, name)
            if os.path.exists(path):
                with open(path, "rb") as handle:
                    result[name] = handle.read()
        return result

    def test_rebuild_from_stored_data(self):

        code, results = update_project.run_pipeline(skip_collection=True, logger=self.logger)

        self.assertEqual(code, 0)
        self.assertEqual([r[0] for r in results], ["collect", "fill", "clean", "analyse", "index", "back-test"])
        self.assertTrue(os.path.exists(config.DAILY_INDEX_FILE))
        report = storage.read_json(config.BACKTEST_REPORT_FILE)
        self.assertEqual(report["backtesting"]["status"], "pending")

        # running again gives identical outputs (no duplicate writes)
        with open(config.CLEANED_FILE, "rb") as handle:
            first = handle.read()
        update_project.run_pipeline(skip_collection=True, logger=self.logger)
        with open(config.CLEANED_FILE, "rb") as handle:
            self.assertEqual(handle.read(), first)

    def test_failed_collection_stops_pipeline_and_keeps_outputs(self):

        update_project.run_pipeline(skip_collection=True, logger=self.logger)
        before = self.snapshot()

        failed = serpapi_collector.CollectionResult(run_id="x", started_at="2026-10-05 10:00:00",
                                                     status="failed")
        with mock.patch.object(serpapi_collector, "collect", return_value=failed), \
                mock.patch.object(clean_data, "clean") as clean:
            code, results = update_project.run_pipeline(logger=self.logger)

        self.assertEqual(code, 1)
        clean.assert_not_called()
        self.assertEqual(results[-1][1], "failed")
        self.assertEqual(self.snapshot(), before)

    def test_partial_collection_returns_exit_code_2(self):

        partial = serpapi_collector.CollectionResult(run_id="x", started_at="2026-10-05 10:00:00",
                                                      status="partial")
        with mock.patch.object(serpapi_collector, "collect", return_value=partial):
            code, _ = update_project.run_pipeline(logger=self.logger)

        self.assertEqual(code, 2)

    def test_stage_failure_stops_later_stages(self):

        update_project.run_pipeline(skip_collection=True, logger=self.logger)
        before = self.snapshot()

        with mock.patch.object(clean_data, "clean", side_effect=clean_data.CleaningError("broken raw file")), \
                mock.patch.object(calculate_index, "calculate") as calculate:
            code, results = update_project.run_pipeline(skip_collection=True, logger=self.logger)

        self.assertEqual(code, 1)
        calculate.assert_not_called()
        self.assertEqual(results[-1], ("clean", "failed", "broken raw file"))
        self.assertEqual(self.snapshot(), before)

    def test_missing_key_fails_collection_cleanly(self):

        with mock.patch.dict(os.environ, {"SERPAPI_API_KEY": ""}), \
                mock.patch.object(config, "ENV_FILE", "missing.env"):
            code, results = update_project.run_pipeline(logger=self.logger)

        self.assertEqual(code, 1)
        self.assertIn("SERPAPI_API_KEY", results[-1][2])

    def test_dry_run_changes_nothing(self):

        before = self.snapshot()
        code, _ = update_project.run_pipeline(dry_run=True, logger=self.logger)

        self.assertEqual(code, 0)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
