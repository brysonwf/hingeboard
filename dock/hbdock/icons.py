# SPDX-License-Identifier: GPL-2.0-or-later
"""The dock's own icons: one flat tile, one colour, one white glyph; and other programs' icons from the icon theme."""
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

SLATE, INDIGO, GREEN, ORANGE, AMBER, BLUE, DARK = (
    "#3f3f5a", "#5b5bf0", "#12b75f", "#f2743b", "#e8a412", "#2f8cf0", "#1d1d26")
LINE = 'fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"'
DOTS = "".join(f'<circle cx="{x}" cy="{y}" r="6.5"/>' for x in (29, 50, 71) for y in (29, 50, 71))
TEETH = "".join(f'<rect x="44.5" y="17" width="11" height="15" rx="2.5" transform="rotate({i * 45} 50 50)"/>'
                for i in range(8))
PHONE = ("M36 26c3-1 6 0 7 3l4 10c1 3 0 5-2 7l-4 3c3 7 9 13 16 16l3-4c2-2 4-3 7-2l10 4c3 1 4 4 3 7l-2 6"
         "c-1 4-5 6-9 6-24-2-43-21-45-45 0-4 2-8 6-9z")

GLYPHS = {
    "start": (INDIGO, f'<g fill="#fff">{DOTS}</g>'),
    "files": (BLUE, '<path d="M22 33a5 5 0 0 1 5-5h14l8 8h24a5 5 0 0 1 5 5v27a5 5 0 0 1-5 5H27a5 5 0 0 1-5-5z" fill="#fff"/>'),
    "terminal": (DARK, f'<path d="M26 34l16 15-16 15M50 68h24" {LINE}/>'),
    "doorman": (ORANGE, f'<path d="{PHONE}" fill="#fff"/>'),
    "voice": (SLATE, '<circle cx="50" cy="50" r="21" fill="#fff"/>'),
    "voice-new": (GREEN, '<circle cx="50" cy="50" r="21" fill="#fff"/>'),
    "porchlight": (AMBER, '<path d="M50 20l24 9v18c0 16-10 27-24 33-14-6-24-17-24-33V29z" fill="#fff"/>'),
    "settings": (SLATE, f'<g fill="#fff">{TEETH}</g><circle cx="50" cy="50" r="18" fill="none" stroke="#fff"'
                 ' stroke-width="10"/>'),
    "trash": (SLATE, '<path d="M29 34h42l-4 42a5 5 0 0 1-5 4H38a5 5 0 0 1-5-4z" fill="#fff"/>'
              f'<path d="M25 27h50M42 20h16" {LINE}/>'),
    "app": (SLATE, '<rect x="27" y="27" width="46" height="46" rx="9" fill="#fff"/>'),
}


def wifi(bars):
    arcs = ("M39.5 64a15 15 0 0 1 21 0", "M28 52a31 31 0 0 1 44 0", "M17 40a47 47 0 0 1 66 0")
    lines = "".join(f'<path d="{d}" {LINE} opacity="{1 if i < bars else .3}"/>' for i, d in enumerate(arcs))
    return SLATE, lines + '<circle cx="50" cy="75" r="6" fill="#fff"/>'


def sound(percent, muted):
    waves = ("M61 41a12 12 0 0 1 0 18", "M69 32a25 25 0 0 1 0 36")
    level = 0 if muted or not percent else 1 if percent < 50 else 2
    right = f'<path d="M62 41l18 18M80 41L62 59" {LINE}/>' if not level else "".join(
        f'<path d="{d}" {LINE}/>' for d in waves[:level])
    return SLATE, '<path d="M19 41h13l18-15v48L32 59H19z" fill="#fff"/>' + right


def battery(percent, charging):
    color = "#fff" if percent > 20 or charging else "#ff6b60"
    body = (f'<rect x="17" y="33" width="60" height="34" rx="9" fill="none" stroke="#fff" stroke-width="6"/>'
            f'<rect x="81" y="43" width="6" height="14" rx="3" fill="#fff"/>'
            f'<rect x="23.5" y="39.5" width="{max(3, 47 * percent / 100):.1f}" height="21" rx="4" fill="{color}"/>')
    bolt = '<path d="M50 24L34 53h13l-5 23 21-32H50z" fill="#fff" stroke="#3f3f5a" stroke-width="4"/>'
    return SLATE, body + (bolt if charging else "")


def cpu(history):
    """The processor's load as a moving graph, newest on the right, with the number on top."""
    points = " ".join(f"{10 + i * 80 / max(1, len(history) - 1):.0f},{88 - v * .42:.0f}" for i, v in enumerate(history))
    return DARK, (f'<polygon points="10,88 {points} 90,88" fill="#8f7bff"/><text x="50" y="40" text-anchor="middle" '
                  f'font-family="sans-serif" font-weight="700" font-size="30" fill="#fff">{history[-1]}%</text>')


def svg(glyph):
    color, body = glyph
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="3" y="3" width="94" height="94" '
            f'rx="22" fill="{color}"/>{body}</svg>')


_cache = {}
_live = {}                                    # tiles that change all the time: only the newest is kept


def _surface(pixbuf):
    return Gdk.cairo_surface_create_from_pixbuf(pixbuf, 1, None)


def _draw(glyph, size):
    stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(svg(glyph).encode()))
    return _surface(GdkPixbuf.Pixbuf.new_from_stream_at_scale(stream, size, size, True, None))


def tile(glyph, size, live=None):
    if live:
        if _live.get((live, size), (None,))[0] != glyph:
            _live[live, size] = (glyph, _draw(glyph, size))
        return _live[live, size][1]
    if (glyph, size) not in _cache:
        _cache[glyph, size] = _draw(glyph, size)
    return _cache[glyph, size]


def themed(icon, size):
    """A program's icon (Gio.Icon) from the icon theme, or our plain tile."""
    key = (icon.to_string() if icon else None, size)
    if key not in _cache:
        info = icon and Gtk.IconTheme.get_default().lookup_by_gicon(icon, size, Gtk.IconLookupFlags.FORCE_SIZE)
        try:
            _cache[key] = _surface(info.load_icon()) if info else tile(GLYPHS["app"], size)
        except GLib.Error:
            _cache[key] = tile(GLYPHS["app"], size)
    return _cache[key]
