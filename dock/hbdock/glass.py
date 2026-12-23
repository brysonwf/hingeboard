# SPDX-License-Identifier: GPL-2.0-or-later
"""The bar as frosted glass, as on a Mac: the wallpaper behind it, blurred, an even tint and a hairline rim.

MATE's window manager cannot blur what is behind a window, so the dock blurs the wallpaper itself: once, not per frame.
"""
import math

import cairo
from gi.repository import Gdk, GdkPixbuf, Gio, GLib

TINTS = {"Glass": (1, 1, 1, .24), "Purple": (.45, .38, .85, .45), "Blue": (.25, .48, .92, .45),
         "Dark": (.1, .1, .13, .55)}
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
            self.back = blurred(part, SOFT)
        self.changed()

    def paint(self, cr, shape, top, tall, tint):
        """shape(inset) makes the bar's outline."""
        shape(0)
        if self.back:
            cr.set_source_surface(self.back, 0, 0)
            cr.fill_preserve()
        r, g, b, a = TINTS.get(tint, TINTS["Glass"])
        cr.set_source_rgba(r, g, b, a if self.back else max(a, .45))
        cr.fill()
        rim = cairo.LinearGradient(0, top, 0, top + tall)
        rim.add_color_stop_rgba(0, 1, 1, 1, .42)
        rim.add_color_stop_rgba(1, 1, 1, 1, .2)
        shape(.5)
        cr.set_source(rim)
        cr.set_line_width(1)
        cr.stroke()
        shape(-.5)
        cr.set_source_rgba(0, 0, 0, .3)
        cr.set_line_width(1)
        cr.stroke()


def blurred(picture, reach):
    """By shrinking and stretching it twice."""
    wide, high = picture.get_width(), picture.get_height()
    for _ in range(2):
        picture = picture.scale_simple(max(2, wide // reach), max(2, high // reach), GdkPixbuf.InterpType.HYPER)
        picture = picture.scale_simple(wide, high, GdkPixbuf.InterpType.BILINEAR)
    return Gdk.cairo_surface_create_from_pixbuf(picture, 1, None)


def rounded(cr, x, y, w, h, r):
    cr.new_path()                             # text leaves a point behind, and a line would be drawn from it
    for cx, cy, a in ((x + w - r, y + r, -1), (x + w - r, y + h - r, 0), (x + r, y + h - r, 1), (x + r, y + r, 2)):
        cr.arc(cx, cy, r, a * math.pi / 2, (a + 1) * math.pi / 2)
    cr.close_path()
