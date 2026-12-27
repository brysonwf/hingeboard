# SPDX-License-Identifier: GPL-2.0-or-later
"""A monitor's taskbar with the look of Hingeboard's dock: one frosted bar in the middle of the bottom edge, with Start, the programs,
the status icons and Downloads as large icons of one size.

Only the look is new. What a click, a right click and a pin do, and which windows are where, is OpenDuo's own (duoshell/taskbar.py).
The size and whether it hides are the owner's choices in Hingeboard's dock.json.
"""
import json
import os

import cairo
from duoshell import dockmodel
from duoshell.i18n import _
from gi.repository import Gio, GLib, Gtk
from gi.repository import Gtk4LayerShell as LayerShell

from .dockglass import Glass
from .dockstatus import SETTINGS, Status

FILES = "org.gnome.Nautilus.desktop"
CALENDAR, CLOCKS = "org.gnome.Calendar.desktop", "org.gnome.clocks.desktop"
BETWEEN, AROUND, UNDER = .16, .15, .07      # of an icon, as in Hingeboard's dock: between them, around them, under the bar
STRIP = 3                                   # px at the edge that bring a hidden dock back
AWAY_MS = 350                               # the pointer may leave this long
CHOICES = os.path.join(GLib.get_user_config_dir(), "hingeboard", "dock.json")


def choices():
    """(icon size on a 4K monitor, hides): what the owner chose for Hingeboard's dock."""
    try:
        with open(CHOICES, encoding="utf-8") as f:
            found = json.load(f)
        return max(32, min(160, int(found.get("size", 112)))), bool(found.get("hide", False))
    except (OSError, ValueError, TypeError, AttributeError):
        return 112, False


def fitting(count, wide, wanted):
    """The icon size at which `count` icons fit into the width."""
    return max(24, min(wanted, int(wide * .98 / (count * (1 + BETWEEN) + 2 * AROUND))))


