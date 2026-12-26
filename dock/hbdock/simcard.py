# SPDX-License-Identifier: GPL-2.0-or-later
"""One icon for a SIM card and its signal: the card in its carrier's color, LTE or 5G and four bars lying on it."""
import math

import cairo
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


# The card's face as if seen from straight above, in its own units: (0, 0) is its back left corner.
# Measured from sim-card.svg. Its side edges lean 1 in 4 and meet at VANISH. The rounding of its corners says how deep it
# is: a quarter circle there is a quarter circle on the card, front and back, only with this depth.
WIDE, DEEP, VANISH = 208, 282, (128, -230)
MARGIN, FLAT = 20, 148                                              # round the print; how far the back edge goes until the cut
CAPITAL = 73                                                        # the letters' height on the face


def on_card(x, y):
    """Where a point of the face is in the picture: the one perspective for everything that lies on the card."""
    away = 1 + .5758 * (DEEP - y) / DEEP                            # how far: 1 at the front edge, 1.5758 at the back
    return VANISH[0] + (x - WIDE / 2) / away, VANISH[1] + (186 - VANISH[1]) / away


def printed(cr, ink, light=1):
    """What was drawn on the face, as it looks in the picture, point by point."""
    d = "".join({cairo.PATH_MOVE_TO: "M%.2f %.2f", cairo.PATH_LINE_TO: "L%.2f %.2f"}[kind] % on_card(*to) if to else "Z"
                for kind, to in cr.copy_path_flat())
    return f'<path d="{d}" fill="{ink}" opacity="{light}"/>'


def face():
    cr = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1))
    cr.set_tolerance(.1)
    return cr


def bars():
    """The four bars on the face: (left, back, width, depth), as far from the letters as from the card's edges."""
    front, longest, gap = DEEP - MARGIN, DEEP - 3 * MARGIN - CAPITAL, 10
    width = (WIDE - 2 * MARGIN - 3 * gap) / 4
    return [(MARGIN + i * (width + gap), front - longest * share, width, longest * share)
            for i, share in enumerate((.31, .54, .77, 1))]


def signal(percent, ink):
    out = []
    for i, (x, y, width, depth) in enumerate(bars()):
        cr, r = face(), 4
        for cx, cy, turn in ((x + width - r, y + r, -1), (x + width - r, y + depth - r, 0), (x + r, y + depth - r, 1), (x + r, y + r, 2)):
            cr.arc(cx, cy, r, turn * math.pi / 2, (turn + 1) * math.pi / 2)
        cr.close_path()
        out.append(printed(cr, ink, 1 if percent > 25 * i else .28))
    return "".join(out)


def words(text, ink):
    """LTE or 5G in the flat part at the back: as far from the left edge and the cut as from the back edge."""
    cr = face()
    cr.select_font_face("Inter ExtraBold", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(100)
    cr.text_path(text)
    left, top, right, bottom = cr.path_extents()
    path, room = cr.copy_path(), FLAT - 2 * MARGIN
    wide = min(room / (right - left), CAPITAL / (bottom - top) * .74)   # 5G is short: not pulled wide, in the middle
    cr.new_path()
    cr.translate(MARGIN + (room - (right - left) * wide) / 2, MARGIN)
    cr.scale(wide, CAPITAL / (bottom - top))
    cr.translate(-left, -top)
    cr.append_path(path)
    cr.identity_matrix()
    return printed(cr, ink)


def drawing(card, carrier, kind, percent):
    """The plain card's own SVG, colored and printed on; None: it is another card than the one this knows."""
    if PLASTIC not in card or '<g id="chip">' not in card:
        return None
    top, middle, bottom, ink = colors(carrier)
    return card.replace(PLASTIC, f'<stop offset="0" stop-color="{top}"/><stop offset=".6" stop-color="{middle}"/>'
                                 f'<stop offset="1" stop-color="{bottom}"/>').replace(
        '<g id="chip">', '<g id="chip" display="none">').replace("</svg>", signal(percent, ink) + words(kind, ink) + "</svg>")


def forget():
    """The icon theme changed."""
    _last.clear()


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
