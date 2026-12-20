import os
import unittest
from unittest.mock import patch
from backend import feeds


class FeedTests(unittest.TestCase):
    @patch.dict(os.environ, {"RAILRADAR_API_KEY": "test"})
    @patch.object(feeds, "_get")
    def test_predicted_actual_is_not_a_confirmed_arrival(self, get):
        halt = dict(stationCode="PNBE", provenance="predicted", status="upcoming",
                    actualArrival="2026-12-21T06:40:00+05:30")
        data = dict(trainNumber="12345", startDate="2026-12-20",
                    lastUpdatedAt="2026-12-20T11:44:12+05:30", route=[halt])
        get.return_value = dict(data=data)
        args = ("train", "12345", "2026-12-20", "PNBE_A")
        self.assertEqual(feeds.resolve(*args)[0]["status"], "estimated")
        halt.update(status="arrived", provenance="observed")
        data["lastUpdatedAt"] = "2026-12-21T06:41:00+05:30"
        self.assertEqual(feeds.resolve(*args)[0]["status"], "actual")

    @patch.dict(os.environ, {"AVIATIONSTACK_API_KEY":"test"})
    @patch.object(feeds, "_get")
    def test_current_flight_requires_exact_date_and_confirmation(self, get):
        item = dict(flight={"iata":"AI123"}, flight_status="scheduled",
                    arrival=dict(iata="PAT", timezone="Asia/Kolkata", scheduled="2026-12-20T20:45:00+00:00"))
        get.return_value = dict(data=[dict(item, flight_date=day) for day in ("2026-12-19", "2026-12-20")])
        rows = feeds.resolve("flight", "AI123", "2026-12-20", "PAT_A")
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["observed"])
        self.assertTrue(rows[0]["needsConfirmation"])
        self.assertNotIn("flight_date=", get.call_args.args[0])
        with self.assertRaises(RuntimeError):
            feeds.resolve("flight", "AI123", "2026-12-21", "PAT_A")

    def test_reject_synthetic(self):
        for mode, service, stop in [("train", "DEMO1", "PNBE_A"), ("flight", "DEMO", "PAT_A")]:
            with self.assertRaises(ValueError):
                feeds.resolve(mode, service, "2026-12-20", stop)

    @patch.dict(os.environ, {"RAILRADAR_API_KEY": "test"})
    @patch.object(feeds, "_get")
    def test_rail_target_stop_and_refresh(self, get):
        get.return_value = {"data": {"trainNumber": "12345", "startDate": "2026-12-20",
            "lastUpdatedAt": "2026-12-20T07:30:00+05:30", "route": [
                {"stationCode": "OTHER", "scheduledArrival": "2026-12-20T08:00:00+05:30"},
                {"stationCode": "PNBE", "scheduledArrival": "2026-12-20T08:10:00+05:30",
                 "estimatedArrival": "2026-12-20T09:20:00+05:30"}]}}
        row = feeds.resolve("train", "12345", "2026-12-20", "PNBE_A")[0]
        self.assertEqual(row["status"], "estimated")
        self.assertEqual(row["eta"], feeds._stamp("2026-12-20T09:20:00+05:30"))
        self.assertEqual(feeds.observe(row), row)
        row["observed"] += 1
        with self.assertRaises(RuntimeError):
            feeds.observe(row)

    @patch.dict(os.environ, {"AVIATIONSTACK_API_KEY": "test"})
    @patch.object(feeds, "_get")
    def test_flight_cancellation(self, get):
        get.return_value = {"data": [{"flight": {"iata": "AI123"}, "flight_date": "2026-12-20",
            "arrival": {"iata": "PAT", "scheduled": "2026-12-20T08:10:00+05:30"},
            "flight_status": "cancelled", "live": {"updated": "2026-12-20T07:30:00+05:30"}}]}
        row = feeds.resolve("flight", "AI123", "2026-12-20", "PAT_A")[0]
        self.assertEqual(row["status"], "cancelled")

    @patch.dict(os.environ, {"SHEETS_ACCESS_TOKEN": "test", "SHEETS_SPREADSHEET_ID": "id", "SHEETS_RANGE": "Runs!A:C"})
    @patch.object(feeds, "_get")
    def test_sheet_csv(self, get):
        get.return_value = {"values": [["a", "b"], ["hello, world", "1"]]}
        self.assertEqual(feeds.sheet_csv(), 'a,b\r\n"hello, world",1\r\n')

    def test_manual_cannot_refresh(self):
        with self.assertRaises(ValueError):
            feeds.observe({"mode": "train", "service": "12345", "date": "2026-12-20",
                           "stop": "PNBE_A", "source": "replay"})

    @patch.dict(os.environ, {"RAILRADAR_API_KEY": "test"})
    @patch.object(feeds, "_get")
    def test_malformed_provider_is_unavailable(self, get):
        get.return_value = {"data": {"trainNumber": "12345", "startDate": "2026-12-20", "route": [None]}}
        with self.assertRaises(RuntimeError):
            feeds.resolve("train", "12345", "2026-12-20", "PNBE_A")


if __name__ == "__main__":
    unittest.main()
