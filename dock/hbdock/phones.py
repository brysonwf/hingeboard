# SPDX-License-Identifier: GPL-2.0-or-later
"""The desktop holds phone apps like widgets. Each has one phone layout and knows nothing of this: from outside, by its
window class, it gets a phone's size, no title bar and a place of its own, which is remembered where the owner moves it.
A click on its icon in the dock shows it, and hides it when it is in front already."""
import json
import os

import gi

gi.require_version("Wnck", "3.0")
from gi.repository import Gdk, GLib, Wnck  # noqa: E402
from Xlib import display, error  # noqa: E402

from hbstart import sizes  # noqa: E402

PLACES = os.path.join(GLib.get_user_config_dir(), "hingeboard", "places.json")
# window class -> (its tile in the dock, its program, its .desktop file)
PHONES = {"doorman-window": ("doorman", "doorman-window", "doorman.desktop"),
          "org.altbryson.porchlight": ("porchlight", "porchlight", "org.altbryson.Porchlight.desktop")}
WRAPPERS = "/usr/lib/hingeboard/phone"      # start them at the monitor's scale (session/phone/phone-app)
FUNCTIONS, DECORATIONS, MOVE, MINIMIZE, CLOSE = 1, 2, 4, 8, 32         # _MOTIF_WM_HINTS
TRIES, QUIET = 5, 3 * GLib.USEC_PER_SEC     # after the screen changed its size, windows jump: that is not the owner


def installed(program):
    """The app itself, not only our wrapper of the same name."""
    return any(os.access(os.path.join(d, program), os.X_OK) for d in os.environ.get("PATH", "").split(":")
               if d and os.path.realpath(d) != os.path.realpath(WRAPPERS))


def scale_of(pid):
    """At which scale this program draws: it was told when it started."""
    try:
        with open(f"/proc/{pid}/environ", "rb") as f:
            told = dict(v.split(b"=", 1) for v in f.read().split(b"\0") if b"=" in v)
        return max(1, int(told.get(b"GDK_SCALE", b"1")))
    except (OSError, ValueError):
        return 1


def home(index, size, screen, bottom):
    """Where the owner has not put it yet: side by side from the right edge, standing on the dock."""
    gap = sizes.GAP
    return max(0, screen[0] - (index + 1) * (size[0] + gap)), max(0, bottom - size[1] - gap)


def inside(place, size, screen, bottom):
    """All of it on the screen: the monitor may be a smaller one than last time."""
    return (int(max(0, min(place[0], screen[0] - size[0]))), int(max(0, min(place[1], bottom - size[1]))))


