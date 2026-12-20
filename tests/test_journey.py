import concurrent.futures
import http.client
import json
import os
import tempfile
import threading
import unittest
from unittest.mock import patch
from uuid import uuid4

from backend import core, ranker
from backend.core import clock
from backend.server import Application, LocalServer
from backend.storage import SQLiteStore


class Journey(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        app = Application(SQLiteStore(temp.name + "/test.db", core.initial(True)), True)
        self.server = LocalServer(("127.0.0.1", 0), app, "http://localhost:3000")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, actor, path="/me/plan", data=None, status=200, method=None):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=6)
        try:
            conn.request(method or ("GET" if data is None else "POST"), path,
                         None if data is None else json.dumps(data),
                         {"Authorization": "Bearer replay-" + actor, "Idempotency-Key": uuid4().hex,
                          "Content-Type": "application/json"})
            response = conn.getresponse()
            value = json.loads(response.read())
            self.assertEqual(response.status, status, value)
            return value
        finally:
            conn.close()

    def advance(self, time):
        self.call("coordinator", "/admin/replay/clock", dict(time=time))

    def vote(self, actor, group, vote="accept", status=200):
        return self.call(actor, "/groups/" + group["id"] + "/vote",
                         dict(version=group["version"], vote=vote), status)

    def test_fixture_over_http_concurrent_votes_and_access(self):
        a = self.call("aarav")
        self.assertEqual((a["bus"]["run_id"], a["margin"], a["sourceMode"]), ("B1", 15, "replay"))
        self.advance("07:40")
        a = self.call("aarav")
        first = a["group"]
        self.assertEqual((a["eta"], a["ready"], a["nextBus"]["run_id"]), (clock("09:20"), clock("09:35"), "B2"))
        self.assertEqual((first["size"], first["meet"]), (3, clock("09:45")))
        self.assertNotIn("aliases", first)
        self.assertIsNone(self.call("isha")["group"])
        self.call("isha", "/groups/" + first["id"], status=404)
        self.advance("07:41")
        self.assertEqual(self.vote("kabir", first, "decline")["state"], "paused")
        self.vote("aarav", first, status=409)
        second = self.call("meera")["group"]
        self.assertEqual((second["version"], second["size"], second["votes"]), (2, 2, 0))
        self.advance("07:42")
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda owner: self.vote(owner, second), ["aarav", "meera"]))
        self.assertEqual(sorted(r["state"] for r in results), ["agreed", "proposed"])
        self.advance("07:43")
        group = self.call("aarav")["group"]
        self.assertFalse(group["booked"])
        self.assertCountEqual(group["aliases"], ["Aarav", "Meera"])
        self.assertEqual(group["landmark"], "Demo Gate A")
        self.call("meera", "/groups/" + group["id"] + "/leave", dict(version=2))
        self.call("aarav", "/groups/" + group["id"], status=404)

    def test_onboarding_cross_stop_change_requires_new_votes(self):
        self.advance("07:40")
        airport = self.call("isha")
        self.call("isha", "/trips/" + airport["id"] + "/choice",
                  dict(action="pause", version=airport["version"]))
        base = dict(eta=clock("09:55"), wait=40, large=False, cab=True)
        self.call("guest", "/trips", dict(base, stop="PNBE_A"), 403)
        self.call("student1", "/trips", dict(base, stop="PNBE_A", places={"PAT_A": 12}))
        two = self.call("student2", "/trips", dict(base, stop="PAT_A", places={"PNBE_A": 10}))
        g = two["group"]
        self.assertEqual(g["stop"], "PNBE_A")
        self.vote("student1", g)
        changed = self.call("student2", "/groups/" + g["id"] + "/meeting",
                            dict(version=g["version"], stop="PAT_A"))["group"]
        self.assertEqual((changed["votes"], changed["stop"], changed["meet"]), (0, "PAT_A", clock("10:10")))
        self.vote("student1", g, status=409)
        self.advance("07:46")
        self.vote("student2", changed, status=409)

    def test_coordinator_changes_and_rollback(self):
        schedule = self.call("guest", "/schedule")
        version = schedule["revision"]
        body = dict(revision=version, service_date="2026-12-20", stop_id="PNBE_A",
                    changes={"status": "cancelled"}, expires_at=clock("07:33"))
        self.call("aarav", "/admin/runs/B1", body, 403, "PATCH")
        self.call("coordinator", "/admin/runs/B1", body, method="PATCH")
        self.assertEqual(self.call("aarav")["state"], "waiting")
        self.call("coordinator", "/admin/runs/B1", body, 409, "PATCH")
        self.advance("07:34")
        self.assertEqual(self.call("aarav")["state"], "bus")
        self.call("coordinator", "/admin/schedule/preview", {"csv": ""}, 422)
        self.assertEqual(self.call("guest", "/schedule")["rows"], schedule["rows"])

    def test_shared_third_location_and_leave(self):
        self.advance("08:25")
        base = dict(eta=clock("10:35"), wait=25, large=False, cab=True)
        self.call("student1", "/trips", dict(base, stop="PNBE_A", places={"COMMON": 12}))
        g = self.call("student2", "/trips", dict(base, stop="PAT_A", places={"COMMON": 8}))["group"]
        self.assertEqual((g["stop"], g["meet"], g["transfer"]), ("COMMON", clock("10:50"), 8))
        self.assertEqual(g["landmark"], "Demo Central Pickup")
        self.vote("student1", g)
        self.vote("student2", g)
        self.call("student1", "/groups/" + g["id"] + "/report", dict(version=g["version"]))
        self.call("student2", "/groups/" + g["id"], status=404)
        self.assertEqual(self.call("coordinator", "/admin/demand")["reports"], 1)

    def test_landmark_change_requires_new_vote(self):
        self.advance("07:40")
        g = self.call("aarav")["group"]
        self.vote("aarav", g)
        self.call("coordinator", "/admin/runs/B1", dict(revision=1, service_date="2026-12-20",
                  stop_id="PNBE_A", changes={"landmark": "Other demo gate"}), method="PATCH")
        self.vote("meera", g, status=409)
        self.assertEqual(self.call("aarav")["group"]["votes"], 0)

    def test_resolve_bound_to_owner_and_manual_override(self):
        run = self.call("student1", "/services/resolve", dict(mode="train", stop="PNBE_A",
                        date="2026-12-20", service="DEMO-T1"))["candidates"][0]
        data = dict(mode="train", stop="PNBE_A", candidate=run["candidate"])
        self.call("student2", "/trips", data, 422)
        t = self.call("student1", "/trips", data)
        self.call("student1", "/trips/" + t["id"], dict(version=t["version"], mode="manual",
                  eta=clock("08:15")), method="PATCH")
        self.advance("07:40")
        self.assertEqual(self.call("student1")["eta"], clock("08:15"))


