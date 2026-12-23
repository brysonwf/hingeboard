"""Bluetooth devices, notifications and the mic sign: python3 -m unittest discover -s dock/test"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    from hbdock import bluetooth, files, icons, media, notices, quick, status, tiles
except (ImportError, ValueError) as e:             # no GTK 3 here
    raise unittest.SkipTest(str(e)) from e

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

    def test_the_gear_offers_the_settings_program(self):
        """Not the clock, which is made after it."""
        programs = {k: mock.Mock(key=k) for k in ("matecc.desktop", "org.gnome.clocks.desktop")}
        for k, p in programs.items():
            p.name = k
        dock = mock.Mock(apps=mock.Mock(right=programs, setup="matecc.desktop"))
        dock.notices.unseen, dock.quick.quiet = 0, None
        dock.status = mock.Mock(mic=False, camera=False, cell="", sim=False, percent=None, ssid="", signal=None,
                                volume=10, muted=False)
        me = mock.Mock(dock=dock, bluetooth=lambda: [])
        gear = next(t for t in tiles.Tiles.system(me, {"settings": None}) if t.key == "gear")
        with mock.patch.object(tiles.menus, "simple") as shown:
            gear.menu(None)
        self.assertEqual(shown.call_args[0][0][0], "matecc.desktop")

    def test_phone_numbers(self):
        for number in ("+15551234567", "15551234567", "5551234567"):
            self.assertEqual(status.pretty(number), "(555) 123-4567")
        self.assertEqual([status.pretty(n) for n in ("+442071234567", "")], ["+442071234567", ""])

    def test_the_sim_card_says_whose_it_is(self):
        self.assertEqual(status.card(mock.Mock(carrier="Any & Co", number="(555) 123-4567")), "Any & Co (555) 123-4567")
        self.assertEqual(status.card(mock.Mock(carrier="", number="")), "SIM card")
        self.assertIsNone(icons.sim(""))

    def test_what_plays(self):
        song = {"Metadata": {"xesam:title": "Song", "xesam:artist": ["A", "B"]}, "PlaybackStatus": "Paused"}
        self.assertEqual(media.describe(song), ("Song", "A, B", False))
        self.assertEqual(media.describe({}), ("", "", False))
        m = media.Media.__new__(media.Media)
        m.players = {"a": ("One", "", False), "b": ("Two", "", True), "c": ("", "", True)}
        self.assertEqual(m.now[:2], ("b", "Two"))

    def test_finding_files(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("Report [1].txt", "report 2.txt", ".hidden/report 3.txt", "other.txt"):
                os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
                with open(os.path.join(d, name), "w"):
                    pass

            def found(text):
                out = subprocess.run(files.command(text, d), capture_output=True, text=True, check=True).stdout
                return sorted(map(os.path.basename, out.splitlines()))
            self.assertEqual(found("REPORT"), ["Report [1].txt", "report 2.txt"])
            self.assertEqual(found("[1]"), ["Report [1].txt"])

    def test_brightness(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(quick, "HELPER", d):
            os.mkdir(d + "/panel")
            for name, value in (("max_brightness", "2047"), ("brightness", "480")):
                with open(f"{d}/panel/{name}", "w") as f:
                    f.write(value)
            self.assertEqual(quick.brightness(d), 23)

    def test_every_picture_draws(self):
        pictures = [icons.in_use(m, c) for m, c in ((1, 0), (0, 1), (1, 1))]
        pictures += [icons.mobile(59, "LTE"), icons.mobile(0, "5G")]
        pictures += [icons.calendar("Dec", 22), icons.clock("12", "59")]
        pictures += [icons.bluetooth(True), icons.bell(0), icons.bell(2), icons.bell(0, True)]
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
