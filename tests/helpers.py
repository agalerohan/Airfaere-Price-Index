"""Shared test helpers: an isolated temporary data folder and fake HTTP."""

import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import config  # noqa: E402

FIXTURES = os.path.join(PROJECT_ROOT, "tests", "fixtures")

PATH_SETTINGS = {
    "RAW_FILE": "airfare_observations.csv",
    "CLEANED_FILE": "cleaned_airfare_observations.csv",
    "REJECTED_FILE": "rejected_observations.csv",
    "CLEANING_REPORT_FILE": "cleaning_report.json",
    "COLLECTION_LOG_FILE": "collection_log.csv",
    "COLLECTION_STATUS_FILE": "collection_status.json",
    "ANALYSIS_SUMMARY_FILE": "analysis_summary.json",
    "PRICE_CHANGES_FILE": "price_changes.csv",
    "INDEX_FILE": "airfare_price_index.csv",
    "DAILY_INDEX_FILE": "daily_airfare_price_index.csv",
    "WEEKLY_INDEX_FILE": "weekly_airfare_price_index.csv",
    "MONTHLY_INDEX_FILE": "monthly_airfare_price_index.csv",
    "INDEX_METADATA_FILE": "index_metadata.json",
    "DGCA_REFERENCE_FILE": os.path.join("dgca", "dgca_reference_fares.csv"),
    "DGCA_TRAFFIC_FILE": os.path.join("dgca", "dgca_route_traffic.csv"),
    "BACKTEST_RESULTS_FILE": "backtest_results.csv",
    "BACKTEST_REPORT_FILE": "backtest_report.json",
}


def fixture(name):

    with open(os.path.join(FIXTURES, name), encoding="utf-8") as handle:
        return json.load(handle)


class TempDataTestCase(unittest.TestCase):
    """Points every config path at a fresh temporary folder."""

    def setUp(self):

        self.tmp = tempfile.mkdtemp(prefix="airfare_test_")
        self.patches = [
            mock.patch.object(config, "DATA_DIR", self.tmp),
            mock.patch.object(config, "LOG_DIR", os.path.join(self.tmp, "logs")),
            mock.patch.object(config, "RAW_RESPONSE_DIR", os.path.join(self.tmp, "raw_responses")),
            mock.patch.object(config, "DGCA_DIR", os.path.join(self.tmp, "dgca")),
            mock.patch.object(config, "REPORTS_DIR", os.path.join(self.tmp, "reports")),
            mock.patch.object(config, "CHECK_QUOTA_BEFORE_RUN", False),
            mock.patch.object(config, "DELAY_BETWEEN_REQUESTS_SECONDS", 0),
            mock.patch.object(config, "BASE_DATE", "2026-09-27"),
        ]
        for name, relative in PATH_SETTINGS.items():
            self.patches.append(
                mock.patch.object(config, name, os.path.join(self.tmp, relative))
            )
        for patch in self.patches:
            patch.start()

    def tearDown(self):

        for patch in reversed(self.patches):
            patch.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def path(self, name):

        return getattr(config, name)


class FakeResponse:

    def __init__(self, status_code=200, payload=None, text=None):

        self.status_code = status_code
        self._payload = payload
        self.text = text if text is not None else json.dumps(payload)

    def json(self):

        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class FakeSession:
    """Returns queued responses (or raises queued exceptions) in order."""

    def __init__(self, responses):

        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None):

        self.calls.append({"url": url, "params": dict(params or {}), "timeout": timeout})
        item = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(item, Exception):
            raise item
        return item


def observation_rows(days, routes=None, windows=None, fares=None, per_cell=3,
                     run_time="10:00:00"):
    """Synthetic CLEAN-style raw rows (v2 schema) for index tests.

    fares: function (date, route, window, i) -> fare
    """

    import storage

    routes = routes or config.ROUTES
    windows = windows or [1, 7]
    fares = fares or (lambda d, r, w, i: 5000 + 100 * i)

    from datetime import date, timedelta

    rows = []

    for day in days:
        y, m, d = map(int, day.split("-"))
        collected = date(y, m, d)
        for origin, destination in routes:
            for window in windows:
                travel = (collected + timedelta(days=window)).isoformat()
                for i in range(per_cell):
                    row = {
                        "run_id": storage.make_run_id(day, run_time),
                        "collection_date": day,
                        "collection_time": run_time,
                        "collection_timezone": "Asia/Kolkata",
                        "airline": "TestAir",
                        "origin": origin,
                        "destination": destination,
                        "travel_date": travel,
                        "advance_days": str(window),
                        "booking_window": f"T+{window}",
                        "flight_number": f"TA {100 + i}",
                        "segment_flight_numbers": f"TA {100 + i}",
                        "departure_time": f"{travel} 0{i % 9}:00",
                        "arrival_time": f"{travel} 1{i % 9}:00",
                        "duration_minutes": "120",
                        "stops": "0",
                        "total_fare": str(fares(day, (origin, destination), window, i)),
                        "currency": "INR",
                        "source": config.SOURCE_LABEL,
                        "collector_version": "test",
                        "schema_version": "2",
                    }
                    row["observation_id"] = storage.make_observation_id(row)
                    rows.append(row)

    return rows
