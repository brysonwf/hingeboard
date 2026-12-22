# SPDX-License-Identifier: GPL-2.0-or-later
"""What plays (MPRIS, which music and video programs and browsers speak): its title, and back, pause, next."""
from gi.repository import Gio, GLib

NAME, PATH = "org.mpris.MediaPlayer2.", "/org/mpris/MediaPlayer2"
PLAYER, PROPS = "org.mpris.MediaPlayer2.Player", "org.freedesktop.DBus.Properties"


def describe(values):
    """(title, who, playing) from a player's properties."""
    meta = values.get("Metadata") or {}
    who = meta.get("xesam:artist") or []
    who = who if isinstance(who, str) else ", ".join(who)
    return meta.get("xesam:title") or "", who, values.get("PlaybackStatus") == "Playing"


class Media:
    def __init__(self):
        self.players = {}                                   # bus name: (title, who, playing)
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        except GLib.Error:
            self.bus = None

    def look(self, done):
        """Ask every player; done() after each answer."""
        def listed(bus, result):
            try:
                names = [n for n in bus.call_finish(result).unpack()[0] if n.startswith(NAME)]
            except GLib.Error:
                names = []
            self.players = {n: p for n, p in self.players.items() if n in names}
            for name in names:
                self._call(name, PROPS, "GetAll", GLib.Variant("(s)", (PLAYER,)), lambda b, r, n=name: got(b, r, n))
            done()

        def got(bus, result, name):
            try:
                self.players[name] = describe(bus.call_finish(result).unpack()[0])
            except GLib.Error:
                self.players.pop(name, None)
            done()
        if self.bus:
            self.bus.call("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "ListNames", None, None,
                          Gio.DBusCallFlags.NONE, 2000, None, listed)

    def _call(self, name, interface, method, values=None, done=None):
        self.bus.call(name, PATH, interface, method, values, None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None, done)

    @property
    def now(self):
        """(bus name, title, who, playing): the one that plays, else one that has something to play."""
        known = [(n, *p) for n, p in sorted(self.players.items()) if p[0]]
        return next((p for p in known if p[3]), known[0] if known else None)

    def press(self, what):
        """Previous, PlayPause or Next."""
        if self.now:
            self._call(self.now[0], PLAYER, what)
