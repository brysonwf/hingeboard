# SPDX-License-Identifier: GPL-2.0-or-later
"""The dock's window: drawing, the pointer, menus."""
import math
import time

import cairo
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo

from .apps import STAYS
from . import glass, layout, menus, strut
from .glass import rounded
from .layout import EDGE, PAD

NAME = 46                                    # room above the biggest icon for its name
HOPS = 8                                     # at most, while a program starts
SLIP = 30                                    # px the pointer may move in a click; more is a drag
BOUNCE = .55                                  # seconds per hop of a starting program


class DockWindow(Gtk.Window):
    def __init__(self, dock):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, type_hint=Gdk.WindowTypeHint.DOCK, decorated=False,
                         app_paintable=True, title="Hingeboard dock", resizable=False, accept_focus=False)
        self.dock, self.tiles, self.places, self.bar = dock, [], [], (0, 0)
        self.pointer, self.amount, self.ticking, self.pressed, self.dragged = None, 0.0, False, None, False
        self.starting, self.gone, self.pulled, self.taking, self.hint = {}, 0.0, False, None, None
        # hint: what a dragged file would do here; gone: 0 shown .. 1 hidden;
        # pulled: an icon off the dock; taking: the part that takes the mouse
        self.measure()
        self.glass = glass.Glass(self.queue_draw)
        self.set_visual(self.get_screen().get_rgba_visual())
        self.stick()
        self.set_keep_above(True)
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.SCROLL_MASK
                        | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect("draw", self._draw)
        self.connect("motion-notify-event", self._motion)
        self.connect("leave-notify-event", self._leave)
        self.connect("button-press-event", self._press)
        self.connect("button-release-event", self._release)
        self.connect("scroll-event", self._scroll)
        self.get_screen().connect("size-changed", lambda *_: self.put())
        self.put()

    def measure(self):
        self.tall = layout.SIZE + 2 * PAD
        self.height = int(layout.SIZE * layout.ZOOM) + PAD + EDGE + NAME
        self.wide = self.get_screen().get_width()

    def put(self):
        self.measure()
        self.set_size_request(self.wide, self.height)
        screen = self.get_screen()
        self.left, self.top = 0, screen.get_height() - self.height
        self.move(self.left, self.top)
        self.glass.place(self.left, self.top, self.wide, self.height)
        if self.get_realized():
            self.reserve()

    def reserve(self):
        room = 0 if self.dock.settings["hide"] else self.tall + EDGE
        strut.reserve(self.get_window().get_xid(), room, self.left, self.left + self.wide - 1)

    def fit(self, tiles):
        """A narrow screen, or many programs: the icons get smaller until all of them fit. True: they changed size."""
        size = layout.fitting([t.width for t in tiles], self.wide, self.dock.settings["size"])
        if size == layout.SIZE:
            return False
        layout.SIZE = size
        self.put()
        return True

    def update(self, tiles):
        self.tiles = tiles
        for tile in tiles:
            if tile.app and tile.app.windows:
                self._land(tile.key)
        self._place()
        self._targets()
        self.queue_draw()

    def _land(self, key):
        """The window is there: the hop it is in is the last one."""
        gone = time.monotonic() - self.starting.get(key, -1e9)
        if gone < (HOPS - 1) * BOUNCE:
            self.starting[key] -= (HOPS - 1 - gone // BOUNCE) * BOUNCE

    def _targets(self):
        """Tells the window manager which icon each window shrinks to when it is minimized (its own animation)."""
        if self.amount:
            return                            # the icons are magnified: they are told once at rest
        for tile, (x, w, _s) in zip(self.tiles, self.places):
            for window in tile.app.windows if tile.app else self.dock.tiles.windows(tile.key):
                window.set_icon_geometry(int(self.left + x), self.top + self.height - self.tall, int(w), layout.SIZE)

    def _place(self):
        self.places, a, b = layout.place([t.width for t in self.tiles], self.wide / 2, self.pointer, self.amount)
        self.bar = (a - PAD - 4, b + PAD + 4)
        # hidden: a thin strip at the edge; all of it from the moment it starts to come up, or the pointer that goes on to
        # an icon "leaves" the strip and the dock hides under the click
        tall = 3 if self.gone == 1 and self.pointer is None else self.height - NAME if self.amount else self.tall + EDGE
        if self.get_realized() and self.taking != (self.bar, tall):
            self.taking = self.bar, tall
            box = cairo.RectangleInt(int(self.bar[0]), self.height - tall, int(self.bar[1] - self.bar[0]) + 1, tall)
            self.input_shape_combine_region(cairo.Region(box))

    def middle(self, key):
        for tile, (x, w, _s) in zip(self.tiles, self.places):
            if tile.key == key:
                return self.left + x + w / 2
        return self.left + self.wide / 2

    # drawing
    def _draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.translate(0, self.gone * (self.tall + EDGE + 2))
        (a, b), top = self.bar, self.height - EDGE - self.tall
        self.glass.paint(cr, lambda inset: rounded(cr, a + inset, top + inset, b - a - 2 * inset, self.tall - 2 * inset,
                                                   self.tall * .29 - inset), top, self.tall, self.dock.settings["color"])
        base = self.height - EDGE - PAD
        held = self.pressed[0] if self.pressed and self.dragged else None
        for tile, (x, w, scale) in zip(self.tiles, self.places):
            if tile.key == held:              # in the hand: over the others, a little lifted
                lift = min(layout.SIZE * .9, base - layout.SIZE * scale) if self.pulled else 10     # inside the window
                last = (tile, self.pointer - w / 2, w, scale, base - lift)
            else:
                self._icon(cr, tile, x, w, scale, base - self._hop(tile.key))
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
        full = layout.SIZE if scale == 1 else int(layout.SIZE * layout.ZOOM)
        self._picture(cr, tile, x, base - size, size, full, scale)
        if tile.app and tile.app.windows:
            cr.set_source_rgba(1, 1, 1, .95)
            cr.new_path()
            cr.arc(x + w / 2, self.height - EDGE - PAD / 2 + .5, 2.5, 0, 7)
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
        cr.set_source_surface(tile.surface(full), 0, 0)
        cr.paint()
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
        if i is None or self.amount < .5:
            return
        name = "Remove from Dock" if self.pulled else self.hint or self.tiles[i].name
        x, w, scale = self.places[i]
        wide, y = self._words(cr, name, 15, False)[1] + 22, base - layout.SIZE * scale - 38
        rounded(cr, x + w / 2 - wide / 2, y, wide, 28, 9)
        cr.set_source_rgba(.14, .13, .2, .95)
        cr.fill()
        cr.set_source_rgb(1, 1, 1)
        self._text(cr, name, x + w / 2, y + 14, 15, False, True)

    # movement

    def animate(self):
        if not self.ticking:
            self.ticking, self.last = True, time.monotonic()
            self.add_tick_callback(self._tick)

    def _tick(self, *_):
        now = time.monotonic()
        step, self.last = (now - self.last) / .11, now
        goal = 0.0 if self.pointer is None else 1.0
        self.amount = min(goal, self.amount + step) if goal else max(0.0, self.amount - step)
        away = float(self.dock.settings["hide"] and self.pointer is None and not self.dock.card_open())
        self.gone = max(away, self.gone - step) if self.gone > away else min(away, self.gone + step / 2)
        self.starting = {k: t for k, t in self.starting.items() if now - t < HOPS * BOUNCE}
        if self.pointer is None and self.amount:
            self.places, a, b = layout.place([t.width for t in self.tiles], self.wide / 2, self.leaving, self.amount)
            self.bar = (a - PAD - 4, b + PAD + 4)
        else:
            self._place()
        self.queue_draw()
        self.ticking = self.amount != goal or self.gone != away or bool(self.starting)
        if not self.ticking:
            self._place()                     # the part that takes clicks may have changed
        return self.ticking

    def _motion(self, _w, event):
        self.pointer = event.x
        over = layout.hit(self.places, event.x)
        held = self.pressed and next((t for t in self.tiles if t.key == self.pressed[0] and t.app and t.app.info), None)
        if held and (self.dragged or max(abs(event.x - self.pressed[1]), abs(event.y - self.pressed[2])) > SLIP):
            self.dragged = True
            self.pulled = held.app.pinned and held.key != STAYS and event.y < self.height - self.tall - layout.SIZE * 1.3
            if over is not None and not self.pulled and self.tiles[over].app:
                self.dock.apps.move(held.key, self.tiles[over].key)
        if self.amount < 1:
            self.animate()
        self._place()
        self.queue_draw()

    def hold(self, x, hint):
        """A file is dragged over the dock at x (None: not any more)."""
        self.leaving, self.pointer, self.hint = self.pointer or 0 if x is None else x, x, hint
        self.animate()
        if x is not None:
            self._place()
        self.queue_draw()

    def _leave(self, _w, event):
        if event.mode == Gdk.CrossingMode.NORMAL and not self.dragged:
            self.pointer, self.leaving, self.pressed = None, event.x, None
            self.animate()

    # clicks

    def _tile(self, event):
        i = layout.hit(self.places, event.x)
        return None if i is None else self.tiles[i]

    def _press(self, _w, event):
        tile = self._tile(event)
        if tile and event.button == 1:
            self.pressed, self.dragged, self.pulled = (tile.key, event.x, event.y), False, False
        elif event.button == 3:
            self._menu(tile, event)
        return True                           # handled: GTK would send it here a second time

    def _release(self, _w, event):
        pressed, self.pressed = self.pressed, None
        if self.dragged:
            if self.pulled:
                self.dock.apps.pin(pressed[0], False)
            self.dragged = self.pulled = False
            self.queue_draw()
            self.settle()
            return True
        tile = self._tile(event)                  # where the button is let go
        if not tile:
            return True
        if event.button == 1 and pressed and pressed[0] == tile.key:
            self._bounce(tile.key)
            if tile.app and tile.app.windows:
                self.dock.apps.show(tile.app, event.time)
            elif tile.app:
                self._launch(tile.app)
            elif tile.click:
                tile.click(event)
        elif event.button == 2 and tile.app and tile.app.info:
            self._launch(tile.app)
        return True

    def _launch(self, app):
        try:
            app.launch()
        except GLib.Error as err:
            menus.tell(f"{app.name} could not be started.", err.message)
        else:
            self._bounce(app.key, HOPS)

    def _bounce(self, key, hops=1):
        """Every icon hops when it is clicked, a program that starts goes on until its window is there."""
        self.starting[key] = time.monotonic() - (HOPS - hops) * BOUNCE
        self.animate()

    def _scroll(self, _w, event):
        tile = self._tile(event)
        if tile and tile.key == "sound" and event.direction in (Gdk.ScrollDirection.UP, Gdk.ScrollDirection.DOWN):
            self.dock.status.set_volume(self.dock.status.volume + (5 if event.direction == Gdk.ScrollDirection.UP else -5))

    def _menu(self, tile, event):
        if tile and tile.app:
            self.shown = menus.app_menu(self.dock.apps, tile.app, self._launch, self.dock.show_windows)
        elif tile and tile.menu:
            self.shown = tile.menu(event)            # some show their own menu themselves: None
        else:
            self.shown = None if tile else menus.dock_menu(Gtk.Menu(), self.dock)
        if self.shown:
            self.shown.show_all()
            self.shown.connect("deactivate", self.settle)
            self.shown.popup_at_pointer(event)

    def settle(self, *_):
        """After a drag, or a menu that had the pointer: did it leave meanwhile? Then shrink back."""
        if self.pointer is None:
            return
        _screen, x, y = Gdk.Display.get_default().get_default_seat().get_pointer().get_position()
        if y < self.top + self.height - self.tall or layout.hit(self.places, x - self.left) is None:
            self.pointer, self.leaving, self.pressed = None, self.pointer or 0, None
            self.animate()
