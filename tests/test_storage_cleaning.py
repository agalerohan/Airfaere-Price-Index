"""Atomic writes, raw-schema migration and cleaning rules."""

import os
import unittest
from unittest import mock

import pandas as pd

from helpers import TempDataTestCase, observation_rows

import config
import storage
from analysis import clean_data


class AtomicWriteTests(TempDataTestCase):

    def test_atomic_write_replaces_file(self):

        path = os.path.join(self.tmp, "out.csv")
        storage.atomic_write_csv(pd.DataFrame({"a": [1, 2]}), path)
        storage.atomic_write_csv(pd.DataFrame({"a": [3]}), path)

        self.assertEqual(pd.read_csv(path)["a"].tolist(), [3])
        self.assertEqual(os.listdir(self.tmp), ["out.csv"])     # no temp files left

    def test_locked_file_keeps_previous_version(self):

        path = os.path.join(self.tmp, "out.csv")
        storage.atomic_write_csv(pd.DataFrame({"a": [1, 2]}), path)

        with mock.patch("storage.os.replace", side_effect=PermissionError("Excel")), \
                mock.patch.object(storage, "REPLACE_RETRY_SECONDS", 0):
            with self.assertRaises(storage.FileSaveError) as ctx:
                storage.atomic_write_csv(pd.DataFrame({"a": [9]}), path)

        self.assertIn("Excel", str(ctx.exception))
        self.assertEqual(pd.read_csv(path)["a"].tolist(), [1, 2])
        self.assertEqual(os.listdir(self.tmp), ["out.csv"])


LEGACY_HEADER = ",".join(storage.LEGACY_COLUMNS)
LEGACY_ROWS = [
    "2026-09-27,13:58:20,Air India,DEL,BOM,2026-10-04,7,AI 2963,Airbus A320neo,2026-10-04 09:00,2026-10-04 11:15,135,0,6425,INR,SerpApi Google Flights",
    "2026-09-27,13:58:20,IndiGo,DEL,BOM,2026-10-04,7,6E 675,,2026-10-04 08:45,2026-10-04 11:00,135,0,,INR,SerpApi Google Flights",
]


class MigrationTests(TempDataTestCase):

    def write_legacy(self):

        with open(config.RAW_FILE, "w", encoding="utf-8") as handle:
            handle.write(LEGACY_HEADER + "\n" + "\n".join(LEGACY_ROWS) + "\n")

    def test_migration_keeps_every_original_value(self):

        self.write_legacy()
        old = storage.read_csv_text(config.RAW_FILE)

        self.assertTrue(storage.migrate_raw_file(config.RAW_FILE))
        new = storage.read_csv_text(config.RAW_FILE)

        self.assertEqual(list(new.columns), storage.RAW_COLUMNS)
        for column in old.columns:
            self.assertTrue(new[column].equals(old[column]), column)
        self.assertEqual(new["run_id"].tolist(), ["20260927T135820"] * 2)
        self.assertEqual(new["booking_window"].tolist(), ["T+7"] * 2)
        self.assertTrue(new["observation_id"].is_unique)

        # running again changes nothing
        self.assertFalse(storage.migrate_raw_file(config.RAW_FILE))

    def test_append_skips_known_ids(self):

        rows = observation_rows(["2026-10-01"], routes=[("DEL", "BOM")], windows=[1])
        self.assertEqual(storage.append_raw_observations(rows, config.RAW_FILE), 3)
        self.assertEqual(storage.append_raw_observations(rows, config.RAW_FILE), 0)
        self.assertEqual(len(storage.load_raw(config.RAW_FILE)), 3)


