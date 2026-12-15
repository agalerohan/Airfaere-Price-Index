"""Dashboard 'Collect latest fares' button: endpoints, lock and safety.
SerpApi and the pipeline are mocked - no search is spent."""

import os
import time
import unittest
from unittest import mock

from helpers import TempDataTestCase

import config
import storage
import update_project
from collectors import serpapi_collector


class CollectButtonTests(TempDataTestCase):

    def setUp(self):

        super().setUp()
        import app
        self.app = app
        app._collect_job.clear()
        app._collect_job["state"] = "idle"
        self.client = app.app.test_client()
        self.env = mock.patch.dict(os.environ, {"SERPAPI_API_KEY": "button-secret-key"})
        self.env.start()
        self.envfile = mock.patch.object(config, "ENV_FILE", "missing.env")
        self.envfile.start()

    def tearDown(self):

        self.envfile.stop()
        self.env.stop()
        super().tearDown()

    def post(self, **kwargs):

        headers = {"X-Requested-With": "airfare-dashboard"}
        return self.client.post("/api/collect", headers=headers, **kwargs)

    def wait_finished(self):

        for _ in range(100):
            body = self.client.get("/api/collect/status").get_json()["data"]
            if body["state"] != "running":
                return body
            time.sleep(0.05)
        self.fail("job did not finish")

    def test_quota_endpoint_reports_cost_without_key(self):

        with mock.patch.object(serpapi_collector, "check_quota", return_value=90):
            response = self.client.get("/api/collect/quota")

        data = response.get_json()["data"]
        self.assertEqual(data["searches_left"], 90)
        self.assertEqual(data["searches_needed"], 25)
        self.assertTrue(data["enough"])
        self.assertNotIn(b"button-secret-key", response.data)

    def test_successful_run_reports_result(self):

        def fake_pipeline(**kwargs):
            storage.atomic_write_json({"latest_run": {"status": "success", "observations_saved": 400,
                                                      "successful_requests": 25, "requests_planned": 25},
                                       "action_needed": None}, config.COLLECTION_STATUS_FILE)
            return 0, [("collect", "ok", "1 s"), ("clean", "ok", "1 s")]

        with mock.patch.object(update_project, "run_pipeline", side_effect=fake_pipeline):
            self.assertEqual(self.post().status_code, 202)
            job = self.wait_finished()

        self.assertEqual(job["outcome"], "success")
        self.assertEqual(job["observations_saved"], 400)

    def test_quota_failure_shows_key_action(self):

        def fake_pipeline(**kwargs):
            storage.atomic_write_json({"latest_run": {"status": "failed"},
                                       "action_needed": serpapi_collector.KEY_ACTION},
                                      config.COLLECTION_STATUS_FILE)
            return 1, [("collect", "failed", "failed")]

        with mock.patch.object(update_project, "run_pipeline", side_effect=fake_pipeline):
            self.post()
            job = self.wait_finished()

        self.assertEqual(job["outcome"], "failed")
        self.assertIn("SERPAPI_API_KEY", job["action_needed"])

    def test_second_click_while_running_is_rejected(self):

        self.app._collect_job.update({"state": "running"})
        response = self.post()
        self.assertEqual(response.status_code, 409)

    def test_lock_held_by_scheduled_task_is_respected(self):

        self.assertTrue(update_project.acquire_lock())
        try:
            self.assertEqual(self.post().status_code, 409)
            code, results = update_project.run_pipeline(skip_collection=True,
                                                        logger=config.get_logger("lock-test"))
            self.assertEqual(code, 1)
            self.assertEqual(results[0][0], "lock")
        finally:
            update_project.release_lock()

        self.assertFalse(update_project.pipeline_running())

    def test_lock_left_by_closed_dashboard_is_cleared(self):

        # a run killed mid-way (dashboard stopped) leaves a lock whose process is gone
        os.makedirs(config.DATA_DIR, exist_ok=True)
        with open(update_project.lock_path(), "w") as handle:
            handle.write("pid=999999 started=2026-10-19 13:10:20\n")

        self.assertFalse(update_project.pipeline_running())
        self.assertTrue(update_project.acquire_lock())
        self.assertTrue(update_project.pipeline_running())     # held by this live process
        update_project.release_lock()

    def test_quota_endpoint_reports_no_connection(self):

        error = serpapi_collector.SerpApiRequestError("network_error", "Cannot reach serpapi.com (ConnectionError).")
        with mock.patch.object(serpapi_collector, "check_quota", side_effect=error):
            response = self.client.get("/api/collect/quota")

        self.assertEqual(response.status_code, 503)
        self.assertIn("Cannot reach serpapi.com", response.get_json()["error"]["message"])

    def test_requires_header_and_post(self):

        self.assertEqual(self.client.post("/api/collect").status_code, 400)
        self.assertEqual(self.client.get("/api/collect").status_code, 405)

    def test_remote_clients_are_refused(self):

        response = self.client.post("/api/collect", headers={"X-Requested-With": "airfare-dashboard"},
                                    environ_base={"REMOTE_ADDR": "192.168.1.20"})
        self.assertEqual(response.status_code, 403)
        quota = self.client.get("/api/collect/quota", environ_base={"REMOTE_ADDR": "10.0.0.5"})
        self.assertEqual(quota.status_code, 403)


if __name__ == "__main__":
    unittest.main()
