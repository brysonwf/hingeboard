# SPDX-License-Identifier: GPL-2.0-or-later
"""The dock's own icons: a softly shaded tile with a white glyph (programs), or only the glyph (status);
and other programs' icons from the icon theme."""
import functools
import os

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

# (top, bottom) of the tile; None: no tile
SLATE, INDIGO, GREEN, ORANGE, AMBER, BLUE, DARK, BARE = (
    ("#a4a9b6", "#5f6473"), ("#8f7bff", "#4a3fe0"), ("#5fe08a", "#0ea95a"), ("#ff9d5c", "#ee5a2a"),
    ("#ffd257", "#f09a0a"), ("#5cc0ff", "#1670ee"), ("#4a4a58", "#15151c"), None)
LINE = 'fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"'
DOTS = "".join(f'<circle cx="{x}" cy="{y}" r="6.5"/>' for x in (29, 50, 71) for y in (29, 50, 71))
TEETH = "".join(f'<rect x="42.5" y="13" width="15" height="18" rx="4.5" transform="rotate({i * 45} 50 50)"/>'
                for i in range(8))
PHONE = ("M36 26c3-1 6 0 7 3l4 10c1 3 0 5-2 7l-4 3c3 7 9 13 16 16l3-4c2-2 4-3 7-2l10 4c3 1 4 4 3 7l-2 6"
         "c-1 4-5 6-9 6-24-2-43-21-45-45 0-4 2-8 6-9z")
# a speech bubble with a receiver in it
VOICE = ('<path d="M50 21c18 0 32 11.5 32 26S68 73 50 73c-3.5 0-7-.4-10-1.2L25.5 80c-1.5.8-3-.5-2.5-2l3.5-11.5'
         'C21 62 18 55 18 47c0-14.5 14-26 32-26z" fill="#fff"/>'
         f'<path d="{PHONE}" transform="translate(28.5 26) scale(.43)" fill="#12a457"/>')

GLYPHS = {
    "start": (INDIGO, f'<g fill="#fff">{DOTS}</g>'),
    "files": (BLUE,
              '<path d="M22 33a5 5 0 0 1 5-5h14l8 8h24a5 5 0 0 1 5 5v27a5 5 0 0 1-5 5H27a5 5 0 0 1-5-5z" fill="#fff"/>'),
    "terminal": (DARK, f'<path d="M26 34l16 15-16 15M50 68h24" {LINE}/>'),
    "doorman": (ORANGE, f'<path d="{PHONE}" fill="#fff"/>'),
    "voice": (GREEN, VOICE),
    "voice-new": (GREEN, VOICE + '<circle cx="80" cy="20" r="13" fill="#ff3b30" stroke="#fff" stroke-width="3"/>'),
    "porchlight": (AMBER, '<path d="M50 20l24 9v18c0 16-10 27-24 33-14-6-24-17-24-33V29z" fill="#fff"/>'),
    "settings": (BARE, f'<g fill="#fff">{TEETH}</g><circle cx="50" cy="50" r="21" fill="none" stroke="#fff"'
                 ' stroke-width="15"/>'),
    "trash": (SLATE, '<path d="M29 34h42l-4 42a5 5 0 0 1-5 4H38a5 5 0 0 1-5-4z" fill="#fff"/>'
              f'<path d="M25 27h50M42 20h16" {LINE}/>'),
    "app": (SLATE, '<rect x="27" y="27" width="46" height="46" rx="9" fill="#fff"/>'),
}


MIC = ('<rect x="38" y="16" width="24" height="42" rx="12" fill="#fff"/>'
       f'<path d="M27 47a23 23 0 0 0 46 0M50 71v13" {LINE}/>')
CAMERA = '<rect x="14" y="30" width="48" height="40" rx="10" fill="#fff"/><path d="M67 45l19-11v32L67 55z" fill="#fff"/>'
BLUE_TOOTH = f'<path d="M32 34l36 32-18 17V17l18 17-36 32" {LINE}/>'
# BlueZ's name for the kind of device -> its picture; anything else shows the Bluetooth sign
KINDS = {
    "audio-head": f'<path d="M21 62V50a29 29 0 0 1 58 0v12" {LINE}/>'
                  f'<rect x="15" y="54" width="18" height="28" rx="8" fill="#fff"/>'
                  '<rect x="67" y="54" width="18" height="28" rx="8" fill="#fff"/>',
    "audio-card": '<rect x="28" y="14" width="44" height="72" rx="10" fill="#fff"/>'
                  '<circle cx="50" cy="60" r="14" fill="#5a5a72"/>'
                  '<circle cx="50" cy="32" r="6" fill="#5a5a72"/>',
    "input-keyboard": '<rect x="10" y="30" width="80" height="42" rx="9" fill="#fff"/>'
                      '<path d="M22 42h56M22 52h56M34 62h32" stroke="#5a5a72" stroke-width="5" stroke-dasharray="6 5"/>',
    "input-mouse": '<rect x="31" y="14" width="38" height="72" rx="19" fill="#fff"/>'
                   '<path d="M50 25v14" stroke="#5a5a72" stroke-width="6" stroke-linecap="round"/>',
    "input-gaming": '<path d="M32 32h36c14 0 20 38 12 42-7 3-11-10-18-10H38c-7 0-11 13-18 10-8-4-2-42 12-42z" fill="#fff"/>'
                    '<path d="M34 42v14M27 49h14" stroke="#5a5a72" stroke-width="5"/>'
                    '<circle cx="66" cy="49" r="5" fill="#5a5a72"/>',
    "input-tablet": f'<path d="M24 78l5-19 41-41 14 14-41 41z" {LINE}/>',
    "phone": f'<rect x="31" y="13" width="38" height="74" rx="9" {LINE}/><path d="M46 75h8" {LINE}/>',
    "computer": f'<rect x="19" y="24" width="62" height="42" rx="6" {LINE}/><path d="M10 78h80" {LINE}/>',
}


