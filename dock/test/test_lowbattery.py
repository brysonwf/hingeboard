"""The low battery warning: python3 -m unittest discover -s dock/test"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hbdock.lowbattery import LowBattery  # noqa: E402


class Low(unittest.TestCase):
    def told(self, *steps):
        out = []
        low = LowBattery(lambda percent, last: out.append((percent, last)))
        for percent, charging in steps:
            low.feed(percent, charging)
        return out

    def test_once_at_each_level(self):
        self.assertEqual(self.told(*((n, False) for n in range(20, 0, -1))), [(15, False), (5, True)])

    def test_not_again_when_it_wobbles(self):
        self.assertEqual(self.told((15, False), (16, False), (15, False)), [(15, False)])

    def test_charging_is_quiet_and_starts_over(self):
        self.assertEqual(self.told((10, True), (4, True)), [])
        self.assertEqual(self.told((14, False), (14, True), (14, False)), [(14, False), (14, False)])

    def test_started_nearly_empty_it_warns_once(self):
        self.assertEqual(self.told((3, False), (2, False)), [(3, True)])

    def test_no_battery(self):
        self.assertEqual(self.told((None, False)), [])


if __name__ == "__main__":
    unittest.main()
