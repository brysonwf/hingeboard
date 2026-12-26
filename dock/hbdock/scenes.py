# SPDX-License-Identifier: GPL-2.0-or-later
"""The desktop's background changes by itself, through our photos or our own designs. A picture the owner chose elsewhere stays."""
import os
import time

from gi.repository import GLib

FOLDER = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "wallpaper"))
PHOTOS = "/usr/share/backgrounds/hingeboard"
KEY = "picture-filename"


def after(names, now):
    """The design that comes after this one."""
    names = sorted(names)
    return names[(names.index(now) + 1) % len(names)] if now in names else names[0] if names else None


class Scenes:
    def __init__(self, dock):
        self.dock, self.settings, self.since = dock, dock.window.glass.settings, time.monotonic()
        GLib.timeout_add_seconds(30, lambda: self.look() or True)

    def ours(self):
        """The folder the picture is from, if it is one of our two."""
        here = os.path.dirname(os.path.realpath(self.settings.get_string(KEY))) if self.settings else ""
        return here if here in (FOLDER, PHOTOS) else ""

    def look(self):
        """Is it time?"""
        wait = self.dock.settings["scene"] * 60
        if wait and self.ours() and time.monotonic() - self.since >= wait:
            self.next()

    def next(self):
        folder = self.ours() or (PHOTOS if os.path.isdir(PHOTOS) else FOLDER)
        name = self.settings and after([n for n in os.listdir(folder) if n.endswith(".jpg")],
                                       os.path.basename(self.settings.get_string(KEY)))
        if name:
            self.settings.set_string(KEY, os.path.join(folder, name))
        self.since = time.monotonic()
