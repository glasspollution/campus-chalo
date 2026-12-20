import unittest
from pathlib import Path
from unittest.mock import patch
from backend import schedule as s

CSV = Path("fixtures/schedule.csv").read_text(encoding="utf-8-sig")
NOW = 1797730200


class ScheduleTests(unittest.TestCase):
    def test_fixture(self):
        rows = s.parse(CSV)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["cutoff_min"], 5)
        self.assertEqual(rows[1]["departure"] - rows[0]["departure"], 11700)

    def test_duplicate_and_empty(self):
        for csv in ["", CSV + CSV.splitlines()[1] + "\n"]:
            with self.assertRaises(s.ScheduleError):
                s.parse(csv)

    def test_preview_publish_revision(self):
        state = s.init(CSV, NOW)
        preview = s.admin(state, "coordinator", "POST", "/admin/schedule/preview", {"csv": CSV}, NOW)
        self.assertTrue(preview["preview"])
        with self.assertRaises(s.ScheduleError) as err:
            s.admin(state, "coordinator", "POST", "/admin/schedule/publish", {"csv": CSV, "revision": 0}, NOW)
        self.assertEqual(err.exception.status, 409)
        updated = s.admin(state, "coordinator", "PATCH", "/admin/runs/B1",
                          {"revision": 1, "service_date": "2026-12-20", "stop_id": "PNBE_A",
                           "changes": {"status": "cancelled"}}, NOW)
        self.assertEqual(updated["revision"], 2)
        self.assertEqual(state["rows"][0]["status"], "active")
        self.assertEqual(updated["rows"][0]["status"], "cancelled")

    def test_auth(self):
        with self.assertRaises(s.ScheduleError):
            s.admin(s.init(CSV, NOW), "student", "POST", "/admin/schedule/preview", {"csv": CSV}, NOW)

    def test_manual_override_survives_import(self):
        state = s.init(CSV, NOW)
        changed = s.admin(state, "coordinator", "PATCH", "/admin/runs/B1",
                          {"revision": 1, "service_date": "2026-12-20", "stop_id": "PNBE_A",
                           "changes": {"status": "cancelled"}}, NOW)
        imported = s.admin(changed, "coordinator", "POST", "/admin/schedule/publish",
                           {"revision": 2, "csv": CSV}, NOW)
        self.assertEqual(imported["rows"][0]["status"], "cancelled")

    def test_missing_requires_review_and_private_metadata(self):
        state = s.init(CSV, NOW)
        partial = "\n".join(CSV.splitlines()[:2]) + "\n"
        with self.assertRaises(s.ScheduleError) as err:
            s.admin(state, "coordinator", "POST", "/admin/schedule/publish",
                    {"revision": 1, "csv": partial}, NOW)
        self.assertEqual(err.exception.status, 409)
        approved = s.admin(state, "coordinator", "POST", "/admin/schedule/publish",
                           {"revision": 1, "csv": partial, "allow_missing": True}, NOW)
        self.assertEqual(len(approved["rows"]), 1)
        edited = s.admin(state, "coordinator", "PATCH", "/admin/runs/B1",
                        {"revision": 1, "service_date": "2026-12-20", "stop_id": "PNBE_A",
                         "changes": {"status": "cancelled"}, "reason": "Service cancelled"}, NOW)
        self.assertNotIn("_reason", s.view(edited, NOW)["rows"][0])
        self.assertEqual(edited["audit"][-1]["action"], "manual")

    def test_override_expires(self):
        state = s.init(CSV, NOW)
        edited = s.admin(state, "coordinator", "PATCH", "/admin/runs/B1",
                         {"revision": 1, "service_date": "2026-12-20", "stop_id": "PNBE_A",
                          "changes": {"status": "cancelled"}, "expires_at": NOW + 60}, NOW)
        with patch.object(s.feeds, "sheet_csv", side_effect=RuntimeError):
            expired = s.tick(edited, NOW + 61)
        self.assertEqual(expired["rows"][0]["status"], "active")
        self.assertEqual(expired["overrides"], [])

    @patch.object(s.feeds, "sheet_csv", side_effect=RuntimeError)
    def test_failed_sync_retains_schedule(self, fetch):
        state = s.init(CSV, NOW)
        later = NOW + 86400
        updated = s.tick(state, later)
        self.assertEqual(updated["rows"], state["rows"])
        self.assertIsNotNone(updated["warning"])
        s.tick(updated, later + 1)
        self.assertEqual(fetch.call_count, 1)

    def test_stale(self):
        self.assertIsNotNone(s.view(s.init(CSV, NOW), NOW + 86401)["warning"])


if __name__ == "__main__":
    unittest.main()