class DeskDock(Status):
    """Goes over OpenDuo's Taskbar class (`dock` in __init__.py)."""

    def __init__(self, app, shell, monitor):
        super().__init__(app, shell, monitor)
        self.wanted, self.hides = choices()
        self.size = self.under = self.pad = 0
        self.away, self.timer, self.popover_open, self.region = False, None, False, None
        self.volume, self.muted, self.drawn = None, False, {}
        self.remove_css_class("duo-taskbar")
        self.add_css_class("duo-deskdock")
        style = Gtk.CssProvider()
        style.load_from_path(os.path.join(os.path.dirname(__file__), "deskdock.css"))
        Gtk.StyleContext.add_provider_for_display(self.get_display(), style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self.move_css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(self.get_display(), self.move_css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)
        self._build()
        pointer = Gtk.EventControllerMotion()
        pointer.connect("enter", lambda *_a: self.come())
        pointer.connect("leave", lambda *_a: self.leave())
        self.add_controller(pointer)
        monitor.connect("notify::geometry", lambda *_a: self.resize(force=True))
        self.connect("map", lambda *_a: (self.look(), self.come(), self.leave()))
        GLib.timeout_add_seconds(5, self.look)

    # -- what is in it ------------------------------------------------------------

    def _build(self):
        self.row = Gtk.Box()
        self.start = self._tile("start", _("Apps"), self.open_start)
        self.status = Gtk.Box()
        self.tiles = {"start": self.start}
        page = self._settings_page
        for key, name, act in (("calendar", _("Calendar"), lambda: self.open(CALENDAR)),
                               ("bluetooth", _("Bluetooth"), lambda: page("bluetooth")),
                               ("wifi", _("Wi-Fi"), lambda: page("wifi")),
                               ("sim", _("Mobile network"), lambda: page("sim")),
                               ("sound", _("Sound"), lambda: page("sound")),
                               ("battery", _("Battery"), lambda: page("battery")),
                               ("notices", _("Quick settings"), self.open_quick),
                               ("settings", _("Settings"), lambda: self.open(SETTINGS)),
                               ("clock", _("Clock"), lambda: self.open(CLOCKS)),
                               ("downloads", _("Downloads"), self.open_downloads)):
            self.tiles[key] = self._tile(key, name, act)
            self.status.append(self.tiles[key])
        for key, desktop in (("calendar", CALENDAR), ("settings", SETTINGS), ("clock", CLOCKS)):
            self.tiles[key].set_visible(self._info(desktop) is not None)
        self.badge = Gtk.Label(halign=Gtk.Align.END, valign=Gtk.Align.START, visible=False)
        self.badge.add_css_class("badge")
        self.tiles["notices"].get_child().add_overlay(self.badge)
        wheel = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL | Gtk.EventControllerScrollFlags.DISCRETE)
        wheel.connect("scroll", lambda _c, _dx, dy: self.louder(-5 if dy > 0 else 5) or True)
        self.tiles["sound"].add_controller(wheel)

        self.icons = Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        for part in (self.start, self.row, self.status):
            self.icons.append(part)
        self.glass = Glass(self)
        self.bar = Gtk.Overlay(halign=Gtk.Align.CENTER, valign=Gtk.Align.END)
        self.bar.add_css_class("dock")
        self.bar.set_child(self.glass)
        self.bar.add_overlay(self.icons)
        self.bar.set_measure_overlay(self.icons, True)
        self.toast.unparent()
        self.toast.set_valign(Gtk.Align.START)
        whole = Gtk.Overlay()
        whole.set_child(Gtk.Box())
        edge = Gtk.Box(valign=Gtk.Align.END)     # GTK sends no picture of an empty window: the hidden dock would stay to be seen
        edge.add_css_class("edge")
        whole.add_overlay(edge)
        whole.add_overlay(self.bar)
        whole.add_overlay(self.toast)
        self.set_child(whole)

    def _info(self, desktop):
        try:
            return Gio.DesktopAppInfo.new(desktop)
        except TypeError:
            return None

    def _tile(self, key, name, act):
        image = Gtk.Image(valign=Gtk.Align.START)
        button = Gtk.Button(child=Gtk.Overlay(child=image), can_focus=False, tooltip_text=name)
        button.add_css_class("task")
        button.update_property([Gtk.AccessibleProperty.LABEL], [name])
        button.connect("clicked", lambda _b: act())
        return button

    def _app_button(self, item, info, front):
        button = super()._app_button(item, info, front)
        image = button.get_child().get_child()
        image.set_valign(Gtk.Align.START)
        image.set_pixel_size(self.size)
        button.get_child().set_size_request(self.size, self.size + self.pad)
        return button

    def populate(self, force=False):
        self._fill(force)
        self.resize()

    def _fill(self, force):
        super().populate(force)
        child = self.row.get_first_child()
        while child is not None:                 # no line between the kept programs and the others
            following = child.get_next_sibling()
            if isinstance(child, Gtk.Separator):
                self.row.remove(child)
            child = following

    # -- its size and place ----------------------------------------------------------

    def count(self):
        n = sum(t.get_visible() for t in self.tiles.values())
        child = self.row.get_first_child()
        while child is not None:
            n += isinstance(child, Gtk.Button)
            child = child.get_next_sibling()
        return n

    def resize(self, force=False):
        screen = self.monitor.get_geometry()
        size = fitting(self.count(), screen.width, round(self.wanted * screen.height / 2160))
        if size == self.size and not force:
            self._places()
            return
        self.size, self.pad, self.under = size, round(size * AROUND), round(size * UNDER)
        gap = round(size * BETWEEN)
        for box in (self.icons, self.row, self.status):
            box.set_spacing(gap)
        self.icons.set_margin_start(self.pad)
        self.icons.set_margin_end(self.pad)
        self.icons.set_margin_top(self.pad)
        self.bar.set_margin_bottom(self.under)
        for tile in self.tiles.values():
            tile.get_child().get_child().set_pixel_size(size)
            tile.get_child().set_size_request(size, size + self.pad)
        self.drawn = {}
        self.draw()
        tall = self.tall()
        self.set_size_request(-1, tall + 60)       # room above the bar for the toast
        self.set_default_size(-1, tall + 60)
        LayerShell.set_exclusive_zone(self, 0 if self.hides else tall)
        self.move_css.load_from_string(".duo-deskdock .dock.away { transform: translateY(%dpx); }" % (tall + 2))
        self._fill(True)
        self._places()

    def tall(self):
        """The dock with the free edge under it."""
        return self.size + 2 * self.pad + self.under

    def _places(self):
        """Only the bar takes the pointer; hidden, only a strip at the edge."""
        GLib.idle_add(self._region)

    def _region(self):
        surface = self.get_surface()
        if surface is None or not self.get_mapped():
            return False
        wide, high = surface.get_width(), surface.get_height()
        bar = self.bar.measure(Gtk.Orientation.HORIZONTAL, -1)[1]
        tall = STRIP if self.away else self.tall()
        box = ((wide - bar) // 2, high - tall, bar, tall)
        surface.set_input_region(cairo.Region(cairo.RectangleInt(*box)))
        self.glass.queue_draw()
        return False

    def wall(self):
        home = self.shell.homes.get(self.connector())
        return getattr(home, "wall", None)

    # -- it hides ----------------------------------------------------------------------

    def busy(self):
        """Something of the dock's is open: it stays."""
        menus = (self.shell.desk_menus.get(self.connector()), self.shell.quicks.get(self.connector()))
        return self.popover_open or any(m is not None and m.get_visible() for m in menus)

    def come(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
        if self.away:
            self.away = False
            self.bar.remove_css_class("away")
            self.look()
            self._places()

    def leave(self):
        if self.hides and self.timer is None:
            self.timer = GLib.timeout_add(AWAY_MS, self._go)

    def _go(self):
        if self.busy():
            return True
        self.timer = None
        self.away = True
        self.bar.add_css_class("away")
        self._places()
        return False

    def open_menu(self, button, item, info):
        before = self.get_child().get_last_child()
        super().open_menu(button, item, info)
        popover = self.get_child().get_last_child()
        if popover is not before and isinstance(popover, Gtk.Popover):
            self.popover_open = True
            popover.connect("closed", self._menu_closed)

    def _menu_closed(self, _popover):
        self.popover_open = False
        self.leave()

    # -- clicks ------------------------------------------------------------------------

    def open(self, desktop):
        """Opens a program, or brings its window forward, or sets it aside: as a click on a pinned one."""
        info = self._info(desktop)
        if info is not None:
            index, _infos = self.shell.app_index()
            found = [w.get("app_id") for w in self._windows() if dockmodel.match_app(w.get("app_id"), index) == desktop]
            self.tap(dockmodel.Item(desktop, found[0] if found else None, False, bool(found)), info)

    def open_start(self):
        """The app menu, over Start; a dock that hides keeps no room free, so it is told how high to stand."""
        menu = self.shell.desk_menu_for(self.connector())
        found, at = self.start.compute_bounds(self)
        if menu is not None and found:
            menu.card.set_margin_start(max(8, round(at.get_x() - self.pad)))
            menu.card.set_margin_bottom(8 + (self.tall() if self.hides else 0))
        self.shell.toggle_desk_menu(self.connector())
        self.come()                                # with the Super key the dock may be away
        self.leave()

    def open_quick(self):
        quick = self.shell.quick_for(self.connector())
        found, at = self.tiles["notices"].compute_bounds(self)
        if quick is not None and found:
            right = self.monitor.get_geometry().width - at.get_x() - self.size / 2
            quick.sheet.set_margin_end(max(0, round(right - quick.sheet.get_size_request()[0] / 2)))
            quick.sheet.set_margin_bottom(max(0, self.tall() - 48))       # its style leaves the plain taskbar's 48 free
        self.shell.toggle_quick(self.monitor)

    def open_downloads(self):
        path = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or GLib.get_home_dir()
        home = self.shell.homes.get(self.connector())
        if hasattr(home, "open_uri"):
            home.open_uri(FILES, Gio.File.new_for_path(path).get_uri())
        else:                                    # OpenDuo's desk has no such thing of its own
            self.open(FILES)

    def _settings_page(self, page):
        self.shell.quick_for(self.connector()).open_settings(page)
