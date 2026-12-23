# SPDX-License-Identifier: GPL-2.0-or-later
"""The right-click menu of a program: the normal GTK menu, with what a Mac's dock has in it."""
from gi.repository import Gdk, GLib, Gtk

from . import glass
from .quick import settings_page


def app_menu(apps, app, launch):
    menu = Gtk.Menu()

    def add(text, action):
        entry = Gtk.MenuItem(label=text)
        entry.connect("activate", lambda *_: action())
        menu.append(entry)

    for window in app.windows:
        add(window.get_name()[:60], lambda w=window: w.activate(Gtk.get_current_event_time()))
    if app.windows:
        menu.append(Gtk.SeparatorMenuItem())
    if app.info:
        add("New Window" if app.windows else "Open", lambda: launch(app))
        for action in app.info.list_actions():
            if app.info.get_action_name(action).lower() not in ("new window", "open a new window"):
                add(app.info.get_action_name(action), lambda a=action: app.info.launch_action(
                    a, Gdk.Display.get_default().get_app_launch_context()))
        menu.append(Gtk.SeparatorMenuItem())
        if app.key not in apps.right:
            add("Remove from Dock" if app.pinned else "Keep in Dock", lambda: apps.pin(app.key, not app.pinned))
    if app.windows:
        add("Quit", lambda: [w.close(Gtk.get_current_event_time()) for w in app.windows])
    return menu


def bluetooth_menu(blue):
    menu = Gtk.Menu()
    power = Gtk.CheckMenuItem(label="Bluetooth", active=blue.on)
    power.connect("toggled", lambda e: blue.power(e.get_active()))
    menu.append(power)
    for one in blue.devices() if blue.on else ():
        entry = Gtk.CheckMenuItem(label=one["name"], active=one["on"])
        entry.connect("toggled", lambda _e, d=one: blue.switch(d))
        menu.append(entry)
    manager = settings_page("bluetooth")
    if manager:
        menu.append(Gtk.SeparatorMenuItem())
        entry = Gtk.MenuItem(label="Add a device...")
        entry.connect("activate", lambda _e: GLib.spawn_command_line_async(manager))
        menu.append(entry)
    menu.show_all()
    return menu


def radio_menu(state, text, page):
    """Wi-Fi's or the mobile network's own menu: how it is, and the settings this system has for it."""
    menu = Gtk.Menu()
    menu.append(Gtk.MenuItem(label=state, sensitive=False))
    command = settings_page(page)
    if command:
        menu.append(Gtk.SeparatorMenuItem())
        entry = Gtk.MenuItem(label=text)
        entry.connect("activate", lambda _e: GLib.spawn_command_line_async(command))
        menu.append(entry)
    menu.show_all()
    return menu


def dock_menu(menu, dock):
    """The dock's own settings, at the end of every menu (alone when the bar itself is right-clicked)."""
    def sub(text):
        entry, inner = Gtk.MenuItem(label=text), Gtk.Menu()
        entry.set_submenu(inner)
        menu.append(entry)
        return inner

    def choose(inner, choices, key):
        for text, value in choices:
            entry = Gtk.CheckMenuItem(label=text, draw_as_radio=True, active=dock.settings[key] == value)
            entry.connect("toggled", lambda _e, v=value: dock.set(**{key: v}))
            inner.append(entry)

    def toggle(name):
        hidden = dock.settings["hidden"]
        dock.set(hidden=[h for h in hidden if h != name] if name in hidden else [*hidden, name])

    if menu.get_children():
        menu.append(Gtk.SeparatorMenuItem())
    choose(sub("Dock Size"),
           (("Small", 40), ("Medium", 48), ("Large", 56), ("Larger", 68), ("Huge", 84), ("Giant", 112)), "size")
    choose(sub("Magnification"), (("Off", 1.0), ("A little", 1.35), ("Normal", 1.7), ("A lot", 2.2)), "zoom")
    choose(sub("Dock Color"), [(c, c) for c in glass.TINTS], "color")
    hide = Gtk.CheckMenuItem(label="Hide Automatically", active=dock.settings["hide"])
    hide.connect("toggled", lambda e: dock.set(hide=e.get_active()))
    menu.append(hide)
    shown = sub("Show in Dock")
    for name in ("Google Voice", "Doorman", "Doorman's number", "Porchlight", "Bluetooth", "Bluetooth devices", "Network",
                 "Mobile network", "Sound", "Battery", "Notifications", "Settings",
                 "Calendar", "Clock"):
        entry = Gtk.CheckMenuItem(label=name, active=name not in dock.settings["hidden"])
        entry.connect("toggled", lambda _e, n=name: toggle(n))
        shown.append(entry)
