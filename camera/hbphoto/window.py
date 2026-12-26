# SPDX-License-Identifier: GPL-2.0-or-later
"""The Camera app's screen: the picture, and round it what a phone's camera has, at the bottom or, sideways, at the right."""
import time

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from . import camera, drawings, files, zoom  # noqa: E402
from .picture import Picture  # noqa: E402

FLASH, TIMER = ("off", "auto", "on"), (0, 3, 10)
BACK = [name for name, lens in camera.LENSES.items() if lens.back]


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Camera", default_width=538, default_height=757)
        self.add_css_class("photo")
        css = Gtk.CssProvider()
        css.load_from_string(drawings.STYLE)
        Gtk.StyleContext.add_provider_for_display(self.get_display(), css, 700)
        self.set_titlebar(Gtk.Box(visible=False))
        self.flash, self.timer, self.waiting, self.since, self.sideways, self.path = 0, 0, 0, None, None, None
        self.picture, self.icons = Picture(), {n: drawings.icon(n) for n in drawings.ICONS}
        self.camera = camera.Camera(self.shown, self.failed)
        self._parts()
        self.connect("close-request", lambda _w: self.camera.stop() or self.camera.torch(False))
        tap = Gtk.GestureClick()
        tap.connect("released", self.tapped)
        self.picture.add_controller(tap)
        pinch = Gtk.GestureZoom()
        pinch.connect("begin", self.pinch_begin)
        pinch.connect("scale-changed", self.pinched)
        pinch.connect("end", self.pinch_end)
        self.picture.add_controller(pinch)
        self.pinch, self.pinch_from, self.pinch_to = pinch, None, None
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.key)
        self.add_controller(keys)
        self.picture.connect("map", lambda _p: GLib.idle_add(self.go))
        self.add_tick_callback(self.lay)
        self.remember(camera.newest())

    # what is on the screen

    def _button(self, name, act, look):
        button = Gtk.Button(child=Gtk.Image(paintable=self.icons[name], pixel_size=30), halign=Gtk.Align.CENTER,
                            valign=Gtk.Align.CENTER)
        button.add_css_class(look)
        button.connect("clicked", lambda _b: act())
        return button

    def _choices(self, look, entries, act):
        box, buttons = Gtk.Box(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER), {}
        box.add_css_class(look)
        for key, text in entries:
            buttons[key] = Gtk.Button(label=text)
            buttons[key].connect("clicked", lambda _b, k=key: act(k))
            box.append(buttons[key])
        return box, buttons

    def _parts(self):
        self.x = self._button("close", self.close, "tool")
        self.bolt = self._button("flash-off", self.next_flash, "tool")
        self.clock = self._button("timer-0", self.next_timer, "tool")
        self.flip = self._button("flip", self.turn_round, "flip")
        self.last = Gtk.Button(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, overflow=Gtk.Overflow.HIDDEN)
        self.last.add_css_class("last")
        self.last.connect("clicked", lambda _b: self.open_last())
        self.shutter = Gtk.Button(child=Gtk.Box(), halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.shutter.add_css_class("shutter")
        self.shutter.connect("clicked", lambda _b: self.press())
        self.chips, self.lens = self._choices("chips", [(n, camera.LENSES[n].text) for n in BACK], self.use)
        self.modes, self.mode = self._choices("modes", (("photo", "Photo"), ("video", "Video")), self.set_mode)
        self.count = Gtk.Label(visible=False, can_target=False)
        self.count.add_css_class("count")
        self.length = Gtk.Label(visible=False, halign=Gtk.Align.CENTER, valign=Gtk.Align.START, margin_top=14)
        self.length.add_css_class("length")
        self.note = Gtk.Label(visible=False, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, wrap=True)
        self.note.add_css_class("note")
        self.chips.set_valign(Gtk.Align.END)
        self.chips.set_margin_bottom(14)
        self.view = Gtk.Overlay(child=self.picture, hexpand=True, vexpand=True)
        for part in (self.chips, self.count, self.length, self.note):
            self.view.add_overlay(part)
        self.tools = Gtk.Box(homogeneous=True, spacing=12, margin_top=8, margin_bottom=8, margin_start=8, margin_end=8)
        self.main = Gtk.Box(homogeneous=True, margin_top=14, margin_bottom=10, margin_start=14, margin_end=14)
        self.below = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        self.all = Gtk.Box()
        for part in (self.x, self.bolt, self.clock):
            self.tools.append(part)
        self.below.append(self.main)
        self.below.append(self.modes)
        self.modes.set_margin_bottom(14)
        for part in (self.tools, self.view, self.below):
            self.all.append(part)
        self.set_child(self.all)

    def lay(self, *_a):
        """Upright: tools at the top, the shutter at the bottom. Sideways: tools at the left, the shutter at the right."""
        sideways = self.get_width() > self.get_height()
        if sideways != self.sideways and self.get_width():
            self.sideways = sideways
            along, across = Gtk.Orientation.HORIZONTAL, Gtk.Orientation.VERTICAL
            self.all.set_orientation(along if sideways else across)
            self.tools.set_orientation(across if sideways else along)
            self.tools.set_valign(Gtk.Align.START if sideways else Gtk.Align.FILL)
            self.main.set_orientation(across if sideways else along)
            self.main.set_spacing(18 if sideways else 0)
            for part in (self.last, self.shutter, self.flip):
                if part.get_parent():
                    self.main.remove(part)
            for part in (self.flip, self.shutter, self.last) if sideways else (self.last, self.shutter, self.flip):
                self.main.append(part)
        return GLib.SOURCE_CONTINUE

    def refresh(self):
        back = camera.LENSES[self.camera.lens].back
        self.chips.set_visible(back and len(BACK) > 1)
        self.bolt.set_visible(bool(camera.LIGHT))
        self.bolt.set_sensitive(back)
        self.bolt.set_opacity(1 if back else .3)
        for group, now in ((self.lens, self.camera.lens), (self.mode, self.camera.mode)):
            for key, button in group.items():
                (button.add_css_class if key == now else button.remove_css_class)("on")
        for name in BACK:                                                   # the lens in use shows how far it is zoomed
            self.lens[name].set_label(zoom.label(self.camera.number()) if name == self.camera.lens else camera.LENSES[name].text)
        self.picture.times = self.camera.times
        self.picture.queue_draw()
        for look, on in (("video", self.camera.mode == "video"), ("running", bool(self.camera.video))):
            (self.shutter.add_css_class if on else self.shutter.remove_css_class)(look)
        for part in (self.modes, self.last, self.flip, self.chips):         # out of sight, in place: the shutter stays put
            part.set_opacity(0 if self.camera.video else 1)
            part.set_can_target(not self.camera.video)

    # the camera's side

    def go(self):
        if not self.camera.pipe:
            self.camera.start()
        return False

    def shown(self, paintable):
        lens = self.camera.lens
        self.note.set_visible(False)
        self.picture.set(paintable, camera.turned(lens), not camera.LENSES[lens].back)
        self.refresh()

    def failed(self, text):
        self.note.set_label(text)
        self.note.set_visible(True)
        GLib.timeout_add(1500, self.go)

    # what the fingers do

    def use(self, lens):
        if self.waiting:
            return
        if lens != self.camera.lens:
            self.camera.start(lens=lens)
        elif self.camera.times > 1:                                         # its button again: all of its picture
            self.camera.zoom_to(0)
            self.refresh()

    def turn_round(self):
        self.use(camera.side(not camera.LENSES[self.camera.lens].back) or self.camera.lens)

    def set_mode(self, mode):
        if mode != self.camera.mode and not self.waiting:
            self.camera.start(mode=mode)

    def next_flash(self):
        self.flash = (self.flash + 1) % len(FLASH)
        self.bolt.get_child().set_from_paintable(self.icons["flash-" + FLASH[self.flash]])

    def next_timer(self):
        self.timer = (self.timer + 1) % len(TIMER)
        self.clock.get_child().set_from_paintable(self.icons[f"timer-{TIMER[self.timer]}"])

    def tapped(self, _gesture, _n, x, y):
        spot = self.picture.spot(x, y)
        if spot and camera.LENSES[self.camera.lens].focus:
            self.picture.focus_ring(x, y)
            self.camera.focus(spot)

    def pinch_begin(self, *_a):
        self.pinch.set_state(Gtk.EventSequenceState.CLAIMED)                # and not a tap as well
        self.pinch_from = None if self.camera.video or self.waiting or self.camera.asked else self.camera.number()
        self.pinch_to = self.pinch_from

    def pinched(self, _gesture, scale):
        if self.pinch_from:
            self.pinch_to = self.pinch_from * scale
            self.camera.zoom_to(self.pinch_to)
            self.refresh()

    def pinch_end(self, *_a):
        if self.pinch_from:
            self.pinch_from = None                                          # with a finger off the gesture has no scale any more
            self.camera.zoom_end(self.pinch_to)
            self.refresh()

    def key(self, _controller, value, _code, _state):
        if value in (Gdk.KEY_AudioRaiseVolume, Gdk.KEY_AudioLowerVolume, Gdk.KEY_space, Gdk.KEY_Return, Gdk.KEY_Camera):
            self.press()
            return True
        if value == Gdk.KEY_Escape:
            self.close()
        return False

    def press(self):
        """The shutter: at once, or after the self-timer; a second press during that stops it."""
        if self.camera.video:
            return self.finish_video()
        if self.waiting:
            self.waiting = 0
        elif TIMER[self.timer]:
            self.waiting = TIMER[self.timer] + 1
            self.tick()
            GLib.timeout_add_seconds(1, self.tick)
        elif self.camera.pipe:
            self.take()

    def tick(self):
        if self.waiting:
            self.waiting -= 1
            if not self.waiting:
                self.take()
        self.count.set_label(str(self.waiting))
        self.count.set_visible(self.waiting > 0)
        return self.waiting > 0

    def take(self):
        back = camera.LENSES[self.camera.lens].back
        light = back and (FLASH[self.flash] == "on" or FLASH[self.flash] == "auto" and self.camera.dark())
        if self.camera.mode == "photo":
            return self.camera.when_sharp(lambda: self.picture.blink() or self.camera.photo(light, self.saved))
        self.camera.torch(light)
        self.camera.record()
        self.since = time.monotonic()
        self.running()
        GLib.timeout_add(500, self.running)
        self.refresh()
        return None

    def running(self):
        if self.since is not None:
            seconds = int(time.monotonic() - self.since)
            self.length.set_label(f"{seconds // 60}:{seconds % 60:02}")
        self.length.set_visible(self.since is not None)
        return self.since is not None

    def finish_video(self):
        self.since = None
        self.camera.torch(False)
        self.camera.record_end(self.saved)
        self.running()
        self.refresh()

    # the last picture

    def saved(self, path):
        if path:
            self.remember(path)
        else:
            self.note.set_label("Not saved")
            self.note.set_visible(True)
            GLib.timeout_add_seconds(3, lambda: self.note.set_visible(False))
        return False

    def remember(self, path):
        self.path = path
        if path:
            GLib.Thread.new("thumbnail", lambda: GLib.idle_add(self.put_last, files.thumbnail(path, 120)))

    def put_last(self, picture):
        if picture:
            self.last.set_child(Gtk.Image(paintable=Gdk.Texture.new_for_pixbuf(picture), pixel_size=58))
        return False

    def open_last(self):
        if self.path:
            Gtk.FileLauncher(file=Gio.File.new_for_path(self.path)).launch(self, None, None)
