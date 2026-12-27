# SPDX-License-Identifier: GPL-2.0-or-later
"""Hingeboard's dock (GTK 3: a dock window with a tray needs X11)."""
import gi

for _name, _version in (("Gtk", "3.0"), ("Gdk", "3.0"), ("GdkX11", "3.0"), ("PangoCairo", "1.0")):
    gi.require_version(_name, _version)
