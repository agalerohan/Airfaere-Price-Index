"""Flask dashboard and API tests on a small synthetic dataset."""

import os
import unittest
from unittest import mock

import pandas as pd

from helpers import TempDataTestCase, observation_rows

import config
import storage
import update_project


class ApiTests(TempDataTestCase):

    def setUp(self):

        super().setUp()
        rows = observation_rows(["2026-09-27", "2026-10-04", "2026-10-05"], windows=[1, 7, 15, 30])
        storage.atomic_write_csv(pd.DataFrame(rows), config.RAW_FILE)
        update_project.run_pipeline(skip_collection=True, logger=config.get_logger("app-test"))

        import app
        app._cache.clear()
        self.client = app.app.test_client()

    def get(self, url, status=200):

        response = self.client.get(url)
        self.assertEqual(response.status_code, status, response.get_data(as_text=True))
        return response.get_json()

    def test_dashboard_page(self):

        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Airfare Price Index", response.data)

    def test_every_endpoint_returns_data_and_meta(self):

        for url in ["/api/summary", "/api/index-trend", "/api/index/daily", "/api/index/weekly",
                    "/api/index/monthly", "/api/route-index", "/api/advance-index",
                    "/api/route-advance-index", "/api/airline-summary", "/api/observations",
                    "/api/data-quality", "/api/collection-status", "/api/price-changes",
                    "/api/lead-time", "/api/methodology", "/api/backtest", "/api/filters",
                    "/api/route-summary", "/api/dgca-summary"]:
            body = self.get(url)
            self.assertIn("data", body, url)
            self.assertEqual(body["meta"]["currency"], "INR", url)
            self.assertEqual(body["meta"]["source"], "Google Flights data accessed through SerpApi", url)

    def test_summary_values_match_index_file(self):

        summary = self.get("/api/summary")["data"]
        daily = pd.read_csv(config.DAILY_INDEX_FILE)
        latest = daily[(daily["index_type"] == "overall")].iloc[-1]

        self.assertEqual(summary["latest_index"], round(latest["price_index"], 2))
        self.assertEqual(summary["base_index"], 100)
        self.assertEqual(summary["base_period"], "2026-09-27")
        self.assertEqual(summary["raw_observations"], len(storage.load_raw(config.RAW_FILE)))
        self.assertIn("not an official", summary["disclaimer"])

    def test_index_filters(self):

        body = self.get("/api/index-trend?frequency=weekly&route=DEL-BOM&advance=7")
        self.assertEqual(body["meta"]["index_type"], "route_advance")
        self.assertEqual(body["meta"]["base_period"], "2026-W39")
        self.assertEqual(body["data"][0]["price_index"], 100.0)

        body = self.get("/api/index/daily?start=2026-10-04&end=2026-10-04")
        self.assertEqual([p["period"] for p in body["data"]], ["2026-10-04"])

    def test_t45_shown_without_inventing_values(self):

        rows = self.get("/api/advance-index")["data"]
        t45 = [r for r in rows if r["booking_window"] == "T+45"][0]
        self.assertIsNone(t45["price_index"])

    def test_invalid_parameters_return_400_json(self):

        for url in ["/api/index-trend?frequency=hourly", "/api/observations?route=DEL-XXX",
                    "/api/observations?page=0", "/api/observations?advance=3",
                    "/api/observations?date_from=18-10-2026"]:
            body = self.get(url, 400)
            self.assertIn("message", body["error"])

        self.assertEqual(self.client.get("/api/unknown").status_code, 404)

    def test_observation_filters_and_pagination(self):

        body = self.get("/api/observations?page_size=5")
        total = body["meta"]["total"]
        self.assertEqual(len(body["data"]), 5)
        self.assertEqual(body["meta"]["pages"], -(-total // 5))

        last = self.get(f"/api/observations?page_size=5&page=999")
        self.assertEqual(last["meta"]["page"], body["meta"]["pages"])

        route = self.get("/api/observations?route=BLR-HYD&advance=7&page_size=200")
        self.assertTrue(route["data"])
        self.assertTrue(all(r["route"] == "BLR-HYD" and r["advance_days"] == 7 for r in route["data"]))

        dated = self.get("/api/observations?date_from=2026-10-05&date_to=2026-10-05&page_size=200")
        self.assertTrue(all(r["collection_date"] == "2026-10-05" for r in dated["data"]))

        search = self.get("/api/observations?q=ta%20101&page_size=200")
        self.assertTrue(all(r["flight_number"] == "TA 101" for r in search["data"]))

        none = self.get("/api/observations?airline=NoSuchAir")
        self.assertEqual(none["meta"]["total"], 0)
        self.assertIsNotNone(none["meta"]["message"])

    def test_csv_export(self):

        response = self.client.get("/api/observations.csv?route=DEL-BOM")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response.content_type)
        text = response.get_data(as_text=True)
        self.assertIn("observation_id", text.splitlines()[0])
        self.assertNotIn("DEL-BLR", text)

    def test_all_csv_export_endpoints(self):

        csv_urls = [
            ("/api/route-summary.csv", ["route"]),
            ("/api/airline-summary.csv", ["airline"]),
            ("/api/price-changes.csv", ["route"]),
            ("/api/lead-time.csv", ["advance_days"]),
            ("/api/dgca-weights.csv", ["route", "passengers_2025"]),
            ("/api/weighted-index.csv", ["period", "price_index"]),
            ("/api/index-series.csv?frequency=daily", ["period", "price_index"]),
        ]

        for url, expected_cols in csv_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"Failed URL: {url}")
            self.assertIn("text/csv", response.content_type, f"Non-csv content type for: {url}")
            data = response.get_data(as_text=True)
            self.assertTrue(len(data) > 0, f"Empty CSV for: {url}")
            first_line = data.splitlines()[0]
            for col in expected_cols:
                self.assertIn(col, first_line, f"Missing {col} in header of {url}: {first_line}")


    def test_no_secret_in_any_response(self):

        with mock.patch.dict(os.environ, {"SERPAPI_API_KEY": "super-secret-value"}):
            for url in ["/api/summary", "/api/methodology", "/api/collection-status", "/"]:
                self.assertNotIn(b"super-secret-value", self.client.get(url).data)

    def test_price_changes_when_no_comparable_data(self):

        body = self.get("/api/price-changes")
        # synthetic flights move travel date with the window, so pairs may exist;
        # the summary must always state the comparable count explicitly
        self.assertIn("comparable_pairs", body["data"]["summary"])


class EmptyDataApiTests(TempDataTestCase):

    def test_missing_files_give_clear_json_errors(self):

        import app
        app._cache.clear()
        client = app.app.test_client()

        for url in ["/api/summary", "/api/index-trend", "/api/observations", "/api/data-quality"]:
            response = client.get(url)
            self.assertEqual(response.status_code, 503, url)
            self.assertIn("update_project.py", response.get_json()["error"]["message"])

        filters = client.get("/api/filters").get_json()
        self.assertEqual(filters["data"]["airlines"], [])
        self.assertEqual(client.get("/api/backtest").status_code, 200)


if __name__ == "__main__":
    unittest.main()
