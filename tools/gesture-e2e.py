#!/usr/bin/python3
"""End-to-end test of Hingeboard's own trackpad gestures, with no hands: a fake multitouch touchscreen (uinput)
stands in for the panel, Hingeboard runs as the trackpad on it (HINGEBOARD_TOUCH = the fake's name), touches are
injected, and what Hingeboard's virtual mouse ("Hingeboard trackpad") sends is read back.

usage (as a user in the input group, with a Wayland session or --windowed):
    python3 tools/gesture-e2e.py /path/to/hingeboard [--hardware]
--hardware tests the window-less trackpad (hingeboard --hardware-trackpad) and its way out (five fingers held).
Prints one line per gesture: PASS / FAIL and what the mouse sent.
"""
import os
import subprocess
import sys
import threading
import time

import evdev
from evdev import AbsInfo, UInput
from evdev import ecodes as e

NAME = "Hingeboard e2e touchscreen"
W, H = 1344, 1892  # units; 10 per mm below = a 134 x 189 mm panel


def fake_screen():
    abs_ = [(e.ABS_MT_SLOT, AbsInfo(0, 0, 9, 0, 0, 0)), (e.ABS_MT_TRACKING_ID, AbsInfo(0, 0, 65535, 0, 0, 0)),
            (e.ABS_MT_POSITION_X, AbsInfo(0, 0, W, 0, 0, 10)), (e.ABS_MT_POSITION_Y, AbsInfo(0, 0, H, 0, 0, 10)),
            (e.ABS_X, AbsInfo(0, 0, W, 0, 0, 10)), (e.ABS_Y, AbsInfo(0, 0, H, 0, 0, 10))]
    caps = {e.EV_KEY: [e.BTN_TOUCH], e.EV_ABS: abs_}
    return UInput(caps, name=NAME, input_props=[e.INPUT_PROP_DIRECT])


class Fingers:
    def __init__(self, ui):
        self.ui, self.next_id = ui, 1

    def frame(self, changes):
        """changes: {slot: (x, y) | None}"""
        for slot, p in changes.items():
            self.ui.write(e.EV_ABS, e.ABS_MT_SLOT, slot)
            if p is None:
                self.ui.write(e.EV_ABS, e.ABS_MT_TRACKING_ID, -1)
                continue
            if not getattr(self, f"down{slot}", False):
                self.ui.write(e.EV_ABS, e.ABS_MT_TRACKING_ID, self.next_id)
                self.next_id += 1
            setattr(self, f"down{slot}", p is not None)
            self.ui.write(e.EV_ABS, e.ABS_MT_POSITION_X, int(p[0]))
            self.ui.write(e.EV_ABS, e.ABS_MT_POSITION_Y, int(p[1]))
        for slot, p in changes.items():
            if p is None:
                setattr(self, f"down{slot}", False)
        self.ui.syn()


def record(dev, out, stop):
    while not stop.is_set():
        try:
            ev = dev.read_one()
        except OSError:  # Hingeboard ended: its mouse is gone
            return
        if ev is None:
            time.sleep(0.002)
            continue
        if ev.type == e.EV_KEY:
            name = e.BTN.get(ev.code, ev.code)
            out.append(("key", name[0] if isinstance(name, (list, tuple)) else name, ev.value))
        elif ev.type == e.EV_REL:
            out.append(("rel", e.REL[ev.code], ev.value))


def gesture(f, name, steps):
    for changes, pause in steps:
        f.frame(changes)
        time.sleep(pause)
    time.sleep(0.6)


def main():
    hb = sys.argv[1] if len(sys.argv) > 1 else "hingeboard"
    with open("/tmp/gt/hb-e2e.log", "w") as log:
        return run(hb, log)


def run(hb, log):
    ui = fake_screen()
    time.sleep(0.5)
    env = dict(os.environ, HINGEBOARD_ROLE="trackpad", HINGEBOARD_TOUCH=NAME, HINGEBOARD_ROTATE="0")
    hard = "--hardware" in sys.argv
    proc = subprocess.Popen([hb] + (["--hardware-trackpad"] if hard else ["--trackpad", "--windowed"]), env=env, stdout=subprocess.DEVNULL,
                            stderr=log)
    mouse = None
    for _ in range(50):
        time.sleep(0.2)
        mouse = next((evdev.InputDevice(p) for p in evdev.list_devices()
                      if evdev.InputDevice(p).name == "Hingeboard trackpad"), None)
        if mouse:
            break
    if not mouse:
        print("FAIL: Hingeboard's virtual mouse never appeared (see /tmp/gt/hb-e2e.log)")
        proc.terminate()
        return 1
    time.sleep(1.0)
    f, out, stop = Fingers(ui), [], threading.Event()
    threading.Thread(target=record, args=(mouse, out, stop), daemon=True).start()
    c = (W / 2, H / 2)
    cases = [
        ("1-finger tap = left click", [({0: c}, 0.05), ({0: None}, 0.0)], lambda o: ("key", "BTN_LEFT", 1) in o),
        ("2-finger tap = right click", [({0: c, 1: (c[0] + 200, c[1])}, 0.05), ({0: None, 1: None}, 0.0)],
         lambda o: ("key", "BTN_RIGHT", 1) in o),
        ("3-finger tap = middle click",
         [({0: c, 1: (c[0] + 200, c[1]), 2: (c[0] - 200, c[1])}, 0.05), ({0: None, 1: None, 2: None}, 0.0)],
         lambda o: ("key", "BTN_MIDDLE", 1) in o),
        ("1-finger move = pointer right", [({0: (c[0] + 20 * i, c[1])}, 0.01) for i in range(15)] + [({0: None}, 0)],
         lambda o: sum(v for k, a, v in o if a == "REL_X") > 100 and not any(k == "key" for k, a, v in o)),
        ("2 fingers up = scroll (natural: wheel down)",
         [({0: (c[0], c[1] - 20 * i), 1: (c[0] + 200, c[1] - 20 * i)}, 0.01) for i in range(15)]
         + [({0: None, 1: None}, 0)],
         lambda o: sum(v for k, a, v in o if a == "REL_WHEEL_HI_RES") < -200),
    ]
    fails = 0
    for name, steps, ok in cases:
        out.clear()
        gesture(f, name, steps)
        got = list(out)
        good = ok(got)
        fails += not good
        summary = {}
        for k, a, v in got:
            summary[a] = summary.get(a, 0) + (v if k == "rel" else 1)
        print(("PASS" if good else "FAIL") + f": {name}  {summary}")
        time.sleep(0.4)
    if hard:
        five = {i: (c[0] - 300 + 150 * i, c[1]) for i in range(5)}
        f.frame(five)
        time.sleep(0.5)
        early = proc.poll() is not None
        time.sleep(1.0)
        good = not early and proc.poll() == 0
        fails += not good
        print(("PASS" if good else "FAIL") + f": 5 fingers held 1 s = the screen back (exit {proc.poll()})")
    stop.set()
    proc.terminate()
    proc.wait(timeout=5)
    ui.close()
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
