#!/usr/bin/env python3
"""Draws the SIM card in its carrier's colour with the signal bars lying on it, for one picture to choose from.
usage (on the phone): sim-carrier-choices.py OUT.png   Nothing here is used by the dock yet."""
import sys

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gio, GLib  # noqa: E402

CARD = open("/usr/share/icons/Hingeboard/scalable/sim-card.svg").read()
PLASTIC = ('<stop offset="0" stop-color="#ffffff"/><stop offset=".6" stop-color="#eceff4"/>'
           '<stop offset="1" stop-color="#cdd3de"/>')
# carrier: (top, middle, bottom of the plastic, colour of what is printed on it)
CARRIERS = {
    "T-Mobile": ("#ff5fb0", "#e20074", "#a80057", "#fff"),
    "Verizon": ("#ff6b6b", "#e0101a", "#a40810", "#fff"),
    "AT&amp;T": ("#6fd0ff", "#1aa3e8", "#0b6fb0", "#fff"),
    None: ("#ffffff", "#eceff4", "#cdd3de", "#232a3d"),        # any other carrier: the plain card
}


def on_card(u, v):
    """A place on the card's face (u across, v down, 0 to 1) on the picture: the card lies back, so it narrows upward."""
    left, right = 60 - 32 * v, 201 + 27 * v
    return left + u * (right - left), 34 + 152 * v


def bars(lit, ink):
    """Four bars printed on the face, following its edges, so they have the card's own vanishing point."""
    out = []
    for i in range(4):
        u0, u1, top = .16 + .185 * i, .30 + .185 * i, .88 - (.16 + .14 * i)
        corners = (on_card(u0, .88), on_card(u1, .88), on_card(u1, top), on_card(u0, top))
        points = " ".join(f"{x:.1f},{y:.1f}" for x, y in corners)
        out.append(f'<polygon points="{points}" fill="{ink}" stroke="{ink}" stroke-width="4" stroke-linejoin="round" '
                   f'opacity="{1 if i < lit else .28}"/>')
    return "".join(out)


def card(carrier, kind, lit):
    top, mid, low, ink = CARRIERS.get(carrier, CARRIERS[None])
    card.made += 1                                       # in one sheet every card needs a gradient of its own
    out = CARD.replace(PLASTIC, f'<stop offset="0" stop-color="{top}"/><stop offset=".6" stop-color="{mid}"/>'
                                f'<stop offset="1" stop-color="{low}"/>')
    out = out.replace('id="p"', f'id="p{card.made}"').replace("url(#p)", f"url(#p{card.made})")
    out = out.replace('<g id="chip">', '<g id="chip" transform="translate(51 28) scale(.34)">')
    words = (f'<text x="122" y="80" font-family="Inter" font-size="25" font-weight="800" fill="{ink}" '
             f'opacity="{1 if lit else .5}">{kind}</text>')
    return out.replace("</svg>", bars(lit, ink) + words + "</svg>")


card.made = 0


def place(svg, x, y, size):
    return (f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 256 256">'
            f'{svg[svg.index(">") + 1:svg.rindex("</svg>")]}</svg>')


def label(text, x, y, size=22, fill="#cfd4e2", weight=600):
    return f'<text x="{x}" y="{y}" font-family="Inter" font-size="{size}" font-weight="{weight}" fill="{fill}">{text}</text>'


def sheet():
    big = (("T-Mobile", "LTE", 3, "T-Mobile, LTE"), ("Verizon", "5G", 4, "Verizon, 5G"), ("AT&amp;T", "LTE", 2, "AT&amp;T, weak"),
           ("Tello", "LTE", 3, "any other carrier"), ("T-Mobile", "", 0, "no service"))
    out = [label("The card in its carrier's colour, no name, the bars lying on the card", 30, 46, 26, "#fff", 700)]
    for i, (carrier, kind, lit, text) in enumerate(big):
        out += [place(card(carrier, kind, lit), 30 + i * 236, 70, 196), label(text, 46 + i * 236, 296)]
    out.append(label("In the dock, at the size they have on the 4K screen: one SIM, two SIMs", 30, 362, 22, "#cfd4e2", 500))
    out.append(place(card("T-Mobile", "LTE", 3), 30, 382, 112))
    for i, (carrier, kind, lit) in enumerate((("T-Mobile", "LTE", 3), ("Verizon", "5G", 2))):
        out.append(place(card(carrier, kind, lit), 330 + i * 124, 382, 112))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1220" height="516">'
            f'<rect width="100%" height="100%" fill="#262b38"/>{"".join(out)}</svg>')


stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(sheet().encode()))
GdkPixbuf.Pixbuf.new_from_stream(stream, None).savev(sys.argv[1], "png", [], [])
