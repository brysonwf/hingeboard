# SPDX-License-Identifier: GPL-2.0-or-later
"""One icon for a SIM card and its signal: the card in its carrier's color, LTE or 5G and four bars lying on it."""
import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gio, GLib  # noqa: E402

PLASTIC = ('<stop offset="0" stop-color="#ffffff"/><stop offset=".6" stop-color="#eceff4"/>'
           '<stop offset="1" stop-color="#cdd3de"/>')               # what is colored in sim-card.svg
# in the carrier's name: (top, middle and bottom of the plastic, the print)
CARRIERS = {
    "t-mobile": ("#ff5fb0", "#e20074", "#a80057", "#fff"),
    "verizon": ("#ff6b6b", "#e0101a", "#a40810", "#fff"),
    "at&t": ("#6fd0ff", "#1aa3e8", "#0b6fb0", "#fff"),
}
PLAIN = ("#ffffff", "#eceff4", "#cdd3de", "#232a3d")
_last = {}                                                          # the newest picture of each card


def colors(carrier):
    """Any other carrier has the plain white card."""
    return next((c for name, c in CARRIERS.items() if name in carrier.lower()), PLAIN)


def on_card(u, v):
    """A place on the card's face (u across, v down, 0 to 1) in the picture: the card lies back, so it narrows upward."""
    left, right = 60 - 32 * v, 201 + 27 * v
    return left + u * (right - left), 34 + 152 * v


def bars(percent, ink):
    """Four bars that follow the card's edges, so they have its vanishing point."""
    out = []
    for i in range(4):
        u, top = .12 + .2 * i, .9 - .5 * (.4 + .2 * i)
        points = " ".join("%.1f,%.1f" % on_card(*at) for at in ((u, .9), (u + .16, .9), (u + .16, top), (u, top)))
        out.append(f'<polygon points="{points}" fill="{ink}" stroke="{ink}" stroke-width="4" stroke-linejoin="round" '
                   f'opacity="{1 if percent > 25 * i else .28}"/>')
    return "".join(out)


def drawing(card, carrier, kind, percent):
    """The plain card's own SVG, colored and printed on; None: it is another card than the one this knows."""
    if PLASTIC not in card or '<g id="chip">' not in card:
        return None
    top, middle, bottom, ink = colors(carrier)
    word = GLib.markup_escape_text(kind)
    return card.replace(PLASTIC, f'<stop offset="0" stop-color="{top}"/><stop offset=".6" stop-color="{middle}"/>'
                                 f'<stop offset="1" stop-color="{bottom}"/>').replace(
        '<g id="chip">', '<g id="chip" display="none">').replace(
        "</svg>", bars(percent, ink) + f'<text x="66" y="84" font-family="Inter" font-size="50" font-weight="800" '
                                       f'fill="{ink}">{word}</text></svg>')


def icon(theme, carrier, kind, percent):
    """None: use the plain card."""
    now = (carrier, kind, sum(percent > 25 * i for i in range(4)))
    if _last.get("now") != now:
        info = theme.lookup_icon("sim-card", 256, 0)
        try:
            with open(info.get_filename()) as f:
                svg = drawing(f.read(), *now[:2], percent)
        except (AttributeError, OSError, TypeError):
            return None
        if not svg:
            return None
        stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(svg.encode()))
        _last.update(now=now, picture=GdkPixbuf.Pixbuf.new_from_stream_at_scale(stream, 256, 256, True, None))
    return _last["picture"]
