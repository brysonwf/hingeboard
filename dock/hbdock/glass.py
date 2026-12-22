# SPDX-License-Identifier: GPL-2.0-or-later
"""The bar as a sheet of glass: the wallpaper behind it, blurred, with a tint, a sheen and a bright rim.

MATE's window manager cannot blur what is behind a window, so the dock blurs the wallpaper itself: once, not per frame.
"""
import math

import cairo
from gi.repository import Gdk, GdkPixbuf, Gio, GLib

TINTS = {"Glass": (1, 1, 1, .16), "Purple": (.5, .42, .95, .5), "Blue": (.25, .5, .98, .5), "Dark": (.06, .06, .1, .62)}
SCHEMA, KEY = "org.mate.background", "picture-filename"
SOFT = 22                                     # px: how far the blur reaches


class Glass:
    def __init__(self, changed):
        self.changed, self.back, self.at, self.settings = changed, None, None, None
        source = Gio.SettingsSchemaSource.get_default()
        if source and source.lookup(SCHEMA, True):
            self.settings = Gio.Settings.new(SCHEMA)
            self.settings.connect("changed::" + KEY, lambda *_: self.load())

    def place(self, *at):
        if at != self.at:
            self.at = at
            self.load()

    def load(self):
        """Cut the wallpaper's part behind the dock out, and blur it by shrinking and stretching it twice."""
        self.back, (left, top, width, height) = None, self.at
        path = self.settings and self.settings.get_string(KEY)
        screen = Gdk.Screen.get_default()
        wide, high = screen.get_width(), screen.get_height()
        try:
            picture = GdkPixbuf.Pixbuf.new_from_file(path) if path else None
        except GLib.Error:
            picture = None
        if picture:
            zoom = max(wide / picture.get_width(), high / picture.get_height())       # like the "zoom" wallpaper
            part = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, width, height)
            part.fill(0)
            x, y = (wide - picture.get_width() * zoom) / 2 - left, (high - picture.get_height() * zoom) / 2 - top
            soft = GdkPixbuf.InterpType.BILINEAR
            picture.scale(part, 0, 0, width, height, x, y, zoom, zoom, soft)
            for _ in range(2):
                part = part.scale_simple(max(2, width // SOFT), max(2, height // SOFT), GdkPixbuf.InterpType.HYPER)
                part = part.scale_simple(width, height, soft)
            self.back = Gdk.cairo_surface_create_from_pixbuf(part, 1, None)
        self.changed()

    def paint(self, cr, shape, top, tall, tint):
        """shape(inset) makes the bar's outline."""
        shape(0)
        if self.back:
            cr.set_source_surface(self.back, 0, 0)
            cr.fill_preserve()
        r, g, b, a = TINTS.get(tint, TINTS["Glass"])
        cr.set_source_rgba(r, g, b, a if self.back else max(a, .45))
        cr.fill_preserve()
        sheen = cairo.LinearGradient(0, top, 0, top + tall)
        for at, alpha in ((0, .34), (.42, .1), (.5, .02), (.85, .02), (1, .14)):
            sheen.add_color_stop_rgba(at, 1, 1, 1, alpha)
        cr.set_source(sheen)
        cr.fill()
        rim = cairo.LinearGradient(0, top, 0, top + tall)
        for at, alpha in ((0, .85), (.35, .28), (.7, .2), (1, .5)):
            rim.add_color_stop_rgba(at, 1, 1, 1, alpha)
        shape(.75)
        cr.set_source(rim)
        cr.set_line_width(1.5)
        cr.stroke()
        shape(-.5)
        cr.set_source_rgba(0, 0, 0, .28)
        cr.set_line_width(1)
        cr.stroke()


def rounded(cr, x, y, w, h, r):
    cr.new_path()                             # text leaves a point behind, and a line would be drawn from it
    for cx, cy, a in ((x + w - r, y + r, -1), (x + w - r, y + h - r, 0), (x + r, y + h - r, 1), (x + r, y + r, 2)):
        cr.arc(cx, cy, r, a * math.pi / 2, (a + 1) * math.pi / 2)
    cr.close_path()
