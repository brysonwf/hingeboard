# SPDX-License-Identifier: GPL-2.0-or-later
"""OpenDuo's app grid (duoshell.launcher.AppGrid, its code and its look, untouched) as Start: an ordinary window above the
dock, with a row for the settings, the lock and the power, and with files in the search."""
import json
import os

from duoshell import launcher
from gi.repository import Gdk, GdkX11, Gio, GLib, Gtk  # noqa: F401  (GdkX11: the surface's own calls)
from Xlib import X, display
from Xlib.protocol import event

from . import render, sizes
from .files import Files

DOCK = os.path.join(GLib.get_user_config_dir(), "hingeboard", "dock.json")
FOOT = (("Settings", "emblem-system-symbolic", "mate-control-center"), ("Lock", "system-lock-screen-symbolic", "duo-lock"),
        ("Restart or shut down", "system-shutdown-symbolic", "mate-session-save --shutdown-dialog"))
CSS = """
window.duo-launcher { background: alpha(black,.01); }
.duo-launcher > box.hb { background: @sd_sheet; border: 1px solid alpha(white,.12); border-radius: 28px; padding: 6px 8px 0; }
.duo-launcher .hb-foot, .duo-launcher .hb-files { padding: 8px 12px 12px; border-top: 1px solid alpha(white,.08); }
.duo-launcher .hb-foot button { min-height: 40px; border-radius: 20px; padding: 0 16px; background: @sd_card; border: none;
  box-shadow: none; color: @sd_text; }
.duo-launcher .hb-files { padding: 6px 8px; }
.duo-launcher .hb-files button { min-height: 40px; border-radius: 12px; padding: 0 12px; background: none; border: none;
  box-shadow: none; color: @sd_text; font-weight: normal; }
.duo-launcher .hb-foot button:hover, .duo-launcher .hb-files button:hover { background: alpha(white,.14); }
.duo-launcher .hb-files .place { opacity: .55; }
"""


class Everywhere(dict):
    """Every app is on the phone's home screen already, as far as the menu's "Add to home screen" goes: not for here."""
    def get(self, _connector, _default=None):
        return [self]

    def __contains__(self, _app):
        return True


class Shell:
    """What the grid asks of duo-shell. The dock is ours: it keeps the pins, and starts the phone apps."""
    home_layout = Everywhere()

    def __init__(self, dock, changed):
        self.dock, self.grid_changed = dock, changed

    @property
    def pinned(self):
        try:
            with open(DOCK, encoding="utf-8") as f:
                return json.load(f).get("pinned", [])      # with the shared ones: hbdock/pins.py
        except (OSError, ValueError):
            return []

    def toggle_pin(self, app_id):
        self.dock("pin", app_id)

    def expect_window(self, *_a):
        pass


