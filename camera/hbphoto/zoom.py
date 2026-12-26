# SPDX-License-Identifier: GPL-2.0-or-later
"""Pinch to zoom: which lens, and how much of its picture. Numbers as on the buttons: 1 is the main lens."""
MOST = 8                                    # times the lens's own picture: beyond that there are only squares


def limits(own, others):
    """The least and the most, from a lens with this number on its button and the others on its side."""
    return min(own, *others), max(own, *others) * MOST


def lens_for(wanted, lenses):
    """The name of the longest lens that still shows all of it. lenses: {name: number}"""
    fits = [name for name, own in lenses.items() if own <= wanted * 1.001]
    return max(fits, key=lenses.get) if fits else min(lenses, key=lenses.get)


def part(times, width, height):
    """left, top, width, height of the middle part of a picture, in even numbers (the video chip wants them)."""
    times = max(times, 1)
    w, h = (int(whole / times) // 2 * 2 for whole in (width, height))
    return (width - w) // 4 * 2, (height - h) // 4 * 2, w, h


def on_whole(spot, times):
    """A spot of the part that shows (0 to 1), on the whole picture."""
    return tuple(.5 + (at - .5) / max(times, 1) for at in spot)


def label(number):
    return f"{number:.1f}".removesuffix(".0")
