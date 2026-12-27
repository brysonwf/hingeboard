# SPDX-License-Identifier: GPL-2.0-or-later
"""How Start draws. Not with OpenGL: on Xwayland, GTK's second picture after a window opens stays unsent until something
moves, and Start was blank (the Duo, GTK 4.18, 2026-12-26). Only for Start itself, not for the programs it starts."""
import glob
import os
from contextlib import contextmanager


def renderer():
    return "vulkan" if glob.glob("/usr/share/vulkan/icd.d/*.json") else "cairo"


@contextmanager
def ours():
    """GTK looks when a window or a menu gets its surface."""
    before = os.environ.get("GSK_RENDERER")
    os.environ["GSK_RENDERER"] = before or renderer()
    try:
        yield
    finally:
        if before is None:
            del os.environ["GSK_RENDERER"]
