#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""session/hingeboard-kwin without Plasma: screens read from kscreen-doctor's text, what it asks for, the touch devices.
Run: python3 test/test_kwin.py"""
import importlib.machinery
import importlib.util
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
LOAD = importlib.machinery.SourceFileLoader("hbkwin", os.path.join(HERE, "..", "session", "hingeboard-kwin"))
hb = importlib.util.module_from_spec(importlib.util.spec_from_loader("hbkwin", LOAD))
LOAD.exec_module(hb)
PANELS = ("DSI-1", "DSI-2")


def output(number, name, on, first, place, turn):
    """One screen as kscreen-doctor 6.3 prints it, colours and all."""
    return (f"\x1b[01;32mOutput: \x1b[0;0m{number} {name} 0c1d-uuid\n\t{'enabled' if on else 'disabled'}\n\tconnected\n\tpriority {first}\n"
            f"\t\x1b[01;33mGeometry: \x1b[0;0m{place}\n\tScale: 1\n\tRotation: {turn}\n")


FRESH = (output(1, "DSI-1", True, 1, "0,0 672x892", 1) + output(2, "DSI-2", True, 2, "672,0 672x892", 2)
         + output(3, "DP-1", True, 3, "1344,0 3840x2160", 1))


class Screens(unittest.TestCase):
    def test_read(self):
        now = hb.screens(FRESH + output(4, "HDMI-A-1", False, 0, "0,0 100x100", 1))
        self.assertEqual(now["DP-1"], (1344, 0, 3840, 2160, 1, 3))
        self.assertEqual(sorted(now), ["DP-1", "DSI-1", "DSI-2"])

    def test_first_time(self):
        self.assertEqual(hb.wanted(hb.screens(FRESH), PANELS), [
            "output.DP-1.priority.1", "output.DP-1.position.0,0", "output.DSI-1.position.4840,0", "output.DSI-2.position.5512,0",
            "output.DSI-2.rotation.none"])

    def test_already_so(self):
        now = {"DP-1": (0, 0, 3840, 2160, 1, 1), "DSI-1": (4840, 0, 672, 892, 1, 2), "DSI-2": (5512, 0, 672, 892, 1, 3)}
        self.assertEqual(hb.wanted(now, PANELS), [])
        x, level, again, y = hb.way(now, PANELS)
        self.assertAlmostEqual(x * 6184, 1920)
        self.assertAlmostEqual(level * 2160, 446)                                 # level with the panels: not across a corner
        self.assertEqual((again, y), (x, 0.5))

    def test_no_monitor(self):
        self.assertEqual(hb.wanted({"DSI-1": (0, 0, 672, 892, 1, 1)}, PANELS), [])


class FakeKWin:
    def __init__(self, **outputs):
        self.outputs, self.calls = outputs, []

    def devices(self):
        return {"Left": "/l", "Right": "/r", hb.PAD_NAME: "/p"}

    def get(self, path, _key):
        return self.outputs.get(path[1:], "")

    def set(self, path, key, value):
        self.calls.append((path, key, value))


class Inputs(unittest.TestCase):
    def test_once(self):
        with tempfile.TemporaryDirectory() as d:
            mark, kwin = os.path.join(d, "a", "set"), FakeKWin(r="DSI-2")
            hb.inputs(kwin, {"Left": "DSI-1", "Right": "DSI-2"}, mark)
            self.assertEqual(kwin.calls[0], ("/l", "outputName", "DSI-1"))       # Right had its panel: left alone
            self.assertEqual(kwin.calls[1:], [("/p", k, True) for k in hb.FIRST])
            again = FakeKWin(l="DSI-1", r="DSI-2")
            hb.inputs(again, {"Left": "DSI-1", "Right": "DSI-2"}, mark)
            self.assertEqual(again.calls, [])                                     # the owner's settings from then on

    def test_no_touchpad(self):
        with tempfile.TemporaryDirectory() as d:
            kwin = FakeKWin(l="DSI-1")
            kwin.devices = lambda: {"Left": "/l"}
            hb.inputs(kwin, {"Left": "DSI-1", "Right": "DSI-2"}, os.path.join(d, "set"), tries=2, wait=lambda _s: None)
            self.assertEqual(kwin.calls, [])
            self.assertFalse(os.path.exists(os.path.join(d, "set")))


if __name__ == "__main__":
    unittest.main()