class CleaningTests(TempDataTestCase):

    def run_clean(self, rows):

        storage.atomic_write_csv(pd.DataFrame(rows), config.RAW_FILE)
        report = clean_data.clean()
        cleaned = pd.read_csv(config.CLEANED_FILE)
        return report, cleaned

    def base_rows(self):
        return observation_rows(["2026-10-01"], routes=[("DEL", "BOM")], windows=[7], per_cell=4)

    def removed(self, report, step):
        return {s["step"]: s["removed"] for s in report["steps"]}[step]

    def test_invalid_rows_are_removed_and_reported(self):

        rows = self.base_rows()
        bad = [dict(rows[0]) for _ in range(7)]
        bad[0].update(total_fare="abc")
        bad[1].update(total_fare="0")
        bad[2].update(total_fare="-10")
        bad[3].update(travel_date="2026-13-40")
        bad[4].update(currency="USD")
        bad[5].update(advance_days="5")                 # inconsistent with dates
        bad[6].update(airline="")                       # missing critical
        for i, row in enumerate(bad):
            row["observation_id"] = f"bad{i}"
            row["flight_number"] = row["segment_flight_numbers"] = f"BAD {i}"

        report, cleaned = self.run_clean(rows + bad)

        self.assertEqual(len(cleaned), 4)
        self.assertEqual(self.removed(report, "non_numeric_fare"), 1)
        self.assertEqual(self.removed(report, "nonpositive_fare"), 2)
        self.assertEqual(self.removed(report, "invalid_dates"), 1)
        self.assertEqual(self.removed(report, "unsupported_currency"), 1)
        self.assertEqual(self.removed(report, "inconsistent_advance_days"), 1)
        self.assertEqual(self.removed(report, "missing_critical_fields"), 1)
        self.assertEqual(set(cleaned["currency"]), {"INR"})        # USD rejected, not converted

        rejected = pd.read_csv(config.REJECTED_FILE)
        self.assertEqual(len(rejected), 7)
        self.assertIn("rejection_reason", rejected.columns)

    def test_route_and_window_membership(self):

        rows = self.base_rows()
        other = dict(rows[0], origin="DEL", destination="GOI", observation_id="x1")
        report, cleaned = self.run_clean(rows + [other])

        self.assertEqual(self.removed(report, "route_not_configured"), 1)
        self.assertEqual(len(cleaned), 4)

    def test_same_day_repeat_removed_but_new_day_and_new_fare_kept(self):

        rows = self.base_rows()
        repeat = [dict(r, collection_time="10:30:00", run_id="20261001T103000",
                       observation_id=r["observation_id"] + "b") for r in rows]
        changed = dict(rows[0], collection_time="11:00:00", total_fare="9999",
                       observation_id="changed")
        next_day = [dict(r, collection_date="2026-10-07", advance_days="1",
                         observation_id=r["observation_id"] + "n") for r in rows]

        report, cleaned = self.run_clean(rows + repeat + [changed] + next_day)

        self.assertEqual(self.removed(report, "same_day_snapshot_duplicate"), 4)
        self.assertEqual(len(cleaned), 4 + 1 + 4)
        self.assertIn(9999.0, cleaned["total_fare"].tolist())
        # earliest observation kept
        day_one = cleaned[(cleaned["collection_date"] == "2026-10-01") & (cleaned["total_fare"] != 9999)]
        self.assertEqual(set(day_one["collection_time"]), {"10:00:00"})

    def test_exact_duplicate_id_removed(self):

        rows = self.base_rows()
        report, cleaned = self.run_clean(rows + [rows[0]])

        self.assertEqual(self.removed(report, "duplicate_observation_id"), 1)
        self.assertEqual(len(cleaned), 4)

    def test_cleaning_is_idempotent(self):

        rows = self.base_rows() + observation_rows(["2026-10-02"], windows=[1, 7])
        self.run_clean(rows)

        with open(config.CLEANED_FILE, "rb") as handle:
            first = handle.read()

        clean_data.clean()

        with open(config.CLEANED_FILE, "rb") as handle:
            self.assertEqual(handle.read(), first)

    def test_empty_raw_does_not_overwrite_previous_output(self):

        self.run_clean(self.base_rows())
        with open(config.CLEANED_FILE, "rb") as handle:
            before = handle.read()

        storage.atomic_write_csv(pd.DataFrame(columns=storage.RAW_COLUMNS), config.RAW_FILE)

        with self.assertRaises(clean_data.CleaningError):
            clean_data.clean()

        with open(config.CLEANED_FILE, "rb") as handle:
            self.assertEqual(handle.read(), before)

    def test_missing_raw_file(self):

        with self.assertRaises(clean_data.CleaningError):
            clean_data.clean()

    def test_locked_cleaned_file_raises_and_keeps_old(self):

        self.run_clean(self.base_rows())
        with open(config.CLEANED_FILE, "rb") as handle:
            before = handle.read()

        storage.atomic_write_csv(pd.DataFrame(self.base_rows() + observation_rows(["2026-10-03"])), config.RAW_FILE)

        with mock.patch("storage.os.replace", side_effect=PermissionError("open in Excel")), \
                mock.patch.object(storage, "REPLACE_RETRY_SECONDS", 0):
            with self.assertRaises(storage.FileSaveError):
                clean_data.clean()

        with open(config.CLEANED_FILE, "rb") as handle:
            self.assertEqual(handle.read(), before)


if __name__ == "__main__":
    unittest.main()
