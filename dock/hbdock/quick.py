# SPDX-License-Identifier: GPL-2.0-or-later
"""The panel of quick switches over the network, sound and battery icons: one for all three, as on Windows 11."""
import glob
import os

from gi.repository import Gio, GLib, Gtk

from .media import Media
from .panels import Card
from .status import read, run

HELPER = "/usr/local/lib/duo-shell/duo-shell-helper"        # OpenDuo's: the light of the phone's own screens
QUIET = "org.mate.NotificationDaemon"


def settings_page(page):
    """The program that has the settings for wifi or bluetooth here, or None."""
    for command in (("duo-settings " + page), {"wifi": "nm-connection-editor", "bluetooth": "blueman-manager"}[page]):
        if GLib.find_program_in_path(command.split()[0]):
            return command
    return None


class Quick(Card):
    def __init__(self, dock):
        super().__init__()
        self.dock, self.status, self.media, self.busy = dock, dock.status, Media(), True
        source = Gio.SettingsSchemaSource.get_default()
        self.quiet = Gio.Settings.new(QUIET) if source and source.lookup(QUIET, True) else None
        top = Gtk.Box(spacing=8, homogeneous=True)
        self.blue = self._switch(top, "Bluetooth", lambda on: dock.blue.power(on))
        self.still = self._switch(top, "Do Not Disturb", self._be_quiet)
        self.card.add(top)
        self.sound, self.mute = self._slider("Sound", self.status.set_volume, self.status.toggle_mute)
        self.light, _button = self._slider("Phone screens", self._shine)
        self.lit = self.light.get_parent()
        self.lit.set_no_show_all(True)
        self.play = Gtk.Box(spacing=4)
        self.title = Gtk.Label(xalign=0, ellipsize=3, max_width_chars=30)
        self.play.pack_start(self.title, True, True, 6)
        self.keys = {}
        for what, icon in (("Previous", "media-skip-backward"), ("PlayPause", "media-playback-pause"),
                           ("Next", "media-skip-forward")):
            button = Gtk.Button(image=Gtk.Image(icon_name=icon + "-symbolic", pixel_size=20), tooltip_text=what)
            button.connect("clicked", lambda _b, w=what: (self.media.press(w), GLib.timeout_add(250, self._listen)))
            self.play.pack_start(button, False, False, 0)
            self.keys[what] = button
        self.play.set_no_show_all(True)
        self.card.add(self.play)
        foot = Gtk.Box(spacing=8)
        self.words = Gtk.Label(xalign=0, ellipsize=3)
        foot.pack_start(self.words, True, True, 6)
        for text, page in (("Wi-Fi...", "wifi"), ("Bluetooth...", "bluetooth")):
            command = settings_page(page)
            if command:
                button = Gtk.Button(label=text)
                button.connect("clicked", lambda _b, c=command: (self.put_away(), GLib.spawn_command_line_async(c)))
                foot.pack_start(button, False, False, 0)
        self.card.add(foot)

    def _switch(self, row, text, act):
        button = Gtk.ToggleButton(label=text)
        button.get_style_context().add_class("hb-switch")
        button.connect("toggled", lambda b: self.busy or act(b.get_active()))
        row.add(button)
        return button

    def _slider(self, text, act, press=None):
        row = Gtk.Box(spacing=10)
        name = Gtk.Button(label=text) if press else Gtk.Label(label=text)
        if press:
            name.set_tooltip_text("Mute")
            name.connect("clicked", lambda _b: (press(), self.update()))
        name.set_size_request(120, -1)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        scale.set_size_request(280, -1)
        scale.set_draw_value(False)
        scale.connect("value-changed", lambda s: self.busy or act(s.get_value()))
        row.pack_start(name, False, False, 0)
        row.pack_start(scale, True, True, 0)
        self.card.add(row)
        return scale, name

    def _be_quiet(self, on):
        self.quiet.set_boolean("do-not-disturb", on)
        self.dock.changed()

    def _shine(self, percent):
        """Sliding sends many values: only the last one in a moment is used."""
        def send():
            self.sending = False
            run(["sudo", "-n", HELPER, "brightness", str(max(1, round(self.light.get_value())))])
            return False
        if not getattr(self, "sending", False):
            self.sending = True
            GLib.timeout_add(120, send)

    def _listen(self):
        def shown():
            now = self.media.now
            self.play.set_visible(bool(now))
            if now:
                self.title.set_text(now[1] + (f" - {now[2]}" if now[2] else ""))
                self.title.show()
                for button in self.keys.values():
                    button.show_all()
                name = "media-playback-pause-symbolic" if now[3] else "media-playback-start-symbolic"
                self.keys["PlayPause"].get_image().set_from_icon_name(name, Gtk.IconSize.BUTTON)
        self.media.look(shown)
        return False

    def update(self):
        s, self.busy = self.status, True
        self.blue.set_active(self.dock.blue.on)
        self.blue.set_sensitive(bool(self.dock.blue.adapter))
        self.still.set_sensitive(self.quiet is not None)
        self.still.set_active(bool(self.quiet and self.quiet.get_boolean("do-not-disturb")))
        self.sound.set_value(0 if s.muted else s.volume)
        self.mute.set_label("Sound off" if s.muted else "Sound")
        words = [s.ssid or "Wi-Fi is off", s.cell]
        if s.percent is not None:
            words.append(f"battery {s.percent}%" + (", charging" if s.charging else ""))
        self.words.set_text("   ".join(w for w in words if w))
        self.busy = False

    def _light(self, percent):
        if percent:
            self.busy = True
            self.light.set_value(percent)
            self.busy = False
            for part in (self.lit, *self.lit.get_children()):
                part.show()

    def toggle(self, x, bottom, stamp=0):
        self.update()
        self._light(brightness())
        self._listen()
        super().toggle(x, bottom, stamp)


def brightness(root="/sys/class/backlight"):
    """Percent of the first screen's light, or None where the phone has no such switch."""
    for d in sorted(glob.glob(root + "/*")) if os.path.exists(HELPER) else ():
        most = int(read(d + "/max_brightness", "0") or 0)
        if most:
            return max(1, round(100 * int(read(d + "/brightness", "0")) / most))
    return None
