# SPDX-License-Identifier: GPL-2.0-or-later
"""What opens above the dock: the start menu, the volume slider, small notes."""
from gi.repository import Gdk, Gio, GLib, Gtk

from . import icons

OWN = {"doorman.desktop": "doorman", "porchlight.desktop": "porchlight", "org.altbryson.Porchlight.desktop": "porchlight",
       "mate-terminal.desktop": "terminal", "caja-browser.desktop": "files"}          # as they look in the dock
CENTERS = ("matecc.desktop", "org.duo2os.Settings.desktop")


def belongs(info):
    """Pages of the control center are found there, not in Start."""
    return info.should_show() and ("Settings" not in (info.get_categories() or "").split(";") or info.get_id() in CENTERS)

CSS = b"""
window.hb { background: transparent; }
.hb-card { background: rgba(38,36,58,.97); border: 1px solid rgba(200,190,255,.35); border-radius: 16px; padding: 14px; }
.hb-card label { color: #fff; font-size: 14px; }
.hb-card entry { background: rgba(255,255,255,.12); color: #fff; border: none; border-radius: 10px; padding: 8px 12px;
  font-size: 16px; box-shadow: none; }
.hb-card button { background: transparent; border: none; box-shadow: none; border-radius: 12px; padding: 8px; }
.hb-card button:hover, .hb-card flowboxchild:selected button { background: rgba(255,255,255,.14); }
.hb-card flowboxchild, .hb-card flowbox, .hb-card scrolledwindow, .hb-card viewport { background: transparent; }
.hb-card scale trough { background: rgba(255,255,255,.2); border-radius: 4px; min-height: 8px; }
.hb-card scale highlight { background: #8f7bff; border-radius: 4px; }
"""


def style():
    css = Gtk.CssProvider()
    css.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 700)


class Card(Gtk.Window):
    """A rounded window above the dock that goes away when something else is clicked."""

    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, decorated=False, resizable=False, skip_taskbar_hint=True,
                         skip_pager_hint=True, type_hint=Gdk.WindowTypeHint.UTILITY)
        self.set_visual(self.get_screen().get_rgba_visual())
        self.get_style_context().add_class("hb")
        self.set_keep_above(True)
        self.card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.card.get_style_context().add_class("hb-card")
        self.add(self.card)
        self.closed = 0
        self.connect("focus-out-event", lambda *_: self.put_away())
        self.connect("key-press-event", lambda _w, e: e.keyval == Gdk.KEY_Escape and self.put_away())
        self.connect("delete-event", lambda *_: self.put_away() or True)

    def put_away(self):
        if self.get_visible():
            self.closed = GLib.get_monotonic_time()
            self.hide()

    def toggle(self, x, bottom, stamp=0):
        """Above the point (x, bottom); the click that closed it by taking the focus must not open it again."""
        if self.get_visible() or GLib.get_monotonic_time() - self.closed < 300000:
            self.put_away()
            return
        self.card.show_all()
        _least, want = self.get_preferred_size()
        screen = self.get_screen().get_width()
        self.move(int(max(8, min(x - want.width / 2, screen - want.width - 8))), int(bottom - want.height - 10))
        self.show()
        self.present_with_time(stamp or Gdk.CURRENT_TIME)


class Volume(Card):
    def __init__(self, status):
        super().__init__()
        self.status, self.busy = status, False
        row = Gtk.Box(spacing=12)
        self.mute = Gtk.Button(label="Mute")
        self.mute.connect("clicked", lambda *_: (status.toggle_mute(), self.update()))
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.scale.set_size_request(280, -1)
        self.scale.set_draw_value(False)
        self.scale.connect("value-changed", self._moved)
        self.number = Gtk.Label(width_chars=5)
        for child in (self.mute, self.scale, self.number):
            row.pack_start(child, False, False, 0)
        self.card.add(row)

    def _moved(self, scale):
        if not self.busy:
            self.status.set_volume(scale.get_value())
            self.number.set_text(f"{self.status.volume}%")

    def update(self):
        self.busy = True
        self.scale.set_value(self.status.volume)
        self.busy = False
        self.number.set_text(f"{self.status.volume}%")
        self.mute.set_label("Unmute" if self.status.muted else "Mute")


class Note(Card):
    def __init__(self):
        super().__init__()
        self.label = Gtk.Label(xalign=0)
        self.card.add(self.label)

    def say(self, text):
        self.label.set_text(text)


class Start(Card):
    """Every program, with a search box; Enter opens the first one found."""

    def __init__(self, apps):
        super().__init__()
        self.apps = apps
        self.search = Gtk.SearchEntry(placeholder_text="Search")
        self.search.connect("search-changed", lambda *_: self.flow.invalidate_filter())
        self.search.connect("activate", lambda *_: self._first())
        self.flow = Gtk.FlowBox(homogeneous=True, min_children_per_line=7, max_children_per_line=7,
                                selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START)
        self.flow.set_filter_func(self._match)
        view = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=620, min_content_width=940)
        view.add(self.flow)
        foot = Gtk.Box(spacing=8, halign=Gtk.Align.END)
        for text, command in (("Settings", "mate-control-center"), ("Lock", "duo-lock"),
                              ("Restart or shut down", "mate-session-save --shutdown-dialog")):
            if GLib.find_program_in_path(command.split()[0]):
                button = Gtk.Button(label=text)
                button.connect("clicked", self._run, command)
                foot.add(button)
        for child in (self.search, view, foot):
            self.card.add(child)
        self.fill()

    def fill(self):
        for child in self.flow.get_children():
            child.destroy()
        for info in sorted(Gio.AppInfo.get_all(), key=lambda a: a.get_display_name().lower()):
            if not belongs(info):
                continue
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            glyph = icons.GLYPHS.get(OWN.get(info.get_id()))
            image = Gtk.Image(surface=icons.tile(glyph, 48)) if glyph else Gtk.Image(gicon=info.get_icon(), pixel_size=48)
            label = Gtk.Label(label=info.get_display_name(), width_chars=13, max_width_chars=13, ellipsize=3)
            box.add(image)
            box.add(label)
            button = Gtk.Button(tooltip_text=info.get_description() or info.get_display_name())
            button.add(box)
            button.info = info
            button.connect("clicked", lambda b: self._open(b.info))
            button.connect("button-press-event", self._keep)
            self.flow.add(button)

    def _keep(self, button, event):
        """Right-click: keep it in the dock, or not."""
        if event.button != 3:
            return False
        key = button.info.get_id()
        pinned, self.menu = key in self.apps.pins, Gtk.Menu(attach_widget=button)
        entry = Gtk.MenuItem(label="Remove from Dock" if pinned else "Keep in Dock")
        entry.connect("activate", lambda *_: self.apps.pin(key, not pinned))
        self.menu.append(entry)
        self.menu.show_all()
        self.menu.popup_at_pointer(event)
        return True

    def _match(self, child):
        info, text = child.get_child().info, self.search.get_text().lower().strip()
        return not text or text in f"{info.get_display_name()} {info.get_description()} {info.get_id()}".lower()

    def _first(self):
        for child in self.flow.get_children():
            if self._match(child):
                self._open(child.get_child().info)
                return

    def _open(self, info):
        self.put_away()
        info.launch([], self.get_display().get_app_launch_context())

    def _run(self, _button, command):
        self.put_away()
        GLib.spawn_command_line_async(command)

    def toggle(self, x, bottom, stamp=0):
        self.search.set_text("")
        self.search.grab_focus()
        super().toggle(x, bottom, stamp)
