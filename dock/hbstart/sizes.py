# SPDX-License-Identifier: GPL-2.0-or-later
"""How large a phone app and Start are on a monitor."""
import os

WIDE, TALL = 420, 840               # a phone app, as on a phone
START, COLUMNS = (538, 757), 4        # as OpenDuo's own menu on one of the Duo's panels: 1344 x 1892 at its scale of 2.5
GAP = 50                            # between windows, and above the dock; pixels. A window's shadow is as wide, and stays on the screen
OPENDUO = os.environ.get("DUO_SHELL", "/usr/local/lib/duo-shell")


def scale(height):
    """Twice as large on a 4K monitor: a phone's letters are small from a desk's distance. Same rule: session/phone/phone-app"""
    return 2 if height >= 2000 else 1


def openduo():
    return os.path.isfile(os.path.join(OPENDUO, "duoshell", "launcher.py"))
