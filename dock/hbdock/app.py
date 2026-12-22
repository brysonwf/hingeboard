# SPDX-License-Identifier: GPL-2.0-or-later
"""Puts the parts together, and answers `hingeboard-dock --menu`."""
import signal

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from . import layout, menus, notices, panels  # noqa: E402
from .apps import Apps  # noqa: E402
from .bluetooth import Bluetooth  # noqa: E402
from .status import Status  # noqa: E402
from .tiles import Tiles, ours  # noqa: E402
from .tray import Tray  # noqa: E402
from .window import DockWindow  # noqa: E402


class Dock:
    def __init__(self):
        self.waiting = self.ready = False
        panels.style()
        self.status, self.tray = Status(self.changed), Tray(self.changed)
        self.blue, self.notices = Bluetooth(self.changed), notices.Notices(self.changed)
        self.notice_list, self.calendar = notices.NoticeList(self.notices), notices.Calendar()
        self.apps = Apps(self.changed, ours)
        self.settings = self.apps.settings
        layout.SIZE, layout.ZOOM = self.settings["size"], self.settings["zoom"]
        self.tiles, self.window = Tiles(self), DockWindow(self)
        self.start, self.volume, self.note = panels.Start(self.apps), panels.Volume(self.status), panels.Note()
        Gio.AppInfoMonitor.get().connect("changed", lambda *_: self.start.fill())
        self.ready = True
        self.window.update(self.tiles.all())
        self.window.show()
        self.window.reserve()
        self.window._place()
        self.window.animate()                 # away at once if it hides itself
        GLib.timeout_add_seconds(5, lambda: self.changed() or True)          # the clock, new messages

    @property
    def screen_width(self):
        return self.window.get_screen().get_width()

    def shows(self, name):
        return name not in self.settings["hidden"]

    def set(self, **values):
        """A change from the dock's own settings menu."""
        self.settings.update(values)
        layout.SIZE, layout.ZOOM = self.settings["size"], self.settings["zoom"]
        self.apps.save()
        self.window.put()
        self.window.animate()
        self.changed()

    def changed(self):
        """Many signals come together: draw once."""
        if self.ready and not self.waiting:
            self.waiting = True
            GLib.timeout_add(30, self._update)

    def _update(self):
        self.waiting = False
        self.window.update(self.tiles.all())
        return False

    def above(self, key):
        return self.window.middle(key), self.window.top + self.window.height - self.window.tall - 4

    def open_start(self, event=None):
        self.start.toggle(*self.above("start"), event.time if event else 0)

    def open_volume(self, event):
        self.volume.update()
        self.volume.toggle(*self.above("sound"), event.time)

    def open_notices(self, event):
        self.notice_list.toggle(*self.above("notices"), event.time)

    def open_calendar(self, event):
        self.calendar.toggle(*self.above("clock"), event.time)

    def open_bluetooth(self, event):
        self.blue_menu = menus.bluetooth_menu(self.blue)     # kept: a menu nobody holds goes away
        self.blue_menu.popup_at_pointer(event)

    def open_network(self, event):
        s = self.status
        self.note.say(f"Wi-Fi: {s.ssid or 'off'}\nPhone: {s.cell or 'no signal'}")
        self.note.toggle(*self.above("network"), event.time)


def main(argv):
    app = Gtk.Application(application_id="org.hingeboard.Dock", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    holder = {}

    def command(application, line):
        if "dock" not in holder:
            application.hold()
            holder["dock"] = Dock()
        elif "--menu" in line.get_arguments():
            holder["dock"].open_start()
        return 0
    app.connect("command-line", command)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, app.quit)
    app.connect("shutdown", lambda _a: "dock" in holder and holder["dock"].notices.stop())
    return app.run(argv)
