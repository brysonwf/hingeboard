# SPDX-License-Identifier: GPL-2.0-or-later
"""All windows side by side as small live pictures, or one program's (a Mac's Mission Control and App Expose; the window
manager has neither). A click brings one forward; Escape, a click beside them or the same swipe again closes it."""
import math
import os

import cairo
import gi

gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk, Pango, PangoCairo, Wnck  # noqa: E402

from . import icons  # noqa: E402
from .glass import rounded  # noqa: E402

GAP, NAME, EDGE = 40, 44, 60                  # px: between the pictures, under each for its name, around all


def arrange(sizes, width, height):
    """[(x, y, w, h)] for windows of these sizes: the number of columns that makes them biggest, never over full size."""
    best, count = None, len(sizes)
    for across in range(1, count + 1):
        down = math.ceil(count / across)
        cw, ch = (width - GAP * (across - 1)) / across, (height - GAP * (down - 1)) / down - NAME
        if cw <= 0 or ch <= 0:
            continue
        scales = [min(cw / w, ch / h, 1) for w, h in sizes]
        shown = sum(w * h * s * s for (w, h), s in zip(sizes, scales))
        if best is None or shown > best[0]:
            best = shown, across, down, cw, ch, scales
    if best is None:
        return []
    _shown, across, down, cw, ch, scales = best
    out = []
    for i, ((w, h), s) in enumerate(zip(sizes, scales)):
        row, column = divmod(i, across)
        alone = across if row < down - 1 else count - across * (down - 1)
        left = (width - alone * cw - (alone - 1) * GAP) / 2                    # the last row is centered
        out.append((left + column * (cw + GAP) + (cw - w * s) / 2,
                    row * (ch + NAME + GAP) + (ch - h * s) / 2, w * s, h * s))
    return out


class Overview(Gtk.Window):
    def __init__(self, dock):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, decorated=False, skip_taskbar_hint=True, skip_pager_hint=True,
                         app_paintable=True, title="All windows")
        self.dock, self.shown, self.over, self.only = dock, [], None, None
        self.set_visual(self.get_screen().get_rgba_visual())
        self.set_keep_above(True)
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect("draw", self._draw)
        self.connect("motion-notify-event", lambda _w, e: self._point(e))
        self.connect("button-release-event", self._click)
        self.connect("key-press-event", self._key)
        self.connect("focus-out-event", lambda *_: GLib.timeout_add(150, self._left) and False)
        self.connect("delete-event", lambda *_: self.hide() or True)

    def _left(self):
        """The key that opened it takes the focus for a moment too: only when it is really gone."""
        if not self.is_active():
            self.hide()
        return False

    def windows(self, only):
        """Newest first; only: a program of the dock, or None for all."""
        every = [w for w in reversed(self.dock.apps.screen.get_windows_stacked())
                 if w.get_window_type() in (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG)
                 and w.get_pid() != os.getpid() and not (w.is_skip_tasklist() and w.is_minimized())]
        return [w for w in every if only is None or w in only.windows]

    def current(self):
        """The program in front."""
        return self._app(self.dock.apps.screen.get_active_window())

    def _app(self, window):
        every = [*self.dock.apps.apps.values(), *self.dock.apps.right.values()]
        return next((a for a in every if window in a.windows), None)

    def toggle(self, only=None):
        if self.get_visible():
            self.hide()
            return
        self.dock.apps.screen.force_update()
        windows = self.windows(only)
        if not windows:
            return
        screen, self.only = self.get_screen(), only
        width, height = screen.get_width(), screen.get_height()
        sizes = [tuple(max(1, v) for v in w.get_client_window_geometry()[2:]) for w in windows]
        places = arrange(sizes, width - 2 * EDGE, height - 2 * EDGE)
        self.shown = [(w, (x + EDGE, y + EDGE, a, b), self._picture(w, a, b)) for w, (x, y, a, b) in zip(windows, places)]
        self.over = None
        self.set_default_size(width, height)
        self.move(0, 0)
        self.fullscreen()
        self.show()
        self.present_with_time(GdkX11.x11_get_server_time(self.get_window()))

    def _picture(self, window, width, height):
        """What the window shows now, made small by the X server; None: it is minimized, there is nothing to copy."""
        if window.is_minimized():
            return None
        display = Gdk.Display.get_default()
        display.error_trap_push()                           # it may be closing just now
        surface = None
        theirs = GdkX11.X11Window.foreign_new_for_display(display, window.get_xid())
        if theirs:
            scale = width / max(1, theirs.get_width())
            surface = cairo.ImageSurface(cairo.FORMAT_RGB24, max(1, int(width)), max(1, int(height)))
            cr = cairo.Context(surface)
            cr.scale(scale, scale)
            Gdk.cairo_set_source_window(cr, theirs, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_GOOD)
            cr.paint()
        return None if display.error_trap_pop() else surface

    def _draw(self, _w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(.07, .06, .12, .96)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        for i, (window, (x, y, w, h), picture) in enumerate(self.shown):
            if i == self.over:
                rounded(cr, x - 8, y - 8, w + 16, h + 16, 16)
                cr.set_source_rgb(.56, .48, 1)
                cr.fill()
            cr.save()
            rounded(cr, x, y, w, h, 10)
            cr.clip()
            if picture:
                cr.set_source_surface(picture, x, y)
            else:
                cr.set_source_rgb(.2, .19, .28)
            cr.paint()
            cr.restore()
            if not picture:
                size = int(min(128, w * .6, h * .6))
                if size > 0:
                    cr.set_source_surface(self._icon(window, size), x + (w - size) / 2, y + (h - size) / 2)
                    cr.paint()
            self._name(cr, window.get_name(), x + w / 2, y + h + 12, max(w, 160))

    def _icon(self, window, size):
        app = self._app(window)
        return icons.themed(app.info.get_icon() if app and app.info else window.get_icon(), size, window.get_xid())

    @staticmethod
    def _name(cr, text, middle, top, wide):
        words = PangoCairo.create_layout(cr)
        words.set_font_description(Pango.FontDescription.from_string("Inter Display, Noto Sans Medium 13"))
        words.set_text(text, -1)
        words.set_width(int(wide * Pango.SCALE))
        words.set_ellipsize(Pango.EllipsizeMode.END)
        words.set_alignment(Pango.Alignment.CENTER)
        cr.move_to(middle - wide / 2, top)
        cr.set_source_rgb(1, 1, 1)
        PangoCairo.show_layout(cr, words)

    def _hit(self, event):
        return next((i for i, (_w, (x, y, w, h), _p) in enumerate(self.shown)
                     if x <= event.x < x + w and y <= event.y < y + h + NAME), None)

    def _point(self, event):
        over = self._hit(event)
        if over != self.over:
            self.over = over
            self.queue_draw()

    def _go(self, i, stamp):
        if i is not None:                     # first: the window manager gives the focus on when this one goes
            self.shown[i][0].activate(stamp)
        self.hide()

    def _click(self, _w, event):
        self._go(self._hit(event), event.time)
        return True

    def _key(self, _w, event):
        step = {Gdk.KEY_Right: 1, Gdk.KEY_Tab: 1, Gdk.KEY_Down: 1, Gdk.KEY_Left: -1, Gdk.KEY_Up: -1}.get(event.keyval)
        if step:
            self.over = ((-1 if step > 0 else 0) if self.over is None else self.over) + step
            self.over %= len(self.shown)
            self.queue_draw()
        elif event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._go(self.over, event.time)
        elif event.keyval == Gdk.KEY_Escape:
            self.hide()
        return True
