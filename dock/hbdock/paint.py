# SPDX-License-Identifier: GPL-2.0-or-later
"""What the dock's window draws: the bar, the icons, the name over the one under the pointer."""
import math
import time

import cairo
from gi.repository import Gdk, Pango, PangoCairo

from . import layout
from .glass import blurred, rounded
from .order import BOTH
from .layout import ease

HOPS = 8                                      # at most, while a program starts
BOUNCE = .55                                  # seconds per hop of a starting program
TURN = .2                                     # seconds: the settings icons come over the programs, or go
SLIDE = .28                                   # seconds: icons move over when one comes, goes or is moved


def words_px():
    """The name's letters: larger with big icons, they are for a big screen."""
    return max(14, round(layout.SIZE * .17))


def name_room():
    """px above the biggest icon for its name and the small arrow under it."""
    return words_px() * 3


class Paint:
    """The drawing half of DockWindow."""

    def _late(self):
        """How much of the last slide is still to go: 1 to 0."""
        return 1 - ease((time.monotonic() - self.slid) / SLIDE)

    def slide(self, before, bar):
        """The icons were at `before` {key: left}, the bar's ends at `bar`: they go to their new places from there."""
        late, now = self._late(), {t.key: p[0] for t, p in zip(self.tiles, self.places)}
        old = {key: left + self.off.get(key, 0) * late for key, left in before.items()}
        if not before or old.keys() == now.keys() and all(abs(old[k] - now[k]) < .5 for k in now):
            return
        self.ends = tuple(a + e * late - b for a, e, b in zip(bar, self.ends, self.bar))
        self.off = {key: old[key] - left for key, left in now.items() if key in old}
        self.fresh, self.slid = now.keys() - old.keys(), time.monotonic()
        self.animate()

    def _second(self, gear, a, b):
        """The settings icons stand right to left from the gear, over the first ones; the dock keeps its size if it can."""
        new = layout.over(self.places, gear, [t.width for t in self.over])
        start, end = new[0][0], new[-1][0] + new[-1][1]
        rest = list(zip(self.first, self.places))
        keep = [(t, p) for t, p in rest if t.key in BOTH and (p[0] >= end or p[0] + p[1] <= start)]
        kept = {t.key for t, _p in keep}
        self.under = [(t, p) for t, p in rest if t.key not in kept]
        self.tiles, self.places = zip(*sorted([*zip(self.over, new), *keep], key=lambda both: both[1][0]))
        return min(a, start), max(b, end)

    def _fog(self):
        """The first icons, out of focus and darker."""
        tall = int(self.tall)
        picture = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.wide, tall)
        cr = cairo.Context(picture)
        for tile, (x, _w, _s) in self.under:
            if not tile.line:
                cr.set_source_surface(tile.surface(layout.SIZE), round(x), layout.PAD)
                cr.paint()
        out = blurred(Gdk.pixbuf_get_from_surface(picture, 0, 0, self.wide, tall), max(2, round(layout.SIZE * .11)))
        cr = cairo.Context(out)
        cr.set_operator(cairo.OPERATOR_ATOP)
        cr.set_source_rgba(0, 0, 0, .4)
        cr.paint()
        return out

    def _draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.translate(0, ease(self.gone) * (self.tall + layout.EDGE + 2))
        late, turn = self._late(), ease((time.monotonic() - self.turned) / TURN)
        deep = turn if self.over else 1 - turn
        (a, b), top = (p + e * late for p, e in zip(self.bar, self.ends)), self.height - layout.EDGE - self.tall
        self.glass.paint(cr, lambda inset: rounded(cr, a + inset, top + inset, b - a - 2 * inset, self.tall - 2 * inset,
                                                   self.tall * (.29 - .17 * deep) - inset), top, self.tall,
                         self.dock.settings["color"])
        base = self.height - layout.EDGE - layout.PAD
        if self.over:
            self.fog = self.fog or self._fog()
            cr.set_source_surface(self.fog, 0, top)
            cr.paint()
        if self.over and deep < 1:                # they come up
            cr.push_group()
        held = self.pressed[0] if self.pressed and self.dragged else None
        for tile, (x, w, scale) in zip(self.tiles, self.places):
            x += self.off.get(tile.key, 0) * late
            if tile.line:
                cr.set_source_rgba(1, 1, 1, .3)
                cr.rectangle(round(x), base - layout.SIZE * .92, tile.width, layout.SIZE * .84)
                cr.fill()
            elif tile.key == held:            # in the hand: over the others, a little lifted
                lift = min(layout.SIZE * .9, base - layout.SIZE * scale) if self.pulled else 10     # inside the window
                last = (tile, self.pointer - w / 2, w, scale, base - lift)
            elif tile.key in self.fresh and late:                                                   # a new one grows
                small = max(.01, 1 - late)
                self._icon(cr, tile, x + w * late / 2, w * small, scale * small, base - layout.SIZE * scale * late / 2)
            else:
                self._icon(cr, tile, x, w, scale, base - self._hop(tile.key))
        if self.over and deep < 1:
            cr.pop_group_to_source()
            cr.paint_with_alpha(deep)
        if held and any(t.key == held for t in self.tiles):
            self._icon(cr, *last)
        self._name(cr, base)

    def _hop(self, key):
        t = (time.monotonic() - self.starting.get(key, 0)) / BOUNCE
        return abs(math.sin(t * math.pi)) * layout.SIZE * .4 if key in self.starting else 0

    def _icon(self, cr, tile, x, w, scale, base):
        size = layout.SIZE * scale
        k = size / 56                         # words and badges grow with the icons
        # sharp at rest; one big picture, scaled, while it grows
        full = layout.SIZE if scale == 1 else int(layout.SIZE * max(1, layout.ZOOM))
        self._picture(cr, tile, x, base - size, size, full, scale)
        if tile.app and tile.app.windows:
            cr.set_source_rgba(1, 1, 1, .85)
            cr.new_path()
            cr.arc(x + w / 2, self.height - layout.EDGE - layout.PAD / 2, max(2, layout.SIZE * .03), 0, 7)
            cr.fill()
        if tile.badge:
            cr.set_source_rgb(1, .23, .19)
            cr.new_path()
            cr.arc(x + size - 6 * k, base - size + 7 * k, 10 * k, 0, 7)
            cr.fill()
            cr.set_source_rgb(1, 1, 1)
            self._text(cr, str(min(tile.badge, 99)), x + size - 6 * k, base - size + 7 * k, 13 * k, True, True)

    def _picture(self, cr, tile, x, y, size, full, scale):
        cr.save()
        cr.translate(x if scale != 1 else round(x), y)
        cr.scale(size / full, size / full)
        picture = tile.surface(full)
        cr.set_source_surface(picture, 0, 0)
        cr.paint()
        if self.pressed and self.pressed[0] == tile.key and not self.dragged:                       # under the finger
            cr.set_source_rgba(0, 0, 0, .4)
            cr.mask_surface(picture, 0, 0)
        cr.restore()

    def _words(self, cr, text, px, bold):
        words = PangoCairo.create_layout(cr)
        font = Pango.FontDescription.from_string("Inter Display, Noto Sans " + ("Semi-Bold" if bold else "Medium"))
        font.set_absolute_size(px * Pango.SCALE)
        words.set_font_description(font)
        words.set_text(text, -1)
        return words, *words.get_pixel_size()

    def _text(self, cr, text, x, middle, px, bold, centered=False):
        words, wide, tall = self._words(cr, text, px, bold)
        cr.move_to(x - (wide / 2 if centered else 0), middle - tall / 2)
        PangoCairo.show_layout(cr, words)

    def _name(self, cr, base):
        i = None if self.pointer is None or self.pressed and not self.pulled else layout.hit(self.places, self.pointer)
        if i is None or self.amount < .5 or self.tiles[i].line or self.shown and self.shown.get_visible():
            return
        name = "Remove" if self.pulled else self.hint or self.tiles[i].name
        x, w, scale = self.places[i]
        px = words_px()
        tall, arrow = px * 1.8, px * .45
        wide, middle = self._words(cr, name, px, False)[1] + px * 1.5, x + w / 2
        y = base - layout.SIZE * scale - layout.PAD - arrow - 2 - tall
        middle = min(max(middle, wide / 2 + 4), self.wide - wide / 2 - 4)
        rounded(cr, middle - wide / 2, y, wide, tall, px * .5)
        cr.move_to(x + w / 2 - arrow, y + tall)
        cr.line_to(x + w / 2, y + tall + arrow)
        cr.line_to(x + w / 2 + arrow, y + tall)
        cr.close_path()
        cr.set_source_rgba(.17, .17, .19, .94)
        cr.fill()
        cr.set_source_rgb(1, 1, 1)
        self._text(cr, name, middle, y + tall / 2, px, False, True)
