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
    from hbdock import bluetooth, files, icons, media, notices, quick, simcard, status, tiles
except (ImportError, ValueError) as e:             # no GTK 3 here
    raise unittest.SkipTest(str(e)) from e

DEVICE = bluetooth.DEVICE


class Parts(unittest.TestCase):
    def test_changed_icon_is_seen(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><rect width="32" height="32" fill="%s"/></svg>'
        with tempfile.TemporaryDirectory() as d:
            apps = os.path.join(d, "hicolor", "scalable", "apps")
            os.makedirs(apps)

            def put(color):
                with open(os.path.join(apps, "hb-test.svg"), "w", encoding="utf-8") as f:
                    f.write(svg % color)
                with open(os.path.join(d, "hicolor", "icon-theme.cache.tmp"), "w", encoding="utf-8"):
                    pass                                   # what gtk-update-icon-cache does: a new file in the theme's folder
                os.utime(os.path.join(d, "hicolor"))
            with open(os.path.join(d, "hicolor", "index.theme"), "w", encoding="utf-8") as f:
                f.write("[Icon Theme]\nName=x\nDirectories=scalable/apps\n[scalable/apps]\nSize=32\nType=Scalable\nMinSize=1\nMaxSize=512\n")
            put("#ff0000")
            icons.Gtk.IconTheme.get_default().prepend_search_path(d)
            loop, icon = icons.GLib.MainLoop(), icons.Gio.ThemedIcon.new("hb-test")
            seen = lambda: bytes(icons.themed(icon, 32).get_data()[:4])
            keep, before = icons.watch(loop.quit), seen()
            icons.GLib.timeout_add(1100, lambda: put("#0000ff"))
            icons.GLib.timeout_add_seconds(6, loop.quit)
            loop.run()
            self.assertTrue(keep)
            self.assertNotEqual(before, seen())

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

    def test_only_the_systems_own_settings_program(self):
        """The Control Center is in the dock; our own settings button is not."""
        programs = {k: mock.Mock(key=k) for k in ("matecc.desktop", "org.gnome.clocks.desktop")}
        for k, p in programs.items():
            p.name = k
        dock = mock.Mock(apps=mock.Mock(right=programs, setup="matecc.desktop"))
        dock.notices.unseen, dock.quick.quiet = 0, None
        dock.status = mock.Mock(mic=False, camera=False, cell="", sim=False, percent=None, ssid="", signal=None,
                                volume=10, muted=False)
        me = mock.Mock(dock=dock, bluetooth=lambda: [])
        keys = [t.key for t in tiles.Tiles.system(me, {"settings": None})]
        self.assertIn("matecc.desktop", keys)                # the system's own settings program stays
        self.assertNotIn("gear", keys)                       # our own settings button is gone

    def test_porchlight_has_its_own_icon(self):
        def tile(there):
            me = mock.Mock()
            me.dock.tray.named.return_value, me.dock.tray.items = [], {}
            me.dock.shows.side_effect = lambda name: name == "Porchlight"
            with mock.patch.object(tiles.GLib, "find_program_in_path", lambda _p: "/usr/bin/porchlight"), \
                    mock.patch.object(tiles.Gtk.IconTheme, "get_default", lambda: mock.Mock(has_icon=lambda _n: there)):
                return tiles.Tiles.tray(me, icons.GLYPHS)[0]
        self.assertEqual((tile(True).glyph, tile(True).icon.get_names()[0]), (None, "org.altbryson.Porchlight"))
        self.assertEqual((tile(False).glyph, tile(False).icon), (icons.GLYPHS["porchlight"], None))

    def test_the_trash_opens_once(self):
        def window(group, name):
            return mock.Mock(get_class_group_name=lambda: group, get_name=lambda: name)
        trash, others = window("Caja", "Trash"), [window("Caja", "Documents"), window("Firefox", "Trash"), window(None, None)]
        me = mock.Mock()
        with mock.patch.object(tiles, "trash_title", lambda: "Trash"), mock.patch.object(tiles, "start_program") as start:
            me.dock.apps.screen.get_windows.return_value = others
            tiles.Tiles.open_trash(me, 5)
            start.assert_called_once_with("caja trash:///")
            me.dock.apps.screen.get_windows.return_value = [*others, trash]
            tiles.Tiles.open_trash(me, 6)
            start.assert_called_once()                       # no second window
        trash.activate.assert_called_once_with(6)
        self.assertFalse(any(w.activate.called for w in others))

    def test_phone_numbers(self):
        for number in ("+15551234567", "15551234567", "5551234567"):
            self.assertEqual(status.pretty(number), "(555) 123-4567")
        self.assertEqual([status.pretty(n) for n in ("+442071234567", "")], ["+442071234567", ""])

    @staticmethod
    def off_edge(simcard, on_face, in_picture):
        """How far beside the card's edge a printed line along it would be, at the height of that point."""
        (x, y), (px, py) = on_face, in_picture
        ax, ay = simcard.on_card(x, y)
        bx, by = simcard.VANISH
        return ax + (bx - ax) * (py - ay) / (by - ay) - px

    def test_the_sim_card_says_whose_it_is(self):
        self.assertEqual(status.card(mock.Mock(carrier="Any & Co", number="(555) 123-4567")), "Any & Co (555) 123-4567")
        self.assertEqual(status.card(mock.Mock(carrier="", number="")), "SIM card")
        self.assertEqual([simcard.colors(c)[1] for c in ("T-Mobile", "Verizon Wireless", "AT&T", "Tello")],
                         ["#e20074", "#e0101a", "#1aa3e8", simcard.PLAIN[1]])
        with open(os.path.join(os.path.dirname(__file__), "../../desktop/icons/Hingeboard/scalable/sim-card.svg")) as f:
            drawn = simcard.drawing(f.read(), "T-Mobile", "LTE", 59)
        self.assertEqual((drawn.count("<path d=\"M"), drawn.count('opacity="0.28"')), (8, 1), "2 of the card, its chip's 1, 4 bars, LTE")
        edges = {(0, 30): (60.3, 40.7), (0, 260): (27.9, 170.3), (208, 260): (228.1, 170.3), (19, 282): (43.2, 186), (19, 0): (74.2, 34)}
        for on_face, in_picture in edges.items():                   # points of the card's outline in the picture
            self.assertAlmostEqual(self.off_edge(simcard, on_face, in_picture), 0, delta=.6)
        self.assertIsNone(simcard.drawing("<svg></svg>", "T-Mobile", "LTE", 59), "another icon theme: the plain card")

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
