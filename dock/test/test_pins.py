# SPDX-License-Identifier: GPL-2.0-or-later
"""One list of pins with OpenDuo: python3 -m unittest discover -s dock/test"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
try:
    from hbdock import pins
except (ImportError, ValueError) as e:
    raise unittest.SkipTest(str(e)) from e

DOORMAN, PORCHLIGHT = pins.OLD["doorman"], pins.OLD["porchlight"]


class Pins(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "duo-shell", "dock.json")
        patch = mock.patch.object(pins, "SHARED", self.path)
        patch.start()
        self.addCleanup(patch.stop)

    def test_what_the_phone_changed_counts(self):
        only = lambda key: key == "monitor"  # noqa: E731
        self.assertEqual(pins.joined(["a", "monitor", "b"], ["b", "c"], only), ["monitor", "b", "c"])
        self.assertEqual(pins.joined(["a", "monitor", "b"], ["a", "b"], only), ["a", "monitor", "b"])
        self.assertEqual(pins.joined(["a"], [], only), [])
        self.assertEqual(pins.joined(["a"], None, only), ["a"])       # no OpenDuo, or nothing chosen there

    def test_both_read_what_one_wrote(self):
        with mock.patch.object(pins.sizes, "openduo", lambda: True):
            self.assertIsNone(pins.shared())
            pins.write(self.path, {"pinned": ["x"], "later": 1})
            pins.save(["a", "b"])
            self.assertEqual(pins.shared(), ["a", "b"])
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["later"], 1)                # what OpenDuo may keep there one day

    def test_without_openduo_its_file_is_left_alone(self):
        with mock.patch.object(pins.sizes, "openduo", lambda: False):
            pins.save(["a"])
            self.assertFalse(os.path.exists(self.path))
            self.assertIsNone(pins.shared())

    def test_broken_files(self):
        for text in ("", "[1]", '{"pinned": 3}', '{"pinned"'):
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(text)
            with mock.patch.object(pins.sizes, "openduo", lambda: True):
                self.assertIsNone(pins.shared())

    def test_from_an_older_dock(self):
        own = ["spotify.desktop", pins.FILES, "web.desktop"]
        order = [pins.FILES, "start", "porchlight", "doorman", "line-1", "spotify.desktop", "web.desktop", "trash"]
        got, places = pins.first(own, order, lambda _k: True)
        self.assertEqual(got, [PORCHLIGHT, DOORMAN, "spotify.desktop", "web.desktop"])
        self.assertEqual(places, ["start", PORCHLIGHT, DOORMAN, "line-1", "spotify.desktop", "web.desktop"])
        self.assertEqual(pins.first(own, [], lambda _k: False)[0], ["spotify.desktop", "web.desktop"])   # not installed

    def test_the_copy_is_of_the_first_state(self):
        pins.write(self.path, {"pinned": ["old"]})
        pins.keep_a_copy(self.path)
        pins.write(self.path, {"pinned": ["new"]})
        pins.keep_a_copy(self.path)
        self.assertEqual(pins.read(self.path + ".before-0.4.7")["pinned"], ["old"])


if __name__ == "__main__":
    unittest.main()
