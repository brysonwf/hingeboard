#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""End-to-end test of the keyboard panel's grabbed touchscreen (src/keystouch.rs), with no hands and no phone: a fake
touchscreen (uinput), a stand-in for the lock screen on the session bus, a stand-in for the screen's switch.

usage (as root, in a mount namespace of its own, evdev loaded):
    unshare -m dbus-run-session xvfb-run python3 tools/keys-e2e.py /path/to/hingeboard
"""
import importlib.util
import os
import signal
import subprocess
import sys
import threading
import time

import evdev
import gi
from evdev import ecodes as e
from gi.repository import Gio, GLib

gi.require_version("Gio", "2.0")
SPEC = importlib.util.spec_from_file_location("gestures", os.path.join(os.path.dirname(__file__), "gesture-e2e.py"))
base = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base)
base.W, base.H = 1892, 1344                   # wide, as the test's window is
SWITCH = "/sys/class/drm/card0-DSI-2/dpms"
COVERED = "io.github.brysonwf.Hingeboard.Covered"
SAVER = "org.freedesktop.ScreenSaver"
XML = f"""<node><interface name="{SAVER}"><method name="GetActive"><arg type="b" direction="out"/></method>
<method name="SimulateUserActivity"/><signal name="ActiveChanged"><arg type="b"/></signal></interface></node>"""
TOP = (e.KEY_Q, e.KEY_W, e.KEY_E, e.KEY_R, e.KEY_T, e.KEY_Y, e.KEY_U, e.KEY_I, e.KEY_O, e.KEY_P)
FAILS = []


def check(name, good, said=""):
    print("PASS" if good else "FAIL", name, said, flush=True)
    if not good:
        FAILS.append(name)


class Saver:
    def __init__(self):
        self.bus, self.asked = Gio.bus_get_sync(Gio.BusType.SESSION), []
        self.bus.register_object("/ScreenSaver", Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], self.call, None, None)
        Gio.bus_own_name_on_connection(self.bus, SAVER, Gio.BusNameOwnerFlags.NONE, None, None)
        threading.Thread(target=GLib.MainLoop().run, daemon=True).start()

    def call(self, _bus, _who, _path, _face, method, _args, answer):
        self.asked.append(method)
        answer.return_value(GLib.Variant("(b)", (False,)) if method == "GetActive" else None)

    def lock(self, on):
        self.bus.emit_signal(None, "/ScreenSaver", SAVER, "ActiveChanged", GLib.Variant("(b)", (on,)))


class Fingers(base.Fingers):
    """As a real touchscreen: BTN_TOUCH while any finger is down."""
    down = frozenset()

    def frame(self, changes):
        self.down = (self.down | set(changes)) - {s for s, p in changes.items() if p is None}
        self.ui.write(e.EV_KEY, e.BTN_TOUCH, int(bool(self.down)))
        super().frame(changes)


def switch(state):
    with open(SWITCH, "w", encoding="ascii") as f:
        f.write(state + "\n")


def tap(f, at, hold=0.03):
    f.frame({0: at})
    time.sleep(hold)
    f.frame({0: None})
    time.sleep(0.03)


def find_keys(f, out):
    """Where the keys are: {code: middle}, by tapping all over the lower part (the bar has the Exit button)."""
    seen = {}
    for x in range(20, 1150, 60):
        for y in range(15, base.H, 30):
            out.clear()
            tap(f, (x, y))
            for code, value in list(out):
                if value == 1:
                    seen.setdefault(code, []).append((x, y))
    return {c: (sum(p[0] for p in at) / len(at), sum(p[1] for p in at) / len(at)) for c, at in seen.items()}


def typing(f, out, keys):
    a, b, shift = keys[e.KEY_A], keys[e.KEY_L], (keys[e.KEY_Z][0], 40)     # Shift: left of the Z
    row = [keys[k][1] for k in TOP]
    check("the keys lie in their order", row == sorted(row))
    out.clear()
    tap(f, a)
    check("a key", out == [(e.KEY_A, 1), (e.KEY_A, 0)], out)
    out.clear()
    f.frame({0: a})
    time.sleep(0.02)
    f.frame({1: b})
    time.sleep(0.02)
    f.frame({0: None})
    time.sleep(0.02)
    f.frame({1: None})
    time.sleep(0.1)
    check("two fingers, rolling", [c for c, v in out if v == 1] == [e.KEY_A, e.KEY_L], out)
    out.clear()
    f.frame({0: shift})
    time.sleep(0.05)
    f.frame({1: a})
    time.sleep(0.05)
    f.frame({1: None})
    f.frame({0: None})
    time.sleep(0.1)
    check("Shift held", out == [(e.KEY_LEFTSHIFT, 1), (e.KEY_A, 1), (e.KEY_A, 0), (e.KEY_LEFTSHIFT, 0)], out)
    out.clear()
    tap(f, a, 1.0)
    time.sleep(0.3)
    downs = out.count((e.KEY_A, 1))
    out.clear()
    time.sleep(0.3)
    check("a held key repeats, and stops", 8 <= downs <= 14 and not out, downs)


def screen_says_nothing(f):
    """The finger is gone, but only BTN_TOUCH says so."""
    f.ui.write(e.EV_KEY, e.BTN_TOUCH, 0)
    f.ui.syn()


def letting_go(f, out, keys, saver):
    a = keys[e.KEY_A]
    owner = []
    ways = [
        ("lock screen", lambda: saver.lock(True), lambda: saver.lock(False)),
        ("a window over the keyboard",
         lambda: owner.append(Gio.bus_own_name(Gio.BusType.SESSION, COVERED, Gio.BusNameOwnerFlags.NONE, None, None)),
         lambda: Gio.bus_unown_name(owner.pop())),
        ("dark panel", lambda: switch("Off"), lambda: switch("On")),
    ]
    for name, on, off in ways:
        out.clear()
        f.frame({0: a})                       # a finger rests on a key meanwhile
        time.sleep(0.6)
        on()
        time.sleep(1.3 if name == "dark panel" else 0.1)
        free = not base.taken()
        out.clear()
        time.sleep(0.2)
        check(f"{name}: let go at once, nothing repeats", free and not out, out)
        off()
        time.sleep(1.3)
        check(f"{name} over, the finger still down: not taken", not base.taken())
        f.frame({0: None})
        time.sleep(0.1)
        check(f"{name} over, finger lifted: taken", base.taken())
        out.clear()
        tap(f, a)
        check(f"{name} over: types again", out == [(e.KEY_A, 1), (e.KEY_A, 0)], out)
    f.frame({0: a})
    time.sleep(0.1)
    screen_says_nothing(f)
    time.sleep(2.5)
    out.clear()
    time.sleep(0.3)
    check("a finger whose lifting got lost: the key stops", not out, out)
    f.frame({0: None})
    switch("Off")
    out.clear()
    tap(f, a)
    check("the first touch on a dark panel is no key", not out and not base.taken(), out)
    switch("On")
    time.sleep(1.3)


def main():
    subprocess.run(["mount", "-t", "tmpfs", "none", "/sys/class/drm"], check=True)
    os.makedirs(os.path.dirname(SWITCH))
    switch("On")
    saver, screen = Saver(), base.fake_screen()
    time.sleep(0.5)
    env = dict(os.environ, HINGEBOARD_KEYS_TOUCH=base.NAME, GDK_BACKEND="x11")
    start = [sys.argv[1], "--windowed", "--output", "DSI-2", "--rotate", "90"]
    for how in (signal.SIGTERM, signal.SIGKILL):
        with subprocess.Popen(start, env=env, stderr=subprocess.DEVNULL) as program:
            GLib.timeout_add_seconds(90, program.kill)
            time.sleep(4)
            check("taken", base.taken())
            if how == signal.SIGTERM:
                board = next(d for d in map(evdev.InputDevice, evdev.list_devices()) if d.name == "Hingeboard")
                out, f = [], Fingers(screen)

                def listen(board=board, out=out):
                    try:
                        for ev in board.read_loop():
                            if ev.type == e.EV_KEY:
                                out.append((ev.code, ev.value))
                    except OSError:
                        pass                  # the program ended

                threading.Thread(target=listen, daemon=True).start()
                keys = find_keys(f, out)
                check("the keys are there", {e.KEY_A, e.KEY_L, e.KEY_Z, *TOP} <= set(keys), len(keys))
                tap(f, keys[e.KEY_A])         # uses up what the search left latched (Shift, Ctrl)
                typing(f, out, keys)
                letting_go(f, out, keys, saver)
                check("Plasma is told that someone is there", 0 < saver.asked.count("SimulateUserActivity") < 12, len(saver.asked))
            program.send_signal(how)
            program.wait(5)
            check(f"ended by {how.name}: free", not base.taken())
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
