import concurrent.futures
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.server import Application, LocalServer, MAX_BODY
from backend.storage import SQLiteStore


class TransportTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "state.db"
        self.app = Application(SQLiteStore(self.path, {"count": 0}), True, lambda: 123)
        self.headers = {"Authorization": "Bearer replay-aarav", "Idempotency-Key": "mutation-1"}

    @staticmethod
    def dispatch(state, actor, method, path, payload, now):
        if method == "POST":
            state["count"] += 1
        return {"actor": actor["id"], "count": state["count"], "payload": payload, "now": now}

    def test_duplicate_mutations_are_concurrent_and_durable(self):
        with patch("backend.server.handle", self.dispatch), concurrent.futures.ThreadPoolExecutor() as pool:
            responses = list(pool.map(lambda _: self.app.request("POST", "/trips", self.headers), range(8)))
            reopened = Application(SQLiteStore(self.path, {"count": 0}), True, lambda: 123)
            self.assertEqual(reopened.request("GET", "/me/plan", self.headers)[1]["count"], 1)
            self.assertEqual(sum(response == (200, {"duplicate": True}) for response in responses), 7)
            self.assertEqual(reopened.request("POST", "/trips", self.headers, b'{"changed":true}')[0], 409)

    def test_auth_and_body_limits(self):
        with patch("backend.server.handle", self.dispatch):
            self.assertEqual(self.app.request("GET", "/me/plan", {})[0], 401)
            self.assertEqual(self.app.request("GET", "/schedule?date=2026-12-20", {})[1]["payload"],
                             {"date": "2026-12-20"})
            self.assertEqual(self.app.request("POST", "/trips", self.headers, b"x" * (MAX_BODY + 1))[0], 413)
            self.assertEqual(self.app.request("POST", "/trips", self.headers, b"[]")[0], 422)
            self.assertEqual(self.app.request("POST", "/trips", self.headers, b"{")[0], 400)
            self.assertEqual(self.app.request("POST", "/trips", {"Authorization": "Bearer replay-meera"})[0], 400)
            live = Application(SQLiteStore(self.path, {"count": 0}, "live"), False)
            self.assertEqual(live.request("GET", "/me/plan", self.headers)[0], 401)

    def test_loopback_http_and_cors(self):
        with LocalServer(("127.0.0.1", 0), self.app, "http://localhost:3000") as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            try:
                with patch("backend.server.handle", self.dispatch):
                    connection.request("GET", "/schedule", headers={"Origin": "http://localhost:3000"})
                    response = connection.getresponse()
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.getheader("Access-Control-Allow-Origin"), "http://localhost:3000")
                    self.assertEqual(response.getheader("Cache-Control"), "no-store")
                    self.assertEqual(json.loads(response.read())["actor"], "")
            finally:
                connection.close()
                server.shutdown()
                worker.join()

    def test_worker_revokes_matching_for_removed_member(self):
        store = SQLiteStore(self.path, {
            "trips": {"removed": {"id": "t1", "verified": True, "cab": True}},
            "groups": {"g1": {"members": ["t1", "t2"]}},
        }, "live")
        live = Application(store, False)
        with patch.dict("os.environ", {"CAMPUS_MEMBERS_JSON": "{}"}), patch("backend.server.tick"):
            live.refresh()
        state = store.transact(lambda state: state)
        self.assertFalse(state["trips"]["removed"]["verified"])
        self.assertFalse(state["trips"]["removed"]["cab"])
        self.assertEqual(state["groups"], {})
