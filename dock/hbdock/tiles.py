# SPDX-License-Identifier: GPL-2.0-or-later
"""What is in the dock, left to right, and what a click on each does."""
import json
import os
import time

from gi.repository import Gio, GLib, Gtk, Wnck

from . import icons, layout, menus, order, simcard
from .status import card
from .apps import STAYS
from .files import downloads, open_path
from .quick import settings_page

VOICE = "google-voice-tray"
DOORMAN, SEEN = "doorman-window", os.path.join(GLib.get_user_config_dir(), "hingeboard", "doorman-seen")
PORCHLIGHT = "org.altbryson.Porchlight"                     # its icon in the theme
MESSAGES = os.path.expanduser("~/Voicemail")
CLASSES = (DOORMAN, "app.doorman.window", VOICE, "org.altbryson.porchlight", "porchlight", "opensnitch-ui")


def ours(window):
    """Windows that belong to a tray tile."""
    return (window.get_class_group_name() or "").lower() in CLASSES


class Tile:
    def __init__(self, key, name, glyph=None, icon=None, click=None, menu=None, app=None, badge=0, live=None):
        self.key, self.name, self.glyph, self.icon, self.click, self.menu = key, name, glyph, icon, click, menu
        self.app, self.badge, self.live = app, badge, live
        self.width = layout.SIZE

    def surface(self, size):
        return icons.tile(self.glyph, size, self.live) if self.glyph else icons.themed(self.icon, size, self.key)


def new_messages():
    """Voice messages and texts since Doorman was last opened from here."""
    seen = os.path.getmtime(SEEN) if os.path.exists(SEEN) else 0
    count = 0
    try:
        for name in os.listdir(MESSAGES):
            path = os.path.join(MESSAGES, name)
            if name.endswith(".json") and os.path.getmtime(path) > seen:
                with open(path) as f:
                    count += bool(json.load(f).get("seconds", 1))
        with open(os.path.join(MESSAGES, "texts.log")) as f:
            for line in f:
                if line.count("\t") < 3:
                    continue
                when, way, _number, text = line.rstrip("\n").split("\t", 3)
                if way == "in" and not text.startswith("//VVM"):
                    count += time.mktime(time.strptime(when, "%Y-%m-%d %H:%M:%S")) > seen
    except (OSError, ValueError, AttributeError):
        pass
    return count


def trash_full():
    try:
        with os.scandir(os.path.join(GLib.get_user_data_dir(), "Trash", "files")) as found:
            return any(found)
    except OSError:
        return False


def trash_title():
    """What the file manager calls the trash, in the owner's language."""
    try:
        return Gio.File.new_for_uri("trash:///").query_info("standard::display-name", 0, None).get_display_name()
    except GLib.Error:
        return "Trash"


def start_program(command):
    def click(_event):
        GLib.spawn_command_line_async(command)
    return click


