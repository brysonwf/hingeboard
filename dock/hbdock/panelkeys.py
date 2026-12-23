# SPDX-License-Identifier: GPL-2.0-or-later
"""Super alone, and Alt+F2: what MATE's own panel and its menu do with these keys.

A shortcut on Super would also take Super+D, Super+E and the others, so a tap is what counts: Super down and up again
with no other key or button in between. Alt+F2 comes from the window manager, as a message for the panel.
"""
from gi.repository import GLib
from Xlib import XK, X, display
from Xlib.ext import xinput

KEYS = xinput.RawKeyPress, xinput.RawKeyRelease


class Tap:
    """Finds a tap on one of `keys` in the stream of keys and buttons."""

    def __init__(self, keys):
        self.keys, self.alone = keys, None

    def feed(self, down, key):
        """True: this ends a tap. key: None for a mouse button."""
        if down:
            if key in self.keys:
                self.alone = key if self.alone in (None, key) else 0
            elif self.alone is not None:      # with Super held down
                self.alone = 0
            return False
        done = key is not None and key == self.alone
        if key in self.keys:
            self.alone = None
        return done


class PanelKeys:
    def __init__(self, start):
        self.start, self.display = start, display.Display()
        d, root = self.display, self.display.screen().root
        self.kind, self.run = d.intern_atom("_MATE_PANEL_ACTION"), d.intern_atom("_MATE_PANEL_ACTION_RUN_DIALOG")
        self.tap = Tap([d.keysym_to_keycode(k) for k in (XK.XK_Super_L, XK.XK_Super_R)])
        root.change_attributes(event_mask=X.StructureNotifyMask)
        d.xinput_query_version()
        root.xinput_select_events([(xinput.AllMasterDevices, xinput.RawKeyPressMask | xinput.RawKeyReleaseMask
                                    | xinput.RawButtonPressMask)])
        d.flush()
        GLib.io_add_watch(d.fileno(), GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN, self._read)

    def _read(self, *_):
        while self.display.pending_events():
            event = self.display.next_event()
            if event.type == X.ClientMessage:
                if event.client_type == self.kind and event.data[1][0] == self.run:
                    self.start()
            elif event.type == self.display.extension_event.GenericEvent:
                self._raw(event.evtype, event.data)
        return True

    def _raw(self, kind, data):
        # the start of a raw event: device (2 bytes), time (4), key or button (4)
        key = int.from_bytes(data[6:10], "little") if isinstance(data, (bytes, bytearray)) else data["detail"]
        if self.tap.feed(kind != xinput.RawKeyRelease, key if kind in KEYS else None):
            self.start()
