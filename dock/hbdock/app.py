# SPDX-License-Identifier: GPL-2.0-or-later
"""Puts the parts together, and answers `hingeboard-dock --menu`."""
import signal

from gi.repository import GdkX11, Gio, GLib, Gtk

from . import drops, layout, menus, notices, panelkeys, panels, scenes
from .apps import Apps
from .bluetooth import Bluetooth
from .openduo import OpenDuo
from .phones import Phones
from .quick import Quick
from .status import Status, card
from .tiles import Tiles, ours
from .overview import Overview
from .tray import Tray
from .window import DockWindow

SIM = "hingeboard-sim"
ASKS = Gio.DBusNodeInfo.new_for_xml("""<node><interface name="org.hingeboard.Dock.Start">
<method name="pin"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
<method name="open"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
</interface></node>""").interfaces[0]


class Dock:
    def __init__(self):
        self.waiting = self.ready = False
        panels.style()
        self.status, self.tray = Status(self.changed), Tray(self.changed)
        self.blue, self.notices = Bluetooth(self.changed), notices.Notices(self.changed)
        self.notice_list = notices.NoticeList(self.notices)
        self.apps = Apps(self.changed, ours)
        self.settings = self.apps.settings
        layout.ZOOM = self.settings["zoom"]
        layout.resize(self.settings["size"])
        self.phones = Phones(self)
        self.tiles, self.window = Tiles(self), DockWindow(self)
        self.start, self.quick = panels.Start(self.apps), Quick(self)
        Gio.AppInfoMonitor.get().connect("changed", lambda *_: self.start.fill())
        self.overview = Overview(self)
        self.drops, self.scenes = drops.Drops(self.window), scenes.Scenes(self)
        self.cards = [self.start, self.quick, self.notice_list]
        for card in self.cards:
            card.connect("hide", lambda _c: self.window.settle())
            card.connect("hide", lambda _c: self.window.animate())
            card.connect("show", lambda _c: self.window.animate())          # opened by a key: the dock comes up under it
        self.openduo = OpenDuo(self._start_changed)
        self.keys = panelkeys.PanelKeys(self.open_start)
        self.ready = True
        self.window.show()
        self.update()
        self.window.reserve()
        self.window._place()
        self.window.animate()                 # away at once if it hides itself
        self.phones.start()
        GLib.timeout_add_seconds(5, lambda: self.changed() or True)          # the clock, new messages

    @property
    def screen_width(self):
        return self.window.get_screen().get_width()

    def card_open(self):
        """A pop-up stands on the dock: it must not slide away under it."""
        return self.openduo.open or any(c.get_visible() for c in self.cards)

    def _start_changed(self):
        if self.ready:
            if not self.openduo.open:
                self.window.settle()
            self.window.animate()

    def asked(self, _bus, _sender, _path, _interface, method, given, call):
        """By OpenDuo's menu: keep a program in the dock or not; open a phone app in its place (False: not one)."""
        (app_id,), done = given.unpack(), True
        if method == "pin":
            self.apps.pin(app_id, app_id not in self.apps.pins)
        else:
            done = self.phones.open(app_id, Gtk.get_current_event_time() or self.stamp())
        call.return_value(GLib.Variant("(b)", (done,)))

    def stamp(self):
        """The X server's own time: the window manager refuses to raise a window for an old click."""
        return GdkX11.x11_get_server_time(self.window.get_window())

    def shows(self, name):
        return name not in self.settings["hidden"]

    def set(self, **values):
        """A change from the dock's own settings menu."""
        self.settings.update(values)
        layout.ZOOM = self.settings["zoom"]
        layout.resize(self.settings["size"])
        self.apps.save()
        self.apps.refresh()
        self.window.put()
        self.window.animate()
        self.changed()

    def changed(self):
        """Many signals come together: draw once."""
        if self.ready and not self.waiting:
            self.waiting = True
            GLib.timeout_add(30, self.update)

    def update(self):
        self.waiting = False
        tiles = self.tiles.all()
        tiles = self.tiles.all() if self.window.fit(tiles) else tiles
        self.window.update(tiles, [])
        return False

    def above(self, key):
        return self.window.middle(key), self.window.top + self.window.height - self.window.tall - 4

    def open_start(self, event=None):
        start = self.openduo if self.openduo.there else self.start
        start.toggle(*self.above("start"), event.time if event else self.stamp())

    def open_quick(self, key):
        return lambda event: self.quick.toggle(key, *self.above(key), event.time)

    def open_notices(self, event):
        self.notice_list.toggle(*self.above("notices"), event.time)

    def open_bluetooth(self, event):
        self._pop(menus.bluetooth_menu(self.blue), event)

    def open_wifi(self, event):
        s = self.status
        state = f"{s.ssid}, {s.signal}%" if s.ssid else "Not connected"
        self._pop(menus.radio_menu([state], "Wi-Fi Settings...", "wifi"), event)

    def open_mobile(self, event):
        s = self.status
        about = [("About This SIM Card...", SIM)] if s.sim and GLib.find_program_in_path(SIM) else []
        lines = [card(s) if s.sim else "No SIM card", s.cell or "No service"]
        self._pop(menus.radio_menu(lines, "SIM Settings...", "sim", about), event)

    def show_windows(self, app=None):
        for card in self.cards:
            card.put_away()
        self.overview.toggle(app)

    def _pop(self, menu, event):
        self.window.stand(menu, event)


def main(argv):
    app = Gtk.Application(application_id="org.hingeboard.Dock", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    holder = {}

    def command(application, line):
        if "dock" not in holder:
            application.hold()
            holder["dock"] = Dock()
            application.get_dbus_connection().register_object("/org/hingeboard/Dock/Start", ASKS, holder["dock"].asked, None, None)
        elif "--menu" in line.get_arguments():
            holder["dock"].open_start()
        return 0
    app.connect("command-line", command)
    # `gapplication action org.hingeboard.Dock menu` (windows, app-windows): at once, without starting Python for it
    for name, act in (("menu", lambda d: d.open_start()), ("windows", lambda d: d.show_windows()),
                      ("app-windows", lambda d: d.show_windows(d.overview.current()))):
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", lambda _a, _p, act=act: "dock" in holder and act(holder["dock"]))
        app.add_action(action)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, app.quit)
    app.connect("shutdown", lambda _a: "dock" in holder and (holder["dock"].notices.stop(), holder["dock"].openduo.stop()))
    return app.run(argv)
