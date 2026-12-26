#!/usr/bin/env python3
"""Draws choices for one icon that is the SIM card AND its signal, for two SIMs side by side, into one picture.
usage (on the phone): sim-signal-choices.py OUT.png   Nothing here is used by the dock: it is a sheet to choose from."""
import sys

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gio, GLib  # noqa: E402

CARD = open("/usr/share/icons/Hingeboard/scalable/sim-card.svg").read()
INK, WORD = "#232a3d", 'font-family="Inter" text-anchor="middle"'
SIMS = (("T-Mobile", "LTE", 3), ("Tello", "5G", 2))


def bars(x, base, w, gap, low, step, lit, on, off):
    """Four bars from left to right; `on` and `off` are the attributes of a lit and an unlit bar."""
    return "".join(f'<rect x="{x + (w + gap) * i}" y="{base - low - step * i}" width="{w}" height="{low + step * i}" '
                   f'rx="{w * .22:.1f}" {on if i < lit else off}/>' for i in range(4))


def name(carrier, y=150):
    size = min(46, 285 / len(carrier))
    return (f'<text x="128" y="{y + size * .36:.0f}" {WORD} font-size="{size:.0f}" font-weight="800" '
            f'fill="{INK}">{carrier}</text>')


def kind(text, x, y, size=24, anchor="start", fill=INK):
    return (f'<text x="{x}" y="{y}" font-family="Inter" text-anchor="{anchor}" font-size="{size}" font-weight="800" '
            f'fill="{fill}">{text}</text>')


def card(chip, extra):
    """The card with its chip moved (None: no chip) and more drawn on it."""
    out = CARD.replace('<g id="chip">', f'<g id="chip" transform="{chip}">' if chip else '<g id="chip" display="none">')
    return out.replace("</svg>", extra + "</svg>")


def printed(carrier, net, lit):
    """A: chip on the left, the signal printed on the right of the card."""
    ink = bars(136, 116, 13, 5, 14, 11, lit, f'fill="{INK}"', f'fill="{INK}" opacity=".22"')
    return card("translate(14 30) scale(.5)", ink + kind(net, 134, 84, 21) + name(carrier))


def stamp(carrier, net, lit):
    """B: the same, turned like a stamp."""
    ink = bars(136, 118, 14, 5, 15, 12, lit, f'fill="{INK}"', f'fill="{INK}" opacity=".22"')
    body = f'<g transform="rotate(-14 168 92)">{ink}{kind(net, 134, 82, 22)}</g>'
    return card("translate(14 30) scale(.5)", body + name(carrier))


def contacts(carrier, net, lit):
    """C: the gold contacts ARE the bars."""
    gold = 'fill="url(#c)" stroke="#a87a26" stroke-width="2"'
    pale = 'fill="#dfe3ea" stroke="#a4adbc" stroke-width="2"'
    return card(None, bars(82, 122, 20, 6, 20, 13, lit, gold, pale) + kind(net, 80, 84, 24) + name(carrier))


def badge(carrier, net, lit):
    """D: today's card, with the signal as a round badge standing on its corner."""
    white = bars(-22, 20, 9, 3.5, 10, 8, lit, 'fill="#fff"', 'fill="#fff" opacity=".3"')
    disc = (f'<g transform="translate(196 62)"><circle r="50" fill="#161a26" stroke="#fff" stroke-opacity=".5" '
            f'stroke-width="2"/>{white}{kind(net, -24, -14, 19, fill="#fff")}</g>')
    return card("translate(47 12) scale(.62)", name(carrier) + disc)


CHOICES = (("A  printed on the card", printed), ("B  turned like a stamp", stamp),
           ("C  the gold contacts are the bars", contacts), ("D  a badge on the corner", badge))


def inner(svg):
    """One icon's markup without its outer <svg> tag, so that it can be placed in the sheet."""
    return svg[svg.index(">") + 1:svg.rindex("</svg>")]


def sheet():
    w, out = 430, []
    for col, (title, draw) in enumerate(CHOICES):
        x0 = 20 + col * w
        out.append(f'<text x="{x0 + 10}" y="50" font-family="Inter" font-size="25" font-weight="700" fill="#fff">'
                   f'{title}</text>')
        for row, size in enumerate((190, 112)):
            for i, (carrier, net, lit) in enumerate(SIMS):
                x, y = x0 + 6 + i * (size + 12), 80 + row * 230
                out.append(f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 256 256">'
                           f'{inner(draw(carrier, net, lit))}</svg>')
    out.append('<text x="30" y="470" font-family="Inter" font-size="20" fill="#aab">Top row: large. Bottom row: the '
               'size they are in the dock on the 4K screen. Left: T-Mobile, LTE, 3 bars. Right: a second SIM, 5G, 2 '
               'bars.</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{40 + 4 * w}" height="500">'
            f'<rect width="100%" height="100%" fill="#262b38"/>{"".join(out)}</svg>')


stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(sheet().encode()))
GdkPixbuf.Pixbuf.new_from_stream(stream, None).savev(sys.argv[1], "png", [], [])