def faded(body, on):
    return body if on else f'<g opacity=".4">{body}</g>'


def in_use(mic, camera):
    """The sign that something listens (orange) or watches (green), as on a phone."""
    if mic and camera:
        body = (f'<g transform="translate(-7 19) scale(.62)">{MIC}</g>'
                f'<g transform="translate(40 24) scale(.52)">{CAMERA}</g>')
    else:
        body = f'<g transform="translate(15 15) scale(.7)">{CAMERA if camera else MIC}</g>'
    return GREEN if camera else ORANGE, body


def bluetooth(on):
    return BARE, faded(BLUE_TOOTH, on)


def device(kind, on, battery):
    """A paired device: pale while it is not connected, its battery as a line under it."""
    body = next((picture for name, picture in KINDS.items() if kind.startswith(name)), BLUE_TOOTH)
    level = ""
    if battery is not None and on:
        color, wide = "#e5484d" if battery <= 20 else "#5fe08a", max(7, .6 * battery)
        level = ('<rect x="20" y="91" width="60" height="7" rx="3.5" fill="#fff" opacity=".3"/>'
                 f'<rect x="20" y="91" width="{wide:.0f}" height="7" rx="3.5" fill="{color}"/>')
    return BARE, faded(f'<g transform="translate(5 1) scale(.9)">{body}</g>', on) + level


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


@functools.lru_cache(maxsize=4)
def sim(carrier):
    """The SIM card with its carrier printed on it, under a smaller chip; None: use the plain card."""
    info = Gtk.IconTheme.get_default().lookup_icon("sim-card", 256, 0)
    try:
        with open(info.get_filename()) as f:
            card = f.read()
    except (AttributeError, OSError, TypeError):
        return None
    if not carrier or '<g id="chip">' not in card:
        return None
    size, name = min(46, 285 / len(carrier)), GLib.markup_escape_text(carrier)
    card = card.replace('<g id="chip">', '<g id="chip" transform="translate(47 12) scale(.62)">').replace(
        "</svg>", f'<text x="128" y="{150 + size * .36:.0f}" {WORD} font-size="{size:.0f}" font-weight="800" '
                  f'fill="#232a3d">{name}</text></svg>')
    stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(card.encode()))
    return GdkPixbuf.Pixbuf.new_from_stream_at_scale(stream, 256, 256, True, None)


def cpu(history):
    """The processor's load as a moving graph, newest on the right (the number is in the tile's name)."""
    step = 76 / max(1, len(history) - 1)
    points = " ".join(f"{12 + i * step:.0f},{74 - v * .48:.0f}" for i, v in enumerate(history))
    return DARK, (f'<polygon points="12,80 {points} 88,80" fill="#5ee6c5" opacity=".28"/>'
                  f'<polyline points="{points}" fill="none" '
                  f'stroke="#5ee6c5" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>')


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


def themed(icon, size, live=None):
    """A program's icon (Gio.Icon) from the icon theme, or our plain tile. live: whose picture it is, if it draws its own."""
    if isinstance(icon, GdkPixbuf.Pixbuf):
        if _live.get((live, size), (None,))[0] is not icon:
            _live[live, size] = (icon, _surface(icon.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)))
        return _live[live, size][1]
    key = (icon.to_string() if icon else None, size)
    if key not in _cache:
        info = icon and Gtk.IconTheme.get_default().lookup_by_gicon(icon, size, Gtk.IconLookupFlags.FORCE_SIZE)
        try:
            _cache[key] = _surface(info.load_icon()) if info else tile(GLYPHS["app"], size)
        except GLib.Error:
            _cache[key] = tile(GLYPHS["app"], size)
    return _cache[key]


def watch(redraw):
    """New pictures without a restart: an installed or updated program touches its icon theme's folder. Keep what this returns."""
    theme, waiting = Gtk.IconTheme.get_default(), []

    def fresh():
        waiting.clear()
        theme.rescan_if_needed()
        _cache.clear()
        sim.cache_clear()
        redraw()
        return False

    def touched(*_):
        if not waiting:                                    # many files at once: look when it is quiet again
            waiting.append(GLib.timeout_add(1500, fresh))

    theme.connect("changed", touched)
    names = {"hicolor", Gtk.Settings.get_default().get_property("gtk-icon-theme-name")}
    folders = [os.path.join(p, name) for p in theme.get_search_path() for name in sorted(names)]
    found = [Gio.File.new_for_path(p).monitor_directory(Gio.FileMonitorFlags.NONE, None) for p in folders if os.path.isdir(p)]
    for monitor in found:
        monitor.connect("changed", touched)
    return found
