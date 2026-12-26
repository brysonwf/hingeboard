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
from hbphoto import camera, device, focus, zoom  # noqa: E402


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

    def test_sharp(self):
        clock = [0]
        sharp = focus.Focus(lambda: clock[0])

        def stands(position, seconds):
            for _ in range(round(seconds * 10)):
                sharp.see(position)
                clock[0] += .1
            return sharp.found()

        self.assertFalse(stands(0, 1))                                      # not started looking yet
        for position in (.1, .25, .4, .6, .5):
            self.assertFalse(stands(position, .4))                          # looking, the slow way
        self.assertTrue(stands(.5, .3))
        self.assertEqual(sharp.at, .5)
        sharp.anew()                                                        # a tap
        self.assertFalse(stands(.5, 1))
        self.assertTrue(stands(.7, .6))

    def test_tapped_spot(self):
        def near(a, b):
            self.assertTrue(all(abs(p - q) < 1e-6 for p, q in zip(a, b)), (a, b))
        upright = 300, 400, 4 / 3, 270, False                               # a wide picture, turned, fills the screen
        near(focus.on_picture(150, 200, *upright), (.5, .5))
        near(focus.on_picture(0, 0, *upright), (1, 0))                      # turned left: its right end is at the top
        near(focus.on_picture(300, 400, *upright), (0, 1))
        near(focus.on_picture(0, 0, 300, 400, 4 / 3, 270, True), (1, 1))    # the front lens is a mirror
        near(focus.on_picture(0, 0, 400, 300, 4 / 3, 0, False), (0, 0))
        self.assertIsNone(focus.on_picture(150, 10, 300, 400, 4 / 3, 0, False))                   # beside the picture
        self.assertEqual(focus.window((.5, .5), 1920, 1440), (802, 562, 317, 317))
        self.assertEqual(focus.window((0, 1), 1920, 1440), (0, 1123, 317, 317))

    def test_zoom(self):
        lenses = {"wide": .6, "main": 1, "zoom": 2}
        self.assertEqual([zoom.lens_for(n, lenses) for n in (.3, .6, .99, 1, 1.9, 2, 9)],
                         ["wide", "wide", "wide", "main", "main", "zoom", "zoom"])
        self.assertEqual(zoom.limits(1, lenses.values()), (.6, 16))
        self.assertEqual(zoom.limits(1, [1]), (1, 8))
        self.assertEqual(zoom.part(1, 4000, 3000), (0, 0, 4000, 3000))
        self.assertEqual(zoom.part(2, 4000, 3000), (1000, 750, 2000, 1500))
        for times in (1.1, 1.37, 3.3, 8):
            left, top, w, h = zoom.part(times, 1920, 1080)
            self.assertTrue(all(v % 2 == 0 for v in (left, top, w, h)) and left + w <= 1920 and top + h <= 1080, times)
        self.assertEqual((zoom.on_whole((0, 1), 2), zoom.on_whole((.2, .3), 1)), ((.25, .75), (.2, .3)))
        self.assertEqual([zoom.label(n) for n in (.6, 1, 1.44, 2.0)], ["0.6", "1", "1.4", "2"])


if __name__ == "__main__":
    unittest.main()
