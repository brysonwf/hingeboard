# SPDX-License-Identifier: GPL-2.0-or-later
"""The programs in the dock: pinned ones, and running ones by their windows."""
import json
import os

import gi

gi.require_version("Wnck", "3.0")
from gi.repository import Gdk, Gio, GLib, Wnck  # noqa: E402

CONFIG = os.path.join(GLib.get_user_config_dir(), "hingeboard", "dock.json")
PINNED = ["caja-browser.desktop", "firefox-esr.desktop", "firefox.desktop", "mate-terminal.desktop",
          "mate-system-monitor.desktop"]
OURS = {"caja-browser.desktop": "files", "mate-terminal.desktop": "terminal", "mate-system-monitor.desktop": "monitor"}

# stock programs with a place of their own on the right: their windows belong to that icon, not to a second one
RIGHT = {"org.gnome.Calendar.desktop": "Calendar", "org.gnome.clocks.desktop": "Clock"}
SETUPS = ("matecc.desktop", "org.gnome.Settings.desktop", "cinnamon-settings.desktop", "systemsettings.desktop",
          "xfce-settings-manager.desktop")    # the settings program of each desktop

# what the owner may take out of the dock; everything else on the right, and the file manager, always stays
OPTIONAL = ("Google Voice", "Doorman's number", "Bluetooth devices", "Calendar", "Downloads")
STAYS = "caja-browser.desktop"


def by_id(app_id):
    try:
        return Gio.DesktopAppInfo.new(app_id)
    except TypeError:                         # not installed
        return None


def setup():
    """This desktop's own settings program: the one that is meant for it, or any that is there."""
    here = [k for k in SETUPS if by_id(k)]
    return next((k for k in here if by_id(k).should_show()), here[0] if here else SETUPS[0])


class App:
    def __init__(self, key, info):
        self.key, self.info, self.windows, self.pinned = key, info, [], False
        self.glyph = OURS.get(key)

    @property
    def name(self):
        return self.info.get_display_name() if self.info else self.windows[0].get_class_group_name() or self.key

    def launch(self):
        self.info.launch([], Gdk.Display.get_default().get_app_launch_context())


class Apps:
    def __init__(self, changed, hidden):
        """hidden(window): it belongs to a tray tile, not to a program in the dock."""
        self.changed, self.hidden = changed, hidden
        self.apps, self.order, self.classes, self.right = {}, [], {}, {}
        self.settings = {"size": 84, "zoom": 1.7, "color": "Glass", "hidden": ["Doorman's number"], "hide": False,
                         "order": [], "scene": 15}
        try:
            with open(CONFIG) as f:
                saved = json.load(f)
        except (OSError, ValueError):
            saved = {}
        self.pins = saved.pop("pinned", None) or [p for p in PINNED if by_id(p)]
        self.settings.update({k: v for k, v in saved.items() if k in self.settings})
        if not isinstance(self.settings["order"], list):
            self.settings["order"] = []
        self.settings["hidden"] = [h for h in self.settings["hidden"] if h in OPTIONAL]
        if by_id(STAYS) and STAYS not in self.pins:
            self.pins.insert(0, STAYS)
        self.scan()
        monitor = Gio.AppInfoMonitor.get()
        monitor.connect("changed", lambda *_: (self.scan(), self.refresh()))
        self.monitor = monitor
        self.setup = setup()
        self.screen = Wnck.Screen.get_default()
        self.screen.force_update()
        for signal in ("window-opened", "window-closed", "active-window-changed"):
            self.screen.connect(signal, lambda *_: self.refresh())
        self.refresh()

    def scan(self):
        """Window class -> .desktop file, the way docks do: StartupWMClass, the file's name, the program's name."""
        self.classes = {}
        for info in Gio.AppInfo.get_all():
            app_id = info.get_id() or ""
            names = [info.get_startup_wm_class(), app_id.removesuffix(".desktop"),
                     os.path.basename(info.get_executable() or "")]
            for rank, name in enumerate(names):
                if name and (name.lower() not in self.classes or self.classes[name.lower()][0] > rank):
                    self.classes[name.lower()] = (rank, app_id)

    def key_of(self, window):
        for name in (window.get_class_group_name(), window.get_class_instance_name()):
            if name and name.lower() in self.classes:
                return self.classes[name.lower()][1]
        return (window.get_class_group_name() or window.get_name() or "window").lower()

    def pinned_twin(self, key, apps):
        """A folder's window belongs to the file manager in the dock, though its .desktop file is another one."""
        info = by_id(key) if key.endswith(".desktop") and key not in apps else None
        if info and info.should_show():       # a program of its own, though it runs the same command (LibreOffice's)
            return key
        program = info and info.get_executable()
        return next((k for k, a in apps.items() if program and a.pinned and a.info.get_executable() == program), key)

    def refresh(self):
        apps = {}
        for key in self.pins:
            info = by_id(key)
            if info:
                apps[key] = App(key, info)
                apps[key].pinned = True
        for window in self.screen.get_windows():
            if window.is_skip_tasklist() or self.hidden(window):
                continue
            if window.get_window_type() not in (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG):
                continue
            key = self.pinned_twin(self.key_of(window), apps)
            if key not in apps:
                apps[key] = App(key, by_id(key) if key.endswith(".desktop") else None)
            apps[key].windows.append(window)
        self.right = {}
        for key, name in {**RIGHT, self.setup: "Settings"}.items():
            if name not in self.settings["hidden"] and (key in apps or by_id(key)):
                self.right[key] = apps.pop(key, None) or App(key, by_id(key))
                self.right[key].pinned = False
        old = {k: i for i, k in enumerate(self.order)}
        extra = sorted((k for k in apps if not apps[k].pinned), key=lambda k: old.get(k, len(old)))
        self.order = [k for k in self.pins if k in apps] + extra
        self.apps = apps
        self.changed()

    def items(self):
        return [self.apps[k] for k in self.order]

    def save(self):
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        with open(CONFIG + ".new", "w") as f:
            json.dump({"pinned": self.pins, **self.settings}, f, indent=1)
        os.replace(CONFIG + ".new", CONFIG)       # never half a file

    def pin(self, key, on):
        if key == STAYS and not on:
            return
        self.pins = [p for p in self.pins if p != key] + ([key] if on else [])
        self.save()
        self.refresh()

    def show(self, app, stamp):
        """A click, like a Mac's: every window of the program to the front, the last used one active."""
        stack, hidden = self.screen.get_windows_stacked(), all(w.is_minimized() for w in app.windows)
        for window in sorted(app.windows, key=lambda w: stack.index(w) if w in stack else -1):
            if hidden or not window.is_minimized():
                window.activate(stamp)
