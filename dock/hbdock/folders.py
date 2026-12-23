# SPDX-License-Identifier: GPL-2.0-or-later
"""The Downloads folder in the dock: its newest files as a grid. A click opens one, and they can be dragged out."""
import os

import cairo
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from . import menus
from .files import open_path
from .panels import Card
from .status import run

MOST, ACROSS = 20, 5
HALF = (".part", ".crdownload", ".tmp")       # still coming


def downloads():
    """The folder, or None: where nobody set one up, GLib names the home folder."""
    path = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
    return path if path and os.path.isdir(path) and not os.path.samefile(path, GLib.get_home_dir()) else None


def newest(path, most=MOST):
    try:
        with os.scandir(path) as found:
            files = [(e.stat(follow_symlinks=False).st_mtime, e.path) for e in found
                     if not e.name.startswith(".") and not e.name.endswith(HALF)]
    except OSError:
        return []
    return [p for _t, p in sorted(files, reverse=True)[:most]]


def picture(path):
    """Its small picture if the file manager has made one, else the icon of its kind."""
    try:
        info = Gio.File.new_for_path(path).query_info("standard::icon,thumbnail::path", Gio.FileQueryInfoFlags.NONE, None)
    except GLib.Error:
        return Gio.ThemedIcon.new("text-x-generic")
    small = info.get_attribute_byte_string("thumbnail::path")
    return Gio.FileIcon.new(Gio.File.new_for_path(small)) if small else info.get_icon()


class Folder(Card):
    def __init__(self, path):
        super().__init__()
        self.path = path
        head = Gtk.Box(spacing=12)
        head.pack_start(Gtk.Label(label=os.path.basename(path), xalign=0), True, True, 0)
        everything = Gtk.Button(label="Open in Files")
        everything.connect("clicked", lambda *_: (self.put_away(), open_path(path)))
        head.pack_end(everything, False, False, 0)
        self.flow = Gtk.FlowBox(homogeneous=True, min_children_per_line=ACROSS, max_children_per_line=ACROSS,
                                selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START)
        self.empty = Gtk.Label(label="Nothing here yet", opacity=.6, no_show_all=True)
        for child in (head, self.empty, self.flow):
            self.card.add(child)
        self.set_size_request(640, -1)

    def toggle(self, x, bottom, stamp=0):
        for child in self.flow.get_children():
            child.destroy()
        files = newest(self.path)
        for path in files:
            self.flow.add(self._button(path))
        self.empty.set_visible(not files)
        super().toggle(x, bottom, stamp)

    def _button(self, path):
        name = os.path.basename(path)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.add(Gtk.Image(gicon=picture(path), pixel_size=64))
        box.add(Gtk.Label(label=name, width_chars=13, max_width_chars=13, ellipsize=Pango.EllipsizeMode.MIDDLE))
        button = Gtk.Button(tooltip_text=name)
        button.add(box)
        button.connect("clicked", lambda *_: (self.put_away(), open_path(path)))
        button.connect("button-press-event", self._menu, path)
        button.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, [Gtk.TargetEntry.new("text/uri-list", 0, 0)],
                               Gdk.DragAction.COPY | Gdk.DragAction.MOVE)
        button.drag_source_set_icon_gicon(picture(path))
        button.connect("drag-data-get", lambda _b, _c, data, _i, _t: data.set_uris([GLib.filename_to_uri(path)]))
        button.connect("drag-begin", lambda *_: self._aside(True))
        button.connect("drag-end", lambda *_: (self.put_away(), self._aside(False)))
        return button

    def _aside(self, on):
        """A file is on its way out: the card is not to be seen, nor in the way (hiding it would end the drag)."""
        self.set_opacity(0 if on else 1)
        self.input_shape_combine_region(cairo.Region() if on else None)

    def _menu(self, _button, event, path):
        if event.button != 3:
            return False

        def trash():
            self.put_away()
            try:
                Gio.File.new_for_path(path).trash(None)
            except GLib.Error as err:
                menus.tell(f"{os.path.basename(path)} could not go to the Trash.", err.message)
        self.menu = menus.simple(("Open", lambda: (self.put_away(), open_path(path))),
                                 ("Show in Files", lambda: (self.put_away(), run(["caja", "--select", path]))),
                                 None, ("Move to Trash", trash))
        self.menu.show_all()
        self.menu.popup_at_pointer(event)
        return True
