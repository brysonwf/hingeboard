# SPDX-License-Identifier: GPL-2.0-or-later
"""The frosted bar of the desk's dock (deskdock.py)."""
import gi

gi.require_version("Graphene", "1.0")
from duoshell import wallpaper  # noqa: E402
from gi.repository import Gdk, Graphene, Gsk, Gtk  # noqa: E402


class Glass(Gtk.Widget):
    """The wallpaper behind the bar, blurred, a light tint and a hairline rim."""

    def __init__(self, dock):
        super().__init__()
        self.dock = dock
        self.set_can_target(False)

    def do_snapshot(self, snapshot):
        w, h = self.get_width(), self.get_height()
        area = Graphene.Rect().init(0, 0, w, h)
        shape = Gsk.RoundedRect()
        shape.init_from_rect(area, h * .29)
        snapshot.push_rounded_clip(shape)
        wall = self.dock.wall()
        if wall is not None and wall.texture is not None:
            screen, tex = self.dock.monitor.get_geometry(), wall.texture
            x, y, dw, dh = wallpaper.draw_rect(wall.name, wall.panels, wall.mode, (screen.width, screen.height),
                                               (tex.get_width(), tex.get_height()))
            left, top = (screen.width - w) / 2, screen.height - h - self.dock.under
            snapshot.push_blur(h * .3)
            snapshot.push_clip(Graphene.Rect().init(-h, -h, w + 2 * h, 3 * h))
            snapshot.append_scaled_texture(tex, Gsk.ScalingFilter.TRILINEAR, Graphene.Rect().init(x - left, y - top, dw, dh))
            snapshot.pop()
            snapshot.pop()
        tint, rim = Gdk.RGBA(), Gdk.RGBA()
        tint.parse("rgba(255,255,255,0.24)")
        rim.parse("rgba(255,255,255,0.32)")
        snapshot.append_color(tint, area)
        snapshot.pop()
        snapshot.append_border(shape, [1] * 4, [rim] * 4)
