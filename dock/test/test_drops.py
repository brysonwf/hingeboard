# SPDX-License-Identifier: GPL-2.0-or-later
"""Files on the dock: which program takes which, the Trash, Downloads, recent files. Needs a display."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    from hbdock import drops, menus
    from gi.repository import Gtk
    if not Gtk.init_check()[0]:
        raise ImportError("no display")
except (ImportError, ValueError) as e:
    raise unittest.SkipTest(str(e)) from e


def program(*types, files=True):
    return mock.Mock(**{"supports_uris.return_value": files, "supports_files.return_value": False,
                        "get_supported_types.return_value": list(types), "get_executable.return_value": "/usr/bin/eom",
                        "get_name.return_value": "Eye", "get_display_name.return_value": "Eye of MATE"})


class Files(unittest.TestCase):
    def test_who_opens_what(self):
        picture, page, both = "file:///a/x.png", "https://example.org/", ["file:///a/x.png", "file:///a/x.pdf"]
        self.assertTrue(drops.opens(program("image/png"), [picture]))
        self.assertFalse(drops.opens(program("image/png"), both))
        self.assertTrue(drops.opens(program("text/plain"), ["file:///a/x.py"]))
        self.assertTrue(drops.opens(program("x-scheme-handler/https"), [page]))
        self.assertFalse(drops.opens(program("image/png"), [page]))
        self.assertFalse(drops.opens(program(files=False), [picture]))
        self.assertFalse(drops.opens(None, [picture]))
        self.assertTrue(drops.opens(program(), None))

    def test_recent_files_of_this_program(self):
        def item(name, programs, when, there=True):
            return mock.Mock(**{"get_display_name.return_value": name, "get_uri.return_value": "file:///" + name,
                                "get_applications.return_value": programs, "get_modified.return_value": when,
                                "exists.return_value": there})
        items = [item("a", ["Eye of MATE"], 1), item("b", ["eom"], 2), item("c", ["Pluma"], 3),
                 item("d", ["eom"], 4, False)]
        manager = mock.Mock(**{"get_items.return_value": items})
        with mock.patch.object(Gtk.RecentManager, "get_default", return_value=manager):
            self.assertEqual([n for n, _u in menus.recent(program())], ["b", "a"])


if __name__ == "__main__":
    unittest.main()
