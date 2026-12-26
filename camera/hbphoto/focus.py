# SPDX-License-Identifier: GPL-2.0-or-later
"""When the live picture is sharp, and where its lens then stands: a photo is taken with a camera started anew, which would
look for the focus from the beginning and be over long before it has found it."""
import math
import time

STILL = .45                                 # seconds the lens has to stand: a search moves it more often than that
LONGEST = 2.5                               # and nobody waits longer than this for a photo
SPOT = .22                                  # a tapped spot is this share of the picture's height, on every side


def shown(w, h, ratio, turn):
    """How large a picture of this shape is, in its own directions, when it lies whole and turned on a screen of w x h."""
    across = turn % 180
    wide = min(w, h / ratio if across else h * ratio)
    tall = wide * ratio if across else wide / ratio
    return (tall, wide) if across else (wide, tall)


def on_picture(x, y, w, h, ratio, turn, mirror):
    """Where on the picture (0 to 1, 0 to 1) the finger is that touches the screen at x, y; None beside it."""
    pw, ph = shown(w, h, ratio, turn)
    x, y, turn = (w / 2 - x if mirror else x - w / 2), y - h / 2, math.radians(turn)
    across, down = x * math.cos(turn) + y * math.sin(turn), y * math.cos(turn) - x * math.sin(turn)
    spot = across / pw + .5, down / ph + .5
    return tuple(min(max(v, 0), 1) for v in spot) if all(-.001 < v < 1.001 for v in spot) else None


def window(spot, width, height):
    """x, y, width, height in the picture's pixels round a spot, all of it inside."""
    size = round(height * SPOT)
    return tuple(round(min(max(at * whole - size / 2, 0), whole - size)) for at, whole in zip(spot, (width, height))) + (size, size)


class Focus:
    def __init__(self, now=time.monotonic):
        self.now = now
        self.anew()

    def anew(self):
        """A search begins: a new picture, or a tap."""
        self.at, self.since, self.moved = None, self.now(), False

    def see(self, position):
        """The lens stands here now (0 to 1)."""
        if position != self.at:
            self.moved = self.moved or self.at is not None
            self.at, self.since = position, self.now()

    def found(self):
        return self.moved and self.now() - self.since >= STILL
