# SPDX-License-Identifier: GPL-2.0-or-later
"""Start as OpenDuo's own app menu (hingeboard-start, a program of its own: OpenDuo's menu is GTK 4, the dock GTK 3).
Without OpenDuo, or if its menu does not come up, Start is the dock's own (panels.Start)."""
import os

from gi.repository import Gdk, Gio, GLib

from hbstart import sizes

NAME, PATH = "org.hingeboard.Start", "/org/hingeboard/Start"


class OpenDuo:
    def __init__(self, changed):
        self.changed, self.there, self.open, self.process = changed, False, False, None
        self.bus, self.scale = Gio.bus_get_sync(Gio.BusType.SESSION), 0
        self.actions = Gio.DBusActionGroup.get(self.bus, NAME, PATH)
        self.actions.connect("action-state-changed", self._state)
        Gio.bus_watch_name_on_connection(self.bus, NAME, Gio.BusNameWatcherFlags.NONE, self._came, self._went)
        Gdk.Screen.get_default().connect("size-changed", lambda *_: GLib.timeout_add(2500, self.run))
        self.run()

    def run(self):
        """At this monitor's scale; again when that is another one."""
        scale = sizes.scale(Gdk.Screen.get_default().get_height())
        if not sizes.openduo() or scale == self.scale:
            return False
        if self.process:
            self.process.force_exit()
        self.scale, start = scale, Gio.SubprocessLauncher.new(Gio.SubprocessFlags.NONE)
        start.setenv("GDK_SCALE", str(scale), True)
        try:
            self.process = start.spawnv([os.environ.get("HINGEBOARD_START", "/usr/bin/hingeboard-start")])
        except GLib.Error as e:
            print("start:", e.message, flush=True)
        return False

    def _came(self, *_):
        self.there = True
        self.actions.list_actions()                         # from now on it tells its state

    def _went(self, *_):
        self.there = False
        self._opened(False)

    def _state(self, _group, name, value):
        if name == "open":
            self._opened(value.get_boolean())

    def _opened(self, is_open):
        if is_open != self.open:
            self.open = is_open
            self.changed()

    def toggle(self, x, bottom, stamp):
        self.actions.activate_action("toggle", GLib.Variant("(iiu)", (int(x), int(bottom), stamp)))

    def stop(self):
        if self.process:
            self.process.force_exit()
