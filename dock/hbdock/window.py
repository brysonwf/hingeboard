# SPDX-License-Identifier: GPL-2.0-or-later
"""The dock's window: drawing, the pointer, menus."""
import time

import cairo
from gi.repository import Gdk, GLib, Gtk

from .apps import STAYS
from . import glass, layout, menus, strut
from .paint import BOUNCE, HOPS, SLIDE, TURN, Paint, name_room

SLIP = 30                                    # px the pointer may move in a click; more is a drag
HIDE = .3                                     # seconds: the dock goes off the screen, or comes back


class DockWindow(Paint, Gtk.Window):
    def __init__(self, dock):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, type_hint=Gdk.WindowTypeHint.DOCK, decorated=False,
                         app_paintable=True, title="Hingeboard dock", resizable=False, accept_focus=False)
        self.dock, self.tiles, self.places, self.bar = dock, [], [], (0, 0)
        self.pointer, self.amount, self.ticking, self.pressed, self.dragged = None, 0.0, False, None, False
        self.starting, self.gone, self.pulled, self.taking, self.hint = {}, 0.0, False, None, None
        # hint: what a dragged file would do here; gone: 0 shown .. 1 hidden;
        # pulled: an icon off the dock; taking: the part that takes the mouse
        self.shown = None                     # the menu that is open
        self.leaving, self.slid, self.off, self.ends, self.fresh = 0, 0.0, {}, (0, 0), set()        # paint.slide
        self.first, self.under, self.over, self.fog, self.turned = [], [], [], None, 0.0             # paint.Fog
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
        self.tall, self.room = layout.SIZE + 2 * layout.PAD, name_room()
        self.height = int(layout.SIZE * max(1, layout.ZOOM)) + 2 * layout.PAD + layout.EDGE + self.room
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
        room = 0 if self.dock.settings["hide"] else self.tall + 2 * layout.EDGE
        strut.reserve(self.get_window().get_xid(), room, self.left, self.left + self.wide - 1)

    def fit(self, tiles):
        """A narrow screen, or many programs: the icons get smaller until all of them fit. True: they changed size."""
        size = layout.fitting([t.width for t in tiles], self.wide, self.dock.settings["size"])
        if size == layout.SIZE:
            return False
        layout.resize(size)
        self.put()
        return True

    def update(self, tiles, over=()):
        """over: the second set of icons, shown over the first."""
        before, bar = {t.key: p[0] for t, p in zip(self.tiles, self.places)}, self.bar
        turned = bool(over) != bool(self.over)
        self.tiles, self.first, self.over = tiles, tiles, list(over)
        if over or turned:
            self.fog = None                   # drawn again
        for tile in tiles:
            if tile.app and tile.app.windows:
                self._land(tile.key)
        self._place()
        if turned:
            self.turned = time.monotonic()
            self.off, self.fresh = {}, set()
            self.animate()
        else:
            self.slide(before, bar)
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
        at = self.leaving if self.pointer is None else self.pointer                    # it shrinks back from where it was
        self.places, a, b = layout.place([t.width for t in self.first], self.wide / 2, at,
                                         0 if self.over else layout.ease(self.amount))
        gear = next((i for i, t in enumerate(self.first) if t.key == "gear"), None)
        if self.over and gear is not None:
            a, b = self._second(gear, a, b)
        self.bar = (a - layout.PAD, b + layout.PAD)
        # hidden: a thin strip at the edge; all of it from the moment it starts to come up, or the pointer that goes on to
        # an icon "leaves" the strip and the dock hides under the click
        tall = 3 if self.gone == 1 and self.pointer is None else self.height - self.room if self.amount \
            else self.tall + layout.EDGE
        if self.get_realized() and self.taking != (self.bar, tall):
            self.taking = self.bar, tall
            box = cairo.RectangleInt(int(self.bar[0]), self.height - tall, int(self.bar[1] - self.bar[0]) + 1, tall)
            self.input_shape_combine_region(cairo.Region(box))

    def middle(self, key):
        for tile, (x, w, _s) in zip(self.tiles, self.places):
            if tile.key == key:
                return self.left + x + w / 2
        return self.left + self.wide / 2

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
        move = step * .11 / HIDE
        self.gone = max(away, self.gone - move) if self.gone > away else min(away, self.gone + move)
        self.starting = {k: t for k, t in self.starting.items() if now - t < HOPS * BOUNCE}
        self._place()
        self.queue_draw()
        self.ticking = self.amount != goal or self.gone != away or bool(self.starting) \
            or now - self.slid < SLIDE or now - self.turned < TURN
        if not self.ticking:
            self._place()                     # the part that takes clicks may have changed
        return self.ticking

    def _motion(self, _w, event):
        self.pointer = event.x
        over = layout.hit(self.places, event.x)
        held = self.pressed and next((t for t in self.tiles if t.key == self.pressed[0]), None)
        if held and (self.dragged or max(abs(event.x - self.pressed[1]), abs(event.y - self.pressed[2])) > SLIP):
            self.dragged = True
            self.pulled = bool(held.app and held.app.pinned and held.key != STAYS) \
                and event.y < self.height - self.tall - layout.SIZE * 1.3
            if over is not None and not self.pulled and not self.over:
                self.dock.tiles.move(held, self.tiles[over].key)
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
            self.queue_draw()

    # clicks

    def _tile(self, event):
        i = layout.hit(self.places, event.x)
        return None if i is None or self.tiles[i].line else self.tiles[i]

    def _press(self, _w, event):
        tile = self._tile(event)
        if tile and event.button == 1:
            self.pressed, self.dragged, self.pulled = (tile.key, event.x, event.y), False, False
            self.queue_draw()                 # darker while it is pressed
        elif event.button == 3:
            self._menu(tile, event)
        return True                           # handled: GTK would send it here a second time

    def _release(self, _w, event):
        pressed, self.pressed = self.pressed, None
        self.queue_draw()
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
            menu = menus.app_menu(self.dock.apps, tile.app, self._launch, self.dock.show_windows)
        elif tile and tile.menu:
            menu = tile.menu(event)            # some show their own menu themselves: None
        else:
            menu = None if tile else menus.dock_menu(Gtk.Menu(), self.dock)
        if menu:
            menu.show_all()
            self.stand(menu, event)

    def stand(self, menu, event):
        """A menu stands on the dock, over the middle of its icon, as on a Mac; the dock's own is at the pointer."""
        self.shown = menu                     # kept: a menu nobody holds goes away
        menu.connect("deactivate", self.settle)
        menu.connect("hide", lambda _m: self.queue_draw())
        menu.props.anchor_hints = Gdk.AnchorHints.SLIDE_X | Gdk.AnchorHints.FLIP_Y       # never cut short
        i = layout.hit(self.places, event.x)
        box = Gdk.Rectangle()
        box.x, box.width = (int(self.places[i][0]), int(self.places[i][1])) if i is not None else (int(event.x), 1)
        box.y, box.height = self.height - self.tall - layout.EDGE - 6, 1
        menu.popup_at_rect(self.get_window(), box, Gdk.Gravity.NORTH, Gdk.Gravity.SOUTH, event)
        self.queue_draw()

    def settle(self, *_):
        """After a drag, or a menu that had the pointer: did it leave meanwhile? Then shrink back."""
        if self.pointer is None:
            return
        _screen, x, y = Gdk.Display.get_default().get_default_seat().get_pointer().get_position()
        if y < self.top + self.height - self.tall or layout.hit(self.places, x - self.left) is None:
            self.pointer, self.leaving, self.pressed = None, self.pointer or 0, None
            self.animate()
