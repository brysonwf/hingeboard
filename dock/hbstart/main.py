# SPDX-License-Identifier: GPL-2.0-or-later
"""hingeboard-start: waits hidden, so that Start opens at once. The dock opens it (hbdock/openduo.py)."""
import os
import sys
import types

import gi

from . import render, sizes

DOCK = "org.hingeboard.Dock"


class Nothing:
    """OpenDuo places its menu with a Wayland layer; here it is an ordinary window."""
    def __getattr__(self, _name):
        return Nothing()

    def __call__(self, *_a, **_k):
        return Nothing()


def openduo():
    """OpenDuo's modules, and its idea of which programs belong in the menu: no desktop's name is set on the phone."""
    for part, version in (("Gtk", "4.0"), ("Gdk", "4.0"), ("GdkX11", "4.0")):
        gi.require_version(part, version)
    from gi.repository import Gio
    layer = types.ModuleType("gi.repository.Gtk4LayerShell")
    layer.__getattr__ = lambda _name: Nothing()
    sys.modules["gi.repository.Gtk4LayerShell"] = gi.repository.Gtk4LayerShell = layer
    desktop = os.environ.pop("XDG_CURRENT_DESKTOP", None)
    for info in Gio.AppInfo.get_all()[:1]:
        info.should_show()                                  # GLib reads the name once, now
    if desktop:
        os.environ["XDG_CURRENT_DESKTOP"] = desktop         # for the programs that start from here
    sys.dont_write_bytecode = True
    sys.path.insert(0, sizes.OPENDUO)


def main():
    if not sizes.openduo():
        return 1
    openduo()
    from gi.repository import Gio, GLib, Gtk

    from . import grid
    GLib.set_prgname("hingeboard-start")                    # its window's class: the dock shows no icon for it
    app = Gtk.Application(application_id="org.hingeboard.Start")
    state, one = Gio.SimpleAction.new_stateful("open", None, GLib.Variant("b", False)), {}

    def dock(method, app_id, done=None):
        def answered(bus, result):
            try:
                answer = bus.call_finish(result).unpack()[0]
            except GLib.Error:
                answer = False
            if done:
                done(answer)
        app.get_dbus_connection().call(DOCK, "/org/hingeboard/Dock/Start", "org.hingeboard.Dock.Start", method,
                                       GLib.Variant("(s)", (app_id,)), GLib.VariantType("(b)"), Gio.DBusCallFlags.NO_AUTO_START,
                                       2000, None, answered)

    def begin(_app):
        app.hold()
        os.environ.pop("GDK_SCALE", None)                   # ours alone, not the programs' that start from here
        grid.look()
        one["start"] = start = grid.Start(app, dock, lambda: state.set_state(GLib.Variant("b", one["start"].get_visible())))
        with render.ours():
            start.realize()
        grid.launcher.watch_apps(start.populate)
    toggle = Gio.SimpleAction.new("toggle", GLib.VariantType("(iiu)"))
    toggle.connect("activate", lambda _a, at: one["start"].toggle_at(*at.unpack()))
    app.add_action(state)
    app.add_action(toggle)
    app.connect("startup", begin)
    app.connect("activate", lambda _a: None)
    return app.run([])
