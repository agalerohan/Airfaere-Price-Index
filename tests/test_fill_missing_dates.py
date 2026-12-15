"""Synthetic gap filling: labelling, preservation of real data, idempotency
and the separation of the real-only and reference index series."""

import os
import unittest
from unittest import mock

import pandas as pd

from helpers import TempDataTestCase, observation_rows

import config
import storage
from analysis import calculate_index, clean_data, fill_missing_dates as fill

ROUTES = [("DEL", "BOM"), ("DEL", "BLR")]
REAL_DAYS = ["2026-09-27", "2026-10-01", "2026-10-23"]


class FillMissingDatesTests(TempDataTestCase):

    def setUp(self):

        super().setUp()
        for patch in (
            mock.patch.object(config, "ROUTES", ROUTES),
            mock.patch.object(config, "BOOKING_WINDOWS", [1, 7, 15]),
            mock.patch.object(config, "BASE_DATE", "2026-09-27"),
            mock.patch.object(config, "SYNTHETIC_FILL_START", "2026-09-27"),
            mock.patch.object(config, "SYNTHETIC_FILL_END", "2026-10-23"),
            mock.patch.object(config, "SYNTHETIC_MAX_NEAREST_DAYS", 3),
            mock.patch.object(config, "GAP_REPORT_FILE", os.path.join(self.tmp, "reports", "gap.csv")),
            mock.patch.object(fill, "AUTO_BACKUP_DIR", os.path.join(self.tmp, "backups")),
        ):
            patch.start()
            self.patches.append(patch)

        level = {"2026-09-27": 5000, "2026-10-01": 6000, "2026-10-23": 5500}
        rows = observation_rows(REAL_DAYS, routes=ROUTES, windows=[1, 7],
                                fares=lambda d, r, w, i: level[d] + 10 * i)
        # T+15 only has real data on the last day: no interpolation possible
        rows += observation_rows(["2026-10-23"], routes=ROUTES, windows=[15])
        self.real_rows = rows
        storage.atomic_write_csv(pd.DataFrame(rows), config.RAW_FILE)
        self.original = storage.read_csv_text(config.RAW_FILE)

    def raw(self):
        return storage.read_csv_text(config.RAW_FILE)

    def synthetic(self):
        raw = self.raw()
        return raw[raw["data_type"] == storage.SYNTHETIC_DATA_TYPE]

    def test_real_records_preserved_exactly(self):

        fill.fill()
        raw = self.raw()
        real = raw[raw["data_type"] == storage.REAL_DATA_TYPE].reset_index(drop=True)

        self.assertEqual(len(real), len(self.original))
        for column in self.original.columns:
            self.assertTrue(real[column].equals(self.original[column]), column)

    def test_provenance_flags(self):

        fill.fill()
        raw = self.raw()

        synthetic = raw[raw["data_type"] == storage.SYNTHETIC_DATA_TYPE]
        real = raw[raw["data_type"] == storage.REAL_DATA_TYPE]

        self.assertTrue(len(synthetic) > 0)
        self.assertEqual(set(synthetic["is_synthetic"]), {"True"})
        self.assertEqual(set(real["is_synthetic"]), {"False"})
        self.assertEqual(set(synthetic["source"]), {"Synthetic Interpolation — Not Live Data"})
        self.assertNotIn(config.SOURCE_LABEL, set(synthetic["source"]))
        # no flight details are invented
        for column in ("airline", "flight_number", "departure_time", "arrival_time", "stops",
                       "collection_time", "base_fare", "taxes_and_fees"):
            self.assertEqual(set(synthetic[column]), {""}, column)

    def test_real_dates_are_never_filled(self):

        fill.fill()
        synthetic = self.synthetic()
        keys = set(zip(synthetic["collection_date"], synthetic["origin"],
                       synthetic["destination"], synthetic["advance_days"]))

        for row in self.real_rows:
            self.assertNotIn((row["collection_date"], row["origin"], row["destination"],
                              row["advance_days"]), keys)

    def test_interpolation_values_and_positive_fares(self):

        fill.fill()
        synthetic = self.synthetic()

        fares = pd.to_numeric(synthetic["total_fare"])
        self.assertTrue((fares > 0).all())

        # DEL-BOM T+1: median 5010 on 27 Sep, 6010 on 1 Oct -> 29 Sep is halfway
        cell = synthetic[(synthetic["collection_date"] == "2026-09-29") & (synthetic["origin"] == "DEL")
                         & (synthetic["destination"] == "BOM") & (synthetic["advance_days"] == "1")]
        self.assertEqual(float(cell["total_fare"].iloc[0]), 5510.0)
        self.assertEqual(cell["result_group"].iloc[0], "linear_interpolation")
        self.assertEqual(cell["travel_date"].iloc[0], "2026-09-30")

    def test_date_range_covered(self):

        fill.fill()
        report = pd.read_csv(config.GAP_REPORT_FILE)

        self.assertEqual(report["date"].min(), "2026-09-27")
        self.assertEqual(report["date"].max(), "2026-10-23")
        self.assertEqual(report["date"].nunique(), 27)
        self.assertEqual(list(report.columns), fill.REPORT_COLUMNS)

        # every T+1/T+7 date is either real or estimated
        windows = report[report["advance_days"].isin([1, 7])]
        self.assertEqual(set(windows["estimation_method"]), {"none (real data)", "linear_interpolation"})

    def test_no_unsupported_combination_is_invented(self):

        summary = fill.fill()
        synthetic = self.synthetic()
        t15 = synthetic[synthetic["advance_days"] == "15"]

        # only 20-22 Oct (within 3 days of the single real T+15 date) are estimated
        self.assertEqual(sorted(t15["collection_date"].unique()), ["2026-10-20", "2026-10-21", "2026-10-22"])
        self.assertEqual(set(t15["result_group"]), {"nearest_carry_backward"})
        self.assertGreater(summary["remaining_gaps"], 0)

        report = pd.read_csv(config.GAP_REPORT_FILE)
        early = report[(report["advance_days"] == 15) & (report["date"] == "2026-10-02")]
        self.assertTrue(early["warning_or_status"].str.startswith("WARNING").all())

        # a collection date is never filled, even for a window it missed
        collected = report[(report["advance_days"] == 15) & (report["date"] == "2026-10-01")]
        self.assertTrue(collected["warning_or_status"].str.startswith("collection date").all())
        self.assertFalse(set(synthetic["collection_date"]) & set(REAL_DAYS))

    def test_pre_collection_and_unlimited_fill_keep_real_base(self):

        with mock.patch.object(config, "SYNTHETIC_FILL_START", "2026-09-20"),                 mock.patch.object(config, "SYNTHETIC_MAX_NEAREST_DAYS", None):
            summary = fill.fill()

        synthetic = self.synthetic()
        self.assertEqual(summary["remaining_gaps"], 0)

        pre = synthetic[synthetic["collection_date"] < "2026-09-27"]
        self.assertEqual(sorted(pre["collection_date"].unique()),
                         [f"2026-09-{d}" for d in range(20, 27)])
        self.assertEqual(set(pre["result_group"]), {"pre_collection_carry_backward"})

        # flat copy of the first real median, no trend invented
        bom_t1 = pre[(pre["destination"] == "BOM") & (pre["advance_days"] == "1")]
        self.assertEqual(set(bom_t1["total_fare"]), {"5010.00"})

        clean_data.clean()
        daily = calculate_index.calculate()["daily"]
        overall = daily[(daily["index_type"] == "overall")]
        reference = overall[overall["series"] == "reference"]
        real = overall[overall["series"] == "real"]

        self.assertEqual(real["period"].min(), "2026-09-27")          # real series unchanged
        self.assertEqual(reference.loc[reference["period"] == "2026-09-27", "price_index"].iloc[0], 100.0)
        self.assertEqual(set(reference.loc[reference["period"] < "2026-09-27", "price_index"]), {100.0})
        self.assertEqual(set(reference["base_period"]), {"2026-09-27"})

    def test_rerun_adds_no_duplicates(self):

        first = fill.fill()
        with open(config.RAW_FILE, "rb") as handle:
            before = handle.read()

        second = fill.fill()

        with open(config.RAW_FILE, "rb") as handle:
            self.assertEqual(handle.read(), before)
        self.assertEqual(second["synthetic_added"], 0)
        self.assertEqual(second["duplicate_synthetic_rows_avoided"], first["synthetic_records"])
        self.assertTrue(self.synthetic()["observation_id"].is_unique)

    def test_estimate_removed_when_real_data_arrives(self):

        fill.fill()
        new_real = observation_rows(["2026-10-10"], routes=ROUTES, windows=[1, 7])
        storage.append_raw_observations(new_real, config.RAW_FILE)

        summary = fill.fill()

        synthetic = self.synthetic()
        self.assertNotIn("2026-10-10", set(synthetic[synthetic["advance_days"].isin(["1", "7"])]["collection_date"]))
        self.assertEqual(summary["synthetic_removed_now_real"], 4)

    def test_failed_write_keeps_previous_file(self):

        with mock.patch("storage.os.replace", side_effect=PermissionError("open in Excel")), \
                mock.patch.object(storage, "REPLACE_RETRY_SECONDS", 0):
            with self.assertRaises(storage.FileSaveError):
                fill.fill()

        self.assertTrue(self.raw().equals(self.original))

    def test_failed_validation_keeps_previous_file(self):

        with mock.patch.object(fill, "estimate", return_value=(
                [fill.synthetic_record(pd.Timestamp("2026-10-02").date(), "DEL", "BOM", 1, -5.0,
                                       "linear_interpolation")], [], [])):
            with self.assertRaises(fill.FillError):
                fill.fill()

        self.assertTrue(self.raw().equals(self.original))

    def test_cleaning_keeps_synthetic_rows_with_provenance(self):

        fill.fill()
        clean_data.clean()
        cleaned = pd.read_csv(config.CLEANED_FILE, dtype=str, keep_default_na=False)

        self.assertEqual((cleaned["data_type"] == storage.SYNTHETIC_DATA_TYPE).sum(), len(self.synthetic()))
        self.assertEqual((cleaned["data_type"] == storage.REAL_DATA_TYPE).sum(), len(self.real_rows))

    def test_real_only_index_excludes_synthetic(self):

        fill.fill()
        clean_data.clean()
        results = calculate_index.calculate()
        daily = results["daily"]

        real = daily[(daily["series"] == "real") & (daily["index_type"] == "overall")]
        reference = daily[(daily["series"] == "reference") & (daily["index_type"] == "overall")]

        self.assertEqual(sorted(real["period"]), REAL_DAYS)
        self.assertEqual((real["synthetic_observation_count"].fillna(0) > 0).sum(), 0)
        self.assertEqual(reference["period"].nunique(), 27)

        # reference marks estimated periods distinctly; real dates are identical
        estimated = reference[reference["synthetic_share"] > 0]
        self.assertEqual(len(estimated), 27 - len(REAL_DAYS))
        for day in REAL_DAYS:
            self.assertEqual(real.loc[real["period"] == day, "price_index"].iloc[0],
                             reference.loc[reference["period"] == day, "price_index"].iloc[0])

    def test_api_series_and_labels(self):

        fill.fill()
        clean_data.clean()
        calculate_index.calculate()

        import app
        app._cache.clear()
        client = app.app.test_client()

        real = client.get("/api/index-trend").get_json()
        reference = client.get("/api/index-trend?series=reference").get_json()

        self.assertEqual(real["meta"]["series"], "real")
        self.assertIsNone(real["meta"]["synthetic_notice"])
        self.assertIn("not live airfare observations", reference["meta"]["synthetic_notice"])
        self.assertTrue(any(p["synthetic_share"] for p in reference["data"]))
        self.assertFalse(any(p["synthetic_share"] for p in real["data"]))
        self.assertEqual(client.get("/api/index-trend?series=fake").status_code, 400)

        synthetic_rows = client.get("/api/observations?data_type=SYNTHETIC&page_size=5").get_json()["data"]
        self.assertTrue(all(r["is_synthetic"] == "True" for r in synthetic_rows))


if __name__ == "__main__":
    unittest.main()
