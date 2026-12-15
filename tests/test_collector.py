"""Collector tests. Every SerpApi response is a saved fixture - no API credit is used."""

import copy
import os
import unittest
from datetime import datetime
from unittest import mock

import requests

from helpers import FakeResponse, FakeSession, TempDataTestCase, fixture

import config
import storage
from collectors import serpapi_collector as collector

SECRET = "test-secret-key-1234567890"
NOW = datetime(2026, 9, 27, 10, 0, 0)          # T+7 -> 2026-10-04 (fixture date)
ROUTE = [("DEL", "BOM")]


def no_sleep(_seconds):
    return None


def read_all_text(folder):

    text = ""
    for root, _, files in os.walk(folder):
        for name in files:
            with open(os.path.join(root, name), encoding="utf-8", errors="ignore") as handle:
                text += handle.read()
    return text


class ConfigTests(unittest.TestCase):

    def test_missing_api_key_raises_clear_error(self):

        with mock.patch.dict(os.environ, {"SERPAPI_API_KEY": ""}), \
                mock.patch.object(config, "ENV_FILE", "does-not-exist.env"):
            with self.assertRaises(config.MissingApiKeyError) as ctx:
                config.get_serpapi_key()

        self.assertIn(".env", str(ctx.exception))

    def test_key_read_from_environment_and_redacted(self):

        with mock.patch.dict(os.environ, {"SERPAPI_API_KEY": SECRET}), \
                mock.patch.object(config, "ENV_FILE", "does-not-exist.env"):
            self.assertEqual(config.get_serpapi_key(), SECRET)

        self.assertNotIn(SECRET, config.redact(f"url?api_key={SECRET}&q=1"))
        self.assertNotIn(SECRET, config.redact(f"plain {SECRET} text"))

    def test_new_key_in_env_file_is_used_without_code_change(self):

        import tempfile
        folder = tempfile.mkdtemp()
        env_file = os.path.join(folder, ".env")
        with open(env_file, "w") as handle:
            handle.write("SERPAPI_API_KEY=new-key-from-env-file\n")

        with mock.patch.dict(os.environ, {"SERPAPI_API_KEY": "old-key"}),                 mock.patch.object(config, "ENV_FILE", env_file):
            self.assertEqual(config.get_serpapi_key(), "new-key-from-env-file")

    def test_placeholder_key_is_rejected(self):

        with mock.patch.dict(os.environ, {"SERPAPI_API_KEY": "your_serpapi_key_here"}), \
                mock.patch.object(config, "ENV_FILE", "does-not-exist.env"):
            with self.assertRaises(config.MissingApiKeyError):
                config.get_serpapi_key()

    def test_t45_and_routes_configured(self):

        self.assertEqual(config.BOOKING_WINDOWS, [1, 7, 15, 30, 45])
        self.assertEqual(len(config.ROUTES), 5)
        for origin, destination in config.ROUTES:
            self.assertIn(origin, config.AIRPORTS)
            self.assertIn(destination, config.AIRPORTS)
            self.assertNotEqual(origin, destination)


