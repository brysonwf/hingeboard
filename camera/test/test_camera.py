#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""The Camera app without a camera: which way is up, file names, the self-timer. Run: python3 camera/test/test_camera.py"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HINGEBOARD_DEVICE"] = os.path.join(HERE, "../../device/surface-duo2/device.ini")
from hbphoto import camera, device  # noqa: E402


class Test(unittest.TestCase):
    def test_which_way_is_up(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(camera, "TURN", d + "/turn"):
            self.assertEqual((camera.turned("main"), camera.turned("front")), (270, 270))     # in the hand
            with open(d + "/turn", "w") as f:
                f.write("270\n")
            self.assertEqual((camera.turned("main"), camera.turned("front")), (0, 180))       # on the desk

    def test_device_file(self):
        self.assertEqual(([n for n, x in camera.LENSES.items() if x.back], camera.side(False), camera.FULL),
                         (["wide", "main", "zoom"], "front", (4000, 3000)))
        lenses, size, light = device.read(["/nonexistent"])                              # an unknown phone: one lens
        self.assertEqual((list(lenses), lenses["main"].camera, size, light), (["main"], "", (1920, 1080), None))

    def test_names_never_meet(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(camera, "folder", lambda: d), \
                mock.patch.object(camera.time, "strftime", lambda f: f[:3] + "_1"):
            names = []
            for _ in range(3):
                names.append(os.path.basename(camera.named("jpg")))
                open(os.path.join(d, names[-1]), "w").close()
            self.assertEqual(names, ["IMG_1.jpg", "IMG_1_1.jpg", "IMG_1_2.jpg"])
            self.assertEqual(os.path.basename(camera.named("mp4")), "VID_1.mp4")
            os.utime(os.path.join(d, "IMG_1.jpg"), (9e9, 9e9))
            self.assertEqual(os.path.basename(camera.newest()), "IMG_1.jpg")


if __name__ == "__main__":
    unittest.main()
