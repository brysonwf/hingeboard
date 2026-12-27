# SPDX-License-Identifier: GPL-2.0-or-later
"""The programs in the dock: pinned ones, and running ones by their windows."""
import os

import gi

gi.require_version("Wnck", "3.0")
from gi.repository import Gdk, Gio, GLib, Wnck  # noqa: E402

from . import phones, pins  # noqa: E402

CONFIG = os.path.join(GLib.get_user_config_dir(), "hingeboard", "dock.json")
PINNED = [*pins.OLD.values(), "firefox-esr.desktop", "firefox.desktop", "mate-terminal.desktop",
          "mate-system-monitor.desktop"]
OURS = {"caja-browser.desktop": "files", "mate-terminal.desktop": "terminal", "mate-system-monitor.desktop": "monitor"}

# stock programs with a place of their own on the right: their windows belong to that icon, not to a second one
RIGHT = {"org.gnome.Calendar.desktop": "Calendar", "org.gnome.clocks.desktop": "Clock"}
SETUPS = ("matecc.desktop", "org.gnome.Settings.desktop", "cinnamon-settings.desktop", "systemsettings.desktop",
          "xfce-settings-manager.desktop")    # the settings program of each desktop

# a folder's window is the file manager's, whichever of Caja's .desktop files the search finds
CAJA = ("caja.desktop", "caja-folder-handler.desktop", "caja-home.desktop", "caja-computer.desktop")

# what the owner may take out of the dock; everything else on the right always stays
OPTIONAL = ("Google Voice", "Doorman's number", "Bluetooth devices", "Calendar", "Downloads")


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
        saved = pins.read(CONFIG)
        own, step = saved.pop("pinned", None), saved.pop("step", 1)
        self.settings.update({k: v for k, v in saved.items() if k in self.settings})
        if not isinstance(self.settings["order"], list):
            self.settings["order"] = []
        self.settings["hidden"] = [h for h in self.settings["hidden"] if h in OPTIONAL]
        self._load(own, step)
        self.shared = Gio.File.new_for_path(pins.SHARED).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.shared.connect("changed", lambda *_: self._shared())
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

    def _load(self, own, step):
        if own and step < pins.STEP:
            pins.keep_a_copy(CONFIG)
            pins.keep_a_copy(pins.SHARED)
            self.pins, self.settings["order"] = pins.first(own, self.settings["order"], by_id)
            self.save()
        else:
            self.pins = pins.joined(own or [], pins.shared()) or [p for p in PINNED if by_id(p)]

    def _shared(self):
        """OpenDuo changed its list while this desktop is on."""
        now = pins.joined(self.pins, pins.shared())
        if now != self.pins:
            self.pins = now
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
                found = self.classes[name.lower()][1]
                return "caja-browser.desktop" if found in CAJA else found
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
            phone = phones.key_of(window)
            if not phone and (window.is_skip_tasklist() or self.hidden(window)):
                continue
            if window.get_window_type() not in (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG):
                continue
            key = phone or self.pinned_twin(self.key_of(window), apps)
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
        pins.write(CONFIG, {"pinned": self.pins, "step": pins.STEP, **self.settings})
        pins.save(self.pins)

    def pin(self, key, on):
        self.pins = [p for p in self.pins if p != key] + ([key] if on else [])
        self.save()
        self.refresh()

    def show(self, app, stamp):
        """A click, like a Mac's: every window of the program to the front, the last used one active."""
        stack, hidden = self.screen.get_windows_stacked(), all(w.is_minimized() for w in app.windows)
        for window in sorted(app.windows, key=lambda w: stack.index(w) if w in stack else -1):
            if hidden or not window.is_minimized():
                window.activate(stamp)