class Tiles:
    def __init__(self, dock):
        self.dock = dock
        dock.apps.screen.connect("window-opened", lambda _s, w: self.attach(w))
        self.trash = Gio.File.new_for_path(os.path.join(GLib.get_user_data_dir(), "Trash", "files")).monitor_directory(
            Gio.FileMonitorFlags.NONE, None)
        self.trash.connect("changed", lambda *_: dock.apps.changed())

    def find(self, name):
        windows = self.dock.apps.screen.get_windows()
        return next((w for w in windows if (w.get_class_group_name() or "").lower() == name), None)

    def windows(self, key):
        """The windows that belong to a tray tile."""
        words = {"doorman": "doorman", "porchlight": "porchlight", "voice": "google-voice"}.get(key)
        return [w for w in self.dock.apps.screen.get_windows() if words and ours(w)
                and words in (w.get_class_group_name() or "").lower()]

    def attach(self, window):
        """Doorman and Google Voice open on their tile."""
        key = {DOORMAN: "doorman", VOICE: "voice"}.get((window.get_class_group_name() or "").lower())
        if not key:
            return
        x, bottom = self.dock.above(key)
        _x, _y, width, height = window.get_geometry()
        left = max(0, min(x - width // 2, self.dock.screen_width - width))
        window.set_skip_tasklist(True)
        window.set_geometry(Wnck.WindowGravity.STATIC, Wnck.WindowMoveResizeMask.X | Wnck.WindowMoveResizeMask.Y,
                            int(left), int(bottom - height - 8), width, height)

    def doorman(self, event):
        os.makedirs(os.path.dirname(SEEN), exist_ok=True)
        with open(SEEN, "w"):
            pass
        window = self.find(DOORMAN)
        if window is None:
            GLib.spawn_command_line_async(DOORMAN)
        elif window.is_active() or not window.is_minimized() and window.get_workspace() is None:
            window.close(event.time)
        else:
            self.attach(window)
            window.activate(event.time)

    def open_trash(self, stamp):
        """Its window to the front if there is one: Caja opens another at every start."""
        title = trash_title()
        window = next((w for w in self.dock.apps.screen.get_windows()
                       if (w.get_class_group_name() or "").lower() == "caja" and w.get_name() == title), None)
        if window:
            window.activate(stamp)
        else:
            start_program("caja trash:///")(None)

    def voice(self, items, stamp):
        """Its window: Messages. In front already: away, as Doorman."""
        window = self.find(VOICE)
        if window and window.is_active():
            window.close(stamp)
        elif window:
            window.activate(Gtk.get_current_event_time())
        else:
            next((i for i in items if "messages" in i.title.lower()), items[0]).activate()

    def voice_menu(self, items):
        def build(_event):
            menu = Gtk.Menu()
            for item in items:
                entry = Gtk.MenuItem(label=item.title.replace("Google Voice - ", ""))
                entry.connect("activate", lambda _m, i=item: i.activate())
                menu.append(entry)
            return menu
        return build

    def all(self):
        """Hard drive and Start | programs | settings | Downloads and Trash, or as the owner dragged them (order.py)."""
        d, g = self.dock, icons.GLYPHS
        start = Tile("start", "Start", None, Gio.ThemedIcon.new_from_names(["hingeboard-apps", "view-app-grid"]), click=d.open_start,
                     menu=lambda _e: menus.start_menu(d, d.open_start))
        apps, files, opened = [], [], []
        for app in d.apps.items():
            glyph, live = (icons.cpu(d.status.cpu), "cpu") if app.glyph == "monitor" else (g.get(app.glyph), None)
            name = f"Activity: processor {d.status.cpu[-1]}%" if live else app.name
            icon = app.info.get_icon() if app.info else Gio.ThemedIcon.new(app.key)
            if app.key == STAYS:                # the file manager is the hard drive, as on a Mac
                name, glyph, icon = "Hard Drive", None, Gio.ThemedIcon.new("drive-harddisk")
            (files if app.key == STAYS else apps if app.pinned else opened).append(Tile(app.key, name, glyph, icon, app=app, live=live))
        hard, s = self.system(g), d.status
        urgent = {"in-use"} | {t.key for t in hard if t.key == "notices" and t.badge or t.app and t.app.windows}
        if s.percent is not None and s.percent <= 20 and not s.charging:
            urgent.add("battery")
        groups = [*files, start], apps + self.tray(g) + self.calendar(), hard, self.folders()
        self.order = order.merged([[t.key for t in group] for group in groups], d.settings["order"])
        tiles, names = {t.key: t for group in (*groups, opened) for t in group}, {t.key for t in hard}
        self.opened = [t.key for t in opened]               # not kept: at the right end, in the order they came
        self.second = [tiles[k] for k in order.second(self.order, names)]
        return [tiles[k] for k in order.shown(self.order, order.first(tiles, names, urgent), self.opened)]

    def move(self, tile, to):
        """Dragged along the dock, onto the icon or line `to`. A program that only runs is kept in the dock then."""
        if to in self.opened:                               # behind the trash nothing has a place of its own
            return
        mine = self.order if tile.key in self.order else [*self.order, tile.key]
        new = order.moved(mine, tile.key, to)
        if new != self.order:
            self.dock.settings["order"] = new
            if tile.app and tile.app.info and not tile.app.pinned and tile.key not in self.dock.apps.right:
                self.dock.apps.pin(tile.key, True)
            else:
                self.dock.apps.save()
            self.dock.update()                # at once: the next move of the hand needs the new places

    def calendar(self):
        """Among the programs, with today's date on it."""
        app, now = self.dock.apps.right.get("org.gnome.Calendar.desktop"), time.localtime()
        return [Tile(app.key, time.strftime("%A, %B %-d", now), icons.calendar(time.strftime("%b", now), now.tm_mday),
                     app=app)] if app else []

    def folders(self):
        d, out = self.dock, []
        path = downloads()
        if path and d.shows("Downloads"):
            out.append(Tile("downloads", "Downloads", None, Gio.ThemedIcon.new("folder-download"),
                            click=lambda _e: open_path(path),
                            menu=lambda _e: menus.folder_menu(path, lambda: d.set(
                                hidden=[*d.settings["hidden"], "Downloads"]))))
        full = trash_full()
        name = "user-trash-full" if full else "user-trash"
        out.append(Tile("trash", "Trash" if full else "Trash is empty", None, Gio.ThemedIcon.new(name),
                        click=lambda e: self.open_trash(e.time),
                        menu=lambda _e: menus.trash_menu(full, lambda: self.open_trash(Gtk.get_current_event_time()))))
        return out

    def tray(self, g):
        d, out = self.dock, []
        voice = d.tray.named("google voice", "google chat")
        if voice and d.shows("Google Voice"):
            new = any(i.colourful() for i in voice)
            out.append(Tile("voice", "Google Voice" + (": something new" if new else ""), g["voice-new" if new else "voice"],
                            click=lambda e: self.voice(voice, e.time), menu=self.voice_menu(voice)))
        if d.shows("Doorman") and GLib.find_program_in_path(DOORMAN):
            new = new_messages()                            # the light on its answering machine is on
            icon = Gio.ThemedIcon.new_from_names(["app.doorman-new", "app.doorman"][not new:])
            out.append(Tile("doorman", f"Doorman: {new} new" if new else "Doorman", None, icon, click=self.doorman,
                            menu=lambda e: menus.program("Doorman", lambda: self.doorman(e), self.windows("doorman")),
                            badge=new if d.shows("Doorman's number") else 0))
        if d.shows("Porchlight") and GLib.find_program_in_path("porchlight"):
            own = Gtk.IconTheme.get_default().has_icon(PORCHLIGHT)      # not there: our drawn shield
            out.append(Tile("porchlight", "Porchlight", None if own else g["porchlight"],
                            Gio.ThemedIcon.new(PORCHLIGHT) if own else None, click=start_program("porchlight"),
                            menu=lambda _e: menus.program("Porchlight", lambda: start_program("porchlight")(None),
                                                          self.windows("porchlight"))))
        for key, item in list(d.tray.items.items()):
            if item not in voice and item.props and "opensnitch" not in str(item.props.get("Id")):
                out.append(Tile(key, item.title, None, item.gicon(), click=lambda e, i=item: i.activate(e, d.window.settle),
                                menu=lambda e, i=item: i.popup(e, d.window.settle)))
        return out

    def bluetooth(self):
        d, blue = self.dock, self.dock.blue
        if not blue.adapter:
            return []
        out = []
        if d.shows("Bluetooth devices") and blue.on:
            for one in blue.devices():
                state = "connecting..." if one["path"] in blue.busy else "connected" if one["on"] else "not connected"
                level = f", battery {one['battery']}%" if one["battery"] is not None and one["on"] else ""
                out.append(Tile("bt" + one["path"], f"{one['name']}: {state}{level}",
                                icons.device(one["icon"], one["on"], one["battery"]),
                                click=lambda e, x=one: self.device(x, e),
                                menu=lambda _e, x=one: self.device_menu(x)))
        if d.shows("Bluetooth"):
            out.append(Tile("bluetooth", "Bluetooth" if blue.on else "Bluetooth is off", icons.bluetooth(blue.on),
                            click=d.open_bluetooth, menu=d.open_bluetooth))
        return out

    def device(self, one, event):
        """A click connects; a device in use (the mouse in your hand) is asked about first, by its menu."""
        if one["on"]:
            menu = self.device_menu(one)
            menu.show_all()
            self.dock._pop(menu, event)
        else:
            self.dock.blue.switch(one)

    def device_menu(self, one):
        page = settings_page("bluetooth")
        rows = [("Disconnect" if one["on"] else "Connect", lambda: self.dock.blue.switch(one))]
        if page:
            rows += [None, ("Bluetooth Settings...", lambda: start_program(page)(None))]
        return menus.simple(*rows)

    def system(self, g):
        s, d, now = self.dock.status, self.dock, time.localtime()
        out = []
        if s.mic or s.camera:                               # always shown: it is a warning
            what = " and ".join(n for n, on in (("microphone", s.mic), ("camera", s.camera)) if on)
            out.append(Tile("in-use", f"In use: {what}", icons.in_use(s.mic, s.camera)))
        out += self.bluetooth()
        if d.shows("Network"):
            out.append(Tile("network", s.ssid or "Wi-Fi: not connected", icons.wifi(s.signal),
                            click=d.open_wifi, menu=d.open_wifi, live="wifi"))
        if d.shows("Mobile network") and (s.sim or s.cell):  # the card and its signal are one icon
            picture = s.sim and simcard.icon(Gtk.IconTheme.get_default(), s.carrier, s.kind, s.bars)
            name = f"{card(s)}: {s.cell or 'no service'}" if s.sim else s.cell
            out.append(Tile("sim", name, None if picture else icons.mobile(s.bars, s.kind), picture or None,
                            click=d.open_mobile, menu=d.open_mobile, live="sim"))
        if d.shows("Sound"):
            out.append(Tile("sound", f"Sound {s.volume}%" + (", muted" if s.muted else ""), icons.sound(s.volume, s.muted),
                            click=d.open_quick("sound"), menu=d.open_quick("sound"), live="sound"))
        if s.percent is not None and d.shows("Battery"):
            out.append(Tile("battery", f"Battery {s.percent}%" + (", charging" if s.charging else ""),
                            icons.battery(s.percent, s.charging),
                            click=d.open_quick("battery"), menu=d.open_quick("battery"), live="battery"))
        right, setup = d.apps.right, d.apps.setup          # stock programs: a click opens them or brings them forward
        if d.shows("Notifications"):
            new, quiet = d.notices.unseen, d.quick.quiet and d.quick.quiet.get_boolean("do-not-disturb")
            name = f"Notifications: {new} new" if new else "Do Not Disturb is on" if quiet \
                else "Notifications"
            out.append(Tile("notices", name, icons.bell(new, quiet),
                            click=d.open_notices, menu=d.open_notices, badge=new))
        app = right.get(setup)
        if app:                                             # the system's own settings program, with its own icon
            out.append(Tile(app.key, app.name, None, app.info.get_icon(), app=app))
        app = right.get("org.gnome.clocks.desktop")
        if app:
            out.append(Tile(app.key, time.strftime("%-I:%M %p", now),
                            icons.clock(time.strftime("%I", now), time.strftime("%M", now)),
                            app=app, live="clock"))
        return out
