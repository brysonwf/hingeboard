# SPDX-License-Identifier: GPL-2.0-or-later
"""The files that a search in Start finds, as rows under the programs."""
import os

from gi.repository import Gio, GLib, Gtk, Pango

from .find import command

MOST = 4


class Files(Gtk.Box):
    def __init__(self, opened):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=["hb-files"], visible=False)
        self.opened, self.text, self.waiting, self.paths = opened, "", 0, []

    def look(self, text):
        self.text = text.strip()
        if self.waiting:
            GLib.source_remove(self.waiting)
        self.waiting = GLib.timeout_add(200, self._find)     # after the typing

    def _find(self):
        self.waiting, asked = 0, self.text
        if len(asked) < 2:
            self._show([])
            return False
        flags = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE
        find = Gio.Subprocess.new(command(asked, GLib.get_home_dir()), flags)

        def done(process, result):
            try:
                text = process.communicate_utf8_finish(result)[1] or ""
            except GLib.Error:                              # a name that is not UTF-8
                text = ""
            if self.text == asked:
                self._show(text.splitlines()[:MOST])
        find.communicate_utf8_async(None, None, done)
        return False

    def _show(self, paths):
        while self.get_first_child():
            self.remove(self.get_first_child())
        self.paths = paths
        for path in paths:
            row = Gtk.Box(spacing=12)
            kind = "inode/directory" if os.path.isdir(path) else Gio.content_type_guess(path, None)[0]
            row.append(Gtk.Image(gicon=Gio.content_type_get_icon(kind), pixel_size=28))
            row.append(Gtk.Label(label=os.path.basename(path), ellipsize=Pango.EllipsizeMode.MIDDLE))
            place = os.path.dirname(path).replace(GLib.get_home_dir(), "Home", 1)
            row.append(Gtk.Label(label=place, css_classes=["place"], ellipsize=Pango.EllipsizeMode.MIDDLE))
            button = Gtk.Button(child=row, can_focus=False)
            button.connect("clicked", lambda _b, p=path: self.open(p))
            self.append(button)
        self.set_visible(bool(paths))

    def open(self, path):
        self.opened()
        uri = GLib.filename_to_uri(path)
        try:
            Gio.AppInfo.launch_default_for_uri(uri, self.get_display().get_app_launch_context())
        except GLib.Error:                                  # no program for it: show where it is
            Gio.Subprocess.new(["caja", "--select", path], Gio.SubprocessFlags.NONE)