class ParsingTests(unittest.TestCase):

    def parse(self, data):
        return collector.extract_observations(
            data, "DEL", "BOM", "2026-10-04", 7, "20260927T100000", "2026-09-27", "10:00:00"
        )

    def test_saved_response_is_parsed(self):

        observations, options, rejected = self.parse(fixture("serpapi_google_flights_del_bom.json"))

        self.assertEqual(options, 8)
        self.assertEqual(len(observations), 8)
        self.assertEqual(rejected, {})

        first = observations[0]
        self.assertEqual(first["total_fare"], "6425")
        self.assertEqual(first["currency"], "INR")
        self.assertEqual(first["source"], "Google Flights data accessed through SerpApi")
        self.assertEqual(first["flight_number"], "AI 2963")
        self.assertEqual(first["booking_window"], "T+7")
        self.assertEqual(first["base_fare"], "")          # never invented
        self.assertEqual(first["taxes_and_fees"], "")
        self.assertEqual(len({o["observation_id"] for o in observations}), 8)

    def test_missing_and_invalid_fields_are_rejected_not_guessed(self):

        data = fixture("serpapi_google_flights_del_bom.json")
        data["best_flights"][0].pop("price")
        data["best_flights"][1]["price"] = -5
        data["best_flights"][2]["flights"] = []
        data["other_flights"][0]["flights"][0]["departure_airport"]["id"] = "HDO"
        data["other_flights"][1]["flights"][0]["departure_airport"]["time"] = "2026-10-05 09:00"
        data["other_flights"][2]["flights"][0].pop("airplane")   # optional field

        observations, _, rejected = self.parse(data)

        self.assertEqual(rejected, {
            "missing_price": 1, "nonpositive_price": 1, "no_segments": 1,
            "origin_mismatch": 1, "travel_date_mismatch": 1,
        })
        self.assertEqual(len(observations), 3)
        self.assertIn("", [o["aircraft"] for o in observations])

    def test_currency_comes_from_response_not_assumed(self):

        data = fixture("serpapi_google_flights_del_bom.json")
        data["search_parameters"]["currency"] = "USD"

        observations, _, _ = self.parse(data)

        self.assertTrue(all(o["currency"] == "USD" for o in observations))

    def test_string_formatted_fare_with_currency_or_commas_is_parsed(self):

        data = fixture("serpapi_google_flights_del_bom.json")
        data["best_flights"][0]["price"] = "₹6,425"
        data["best_flights"][1]["price"] = "5,100"

        observations, _, _ = self.parse(data)

        self.assertEqual(observations[0]["total_fare"], "6425")
        self.assertEqual(observations[1]["total_fare"], "5100")

    def test_response_without_currency_is_invalid(self):

        data = fixture("serpapi_google_flights_del_bom.json")
        data["search_parameters"].pop("currency")

        with self.assertRaises(collector.SerpApiRequestError) as ctx:
            self.parse(data)

        self.assertEqual(ctx.exception.status, collector.INVALID_RESPONSE)

    def test_unexpected_schema(self):

        with self.assertRaises(collector.SerpApiRequestError):
            self.parse({"best_flights": "not a list", "search_parameters": {"currency": "INR"}})

        with self.assertRaises(collector.SerpApiRequestError):
            self.parse(["not", "a", "dict"])


