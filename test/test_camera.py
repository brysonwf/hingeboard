#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""session/hingeboard-camera: which camera another program uses, from PipeWire's own list. GTK is a stand-in here.
Run: python3 test/test_camera.py"""
import importlib.machinery
import importlib.util
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
LOAD = importlib.machinery.SourceFileLoader("hbcamera", os.path.join(HERE, "..", "session", "hingeboard-camera"))
hb = importlib.util.module_from_spec(importlib.util.spec_from_loader("hbcamera", LOAD))
GI = mock.MagicMock()
GI.repository.Gtk.Widget = object                       # the picture's own class stands on it
with mock.patch.dict(sys.modules, {"gi": GI, "gi.repository": GI.repository}), mock.patch("ctypes.CDLL"):
    LOAD.exec_module(hb)


def thing(number, kind, **props):
    return {"id": number, "type": f"PipeWire:Interface:{kind}", "info": {"props": props}}


def link(number, source, user):
    return {"id": number, "type": "PipeWire:Interface:Link", "info": {"output-node-id": source, "input-node-id": user}}


CAMERA = thing(10, "Node", **{"media.class": "Video/Source", "api.libcamera.location": "front", "node.name": "cam"})
BROWSER = thing(20, "Node", **{"node.name": "browser", "client.id": 5})
OURS = thing(30, "Node", **{"node.name": hb.NAME})
CLIENT = thing(5, "Client", **{"application.process.binary": "firefox", "application.process.id": "77"})


class InUse(unittest.TestCase):
    def test_nobody(self):
        self.assertIsNone(hb.in_use([CAMERA, BROWSER, CLIENT]))

    def test_a_video_call(self):
        self.assertEqual(hb.in_use([CAMERA, BROWSER, OURS, CLIENT, link(40, 10, 30), link(41, 10, 20)]), ("cam", "front", "firefox", 77, 20))

    def test_only_our_own_picture(self):
        self.assertIsNone(hb.in_use([CAMERA, OURS, link(40, 10, 30)]))


if __name__ == "__main__":
    unittest.main()
