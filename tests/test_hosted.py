import unittest
from api.index import invoke


class HostedReplayTest(unittest.TestCase):
    key = b"synthetic" * 4

    def call(self, path="/schedule", state=None, method="GET", user="aarav", **data):
        return invoke({"path": path, "method": method, "data": data,
                       "headers": {"Authorization": f"Bearer replay-{user}",
                                   "Idempotency-Key": "test"},
                       "snapshot": state}, self.key)

    def test_replay_isolation(self):
        _, original = self.call()
        status, changed = self.call("/admin/replay/clock", original["snapshot"],
                                    "POST", "coordinator", time="07:40")
        self.assertEqual(status, 200)
        _, updated = self.call(state=changed["snapshot"])
        self.assertEqual(updated["result"]["now"] - original["result"]["now"], 600)
        self.assertEqual(self.call()[1]["result"]["now"], original["result"]["now"])

    def test_invalid_state(self):
        with self.assertRaises(ValueError):
            self.call(state=self.call()[1]["snapshot"] + "x")

    def test_student_cannot_publish(self):
        self.assertEqual(self.call("/admin/replay/clock", None, "POST", time="07:40")[0], 403)

