# SPDX-License-Identifier: GPL-2.0-or-later
"""The app's own icons, white lines on nothing, and its colors."""
import gi

gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib  # noqa: E402

LINE = 'fill="none" stroke="#fff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"'
BOLT = '<path d="M36 6L14 36h15l-4 22 25-32H34z" fill="#fff"/>'
CLOCK = f'<circle cx="32" cy="36" r="20" {LINE}/><path d="M26 7h12" {LINE}/>'


def number(n):
    return (f'<text x="32" y="44" font-family="Inter" font-size="22" font-weight="700" text-anchor="middle" '
            f'fill="#fff">{n}</text>')


ICONS = {
    "flash-off": f'<g opacity=".55">{BOLT}</g><path d="M10 10l44 44" {LINE}/>',
    "flash-auto": f'<g transform="translate(-8 0)">{BOLT}</g><text x="50" y="26" font-family="Inter" font-size="22" '
                  f'font-weight="800" text-anchor="middle" fill="#fff">A</text>',
    "flash-on": BOLT,
    "timer-0": CLOCK + f'<path d="M32 36V25" {LINE}/>',
    "timer-3": CLOCK + number(3),
    "timer-10": CLOCK + number(10),
    "flip": f'<path d="M12 27a21 21 0 0 1 37-9M52 37a21 21 0 0 1-37 9M50 6v13H37M14 58V45h13" {LINE}/>',
    "close": f'<path d="M16 16l32 32M48 16L16 48" {LINE}/>',
}

STYLE = """
window.photo { background: #000; color: #fff; font-family: Inter, sans-serif; }
.photo button { background: none; border: none; box-shadow: none; outline: none; padding: 0; min-width: 0; min-height: 0;
                color: #fff; }
.photo .tool { min-width: 56px; min-height: 56px; border-radius: 28px; }
.photo .tool:active { background: rgba(255,255,255,.2); }
.photo .flip { min-width: 60px; min-height: 60px; border-radius: 30px; background: rgba(255,255,255,.16); }
.photo .last { min-width: 58px; min-height: 58px; border-radius: 40px; border: 2.5px solid #fff; background-color: #222; }
.photo .shutter { min-width: 72px; min-height: 72px; border-radius: 45px; border: 5px solid #fff; padding: 5px; }
.photo .shutter > * { min-width: 62px; min-height: 62px; border-radius: 40px; background: #fff;
                      transition: all 160ms ease-out; }
.photo .shutter:active > * { background: #bbb; }
.photo .shutter.video > * { background: #f2453d; margin: 20px; min-width: 22px; min-height: 22px; }
.photo .shutter.running > * { border-radius: 6px; }
.photo .chips { background: rgba(0,0,0,.42); border-radius: 28px; padding: 5px; }
.photo .chips button { min-width: 42px; min-height: 42px; border-radius: 21px; margin: 0 5px; font-weight: 700;
                       font-size: 14px; background: rgba(255,255,255,.14); }
.photo .chips button.on, .photo .modes button.on { background: #e9ddff; color: #22005d; }
.photo .modes button { padding: 6px 16px; border-radius: 18px; font-weight: 600; font-size: 15px; }
.photo .count { font-size: 120px; font-weight: 700; text-shadow: 0 0 12px rgba(0,0,0,.7); }
.photo .length { background: #f2453d; border-radius: 14px; padding: 4px 14px; font-weight: 700; }
.photo .note { background: rgba(0,0,0,.6); border-radius: 16px; padding: 10px 18px; font-size: 16px; }
"""


def icon(name):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="128" height="128">{ICONS[name]}</svg>'
    return Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg.encode()))
