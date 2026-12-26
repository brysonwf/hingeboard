# SPDX-License-Identifier: GPL-2.0-or-later
"""The phone's lenses, from its device file (device/README.md). This app itself knows no hardware."""
import configparser
import os
from typing import NamedTuple

FILES = "/usr/share/hingeboard/device.ini", "/etc/hingeboard/device.ini"


class Lens(NamedTuple):
    text: str        # on its button
    camera: str      # libcamera's name; "" = the first there is
    back: bool
    stands: int      # degrees
    focus: bool


def read(files=None):
    """(lenses by name, full photo size, the light's file or None); one plain lens where nothing describes the phone."""
    parser = configparser.ConfigParser(delimiters=("=",), interpolation=None)
    parser.optionxform = str
    parser.read(files or os.environ.get("HINGEBOARD_DEVICE", "").split() or FILES, encoding="utf-8")
    lenses = {name[5:]: Lens(s.get("zoom", "1"), s.get("camera", ""), s.get("side") != "front", s.getint("stands", 0),
                             s.getboolean("focus", False))
              for name, s in parser.items() if name.startswith("lens ")}
    about = parser["camera"] if parser.has_section("camera") else {}
    width, height = about.get("photo", "1920x1080").split("x")
    return lenses or {"main": Lens("1", "", True, 0, False)}, (int(width), int(height)), about.get("light")
