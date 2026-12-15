"""
OPTIONAL live SerpApi integration test - uses ONE real search from your quota.

Skipped unless you enable it explicitly:

    $env:RUN_SERPAPI_LIVE_TEST = "1"
    .venv\\Scripts\\python.exe -m unittest tests.test_serpapi_live -v
    Remove-Item Env:RUN_SERPAPI_LIVE_TEST

It searches DEL -> BOM for T+7, parses the response and checks the schema.
Nothing is written to data/ (the result is discarded).
"""

import os
import unittest
from datetime import timedelta

import requests

from helpers import PROJECT_ROOT  # noqa: F401  (adds project to sys.path)

import config
from collectors import serpapi_collector as collector


@unittest.skipUnless(os.environ.get("RUN_SERPAPI_LIVE_TEST") == "1",
                     "live SerpApi test disabled (set RUN_SERPAPI_LIVE_TEST=1 to run)")
class LiveSerpApiTest(unittest.TestCase):

    def test_one_live_search(self):

        key = config.get_serpapi_key()
        travel = (config.now_local().date() + timedelta(days=7)).isoformat()

        data, status, _ = collector.fetch_flights(requests.Session(), "DEL", "BOM", travel, key)
        observations, options, rejected = collector.extract_observations(
            data, "DEL", "BOM", travel, 7, "LIVETEST", travel, "00:00:00"
        )

        self.assertEqual(status, 200)
        self.assertGreater(options, 0)
        self.assertTrue(observations, f"no usable flights; rejected={rejected}")
        self.assertTrue(all(o["currency"] == "INR" for o in observations))
        self.assertNotIn(key, str(observations))


if __name__ == "__main__":
    unittest.main()
