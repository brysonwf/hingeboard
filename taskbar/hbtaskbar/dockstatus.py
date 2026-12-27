# SPDX-License-Identifier: GPL-2.0-or-later
"""The status half of the desk's dock (deskdock.py): what its Wi-Fi, SIM, sound, battery, bell, calendar and clock icons show."""
import re

from duoshell import apps, mobilemodel
from duoshell.i18n import _
from gi.repository import Gio, GLib

from . import dockart

SETTINGS = "org.duo2os.Settings.desktop"
SINK = "@DEFAULT_AUDIO_SINK@"


class Status:
    """Needs of the dock: tiles, badge, size, shell, away, volume, muted, drawn, _info() and _places()."""

    def _run(self, argv, done=None):
        try:
            process = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            return

        def finish(p, result):
            try:
                text = p.communicate_utf8_finish(result)[1] or ""
            except GLib.Error:
                return
            if done:
                done(text)

        process.communicate_utf8_async(None, None, finish)

    def look(self):
        """The volume: asked now and then, and only while the dock is seen."""
        if self.get_mapped() and not self.away:
            self._run(["wpctl", "get-volume", SINK], self._heard)
        return True

    def _heard(self, text):
        found = re.search(r"Volume:\s*([\d.]+)", text)
        if found:
            self.volume, self.muted = round(float(found[1]) * 100), "MUTED" in text
            self.draw()

    def louder(self, step):
        if self.volume is not None:
            self.volume, self.muted = max(0, min(100, self.volume + step)), False
            self._run(["wpctl", "set-mute", SINK, "0"])
            self._run(["wpctl", "set-volume", SINK, "%d%%" % self.volume])
            self.draw()

    def update(self, st):
        self.st = st
        self.draw()

    def draw(self):
        st, now = getattr(self, "st", None) or self.shell.state, GLib.DateTime.new_now_local()
        if not self.size:
            return
        wifi, (percent, state) = st.get("wifi") or {}, st.get("battery") or (None, None)
        on = wifi.get("state") == "connected"
        rssi = wifi.get("rssi")
        level = None if not on else 100 if rssi is None else max(0, min(100, 2 * (rssi + 100)))
        self._show("wifi", dockart.wifi(level and 5 * round(level / 5)), (wifi.get("ssid") if on else None) or _("Wi-Fi: not connected"))
        self._show("bluetooth", dockart.bluetooth(bool(st.get("bluetooth"))), _("Bluetooth"), st.get("bluetooth") is not None)
        self._show("sound", dockart.sound(self.volume or 0, self.muted), "%s %d%%" % (_("Sound"), self.volume or 0))
        charging = state in ("Charging", "Full")
        self._show("battery", dockart.battery(percent or 0, charging), "%s %s%%" % (_("Battery"), percent), percent is not None)
        self._show("calendar", dockart.calendar(now.format("%b"), now.get_day_of_month()), now.format("%A, %B %-d"), None)
        self._show("clock", dockart.clock(now.format("%I"), now.format("%M")), now.format("%-I:%M %p"), None)
        new = len(self.shell.notifications.store.newest_first())
        self._show("notices", dockart.bell(new, bool(st.get("dnd"))), "%d %s" % (new, _("notifications")) if new else _("Quick settings"))
        self.badge.set_label(str(min(new, 99)))
        self.badge.set_visible(bool(new))
        self._sim(st)
        if "fixed" not in self.drawn:
            self.drawn["fixed"] = True
            info = self._info(SETTINGS)
            self.tiles["start"].get_child().get_child().set_from_paintable(dockart.launcher(self._pixels()))
            self._picture("downloads", Gio.ThemedIcon.new("folder-download"))
            if info is not None:
                self._picture("settings", apps.icon(info))

    def _picture(self, key, icon):
        self.tiles[key].get_child().get_child().set_from_gicon(icon)

    def _sim(self, st):
        modem = st.get("mobile") or {}
        shown = mobilemodel.bar(modem, bool(st.get("airplane")))
        self.tiles["sim"].set_visible(shown is not None)
        if shown is None:
            return
        tech = modem.get("tech") or ""
        kind = "LTE" if tech == "lte" else shown.get("tech") or ""
        bars = modem.get("quality") or 0 if "tech" in shown else 0
        carrier = modem.get("sim_operator") or modem.get("operator") or ""
        want = (carrier, kind, sum(bars > 25 * i for i in range(4)))
        if self.drawn.get("sim") != want:
            self.drawn["sim"] = want
            text = dockart.sim(carrier, kind or "SIM", bars) or dockart.svg(dockart.mobile(bars, kind))
            self._paint("sim", text)
        self.tiles["sim"].set_tooltip_text(shown.get("tip") or carrier)

    def _show(self, key, glyph, name, visible=True):
        tile = self.tiles[key]
        if visible is not None and tile.get_visible() != visible:
            tile.set_visible(visible)
            self._places()
        if self.drawn.get(key) != glyph:
            self.drawn[key] = glyph
            self._paint(key, dockart.svg(glyph))
        tile.set_tooltip_text(name)

    def _paint(self, key, text):
        self.tiles[key].get_child().get_child().set_from_paintable(dockart.texture(text, self._pixels()))

    def _pixels(self):
        return max(1, round(self.size * (self.get_scale_factor() or 1)))
