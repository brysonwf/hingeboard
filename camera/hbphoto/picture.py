# SPDX-License-Identifier: GPL-2.0-or-later
"""The live picture on the Camera app's screen."""
import math
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, Graphene, Gtk  # noqa: E402

from .focus import on_picture, shown  # noqa: E402


class Picture(Gtk.Widget):
    """The live picture, whole and upright; the front one as a mirror. Also the ring where a finger asked for the focus."""

    def __init__(self):
        super().__init__(hexpand=True, vexpand=True, overflow=Gtk.Overflow.HIDDEN)
        self.paintable, self.turn, self.mirror, self.ring, self.dim, self.times = None, 0, False, None, 0, 1

    def set(self, paintable, turn, mirror):
        self.paintable, self.turn, self.mirror = paintable, turn, mirror
        paintable.connect("invalidate-contents", lambda _p: self.queue_draw())

    def blink(self):
        self.dim = time.monotonic()
        self.add_tick_callback(lambda *_a: self.queue_draw() or time.monotonic() - self.dim < .3)

    def ratio(self):
        return self.paintable.get_intrinsic_aspect_ratio() or 4 / 3

    def spot(self, x, y):
        """The part of the picture under a finger, or None."""
        size = self.get_width(), self.get_height()
        return self.paintable and on_picture(x, y, *size, self.ratio(), self.turn, self.mirror)

    def focus_ring(self, x, y):
        self.ring = x, y, time.monotonic()
        self.add_tick_callback(lambda *_a: self.queue_draw() or time.monotonic() - self.ring[2] < 1.2)

    def do_snapshot(self, snapshot):
        w, h = self.get_width(), self.get_height()
        if self.paintable:
            pw, ph = shown(w, h, self.ratio(), self.turn)
            snapshot.save()
            snapshot.translate(Graphene.Point().init(w / 2, h / 2))
            snapshot.scale(-1 if self.mirror else 1, 1)
            snapshot.rotate(self.turn)
            snapshot.translate(Graphene.Point().init(-pw / 2, -ph / 2))
            snapshot.push_clip(Graphene.Rect().init(0, 0, pw, ph))
            if self.times > 1:                                              # the middle part, as large as the whole
                snapshot.translate(Graphene.Point().init(pw / 2, ph / 2))
                snapshot.scale(self.times, self.times)
                snapshot.translate(Graphene.Point().init(-pw / 2, -ph / 2))
            self.paintable.snapshot(snapshot, pw, ph)
            snapshot.pop()
            snapshot.restore()
        age = time.monotonic() - self.dim
        whole = Graphene.Rect().init(0, 0, w, h)
        if age < .3:
            black = Gdk.RGBA()
            black.parse(f"rgba(0,0,0,{max(0, .8 - age * 2.7):.2f})")
            snapshot.append_color(black, whole)
        if self.ring and time.monotonic() - self.ring[2] < 1.2:
            x, y, since = self.ring
            old = time.monotonic() - since
            cr = snapshot.append_cairo(whole)
            cr.set_source_rgba(1, 1, 1, min(1, (1.2 - old) * 3))
            cr.set_line_width(2.5)
            cr.arc(x, y, 34 + 14 * max(0, 1 - old * 5), 0, 2 * math.pi)
            cr.stroke()
            cr.arc(x, y, 2.5, 0, 2 * math.pi)
            cr.fill()