class Agent(unittest.TestCase):
    def test_undated_telemetry_never_auto_matches(self):
        s = core.initial(False)
        start = clock("07:30")
        run = dict(mode="flight", service="AI123", date="2026-12-20", stop="PAT_A",
                   eta=clock("08:10"), observed=None, status="scheduled", source="aviationstack")
        for owner in ["a", "b"]:
            actor = dict(id=owner, verified=True, role="student", alias=owner)
            key = core.cache(s, owner, run.copy(), start)
            plan = core.handle(s, actor, "POST", "/trips", dict(mode="flight", candidate=key,
                               stop="PAT_A", cab=True, large=False), start)
            self.assertEqual(plan["state"], "uncertain")
        with patch.object(core.feeds, "observe", return_value=run):
            core.refresh(s, start + 301)
        self.assertFalse(s["groups"])

    def test_live_lookup_cache_does_not_extend_on_read(self):
        state = core.initial(False)
        now = clock("07:30")
        data = dict(mode="train", service="12345", date="2026-12-20", stop="PNBE_A")
        row = dict(data, eta=now+600, observed=now, source="railradar", status="estimated")
        with patch.object(core.feeds, "resolve", return_value=[row]) as fetch:
            first = core.resolve(state, "a", data, now)
            second = core.resolve(state, "b", data, now+30)
            self.assertNotEqual(first, second)
            fetch.assert_called_once()
            core.resolve(state, "b", data, now+61)
            self.assertEqual(fetch.call_count, 2)

    @patch.dict(os.environ, CAMPUS_BEDROCK_MODEL="mock")
    def test_ai_can_only_select_a_valid_allocation(self):
        trips = {k: dict(ready=0, places={"A": 0}, alias="private") for k in "abc"}
        choices = [[dict(stop="A", meet=300, members=pair)] for pair in ("ab", "bc")]
        for answer, expected in [("1", 1), ("99", 0), ("book now", 0)]:
            with patch.object(ranker, "invoke", return_value=answer) as model:
                result, source = ranker.choose(dict(replay=False), trips, choices, 1)
                self.assertEqual(result, choices[expected])
                self.assertNotIn("private", str(model.call_args))
                self.assertEqual(source, "bedrock" if expected else "rules")

    def test_refresh_shared_service_stale_and_cancelled(self):
        s = core.initial(False)
        start = clock("07:30")
        run = dict(mode="train", service="12345", date="2026-12-20", stop="PNBE_A",
                   eta=clock("08:10"), observed=start, status="estimated", source="railradar")
        for owner in ["a", "b"]:
            actor = dict(id=owner, verified=True, role="student", alias=owner)
            key = core.cache(s, owner, run.copy(), start)
            core.handle(s, actor, "POST", "/trips", dict(mode="train", candidate=key,
                        stop="PNBE_A", cab=True, large=False), start)
        with patch.object(core.feeds, "observe", return_value=dict(run, observed=start-1, eta=start)) as read:
            core.tick(s, start + 960)
            read.assert_called_once()
            self.assertEqual(s["trips"]["a"]["eta"], run["eta"])
            self.assertEqual(s["trips"]["a"]["plan"]["state"], "uncertain")
        with patch.object(core.feeds, "observe", return_value=dict(run, observed=start+1260, status="cancelled")):
            core.tick(s, start + 1260)
            self.assertEqual(s["trips"]["b"]["run"]["status"], "cancelled")
            self.assertFalse(s["groups"])
