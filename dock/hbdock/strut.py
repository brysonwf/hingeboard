# SPDX-License-Identifier: GPL-2.0-or-later
"""Room for the dock at the bottom of the screen."""
from Xlib import Xatom, display


def reserve(xid, room, left, right):
    """Maximized windows end above the bar (a "strut"; GDK cannot set one from Python, so Xlib does)."""
    d = display.Display()
    w = d.create_resource_object("window", xid)
    w.change_property(d.intern_atom("_NET_WM_STRUT_PARTIAL"), Xatom.CARDINAL, 32,
                      [0, 0, 0, room] + [0] * 6 + [max(0, left), right])
    w.change_property(d.intern_atom("_NET_WM_STRUT"), Xatom.CARDINAL, 32, [0, 0, 0, room])
    d.sync()
    d.close()
