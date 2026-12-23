# SPDX-License-Identifier: GPL-2.0-or-later
"""Files by name for the Start menu: `find` in the home folder, hidden ones left out. No index to keep, always up to date."""
import os

from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from .status import run

MOST = 8


def command(text, home):
    """The find command for a part of a name; what find would take as a pattern is meant literally."""
    literal = "".join("\\" + c if c in "*?[]\\" else c for c in text)
    return ["timeout", "3", "find", home, "-maxdepth", "8", "-mindepth", "1", "-name", ".*", "-prune", "-o",
            "-iname", f"*{literal}*", "-print"]


def open_path(path):
    try:
        context = Gdk.Display.get_default().get_app_launch_context()
        Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(path), context)
    except GLib.Error:                                      # no program for it: show where it is
        run(["caja", "--select", path])


class Files(Gtk.Box):
    """The found ones as rows; a click opens one."""

    def __init__(self, opened):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.opened, self.text, self.waiting = opened, "", 0
        self.set_no_show_all(True)

    def look(self, text):
        self.text = text.strip()
        if self.waiting:
            GLib.source_remove(self.waiting)
        self.waiting = GLib.timeout_add(200, self._find)     # after the typing

    def _find(self):
        self.waiting, asked, home = 0, self.text, GLib.get_home_dir()
        if len(asked) < 2:
            self._show([])
        else:
            run(command(asked, home), lambda out: self.text == asked and self._show(out.splitlines()[:MOST]))
        return False

    def _show(self, paths):
        for row in self.get_children():
            row.destroy()
        for path in paths:
            box = Gtk.Box(spacing=10)
            kind = "inode/directory" if os.path.isdir(path) else Gio.content_type_guess(path, None)[0]
            box.add(Gtk.Image(gicon=Gio.content_type_get_icon(kind), pixel_size=28))
            place = os.path.dirname(path).replace(GLib.get_home_dir(), "Home", 1)
            box.add(Gtk.Label(label=os.path.basename(path), ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=60))
            box.add(Gtk.Label(label=place, opacity=.55, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=40))
            button = Gtk.Button()
            button.add(box)
            button.connect("clicked", self._open, path)
            self.add(button)
            button.show_all()
        self.set_visible(bool(paths))

    def _open(self, _button, path):
        self.opened()
        open_path(path)


def downloads():
    """The Downloads folder, or None: where nobody set one up, GLib names the home folder."""
    path = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
    return path if path and os.path.isdir(path) and not os.path.samefile(path, GLib.get_home_dir()) else None
