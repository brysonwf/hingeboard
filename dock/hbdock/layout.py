# SPDX-License-Identifier: GPL-2.0-or-later
"""Where the icons are: the Mac dock's magnification, without any drawing (so it can be tested)."""
import math

REACH = 2.6                                   # icons each side that grow
SIZE, ZOOM = 56, 1.7                          # these two are the user's settings
BETWEEN, AROUND, UNDER = .16, .15, .07        # of an icon: between them, in the bar around them, under the bar (as on a Mac)
GAP = PAD = EDGE = 0                          # the same in px


def resize(size):
    """Everything grows with the icons."""
    global SIZE, GAP, PAD, EDGE
    SIZE, GAP, PAD, EDGE = size, round(size * BETWEEN), round(size * AROUND), round(size * UNDER)


resize(SIZE)


def ease(t):
    """0 to 1, soft at both ends."""
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def grow(distance, slot, amount):
    """An icon's scale by the pointer's distance from its middle: a smooth bump."""
    d = abs(distance) / (REACH * slot)
    return 1 + (ZOOM - 1) * amount * math.cos(d * math.pi / 2) ** 2 if d < 1 else 1.0


def place(widths, middle, pointer, amount):
    """[(left, width, scale)] of every icon, and the bar's left and right.

    widths: each icon's resting width; middle: the dock's middle; pointer: its x or None; amount: 0 (rest) to 1.
    The point under the pointer keeps its place while the icons grow, so the dock never slides away from the finger.
    """
    rest, x = [], middle - (sum(widths) + GAP * (len(widths) - 1)) / 2
    start = x
    for w in widths:
        rest.append((x, w))
        x += w + GAP
    if pointer is None or not amount:
        return [(a, w, 1.0) for a, w in rest], start, x - GAP
    scales = [grow(pointer - (a + w / 2), SIZE + GAP, amount) for a, w in rest]
    lefts, x, fixed = [], 0.0, 0.0
    for (a, w), s in zip(rest, scales):
        lefts.append(x)
        if pointer >= a - GAP / 2:
            fixed = x + min(max(pointer - a, -GAP / 2), w + GAP / 2) * (s if a <= pointer <= a + w else 1)
            if pointer > a + w:
                fixed = x + w * s + min(pointer - a - w, GAP / 2)
        x += w * s + GAP
    shift = (min(max(pointer, start), rest[-1][0] + rest[-1][1]) - fixed) if pointer >= start else start
    return [(left + shift, w * s, s) for left, (a, w), s in zip(lefts, rest, scales)], shift, shift + x - GAP


def over(places, at, widths):
    """[(left, width, scale)] of a second row of icons over the first: right to left from icon `at`, or on its other side
    if only that one has the room."""
    need, (left, wide, _s) = sum(widths) + GAP * len(widths), places[at]
    end = places[-1][0] + places[-1][1]
    x = left - need if left - places[0][0] >= need or end - left - wide < need else left + wide + GAP
    out = []
    for w in widths:
        out.append((x, w, 1.0))
        x += w + GAP
    return out


def fitting(widths, room, wanted):
    """The icon size at which all fit into the room, magnified too: the wanted one, or smaller.
    widths are at the size of now."""
    icons = sum(widths) / SIZE + (ZOOM - 1) * REACH
    icons += (len(widths) - 1) * BETWEEN + 2 * AROUND
    return max(24, min(wanted, int((room - len(widths) - 16) / icons))) if widths else wanted        # gaps are whole px


def hit(places, x):
    for i, (left, width, _s) in enumerate(places):
        if left - GAP / 2 <= x < left + width + GAP / 2:
            return i
    return None