class Start(launcher.AppGrid):
    def __init__(self, app, dock, changed):
        monitor = Gdk.Display.get_default().get_monitors().get_item(0)
        self.dock, self.stamp, self.spot, self.closed, self.x = dock, 0, (0, 0), 0, display.Display()
        super().__init__(app, Shell(dock, changed), monitor)
        self.set_title("Start")
        self.set_resizable(False)
        box = self.get_child()
        box.add_css_class("hb")
        box.set_size_request(*sizes.START)
        self.flow.set_max_children_per_line(sizes.COLUMNS)   # a window of a fixed size takes what its content would like
        self.files = Files(self.close_grid)
        box.append(self.files)
        foot = Gtk.Box(spacing=8, css_classes=["hb-foot"])
        foot.append(Gtk.Box(hexpand=True))                  # the buttons on the right, the line above them all the way
        for text, icon, command in FOOT:
            if GLib.find_program_in_path(command.split()[0]):
                row = Gtk.Box(spacing=8)
                row.append(Gtk.Image(icon_name=icon))
                row.append(Gtk.Label(label=text))
                button = Gtk.Button(child=row, can_focus=False)
                button.connect("clicked", lambda _b, c=command: (self.close_grid(), GLib.spawn_command_line_async(c)))
                foot.append(button)
        box.append(foot)
        self.connect("notify::is-active", lambda *_: GLib.timeout_add(80, self._left))
        self.connect("close-request", lambda *_: self.close_grid() or True)
        self.search.connect("search-changed", lambda e: self.files.look(e.get_text()))

    def toggle_at(self, x, bottom, stamp):
        """Above the point (x, bottom); the click that closed it by taking the focus must not open it again."""
        if self.get_visible() or GLib.get_monotonic_time() - self.closed < 300000:
            self.close_grid()
            return
        scale, wide = self.get_scale_factor(), self.monitor.get_geometry().width
        width, height = sizes.START[0] * scale, sizes.START[1] * scale
        left = max(8, min(x - width // 2, wide * scale - width - 8))
        self.stamp, self.spot = stamp, (int(left), int(max(0, bottom - height - 10)))
        self.open_grid()

    def present(self):
        """Seen only once it is in its place: the window manager puts new windows in the middle first. Never fully
        see-through, nor its background: with nothing to draw GTK 4 forgets that the X server asked for a new picture,
        later finds nothing changed since the last time it was open, and Start stayed blank."""
        self.set_opacity(.01)
        self.present_with_time(self.stamp)
        GLib.idle_add(self._place)
        GLib.timeout_add(60, lambda: self._place() or self.set_opacity(1))
        GLib.idle_add(self._type)

    def _left(self):
        """Something else was clicked: away. Its own menus take the keyboard too, but the window stays the active one."""
        if self.is_active() or not self.get_visible():
            return False
        root = self.x.screen().root
        active = root.get_full_property(self.x.intern_atom("_NET_ACTIVE_WINDOW"), X.AnyPropertyType)
        if active and active.value and active.value[0] == self.get_surface().get_xid():
            return True                                     # look again while the menu is open
        self.close_grid()
        return False

    def _place(self):
        surface = self.get_surface()
        if surface:
            surface.set_skip_taskbar_hint(True)
            surface.set_skip_pager_hint(True)
            root = self.x.screen().root
            flags = 1 | 1 << 8 | 1 << 9 | 2 << 12           # north-west, x and y are given, asked by a tool
            message = event.ClientMessage(window=self.x.create_resource_object("window", surface.get_xid()), data=(
                32, [flags, *self.spot, 0, 0]), client_type=self.x.intern_atom("_NET_MOVERESIZE_WINDOW"))
            root.send_event(message, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
            self.x.flush()
        return False

    # A keyboard is here: typing searches at once (on the phone the field waits for a tap).
    def _type(self):
        self._search_focusable(True)
        self.search.grab_focus()
        return False

    def _unfocus(self):
        return False

    def _closed(self):
        self.closed = GLib.get_monotonic_time()
        return super()._closed()

    def populate(self):
        """And the right mouse button, as holding a finger."""
        super().populate()
        for rows in (self.flow, self.listbox):
            row = rows.get_first_child()
            while row:
                if row.app:
                    click = Gtk.GestureClick(button=3)
                    click.connect("pressed", lambda g, _n, _x, _y, r=row: self.app_menu(r))
                    row.button.add_controller(click)
                row = row.get_next_sibling()

    def app_menu(self, tile):
        with render.ours():
            super().app_menu(tile)

    def _launch_first(self, entry):
        if self._first_visible() is None and self.files.paths:
            self.files.open(self.files.paths[0])
        else:
            super()._launch_first(entry)

    def launch(self, app):
        """The phone apps by the dock: it knows their size and place."""
        self.dock("open", app.app_id, lambda is_phone: is_phone or launcher.AppGrid.launch(self, app))
        self.close_grid()


def look():
    shown, shell = Gdk.Display.get_default(), sizes.OPENDUO
    for load, what in (("load_from_path", os.path.join(shell, "duoshell", "style.css")), ("load_from_string", CSS)):
        css = Gtk.CssProvider()
        getattr(css, load)(what)
        Gtk.StyleContext.add_provider_for_display(shown, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    Gtk.IconTheme.get_for_display(shown).add_search_path(os.path.join(shell, "icons"))
    Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
