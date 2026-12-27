# SPDX-License-Identifier: GPL-2.0-or-later
"""The dock's own pictures (deskdock.py), as SVG on a field of 100 by 100."""
import os

from gi.repository import Gdk, GdkPixbuf, Gio, GLib

from . import dockcard

HERE = "/usr/share/icons/Hingeboard/scalable/"

# (top, bottom) of the tile; None: no tile
DARK, BARE = ("#4a4a58", "#15151c"), None
LINE = 'fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"'
BLUE_TOOTH = f'<path d="M32 34l36 32-18 17V17l18 17-36 32" {LINE}/>'


def faded(body, on):
    return body if on else f'<g opacity=".4">{body}</g>'


def bluetooth(on):
    return BARE, faded(BLUE_TOOTH, on)


def bell(new, quiet=False):
    """Full while there is something new; pale while programs are kept quiet."""
    body = ('<path d="M50 14c-16 0-25 11-25 26v15l-8 12c-1 2 0 4 3 4h60c3 0 4-2 '
                  '3-4l-8-12V40c0-15-9-26-25-26z" fill="#fff"/>'
                  '<path d="M41 77a9.5 9.5 0 0 0 18 0z" fill="#fff"/>' if new else
                  f'<path d="M50 17c-14 0-22 10-22 24v14l-7 12h58l-7-12V41c0-14-8-24-22-24z" {LINE}/>'
                  f'<path d="M42 80h16" {LINE}/>')
    return BARE, faded(body, not quiet)


def waves(paths, level, width):
    """Lines that light up one after the other, each softly, as the level (0 to 1) rises through them."""
    return "".join(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{width}" stroke-linecap="round" '
                   f'opacity="{.2 + .8 * max(0, min(1, level * len(paths) - i)):.2f}"/>' for i, d in enumerate(paths))


def wifi(percent):
    """None: not connected."""
    arcs = ("M39 62a15.5 15.5 0 0 1 22 0", "M27.5 50a32 32 0 0 1 45 0", "M16.5 38.5a47.5 47.5 0 0 1 67 0")
    dot = f'<circle cx="50" cy="75" r="6.5" fill="#fff" opacity="{.3 if percent is None else 1}"/>'
    return BARE, dot + waves(arcs, (percent or 0) / 100, 8)


def mobile(percent, kind):
    """Four bars, as on every phone, with LTE or 5G over the short ones."""
    bars = "".join(f'<rect x="{18 + 17 * i}" y="{66 - 13 * i}" width="12" height="{14 + 13 * i}" rx="3" '
                   f'fill="#fff" opacity="{1 if percent > 25 * i else .3}"/>' for i in range(4))
    return BARE, bars + (
        f'<text x="16" y="40" font-family="Inter" font-size="21" font-weight="700" fill="#fff">{kind}</text>')


WORD = 'font-family="Inter" text-anchor="middle"'


def calendar(month, day):
    """A calendar leaf with today on it."""
    return ("#ffffff", "#e6e6ee"), (
        '<path d="M4 34V26A22 22 0 0 1 26 4h48a22 22 0 0 1 22 22v8z" fill="#ef4444"/>'
        f'<text x="50" y="27" {WORD} font-size="21" font-weight="700" fill="#fff">{month}</text>'
        f'<text x="50" y="82" {WORD} font-size="50" font-weight="600" fill="#26243a">{day}</text>')


def clock(hour, minute):
    """The hour over the minutes, as on an Android phone."""
    return DARK, "".join(f'<text x="50" y="{y}" {WORD} font-size="45" font-weight="700" fill="{color}">{part}</text>'
                         for part, y, color in ((hour, 47, "#fff"), (minute, 85, "#b8a9ff")))


def sound(percent, muted):
    speaker = ('<path d="M20 43q0-4 4-4h9L45 28q5-4 5 2v40q0 6-5 2L33 61h-9q-4 0-4-4z" fill="#fff" '
               f'opacity="{.45 if muted else 1}"/>')
    if muted:
        return BARE, (speaker + '<path d="M63 41l18 18M81 41L63 59" fill="none" stroke="#fff" stroke-width="8" '
                               'stroke-linecap="round"/>')
    arcs = ("M60 42.5a11 11 0 0 1 0 15", "M68.5 34a23 23 0 0 1 0 32", "M77 25.5a35 35 0 0 1 0 49")
    return BARE, speaker + waves(arcs, percent / 100, 7)


def battery(percent, charging):
    """Flat like its neighbours: it fills up in white (red when low), the number inside, a bolt while it charges.
    What is written stands dark on the full part and white on the empty one."""
    level, low = 5 + 82 * percent / 100, percent <= 20 and not charging
    size, middle = (29, 37) if charging and percent == 100 else (33, 38) if charging else (35, 46)
    inside = (f'<text x="{middle}" y="{50 + size * .36:.0f}" {WORD} font-size="{size}" font-weight="700">{percent}</text>'
              + ('<path d="M75 33L62 52h8l-4 15 13-20h-8z"/>' if charging else ""))
    return BARE, ('<clipPath id="body"><rect x="5" y="26" width="82" height="48" rx="15"/></clipPath>'
                  f'<clipPath id="full"><rect x="0" y="0" width="{level:.1f}" height="100"/></clipPath>'
                  f'<clipPath id="empty"><rect x="{level:.1f}" y="0" width="100" height="100"/></clipPath>'
                  '<g clip-path="url(#body)"><rect x="5" y="26" width="82" height="48" fill="#fff" opacity=".32"/>'
                  f'<rect x="5" y="26" width="{level - 5:.1f}" height="48" fill="{"#ff5a5f" if low else "#fff"}"/></g>'
                  '<path d="M90.5 42q6 3 6 8t-6 8z" fill="#fff" opacity=".45"/>'
                  f'<g clip-path="url(#full)" fill="{"#fff" if low else "#34306a"}">{inside}</g>'
                  f'<g clip-path="url(#empty)" fill="#fff">{inside}</g>')


def svg(glyph):
    colors, body = glyph
    tile = "" if colors is None else (
        f'<defs><linearGradient id="t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{colors[0]}"/>'
        f'<stop offset="1" stop-color="{colors[1]}"/></linearGradient>'
        '<linearGradient id="e" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/>'
        '<stop offset=".35" stop-color="#fff" stop-opacity=".08"/></linearGradient></defs>'
        '<rect x="4" y="4" width="92" height="92" rx="22" fill="url(#t)"/>'
        '<rect x="4.8" y="4.8" width="90.4" height="90.4" rx="21.2" fill="none" stroke="url(#e)" stroke-width="1.6"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{tile}{body}</svg>'


def texture(text, size):
    stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(text.encode()))
    return Gdk.Texture.new_for_pixbuf(GdkPixbuf.Pixbuf.new_from_stream_at_scale(stream, size, size, True, None))


def launcher(size):
    """Start: a Surface Duo lying open with Hingeboard on it (desktop/launcher draws it), made as small as it is shown."""
    path = os.path.join(os.path.dirname(__file__), "launcher.png")
    return Gdk.Texture.new_for_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True))


def sim(carrier, kind, percent):
    """The SIM card in its carrier's color with its signal on it; None: no such picture here."""
    try:
        with open(HERE + "sim-card.svg", encoding="utf-8") as f:
            return dockcard.drawing(f.read(), carrier, kind, percent)
    except (OSError, TypeError):
        return None
