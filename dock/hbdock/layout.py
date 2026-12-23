# SPDX-License-Identifier: GPL-2.0-or-later
"""Where the icons are: the Mac dock's magnification, without any drawing (so it can be tested)."""
import math

GAP, PAD, EDGE, REACH = 8, 8, 4, 2.6          # px at 100 % (EDGE: under the bar); REACH: icons each side that grow
SIZE, ZOOM = 56, 1.7                          # these two are the user's settings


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


def fitting(widths, room, wanted):
    """The icon size at which all fit into the room, magnified too: the wanted one, or smaller.
    widths are at the size of now."""
    icons = sum(widths) / SIZE + (ZOOM - 1) * REACH
    free = room - GAP * (len(widths) - 1) - 2 * PAD - 16
    return max(24, min(wanted, int(free / icons))) if widths else wanted


def hit(places, x):
    for i, (left, width, _s) in enumerate(places):
        if left - GAP / 2 <= x < left + width + GAP / 2:
            return i
    return None
