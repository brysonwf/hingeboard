#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""The dock built on OpenDuo's real taskbar, with a stand-in shell on a 4K monitor: does it still fit this OpenDuo?
  GDK_BACKEND=x11 xvfb-run -a -s "-screen 0 3840x2160x24" python3 taskbar/test/gtk_dock.py FOLDER-WITH-duoshell"""
import importlib
import os
import sys
import types

import gi

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [sys.argv[1], os.path.join(HERE, "..")]
sys.dont_write_bytecode = True
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

taskbar = importlib.import_module("duoshell.taskbar")
hbtaskbar = importlib.import_module("hbtaskbar")
deskdock = importlib.import_module("hbtaskbar.deskdock")
called = []


class NoLayerShell:
    def __getattr__(self, _name):
        return self

    def __call__(self, *_args, **_kwargs):
        return None


class Shell:
    wc_state = {"windows": [{"id": 1, "app_id": "foot", "minimized": False, "placement": {"output": "DP-1"}}]}
    pinned, homes, desk_menus, quicks = ["foot.desktop"], {}, {}, {}
    notifications = types.SimpleNamespace(store=types.SimpleNamespace(newest_first=lambda: [1, 2]))
    state = {"wifi": {"state": "connected", "rssi": -60, "ssid": "net"}, "battery": (89, "Charging"), "bluetooth": True,
             "mobile": {"tech": "lte", "quality": 80, "operator": "T-Mobile", "state": "registered"}}

    def app_index(self):
        return {"foot.desktop": ("foot", "foot")}, {}

    def desk_menu_for(self, _name):
        return None

    def quick_for(self, _name):
        return None

    def __getattr__(self, name):
        return lambda *a, **_k: called.append(name)


def main():
    taskbar.LayerShell = deskdock.LayerShell = NoLayerShell()
    app = Gtk.Application(application_id="org.altbryson.DockTest")
    app.register(None)
    screen = Gdk.Display.get_default().get_monitors().get_item(0)
    monitor = types.SimpleNamespace(get_connector=lambda: "DP-1", get_geometry=screen.get_geometry, connect=lambda *_a: 0)
    dock = hbtaskbar.look(taskbar.Taskbar, wanted=lambda _output: True)(app, Shell(), monitor)
    assert isinstance(dock, deskdock.DeskDock), "the plain taskbar came instead"
    dock.set_default_size(screen.get_geometry().width, dock.tall() + 60)
    dock.update(Shell.state)
    dock.populate(True)
    dock.present()
    loop = GLib.MainLoop()
    GLib.timeout_add(1500, loop.quit)
    loop.run()
    assert dock.size >= 32 and dock.count() >= 8, (dock.size, dock.count())
    dock.open_start()
    dock.open_quick()
    assert {"toggle_desk_menu", "toggle_quick"} <= set(called), called
    dock.hides = True
    dock._go()
    assert dock.away
    dock.come()
    assert not dock.away
    dock.show_toast("Pinned")
    print(f"ok: {dock.count()} icons of {dock.size} px")


main()
