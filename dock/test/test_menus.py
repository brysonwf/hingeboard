# SPDX-License-Identifier: GPL-2.0-or-later
"""The right-click menus: each about its own icon, the dock's settings in none of them. Needs a display (xvfb-run)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    from hbdock import apps, menus, tiles, window
    from gi.repository import Gtk
    if not Gtk.init_check()[0]:
        raise ImportError("no display")
except (ImportError, ValueError) as e:
    raise unittest.SkipTest(str(e)) from e

DOCK = ("Dock Size", "Magnification", "Dock Color", "Desktop Background", "Hide Automatically", "Show in Dock")


def labels(menu):
    return [e.get_label() for e in menu.get_children() if e.get_label()]


def a_window(name, active=False, small=False):
    w = mock.Mock()
    w.get_name.return_value, w.is_active.return_value, w.is_minimized.return_value = name, active, small
    return w


def an_app(*windows, pinned=True):
    info = mock.Mock()
    info.get_executable.return_value = "firefox"
    info.list_actions.return_value = ["new-private-window"]
    info.get_action_name.return_value = "New Private Window"
    app = apps.App("firefox.desktop", info)
    app.windows, app.pinned = list(windows), pinned
    return app


class Menus(unittest.TestCase):
    def setUp(self):
        self.apps = mock.Mock(right={})
        self.dock = mock.Mock(settings={"size": 56, "zoom": 1.7, "color": "Glass", "hidden": [], "hide": False,
                                        "order": [], "scene": 15})

    def test_a_program(self):
        found = labels(menus.app_menu(self.apps, an_app(a_window("One", True), a_window("Two")), mock.Mock(), mock.Mock()))
        self.assertEqual(found, ["One", "Two", "New Window", "New Private Window", "Keep in Dock",
                                 "Show All Windows", "Hide", "Quit"])
        found = labels(menus.app_menu(self.apps, an_app(pinned=False), mock.Mock()))
        self.assertEqual(found, ["Open", "New Private Window", "Keep in Dock"])
        self.assertIn("Show", labels(menus.app_menu(self.apps, an_app(a_window("One", small=True)), mock.Mock())))

    def test_keep_in_dock_is_a_check_mark(self):
        for pinned in (True, False):
            menu = menus.app_menu(self.apps, an_app(pinned=pinned), mock.Mock())
            entry = next(e for e in menu.get_children() if e.get_label() == "Keep in Dock")
            self.assertEqual(entry.get_active(), pinned)
            entry.emit("activate")
            self.apps.pin.assert_called_with("firefox.desktop", not pinned)

    def test_hide_and_quit_do_it(self):
        one = a_window("One")
        menu = menus.app_menu(self.apps, an_app(one), mock.Mock())
        for entry in menu.get_children():
            if entry.get_label() in ("Hide", "Quit"):
                entry.emit("activate")
        one.minimize.assert_called_once()
        one.close.assert_called_once()
        one.activate.assert_not_called()

    def test_a_click_after_hide_brings_all_back(self):
        for small, back in (((True, True), (1, 1)), ((True, False), (0, 1)), ((True,), (1,))):
            windows = [a_window("w", small=s) for s in small]
            apps.Apps.show(mock.Mock(screen=mock.Mock(get_windows_stacked=lambda w=windows: w)), an_app(*windows), 5)
            self.assertEqual(tuple(w.activate.call_count for w in windows), back)

    def test_trash(self):
        full, empty = (menus.trash_menu(f, mock.Mock()).get_children()[-1] for f in (True, False))
        self.assertEqual((full.get_sensitive(), empty.get_sensitive()), (True, False))

    def test_dock_settings_only_on_the_bar_and_start(self):
        self.assertEqual(labels(menus.dock_menu(Gtk.Menu(), self.dock)), list(DOCK))
        start = menus.start_menu(self.dock, mock.Mock())
        self.assertEqual(labels(start), ["Open Start Menu", "Dock Settings"])
        self.assertEqual(labels(start.get_children()[-1].get_submenu()), list(DOCK))

    def test_what_the_window_shows(self):
        w = mock.Mock(dock=self.dock)
        event = mock.Mock()
        window.DockWindow._menu(w, tiles.Tile("in-use", "In use: microphone"), event)
        window.DockWindow._menu(w, tiles.Tile("own", "shows its own", menu=lambda _e: None), event)
        w.stand.assert_not_called()
        window.DockWindow._menu(w, tiles.Tile("x", "X", menu=lambda _e: menus.simple(("Open", mock.Mock()))), event)
        self.assertEqual(labels(w.stand.call_args[0][0]), ["Open"])
        window.DockWindow._menu(w, None, event)
        self.assertEqual(labels(w.stand.call_args[0][0]), list(DOCK))


if __name__ == "__main__":
    unittest.main()
