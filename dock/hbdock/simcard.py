# SPDX-License-Identifier: GPL-2.0-or-later
"""One icon for a SIM card and its signal: the card in its carrier's color, LTE or 5G and four bars lying on it."""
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


def on_card(x, y):
    """Where a point of the card's face is in the picture; the face is 200 wide and 190 deep, (0, 0) its left back corner.
    A true perspective: its side edges meet at (136.5, -329), and what is farther back is narrower and shorter."""
    away = 1.418 - .418 * y / 190                                   # how far: 1 at the front edge, 1.418 at the back
    return 136.5 + (x - 108.5) / away, 515 / away - 329


def shape(points, ink, light=1):
    d = " ".join("%.1f,%.1f" % on_card(*point) for point in points)
    return f'<polygon points="{d}" fill="{ink}" stroke="{ink}" stroke-width="3" stroke-linejoin="round" opacity="{light}"/>'


def bars(percent, ink):
    """Four bars that lie on the card."""
    out = []
    for i in range(4):
        x, far = 24 + 40 * i, 174 - (32 + 20 * i)
        out.append(shape(((x, 174), (x + 31, 174), (x + 31, far), (x, far)), ink, 1 if percent > 25 * i else .28))
    return "".join(out)


def words(text, ink):
    """LTE or 5G, lying on the card too: the letters' outlines, point by point."""
    cr = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1))
    cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(66)
    cr.set_tolerance(.3)
    cr.move_to(20, 70)
    cr.text_path(text)
    d = "".join({cairo.PATH_MOVE_TO: "M%.1f %.1f", cairo.PATH_LINE_TO: "L%.1f %.1f"}[kind] % on_card(*to) if to else "Z"
                for kind, to in cr.copy_path_flat())
    return f'<path d="{d}" fill="{ink}" stroke="{ink}" stroke-width="2"/>'


def drawing(card, carrier, kind, percent):
    """The plain card's own SVG, colored and printed on; None: it is another card than the one this knows."""
    if PLASTIC not in card or '<g id="chip">' not in card:
        return None
    top, middle, bottom, ink = colors(carrier)
    return card.replace(PLASTIC, f'<stop offset="0" stop-color="{top}"/><stop offset=".6" stop-color="{middle}"/>'
                                 f'<stop offset="1" stop-color="{bottom}"/>').replace(
        '<g id="chip">', '<g id="chip" display="none">').replace("</svg>", bars(percent, ink) + words(kind, ink) + "</svg>")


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
