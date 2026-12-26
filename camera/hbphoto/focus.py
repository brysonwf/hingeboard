# SPDX-License-Identifier: GPL-2.0-or-later
"""When the live picture is sharp, and where its lens then stands: a photo is taken with a camera started anew, which would
look for the focus from the beginning and be over long before it has found it."""
import time

STILL = .45                                 # seconds the lens has to stand: a search moves it more often than that
LONGEST = 2.5                               # and nobody waits longer than this for a photo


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