class Phones:
    def __init__(self, dock):
        self.dock, self.held, self.saving, self.x = dock, {}, {}, display.Display()
        self.hints, self.changed = self.x.intern_atom("_MOTIF_WM_HINTS"), 0
        try:
            with open(PLACES, encoding="utf-8") as f:
                found = json.load(f)
            self.places = {k: v for k, v in found.items() if len(v) == 2 and all(isinstance(n, int) for n in v)}
        except (OSError, ValueError, AttributeError, TypeError):
            self.places = {}
        self.wnck = dock.apps.screen
        self.wnck.connect("window-opened", lambda _s, w: self.hold(w))
        self.wnck.connect("window-closed", lambda _s, w: self.held.pop(w.get_xid(), None))
        Gdk.Screen.get_default().connect("size-changed", lambda *_: self._screen_changed())

    def key(self, window):
        return PHONES.get((window.get_class_group_name() or "").lower(), (None,))[0]

    def find(self, key):
        return next((w for w in self.wnck.get_windows() if self.key(w) == key
                     and w.get_window_type() == Wnck.WindowType.NORMAL), None)

    def start(self):
        """Once the dock stands: what was open before it."""
        for window in self.wnck.get_windows():
            self.hold(window)

    # -- from the dock ----------------------------------------------------------------------------------------------------

    def click(self, key, stamp):
        """Not there: start it. In front: away. Behind others or hidden: back, where it was."""
        window = self.find(key)
        if window is None:
            program = next(p for k, p, _d in PHONES.values() if k == key)
            GLib.spawn_command_line_async(program)
        elif window.is_active() and not window.is_minimized():
            window.minimize()
        else:
            window.activate(stamp)

    def open(self, app_id, stamp):
        """From Start: always shown. False: not a phone app."""
        key = next((k for k, _p, d in PHONES.values() if d == app_id), None)
        window = key and self.find(key)
        if window:
            window.activate(stamp)
        elif key:
            self.click(key, stamp)
        return bool(key)

    # -- its size and place -----------------------------------------------------------------------------------------------

    def hold(self, window):
        key = self.key(window)
        if not key or window.get_window_type() != Wnck.WindowType.NORMAL or window.get_transient():
            return
        xid = window.get_xid()
        window.set_skip_tasklist(True)
        if xid not in self.held:
            window.connect("geometry-changed", self._moved)
        self.held[xid] = False                              # not settled yet
        self._bare(xid)
        self._fit(window, key, TRIES, None)
        GLib.timeout_add(250, lambda: self._bare(xid))      # GTK writes its own once more when the window is shown

    def _bare(self, xid):
        """No title bar and no edges to pull."""
        hint = [FUNCTIONS | DECORATIONS, MOVE | MINIMIZE | CLOSE, 0, 0, 0]
        ignore = error.CatchError(error.BadWindow)          # closed meanwhile
        self.x.create_resource_object("window", xid).change_property(self.hints, self.hints, 32, hint, onerror=ignore)
        self.x.sync()
        return False

    def wanted(self, window, key):
        screen, bottom = (self.wnck.get_width(), self.wnck.get_height()), self.dock.above(key)[1]
        scale = scale_of(window.get_pid())
        size = (sizes.WIDE * scale, min(sizes.TALL * scale, bottom - sizes.GAP))
        index = [k for k, _p, _d in PHONES.values()].index(key)
        place = self.places.get(key) or home(index, size, screen, bottom)
        return (*inside(place, size, screen, bottom), *size)

    def _fit(self, window, key, tries, ask):
        """The window manager counts a window's own shadow and edges in different ways: ask, look, ask by the difference."""
        if self.held.get(window.get_xid()) is None:
            return False
        want, have = self.wanted(window, key), tuple(window.get_geometry())
        if window.is_maximized():
            window.unmaximize()
        if have == want or not tries:
            GLib.timeout_add(300, self._settled, window)
            return False
        ask = tuple(a + w - h for a, w, h in zip(ask, want, have)) if ask else want
        mask = Wnck.WindowMoveResizeMask
        window.set_geometry(Wnck.WindowGravity.STATIC, mask.X | mask.Y | mask.WIDTH | mask.HEIGHT, *map(int, ask))
        GLib.timeout_add(200, self._fit, window, key, tries - 1, ask)
        return False

    def _settled(self, window):
        if window.get_xid() in self.held:
            self.held[window.get_xid()] = tuple(window.get_geometry())[:2]
        return False

    def _moved(self, window):
        """By the owner's hand, once it stands: remember. Its size stays."""
        xid = window.get_xid()
        if self.held.get(xid):
            if xid in self.saving:
                GLib.source_remove(self.saving.pop(xid))
            self.saving[xid] = GLib.timeout_add(700, self._remember, window, xid)

    def _remember(self, window, xid):
        self.saving.pop(xid, None)
        if not self.held.get(xid) or window.is_minimized() or GLib.get_monotonic_time() - self.changed < QUIET:
            return False
        key, (x, y, wide, tall) = self.key(window), window.get_geometry()
        size = self.wanted(window, key)[2:]
        if window.is_maximized() or (wide, tall) != size:
            self.hold(window)
        elif self.held[xid] != (x, y):
            self.held[xid], self.places[key] = (x, y), [x, y]
            os.makedirs(os.path.dirname(PLACES), exist_ok=True)
            with open(PLACES + ".new", "w", encoding="utf-8") as f:
                json.dump(self.places, f)
            os.replace(PLACES + ".new", PLACES)
        return False

    def _screen_changed(self):
        """Another monitor, or it was away for a moment: everyone back to their place when it has calmed down."""
        self.changed = now = GLib.get_monotonic_time()
        for source in self.saving.values():
            GLib.source_remove(source)
        self.saving = {}
        GLib.timeout_add(2500, lambda: self.changed == now and self.start())
