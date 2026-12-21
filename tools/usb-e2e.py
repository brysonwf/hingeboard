#!/usr/bin/python3
"""End-to-end test of the phone as a computer's keyboard and mouse, without a computer (root): dummy_hcd is a USB cable
from the phone to itself. A test gadget gets the HID functions, Hingeboard's trackpad runs on a fake touchscreen, and
what the "computer" (this same system) receives from the USB mouse is read back.

usage: usb-e2e.py /path/to/hingeboard /path/to/usb-hid      (usb_f_hid and dummy_hcd loaded)
"""
import importlib.util
import os
import subprocess
import sys
import time

import evdev
from evdev import ecodes as e

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("g", os.path.join(HERE, "gesture-e2e.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
G = "/sys/kernel/config/usb_gadget/hbtest"


def put(path, text):
    with open(f"{G}/{path}", "w") as f:
        f.write(text)


def devices():
    return [d for d in map(evdev.InputDevice, evdev.list_devices()) if "Hingeboard test" in d.name]


def read(devs, seconds):
    out, end = [], time.time() + seconds
    while time.time() < end:
        for d in devs:
            while (ev := d.read_one()) is not None:
                if ev.type in (e.EV_KEY, e.EV_REL):
                    names = e.REL if ev.type == e.EV_REL else {**e.KEY, **e.BTN}
                    out.append((names.get(ev.code, ev.code), ev.value))
        time.sleep(0.005)
    return out


def main():
    hb, tool = sys.argv[1:3]
    for d in ("", "/strings/0x409", "/configs/c.1"):
        os.makedirs(G + d, exist_ok=True)
    put("idVendor", "0x1d6b")
    put("idProduct", "0x0104")
    put("strings/0x409/product", "Hingeboard test")
    env = dict(os.environ, USB_GADGET=G, USB_UDC="dummy_udc.0")
    fails = 0

    def check(name, ok, got):
        nonlocal fails
        fails += not ok
        print(("PASS" if ok else "FAIL") + f": {name}  {got}")

    try:
        subprocess.run([tool, "on"], env=env, check=True)
        time.sleep(2)
        devs = devices()
        for d in devs:
            d.grab()  # nothing of this reaches the phone's own screen
        check("the computer sees a keyboard and a mouse", len(devs) >= 3, [d.name for d in devs])
        with open("/run/hingeboard-usb/kbd", "wb", buffering=0) as k:
            for r in ([2, 0, 0x0B], [0] * 3, [0, 0, 0x0C], [0] * 3):
                k.write(bytes(r + [0] * 5))
        got = read(devs, 0.3)
        want = [("KEY_LEFTSHIFT", 1), ("KEY_H", 1), ("KEY_LEFTSHIFT", 0), ("KEY_H", 0), ("KEY_I", 1), ("KEY_I", 0)]
        check("typing Hi", got == want, got)
        ui = g.fake_screen()
        time.sleep(0.5)
        run_env = dict(env, HINGEBOARD_TOUCH=g.NAME, HINGEBOARD_ROTATE="0", HINGEBOARD_ROLE="trackpad", HINGEBOARD_USB="/run/hingeboard-usb")
        run_env["HINGEBOARD_PAD_DEVICE"] = "touchpad"  # must give way to the computer
        proc = subprocess.Popen([hb, "--hardware-trackpad"], env=run_env)
        time.sleep(1.5)
        f, c = g.Fingers(ui), (600, 900)

        def do(steps):
            read(devs, 0.05)
            for changes, pause in steps:
                f.frame(changes)
                time.sleep(pause)
            got = read(devs, 0.8)
            total = {}
            for n, v in got:
                total[str(n)] = total.get(str(n), 0) + (v if str(n).startswith("REL") else 1)
            return total

        t = do([({0: c}, 0.05), ({0: None}, 0)])
        check("tap = left click", any("BTN_LEFT" in k for k in t), t)
        t = do([({0: c, 1: (c[0] + 150, c[1])}, 0.05), ({0: None, 1: None}, 0)])
        check("two-finger tap = right click", any("BTN_RIGHT" in k for k in t), t)
        t = do([({0: (c[0] + 10 * i, c[1])}, 0.008) for i in range(30)] + [({0: None}, 0)])
        check("one finger moves the pointer", t.get("REL_X", 0) > 100, t)
        two = [({0: (c[0], c[1] - 10 * i), 1: (c[0] + 150, c[1] - 10 * i)}, 0.008) for i in range(30)]
        t = do(two + [({0: None, 1: None}, 0)])
        check("two fingers scroll", t.get("REL_WHEEL", 0) < 0, t)
        proc.terminate()
        proc.wait(5)
        ui.close()
    finally:
        subprocess.run([tool, "off"], env=env)
        if open(f"{G}/UDC").read().strip():
            put("UDC", "\n")
        for d in ("/configs/c.1", "/strings/0x409", ""):
            os.rmdir(G + d)
    check("everything put back", not os.path.exists(G) and not os.path.exists("/run/hingeboard-usb"), "")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
