# SPDX-License-Identifier: GPL-2.0-or-later
"""Files dropped on the dock: on a program it opens them, on the Trash they go there."""
import os

from gi.repository import Gdk, Gio, GLib, Gtk

from . import layout, menus

LIST = Gtk.TargetEntry.new("text/uri-list", 0, 0)


def kind(uri):
    """A file's type by its name (nothing is read), or the type programs use for a link."""
    scheme = GLib.uri_parse_scheme(uri)
    if scheme != "file":
        return f"x-scheme-handler/{scheme}"
    path = GLib.filename_from_uri(uri)[0]
    return "inode/directory" if os.path.isdir(path) else Gio.content_type_guess(path, None)[0]


def opens(info, uris):
    """Whether this program can open all of them. uris None: not known yet."""
    if not info or not (info.supports_uris() or info.supports_files()):
        return False
    known = info.get_supported_types()
    return not uris or not known or all(any(Gio.content_type_is_a(kind(u), k) for k in known) for u in uris)


class Drops:
    def __init__(self, window):
        self.window, self.uris, self.asked, self.dropped = window, None, False, None
        window.drag_dest_set(0, [LIST], Gdk.DragAction.COPY | Gdk.DragAction.MOVE | Gdk.DragAction.LINK)
        window.connect("drag-motion", self._motion)
        window.connect("drag-leave", self._leave)
        window.connect("drag-drop", self._drop)
        window.connect("drag-data-received", self._data)

    def _what(self, x):
        """(tile, what would happen) under the pointer; (tile, None): nothing."""
        i = layout.hit(self.window.places, x)
        tile = None if i is None else self.window.tiles[i]
        if tile and tile.key == "trash" and all(u.startswith("file:") for u in self.uris or ()):
            return tile, "Move to Trash"
        if tile and tile.app and opens(tile.app.info, self.uris):
            return tile, f"Open with {tile.app.name}"
        return tile, None

    def _target(self, context):
        return self.window.drag_dest_find_target(context, None)

    def _motion(self, window, context, x, _y, stamp):
        target = self._target(context)
        if target.name() == "NONE":
            return False
        if not self.asked:
            self.asked = True
            window.drag_get_data(context, target, stamp)
        window.hold(x, self._what(x)[1])
        offered = context.get_actions()
        action = Gdk.DragAction.COPY if offered & Gdk.DragAction.COPY else context.get_suggested_action()
        Gdk.drag_status(context, action if window.hint else 0, stamp)
        return True

    def _leave(self, window, _context, _stamp):
        self.uris, self.asked = None, False
        window.hold(None, None)

    def _drop(self, window, context, x, _y, stamp):
        self.dropped = x
        window.drag_get_data(context, self._target(context), stamp)
        return True

    def _data(self, _window, context, _x, _y, data, _info, stamp):
        self.uris = data.get_uris() or None
        if self.dropped is None:
            return
        x, self.dropped = self.dropped, None
        tile, does = self._what(x)
        Gtk.drag_finish(context, bool(does and self.uris), False, stamp)
        uris, self.uris = self.uris, None
        if does and uris:
            self.do(tile, uris)

    def do(self, tile, uris):
        if tile.key == "trash":
            for uri in uris:
                Gio.File.new_for_uri(uri).trash_async(GLib.PRIORITY_DEFAULT, None, self._gone)
            return
        try:
            tile.app.info.launch_uris(uris, self.window.get_display().get_app_launch_context())
        except GLib.Error as err:
            menus.tell(f"{tile.app.name} could not open it.", err.message)

    @staticmethod
    def _gone(file, result):
        try:
            file.trash_finish(result)
        except GLib.Error as err:
            menus.tell(f"{file.get_basename()} could not go to the Trash.", err.message)
