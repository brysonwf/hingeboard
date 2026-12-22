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
    "files": (BLUE,
              '<path d="M22 33a5 5 0 0 1 5-5h14l8 8h24a5 5 0 0 1 5 5v27a5 5 0 0 1-5 5H27a5 5 0 0 1-5-5z" fill="#fff"/>'),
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


def number(text, y=86, size=25):
    return (f'<text x="50" y="{y}" text-anchor="middle" font-family="sans-serif" font-weight="700" font-size="{size}" '
            f'fill="#fff">{text}</text>')


def waves(paths, level, width):
    """Lines that light up one after the other, each softly, as the level (0 to 1) rises through them."""
    return "".join(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{width}" stroke-linecap="round" '
                   f'opacity="{.2 + .8 * max(0, min(1, level * len(paths) - i)):.2f}"/>' for i, d in enumerate(paths))


def wifi(percent):
    """None: not connected."""
    arcs = ("M39 62a15.5 15.5 0 0 1 22 0", "M27.5 50a32 32 0 0 1 45 0", "M16.5 38.5a47.5 47.5 0 0 1 67 0")
    dot = f'<circle cx="50" cy="75" r="6.5" fill="#fff" opacity="{.3 if percent is None else 1}"/>'
    return SLATE, dot + waves(arcs, (percent or 0) / 100, 8)


def sound(percent, muted):
    speaker = ('<path d="M20 43q0-4 4-4h9L45 28q5-4 5 2v40q0 6-5 2L33 61h-9q-4 0-4-4z" fill="#fff" '
               f'opacity="{.45 if muted else 1}"/>')
    if muted:
        return SLATE, (speaker + '<path d="M63 41l18 18M81 41L63 59" fill="none" stroke="#fff" stroke-width="8" '
                               'stroke-linecap="round"/>')
    arcs = ("M60 42.5a11 11 0 0 1 0 15", "M68.5 34a23 23 0 0 1 0 32", "M77 25.5a35 35 0 0 1 0 49")
    return SLATE, speaker + waves(arcs, percent / 100, 7)


def battery(percent, charging):
    """One pill that fills up, with the number inside, as on a Galaxy phone: green while it charges, red when low."""
    color = "#1fb655" if charging else "#e5484d" if percent <= 20 else "#8a8aa6"
    bolt = '<path d="M80 36L69 53h8l-4 13 12-18h-8z" fill="#fff"/>' if charging else ""
    middle, size = (39, 32) if charging else (50, 36)
    if percent == 100:
        size -= 5
    return SLATE, ('<clipPath id="pill"><rect x="7" y="27" width="86" height="46" rx="23"/></clipPath>'
                   '<g clip-path="url(#pill)">'
                   '<rect x="7" y="27" width="86" height="46" fill="#23233a"/>'
                   f'<rect x="7" y="27" width="{86 * percent / 100:.0f}" height="46" fill="{color}"/></g>{bolt}'
                   f'<text x="{middle}" y="{50 + size * .36:.0f}" text-anchor="middle" font-family="sans-serif" '
                   f'font-weight="700" font-size="{size}" fill="#fff">{percent}</text>')


def cpu(history):
    """The processor's load as a moving graph, newest on the right, with the number under it."""
    step = 76 / max(1, len(history) - 1)
    points = " ".join(f"{12 + i * step:.0f},{54 - v * .38:.0f}" for i, v in enumerate(history))
    return DARK, (f'<polygon points="12,58 {points} 88,58" fill="#8f7bff" opacity=".45"/>'
                  f'<polyline points="{points}" fill="none" '
                  f'stroke="#a898ff" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>'
                  + number(f"{history[-1]}%"))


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
