# SPDX-License-Identifier: GPL-2.0-or-later
"""Which icon stands where: hard drive and Start | programs | settings | folders, then what is only open, and what the owner dragged elsewhere.
Only keys, so it can be tested. A saved order also holds the lines, and icons that are away just now: they come back to
their place."""
LINES = ("line-1", "line-2", "line-3")
BOTH = ("gear", "org.gnome.clocks.desktop")   # in the dock with either set of icons


def first(keys, hard, urgent):
    """The dock's first set of icons: without the settings (`hard`), which the gear brings, but with what is urgent."""
    return {k for k in keys if k in BOTH or k not in hard or k in urgent}


def second(order, hard):
    """The settings icons, in the owner's order."""
    return [k for k in order if k in hard and k not in BOTH]


def part(order, i):
    """How many lines are before place i: the group it is in."""
    return sum(k in LINES for k in order[:i])


def merged(groups, saved):
    """All keys with their lines: the saved order, and what is new at its usual place in its own group."""
    out = [k for k in saved if k not in LINES or saved.count(k) == 1] if all(n in saved for n in LINES) else []
    if not out:
        return [k for i, group in enumerate(groups) for k in (*LINES[i - 1:i], *group)]
    for g, group in enumerate(groups):
        for i, key in enumerate(group):
            if key in out:
                continue
            before = [out.index(k) for k in group[:i] if part(out, out.index(k)) == g]     # those still at home
            out.insert(before[-1] + 1 if before else out.index(LINES[g - 1]) + 1 if g else 0, key)
    return out


def shown(order, here, opened=()):
    """What is there now; programs that are only open (not kept in the dock) stand at the right end, behind the trash.
    The lines are only in the order, to keep the groups: nothing is drawn for them."""
    return [k for k in order if k in here and k not in LINES and k not in opened] + list(opened)


def moved(order, key, to):
    """The dragged icon takes the place of `to`, an icon or a line."""
    if key == to or key not in order or to not in order:
        return order
    there = order.index(to)
    out = [k for k in order if k != key]
    out.insert(there, key)
    return out
