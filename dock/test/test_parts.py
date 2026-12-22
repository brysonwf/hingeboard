"""Bluetooth devices, notifications and the mic sign: python3 -m unittest discover -s dock/test"""
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    from hbdock import bluetooth, icons, notices, status
except (ImportError, ValueError) as e:
    raise unittest.SkipTest(f"needs GTK 3: {e}") from e

DEVICE = bluetooth.DEVICE


class Parts(unittest.TestCase):
    def test_paired_devices_only(self):
        found = bluetooth.devices({
            "/a": {DEVICE: {"Paired": True, "Alias": "Pen", "Icon": "input-tablet", "Connected": False}},
            "/b": {DEVICE: {"Paired": True, "Alias": "Buds", "Connected": True}, bluetooth.BATTERY: {"Percentage": 40}},
            "/c": {DEVICE: {"Paired": False, "Alias": "The neighbour's TV"}}})
        self.assertEqual([(d["name"], d["on"], d["battery"]) for d in found], [("Buds", True, 40), ("Pen", False, None)])

    def line(self, title, text, hints=None):
        return json.dumps({"member": "Notify", "payload": {"data": ["App", 0, "", title, text, [], hints or {}, -1]}})

    def test_notifications(self):
        notice = notices.parse(self.line("Hi", "a <b>bold</b> R&D &amp; <img src='x'/>1 < 2"))
        self.assertEqual((notice["program"], notice["title"], notice["text"]),
                         ("App", "Hi", "a bold R&amp;D &amp; 1 &lt; 2"))
        self.assertIsNone(notices.parse(self.line("Volume", "", {"value": {"type": "i", "data": 40}})))
        self.assertIsNone(notices.parse("not json"))

    def test_every_picture_draws(self):
        pictures = [icons.in_use(m, c) for m, c in ((1, 0), (0, 1), (1, 1))]
        pictures += [icons.bluetooth(True), icons.bell(0), icons.bell(2)]
        pictures += [icons.device(k, on, 50) for k in (*icons.KINDS, "unknown") for on in (True, False)]
        for picture in pictures:
            self.assertGreater(icons._draw(picture, 64).get_width(), 0)

    def test_the_mic_sign(self):
        s = status.Status.__new__(status.Status)
        s.mic = s.camera = False
        s.changed = mock.Mock()
        with mock.patch.object(status, "read", return_value="state: RUNNING"), \
                mock.patch.object(status.glob, "glob", side_effect=lambda p: ["x"] if "asound" in p else []):
            s.in_use()
        self.assertEqual((s.mic, s.camera, s.changed.call_count), (True, False, 1))


if __name__ == "__main__":
    unittest.main()
