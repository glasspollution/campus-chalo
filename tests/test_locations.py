import unittest

from backend import locations


class MeetingLocationTests(unittest.TestCase):
    def setUp(self):
        self.group = {"state": "agreed", "members": ["a", "b"], "version": 4}
        self.a = {"id": "a", "alias": "Replay A"}
        self.b = {"id": "b", "alias": "Replay B"}
        self.guest = {"id": "c", "alias": "Replay C"}
        self.trips = [self.a, self.b, self.guest]
        self.pin = {"version": 4, "lat": 25.60223, "lng": 85.13789}

    def test_update_and_stop_are_visible_only_to_members(self):
        locations.update(self.group, self.a, self.pin, 1000)
        self.assertEqual(locations.view(self.group, self.b, 1001, self.trips), [
            {"at": 1000, "lat": 25.6022, "lng": 85.1379, "alias": "Replay A", "mine": False},
        ])
        self.assertTrue(locations.view(self.group, self.a, 1001, self.trips)[0]["mine"])
        self.assertEqual(locations.view(self.group, self.guest, 1001, self.trips), [])
        locations.update(self.group, self.a, {"version": 4, "stopSharing": True}, 1002)
        self.assertEqual(locations.view(self.group, self.b, 1002, self.trips), [])

    def test_expiry_and_disruption_revoke_and_purge(self):
        locations.update(self.group, self.a, self.pin, 1000)
        self.assertEqual(locations.view(self.group, self.b, 1300, self.trips), [])
        locations.expire(self.group, 1300)
        self.assertEqual(self.group["locations"], {})
        locations.update(self.group, self.a, self.pin, 1400)
        self.group["state"] = "disrupted"
        self.assertEqual(locations.view(self.group, self.b, 1401, self.trips), [])
        locations.expire(self.group, 1401)
        self.assertEqual(self.group["locations"], {})

    def test_requires_agreement_membership_version_and_valid_numbers(self):
        for patch in ({"version": 1}, {"lat": True}, {"lng": float("nan")}, {"lat": 91}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                locations.update(self.group, self.a, self.pin | patch, 1000)
        with self.assertRaises(ValueError):
            locations.update(self.group, self.guest, self.pin, 1000)
        self.group["state"] = "proposed"
        with self.assertRaises(ValueError):
            locations.update(self.group, self.a, self.pin, 1000)
        self.assertNotIn("locations", self.group)
