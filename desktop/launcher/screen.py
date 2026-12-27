#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""The keyboard panel for the launcher's icon (duo.py): Hingeboard's layout (src/layout.rs) with bolder lines, for it is seen small.
  python3 screen.py keys.png          the panel, 1892 x 1344
  python3 screen.py --finish render.png icon.png     the render on the shadow the drive icons have, 512 x 512"""
import math
import sys

import cairo

W, H = 1892, 1344
ROWS = (
    (("esc", .9), *((c, 1.04) for c in "1234567890"), ("-", .85), ("=", .85), ("", 1.6)),
    (("tab", 1), *((c, 1.12) for c in "qwertyuiop"), ("[", .8), ("]", .8), ("\\", .8)),
    (("", 1.3), *((c, 1.12) for c in "asdfghjkl"), (";", .9), ("'", .85), ("", 1.47)),
    (("", 1.8), *((c, 1.12) for c in "zxcvbnm"), (",", .95), (".", .95), ("/", .95), ("", 2.11)),
    (("", 1.2), ("", 1.2), ("", 1.2), ("", 6.3), ("", 1.1), ("<", .9), ("^", .9), ("v", .9), (">", .9)))
WHITE, ORANGE = (.95, .96, 1), (1, .54, .08)


def rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    for cx, cy, a in ((x + w - r, y + r, -1), (x + w - r, y + h - r, 0), (x + r, y + h - r, 1), (x + r, y + r, 2)):
        cr.arc(cx, cy, r, a * math.pi / 2, (a + 1) * math.pi / 2)
    cr.close_path()


def mouse(cr, x, y, right):
    w, h = 104, 140
    cr.save()
    rounded(cr, x - w / 2, y - h / 2, w, h, 50)
    cr.clip()
    cr.set_source_rgb(*ORANGE)
    cr.rectangle(x if right else x - w / 2, y - h / 2, w / 2, h / 2)
    cr.fill()
    cr.restore()
    rounded(cr, x - w / 2, y - h / 2, w, h, 50)
    cr.stroke()


def keys(path):
    picture = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(picture)
    cr.set_line_width(12)
    cr.set_source_rgb(*WHITE)
    top, step = 262, (H - 262 - 14) / 5
    for i in range(5):                                      # the row of buttons: two mouse keys, microphone, gamepad, phone
        x, y = W * (i + .5) / 5, 132
        cr.set_source_rgb(*WHITE)
        if i < 2:
            mouse(cr, x, y, i == 1)
        elif i == 2:
            rounded(cr, x - 27, y - 70, 54, 92, 27)
            cr.fill()
            cr.arc(x, y - 6, 50, 0, math.pi)
            cr.stroke()
            cr.rectangle(x - 6, y + 44, 12, 28)
            cr.fill()
        elif i == 3:
            rounded(cr, x - 92, y - 52, 184, 104, 50)
            cr.stroke()
            cr.rectangle(x - 66, y - 8, 48, 16)
            cr.rectangle(x - 50, y - 24, 16, 48)
            cr.arc(x + 44, y, 20, 0, 7)
            cr.fill()
        else:
            rounded(cr, x - 42, y - 72, 84, 144, 16)
            cr.stroke()
    cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    for r, row in enumerate(ROWS):
        x, unit = 8, (W - 16) / sum(w for _k, w in row)
        for name, wide in row:
            rounded(cr, x + 11, top + r * step + 11, wide * unit - 22, step - 22, 26)
            cr.set_source_rgb(.27, .285, .355)
            cr.fill_preserve()
            cr.set_source_rgb(.56, .59, .70)
            cr.set_line_width(7)
            cr.stroke()
            cr.set_source_rgb(*WHITE)
            cr.set_font_size(124 if len(name) == 1 else 50)
            box = cr.text_extents(name)
            cr.move_to(x + wide * unit / 2 - box.x_advance / 2, top + (r + .5) * step + (42 if len(name) == 1 else 17))
            cr.show_text(name)
            x += wide * unit
    picture.write_to_png(path)


def finish(render, path, size=512):
    seen = cairo.ImageSurface.create_from_png(render)
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(out)
    cr.save()
    cr.scale(size / 256, size / 256)
    cr.translate(128, 218)
    cr.scale(122, 13)
    shade = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    shade.add_color_stop_rgba(0, 0, 0, 0, .5)
    shade.add_color_stop_rgba(1, 0, 0, 0, 0)
    cr.set_source(shade)
    cr.arc(0, 0, 1, 0, 7)
    cr.fill()
    cr.restore()
    cr.scale(size / seen.get_width(), size / seen.get_height())
    cr.set_source_surface(seen, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BEST)
    cr.paint()
    out.write_to_png(path)


if __name__ == "__main__":
    finish(*sys.argv[2:4]) if sys.argv[1] == "--finish" else keys(sys.argv[1])
