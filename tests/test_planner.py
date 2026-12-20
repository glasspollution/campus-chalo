import csv
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import unittest

from backend.planner import bus_plan, match


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
IST = timezone(timedelta(hours=5, minutes=30))


def instant(clock, day="2026-12-20"):
    return int(datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=IST).timestamp())


def traveller(identifier, ready="09:40", latest="10:15", **preferences):
    return dict(id=identifier, stop="Station", ready=instant(ready),
                latest=instant(latest), **preferences)


class PlannerTests(unittest.TestCase):
    def test_replay_fixture_bus_delay_decline_and_airport(self):
        replay = json.loads((FIXTURES / "replay.json").read_text())
        with (FIXTURES / "schedule.csv").open(newline="") as file:
            rows = [dict(row, cutoff_min=int(row["cutoff_min"]),
                         departure=instant(row["departure_ist"], row["service_date"]))
                    for row in csv.DictReader(file)]
        trips = [dict(student, eta=instant(student["eta"])) for student in replay["students"]]
        initial, fog, decline, *_ = replay["events"]
        plan = bus_plan(trips[0], rows, instant(initial[0]))
        self.assertEqual(plan["bus"]["run_id"], initial[-1])
        self.assertEqual(plan["margin"], 15)
        now = instant(fog[0])
        trips[0]["eta"] = instant(fog[-1])
        for trip in trips:
            plan = bus_plan(trip, rows, now)
            self.assertEqual(plan["state"], "waiting")
            trip.update(ready=plan["ready"], latest=plan["latest"])
        self.assertEqual(bus_plan(trips[0], rows, now)["nextBus"]["run_id"], "B2")
        groups = match(trips, now, [])
        self.assertEqual(len(groups), 1)
        self.assertCountEqual(groups[0]["members"], replay["expected"]["v1"])
        remaining = [trip for trip in trips if trip["id"] != decline[2]]
        [group] = match(remaining, instant(decline[0]), groups)
        self.assertCountEqual(group["members"], replay["expected"]["v2"])
        self.assertEqual(group["meet"], instant(replay["expected"]["meet"]))

    def test_tight_bus_requires_choice_and_expiry_never_moves(self):
        trip = dict(stop="Station", eta=instant("09:30"), buffer=0, wait=15)
        row = dict(run_id="run", stop_id="Station", campus_id="CAMPUS", status="active",
                   capacity_state="unknown", departure=instant("09:43"), cutoff_min=5)
        self.assertEqual(bus_plan(trip, [row], instant("09:00"))["state"], "tight")
        self.assertEqual(bus_plan(dict(trip, chosen="run"), [row], instant("09:00"))["state"], "bus")
        self.assertEqual(bus_plan(trip, [dict(row, capacity_state="full")], instant("09:00"))["state"],
                         "waiting")
        self.assertEqual(bus_plan(trip, [row], instant("09:46"))["latest"], instant("09:45"))
        self.assertEqual(bus_plan(trip, [row], instant("09:46"))["state"], "expired")

    def test_common_locations_respect_approval_burden_and_rounding(self):
        first = traveller("a", places={"Station": 0, "Midpoint": 4, "Airport": 9})
        second = traveller("b", places={"Airport": 0, "Midpoint": 4})
        second["stop"] = "Airport"
        [group] = match([first, second], instant("09:00"), [])
        self.assertEqual(group["stop"], "Midpoint")
        self.assertEqual(group["meet"], instant("09:45"))
        self.assertEqual([option["stop"] for option in group["options"]], ["Midpoint", "Airport"])
        self.assertEqual(match([first, dict(second, places={"Other": 0})], instant("09:00"), []), [])

    def test_optimizer_prefers_coverage_and_excludes_blocked_and_heavy_pairs(self):
        trips = [traveller("a", large=True, blocked=["d"]), traveller("b"),
                 traveller("c"), traveller("d", large=True)]
        groups = match(trips, instant("09:00"), [])
        self.assertEqual(len(groups), 2)
        self.assertCountEqual([member for group in groups for member in group["members"]], "abcd")
        self.assertEqual(match(trips, instant("09:00"), []),
                         match(list(reversed(trips)), instant("09:00"), []))
        self.assertEqual(match([traveller("1", large=True), traveller("2", large=True)],
                               instant("09:00"), []), [])
        self.assertEqual(match([traveller("1", blocked=["2"]), traveller("2")],
                               instant("09:00"), []), [])

    def test_already_here_at_slot_boundary(self):
        trips = [traveller("a", ready="09:40"), traveller("b", ready="09:40")]
        [group] = match(trips, instant("09:40"), [])
        self.assertEqual(group["meet"], instant("09:45"))
        self.assertEqual(match([dict(trip, latest=instant("09:44")) for trip in trips],
                               instant("09:40"), []), [])

    def test_equal_coverage_alternatives_and_large_fallback(self):
        trips = [traveller(str(i)) for i in range(13)]
        alternatives = []
        primary = match(trips[:4], instant("09:00"), [], alternatives)
        self.assertTrue(alternatives)
        self.assertNotIn(primary, alternatives)
        for allocation in alternatives:
            self.assertCountEqual([member for group in allocation for member in group["members"]],
                                  ["0", "1", "2", "3"])
        fallback = match(trips, instant("09:00"), [])
        self.assertTrue(fallback)
        self.assertTrue(all(proposal["approximate"] for proposal in fallback))
        members = [member for group in fallback for member in group["members"]]
        self.assertEqual(len(members), len(set(members)))


if __name__ == "__main__":
    unittest.main()

