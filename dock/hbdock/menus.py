# SPDX-License-Identifier: GPL-2.0-or-later
"""The right-click menus, each about its own icon, like a Mac's dock. The dock's settings: on the bar's ends and Start."""
import os

from gi.repository import Gdk, GLib, Gtk

from . import glass
from .apps import OPTIONAL, STAYS
from .files import open_path
from .quick import settings_page


def simple(*entries):
    """[(text, action)]: an action of None is only a line of text, None instead of a pair a separator."""
    menu = Gtk.Menu()
    for one in entries:
        entry = Gtk.MenuItem(label=one[0], sensitive=one[1] is not None) if one else Gtk.SeparatorMenuItem()
        if one and one[1]:
            entry.connect("activate", lambda _e, action=one[1]: action())
        menu.append(entry)
    return menu


def program(name, start, windows):
    """One of ours with a place of its own on the right."""
    if windows:                               # a click on its icon would close it when it is in front
        start = lambda: windows[0].activate(Gtk.get_current_event_time())  # noqa: E731
    rows = [(f"Open {name}", start)]
    if windows:
        rows += [None, ("Quit", lambda: [w.close(Gtk.get_current_event_time()) for w in windows])]
    return simple(*rows)


def folder_menu(path, remove):
    return simple(("Open in Files", lambda: open_path(path)), None, ("Remove from Dock", remove))


def recent(info, most=8):
    """The files this program opened last, from the list every GTK program writes to: [(name, uri)]."""
    program = os.path.basename(info.get_executable() or "")
    names = {str(n).lower() for n in (info.get_name(), info.get_display_name(), program) if n}
    found = [i for i in Gtk.RecentManager.get_default().get_items()
             if names & {a.lower() for a in i.get_applications()} and i.is_local() and i.exists()]
    return [(i.get_display_name(), i.get_uri()) for i in sorted(found, key=lambda i: -i.get_modified())[:most]]


def trash_menu(full, start):
    return simple(("Open", start), None, ("Empty Trash...", empty_trash if full else None))


def tell(text, more):
    note = Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
                             text=text, secondary_text=more)
    note.set_position(Gtk.WindowPosition.CENTER)
    note.connect("response", lambda *_: note.destroy())
    note.show_all()


def empty_trash():
    ask = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, text="Empty the Trash?",
                            secondary_text="Everything in it is deleted for good.")
    ask.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Empty Trash", Gtk.ResponseType.OK)
    ask.set_default_response(Gtk.ResponseType.CANCEL)
    ask.set_position(Gtk.WindowPosition.CENTER)

    def answer(_d, choice):
        ask.destroy()
        if choice == Gtk.ResponseType.OK:
            GLib.spawn_command_line_async("gio trash --empty")
    ask.connect("response", answer)
    ask.show_all()


def start_menu(dock, start):
    menu, settings = simple(("Open Start Menu", start), None), Gtk.MenuItem(label="Dock Settings")
    settings.set_submenu(dock_menu(Gtk.Menu(), dock))
    menu.append(settings)
    return menu


def app_menu(apps, app, launch, spread=None):
    menu = Gtk.Menu()

    def add(text, action):
        entry = Gtk.MenuItem(label=text)
        entry.connect("activate", lambda *_: action())
        menu.append(entry)

    for window in app.windows:
        entry = Gtk.CheckMenuItem(label=window.get_name()[:60], active=window.is_active())
        entry.connect("activate", lambda _e, w=window: w.activate(Gtk.get_current_event_time()))
        menu.append(entry)
    if app.windows:
        menu.append(Gtk.SeparatorMenuItem())
    if app.info:
        add("New Window" if app.windows else "Open", lambda: launch(app))
        for action in app.info.list_actions():
            if app.info.get_action_name(action).lower() not in ("new window", "open a new window"):
                add(app.info.get_action_name(action), lambda a=action: app.info.launch_action(
                    a, Gdk.Display.get_default().get_app_launch_context()))
        files = recent(app.info)
        if files:
            entry = Gtk.MenuItem(label="Open Recent")
            entry.set_submenu(simple(*((name[:60], lambda u=uri: app.info.launch_uris(
                [u], Gdk.Display.get_default().get_app_launch_context())) for name, uri in files)))
            menu.append(entry)
        movable = app.key not in apps.right and app.key != STAYS
        if movable or app.windows:
            menu.append(Gtk.SeparatorMenuItem())
        if movable:
            keep = Gtk.CheckMenuItem(label="Keep in Dock", active=app.pinned)
            keep.connect("toggled", lambda e: apps.pin(app.key, e.get_active()))
            menu.append(keep)
    if app.windows:
        if len(app.windows) > 1 and spread:
            add("Show All Windows", lambda: spread(app))
        if all(w.is_minimized() for w in app.windows):
            add("Show", lambda: apps.show(app, Gtk.get_current_event_time()))
        else:
            add("Hide", lambda: [w.minimize() for w in app.windows])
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
    """The dock's own settings: never in an icon's menu, only on the bar's ends and in Start's submenu."""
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

    choose(sub("Dock Size"),
           (("Small", 40), ("Medium", 48), ("Large", 56), ("Larger", 68), ("Huge", 84), ("Giant", 112)), "size")
    choose(sub("Magnification"), (("Off", 1.0), ("A little", 1.35), ("Normal", 1.7), ("A lot", 2.2)), "zoom")
    choose(sub("Dock Color"), [(c, c) for c in glass.TINTS], "color")
    scene = sub("Desktop Background")
    now = Gtk.MenuItem(label="Next Design")
    now.connect("activate", lambda _e: dock.scenes.next())
    scene.append(now)
    choose(scene, (("Change Every 5 Minutes", 5), ("Change Every 15 Minutes", 15), ("Change Every Hour", 60),
                   ("Do Not Change", 0)), "scene")
    hide = Gtk.CheckMenuItem(label="Hide Automatically", active=dock.settings["hide"])
    hide.connect("toggled", lambda e: dock.set(hide=e.get_active()))
    menu.append(hide)
    if dock.settings["order"]:
        back = Gtk.MenuItem(label="Put Icons Back in Order")
        back.connect("activate", lambda _e: dock.set(order=[]))
        menu.append(back)
    shown = sub("Show in Dock")
    for name in OPTIONAL:
        entry = Gtk.CheckMenuItem(label=name, active=name not in dock.settings["hidden"])
        entry.connect("toggled", lambda _e, n=name: toggle(n))
        shown.append(entry)
    return menu