class CollectTests(TempDataTestCase):

    def collect(self, responses, windows=(7,), **kwargs):

        session = FakeSession(responses)
        result = collector.collect(
            routes=ROUTE, windows=list(windows), session=session, now=NOW,
            api_key=SECRET, sleep=no_sleep, **kwargs
        )
        return result, session

    def test_successful_collection_writes_raw_log_and_status(self):

        result, session = self.collect([FakeResponse(200, fixture("serpapi_google_flights_del_bom.json"))])

        self.assertEqual(result.status, "success")
        self.assertEqual(result.successful_requests, 1)
        self.assertEqual(result.observations_saved, 8)

        params = session.calls[0]["params"]
        self.assertEqual(params["engine"], "google_flights")
        self.assertEqual(params["currency"], "INR")
        self.assertEqual(params["type"], "2")
        self.assertEqual(params["outbound_date"], "2026-10-04")
        self.assertIsNotNone(session.calls[0]["timeout"])

        raw = storage.load_raw(config.RAW_FILE)
        self.assertEqual(len(raw), 8)
        self.assertTrue(os.path.exists(config.COLLECTION_LOG_FILE))
        status = storage.read_json(config.COLLECTION_STATUS_FILE)
        self.assertEqual(status["last_successful_collection"], "2026-09-27 10:00:00")

        self.assertNotIn(SECRET, read_all_text(self.tmp))

    def test_no_results_is_not_a_success(self):

        result, _ = self.collect([FakeResponse(200, fixture("serpapi_no_results.json"))])

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.successful_requests, 0)
        self.assertEqual(result.no_result_requests, 1)
        self.assertFalse(os.path.exists(config.RAW_FILE))
        self.assertIn("DEL-BOM T+7 (no_results)", result.missing_combinations)
        self.assertIsNone(storage.read_json(config.COLLECTION_STATUS_FILE)["last_successful_collection"])

    def test_quota_exhaustion_stops_remaining_requests(self):

        result, session = self.collect(
            [FakeResponse(429, fixture("serpapi_quota.json"))], windows=(1, 7)
        )

        self.assertEqual(len(session.calls), 1)
        self.assertEqual([r.status for r in result.requests], ["quota_exceeded", "not_attempted"])
        self.assertEqual(result.status, "failed")

    def test_low_quota_stops_before_searching_and_asks_for_new_key(self):

        account = FakeResponse(200, {"total_searches_left": 10})
        with mock.patch.object(config, "CHECK_QUOTA_BEFORE_RUN", True):
            result = collector.collect(session=FakeSession([account]), now=NOW,
                                       api_key=SECRET, sleep=no_sleep)

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.requests_attempted, 0)
        status = storage.read_json(config.COLLECTION_STATUS_FILE)
        self.assertIn("SERPAPI_API_KEY", status["action_needed"])
        self.assertIn(".env", status["action_needed"])
        self.assertFalse(os.path.exists(config.RAW_FILE))

    def test_invalid_key_stops_run(self):

        result, session = self.collect(
            [FakeResponse(401, {"error": "Invalid API key."})], windows=(1, 7)
        )

        self.assertEqual(len(session.calls), 1)
        self.assertEqual(result.requests[0].status, "auth_error")
        self.assertIn("SERPAPI_API_KEY", storage.read_json(config.COLLECTION_STATUS_FILE)["action_needed"])

    def test_server_error_is_retried_with_backoff(self):

        sleeps = []
        session = FakeSession([
            FakeResponse(503, None, text="busy"),
            FakeResponse(200, fixture("serpapi_google_flights_del_bom.json")),
        ])
        result = collector.collect(routes=ROUTE, windows=[7], session=session, now=NOW,
                                   api_key=SECRET, sleep=sleeps.append)

        self.assertEqual(result.status, "success")
        self.assertEqual(result.requests[0].attempts, 2)
        self.assertEqual(sleeps, [config.RETRY_BACKOFF_SECONDS])

    def test_network_error_message_never_contains_key(self):

        error = requests.ConnectionError(f"failed https://serpapi.com/search?api_key={SECRET}")
        result, session = self.collect([error])

        self.assertEqual(result.requests[0].status, "network_error")
        self.assertEqual(len(session.calls), config.MAX_RETRIES + 1)
        self.assertNotIn(SECRET, result.requests[0].message)
        self.assertNotIn(SECRET, read_all_text(self.tmp))

    def test_no_internet_detected_before_any_search(self):

        with mock.patch.object(config, "CHECK_QUOTA_BEFORE_RUN", True):
            session = FakeSession([requests.ConnectionError("offline")])
            result = collector.collect(routes=ROUTE, windows=[1, 7], session=session, now=NOW,
                                       api_key=SECRET, sleep=no_sleep)

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.requests_attempted, 0)
        self.assertEqual(len(session.calls), 1)            # only the free account check
        self.assertIn("Cannot reach serpapi.com", " ".join(result.messages))
        self.assertFalse(os.path.exists(config.RAW_FILE))

    def test_run_stops_after_repeated_network_errors(self):

        session = FakeSession([requests.ConnectionError("offline")])
        result = collector.collect(routes=ROUTE, windows=[1, 7, 15, 30, 45], session=session,
                                   now=NOW, api_key=SECRET, sleep=no_sleep)

        statuses = [r.status for r in result.requests]
        self.assertEqual(statuses[:3], ["network_error"] * 3)
        self.assertEqual(statuses[3:], ["not_attempted"] * 2)
        self.assertEqual(len(session.calls), 3 * (config.MAX_RETRIES + 1))
        self.assertIn("internet", " ".join(result.messages))

    def test_partial_collection(self):

        result, _ = self.collect([
            FakeResponse(200, fixture("serpapi_google_flights_del_bom.json")),
            FakeResponse(200, fixture("serpapi_no_results.json")),
        ], windows=(7, 1))

        self.assertEqual(result.status, "partial")
        self.assertEqual(collector.EXIT_CODES[result.status], 2)

    def test_same_day_repeat_is_not_stored_again(self):

        self.collect([FakeResponse(200, fixture("serpapi_google_flights_del_bom.json"))])
        later = NOW.replace(minute=30)
        result = collector.collect(routes=ROUTE, windows=[7], now=later, api_key=SECRET, sleep=no_sleep,
                                   session=FakeSession([FakeResponse(200, fixture("serpapi_google_flights_del_bom.json"))]))

        self.assertEqual(result.status, "success")
        self.assertEqual(result.duplicates_skipped, 8)
        self.assertEqual(result.observations_saved, 0)
        self.assertEqual(len(storage.load_raw(config.RAW_FILE)), 8)

    def test_next_day_observation_is_a_new_snapshot(self):

        self.collect([FakeResponse(200, fixture("serpapi_google_flights_del_bom.json"))])

        data = fixture("serpapi_google_flights_del_bom.json")
        result = collector.collect(routes=ROUTE, windows=[6], now=NOW.replace(day=28),
                                   api_key=SECRET, sleep=no_sleep, session=FakeSession([FakeResponse(200, data)]))

        self.assertEqual(result.observations_saved, 8)
        self.assertEqual(len(storage.load_raw(config.RAW_FILE)), 16)

    def test_locked_raw_file_keeps_old_data_and_pending_batch(self):

        self.collect([FakeResponse(200, fixture("serpapi_google_flights_del_bom.json"))])

        with open(config.RAW_FILE, "rb") as handle:
            before = handle.read()

        real_replace = os.replace

        def locked(src, dst):
            if os.path.abspath(dst) == os.path.abspath(config.RAW_FILE):
                raise PermissionError("locked by Excel")
            return real_replace(src, dst)

        data = copy.deepcopy(fixture("serpapi_google_flights_del_bom.json"))
        with mock.patch("storage.os.replace", side_effect=locked), \
                mock.patch.object(storage, "REPLACE_RETRY_SECONDS", 0):
            result = collector.collect(routes=ROUTE, windows=[6], now=NOW.replace(day=28),
                                       api_key=SECRET, sleep=no_sleep,
                                       session=FakeSession([FakeResponse(200, data)]))

        self.assertEqual(result.status, "failed_to_save")
        with open(config.RAW_FILE, "rb") as handle:
            self.assertEqual(handle.read(), before)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "pending", f"{result.run_id}.csv")))

        # next collection merges the pending batch
        collector.merge_pending_files(config.get_logger("test"))
        self.assertEqual(len(storage.load_raw(config.RAW_FILE)), 16)

    def test_dry_run_makes_no_request_and_writes_nothing(self):

        session = FakeSession([AssertionError("should not be called")])
        result = collector.collect(dry_run=True, session=session, now=NOW)

        self.assertEqual(result.status, "dry_run")
        self.assertEqual(result.requests_planned, 25)
        self.assertEqual(session.calls, [])
        self.assertEqual(os.listdir(self.tmp), [])

    def test_request_cap_is_respected(self):

        result, session = self.collect(
            [FakeResponse(200, fixture("serpapi_no_results.json"))],
            windows=(1, 7, 15), max_requests=2,
        )

        self.assertEqual(len(session.calls), 2)
        self.assertEqual(result.requests[-1].status, "not_attempted")

    def test_t_plus_n_date_boundaries(self):

        plan = collector.plan_requests([("DEL", "BOM")], [1, 30, 45],
                                       datetime(2026, 12, 31, 23, 59).date())

        self.assertEqual([p[3] for p in plan], ["2027-01-01", "2027-01-30", "2027-02-14"])


if __name__ == "__main__":
    unittest.main()
