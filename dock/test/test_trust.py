# SPDX-License-Identifier: GPL-2.0-or-later
"""What must not go wrong again: merged programs, shared pictures, lost pins, notices counted twice. Needs a display."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    from hbdock import apps, icons, notices, tray, window
    from gi.repository import GdkPixbuf, GLib, Gtk
    if not Gtk.init_check()[0]:
        raise ImportError("no display")
except (ImportError, ValueError) as e:
    raise unittest.SkipTest(str(e)) from e


def picture(color):
    p = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 16, 16)
    p.fill(color)
    return p


class Trust(unittest.TestCase):
    def test_same_command_other_program(self):
        for shown, home in ((True, "calc.desktop"), (False, "writer.desktop")):
            info = mock.Mock(**{"get_executable.return_value": "libreoffice", "should_show.return_value": shown})
            pinned = {"writer.desktop": mock.Mock(pinned=True, info=info)}
            with mock.patch.object(apps, "by_id", return_value=info):
                self.assertEqual(apps.Apps.pinned_twin(None, "calc.desktop", pinned), home)

    def test_tray_pictures_are_their_own_and_change(self):
        def first(surface):
            return bytes(surface.get_data()[:4])
        red, blue = picture(0xff0000ff), picture(0x0000ffff)
        self.assertNotEqual(first(icons.themed(red, 32, "a")), first(icons.themed(blue, 32, "b")))
        self.assertEqual(first(icons.themed(blue, 32, "a")), first(icons.themed(blue, 32, "b")))

    def test_pins_are_never_half_written(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(apps, "CONFIG", d + "/dock.json"), \
                mock.patch.object(apps.pins, "SHARED", d + "/shared.json"):
            a = mock.Mock(pins=["a.desktop"], settings={"size": 56})
            apps.Apps.save(a)
            a.settings = {"size": object()}
            self.assertRaises(TypeError, apps.Apps.save, a)
            with open(d + "/dock.json") as f:
                self.assertEqual(json.load(f), {"pinned": ["a.desktop"], "step": 2, "size": 56})

    def test_progress_is_one_notice(self):
        n = notices.Notices.__new__(notices.Notices)
        n.past, n.unseen = [], 0
        for program, replaces, title in (
                ("A", 0, "10 %"), ("B", 0, "Hi"), ("A", 7, "50 %"), ("A", 7, "Done"), ("A", 0, "New")):
            n.add({"program": program, "replaces": replaces, "title": title})
        self.assertEqual(([x["title"] for x in n.past], n.unseen), (["New", "Done", "Hi"], 3))

    def test_a_program_that_only_has_a_menu(self):
        item = tray.Item.__new__(tray.Item)
        item.props, item.popup, item.bus = {"ItemIsMenu": True}, mock.Mock(), mock.Mock()
        item.activate("event", "done")
        item.popup.assert_called_once_with("event", "done")
        item.bus.call.assert_not_called()

    def test_a_program_that_cannot_start(self):
        w, app = mock.Mock(), mock.Mock()
        app.launch.side_effect = GLib.Error("no such file")
        with mock.patch.object(window.menus, "tell") as tell:
            window.DockWindow._launch(w, app)
        tell.assert_called_once()


if __name__ == "__main__":
    unittest.main()
