# SPDX-License-Identifier: GPL-2.0-or-later
"""Battery, sound, Wi-Fi and phone signal, read from the system's own files and tools (never blocking the dock)."""
import glob
import os
import re

from gi.repository import Gio, GLib

from .lowbattery import LowBattery

SINK = "@DEFAULT_AUDIO_SINK@"


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def run(argv, done=None):
    """Run a program; done(its output) later, also when it is missing or fails (then the output is empty)."""
    try:
        p = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
    except GLib.Error:
        if done:
            done("")
        return

    def finish(proc, result):
        try:
            text = proc.communicate_utf8_finish(result)[1] or ""
        except GLib.Error:
            text = ""
        if done:
            done(text)
    p.communicate_utf8_async(None, None, finish)


def pretty(number):
    """+15551234567 -> (555) 123-4567; numbers from elsewhere as they are."""
    m = re.fullmatch(r"\+?1?(\d{3})(\d{3})(\d{4})", number)
    return f"({m[1]}) {m[2]}-{m[3]}" if m else number


def card(status):
    """What the SIM card's icon is called: the carrier and the phone number."""
    return " ".join(x for x in (status.carrier, status.number) if x) or "SIM card"


def cameras():
    """The video devices that are cameras (a phone's camera unit, or a USB one), not the video decoder."""
    for d in glob.glob("/sys/class/video4linux/video*"):
        driver = os.path.basename(os.path.realpath(d + "/device/driver"))
        if "camss" in driver or driver == "uvcvideo":
            yield d


class Status:
    def __init__(self, changed):
        self.changed = changed
        self.percent, self.charging, self.volume, self.muted = None, False, 0, False
        self.signal, self.ssid, self.cell = None, "", ""           # signal: percent, in steps of 5
        self.bars, self.kind = 0, ""                               # the mobile network: percent, and LTE or 5G
        self.sim, self.number, self.carrier = False, "", ""        # a card is in the phone, its phone number, whose it is
        self.cpu, self.ticks = (0,) * 16, None
        self.mic = self.camera = False
        self.low = LowBattery()
        for seconds, look in ((2, self.in_use), (20, self.battery), (3, self.sound), (15, self.wifi), (30, self.phone),
                              (2, self.load)):
            look()
            GLib.timeout_add_seconds(seconds, look)

    def _set(self, **values):
        if any(getattr(self, k) != v for k, v in values.items()):
            self.__dict__.update(values)
            self.changed()

    def battery(self):
        """The first real battery; a computer without one has percent None."""
        for d in sorted(glob.glob("/sys/class/power_supply/*")):
            if read(d + "/type") == "Battery" and read(d + "/scope") != "Device" and read(d + "/capacity"):
                self._set(percent=int(read(d + "/capacity")), charging=read(d + "/status") in ("Charging", "Full"))
                self.low.feed(self.percent, self.charging)
                break
        return True

    def in_use(self):
        """Whether anything records right now: asked of the hardware, so every program and a phone call count."""
        mic = any("RUNNING" in read(p) for p in glob.glob("/proc/asound/card*/pcm*c/sub*/status"))
        self._set(mic=mic, camera=any(read(d + "/device/power/runtime_status") == "active" for d in cameras()))
        return True

    def load(self):
        values = [int(v) for v in read("/proc/stat").split("\n")[0].split()[1:9]]
        total, idle = sum(values), values[3] + values[4]
        if self.ticks and total > self.ticks[0]:
            busy = 100 - round(100 * (idle - self.ticks[1]) / (total - self.ticks[0]))
            self._set(cpu=(*self.cpu[1:], max(0, min(100, busy))))
        self.ticks = total, idle
        return True

    def sound(self):
        def got(text):
            m = re.search(r"Volume:\s*([\d.]+)", text)
            if m:
                self._set(volume=round(float(m[1]) * 100), muted="MUTED" in text)
        run(["wpctl", "get-volume", SINK], got)
        return True

    def set_volume(self, percent):
        percent = max(0, min(100, round(percent)))
        self._set(volume=percent, muted=False)
        run(["wpctl", "set-mute", SINK, "0"])
        run(["wpctl", "set-volume", SINK, f"{percent}%"])

    def toggle_mute(self):
        self._set(muted=not self.muted)
        run(["wpctl", "set-mute", SINK, "toggle"])

    def wifi(self):
        card = next((os.path.basename(os.path.dirname(p)) for p in glob.glob("/sys/class/net/*/wireless")), None)
        if card:
            def got(text):
                name, level = re.search(r"SSID: (.+)", text), re.search(r"signal: (-?\d+)", text)
                dbm = int(level[1]) if level else -100
                strong = 5 * round(max(0, min(100, 2 * (dbm + 100))) / 5)              # -50 dBm and better: 100 %
                self._set(ssid=name[1] if name else "", signal=strong if name else None)
            run(["iw", "dev", card, "link"], got)
        return True

    def phone(self):
        def got(text):
            def field(key):
                m = re.search(rf"^{re.escape(key)}\s*: (.+)$", text, re.M)
                return m[1].strip() if m and m[1].strip() != "--" else ""
            name = field("modem.3gpp.operator-name")
            kind = field("modem.generic.access-technologies.value[1]").upper()
            level = field("modem.generic.signal-quality.value")
            kind = {"5GNR": "5G", "UMTS": "3G", "HSPA": "3G", "HSPA+": "3G", "GSM": "2G", "EDGE": "2G"}.get(kind, kind)
            sim = field("modem.generic.sim").startswith("/")
            self._set(sim=sim, carrier=name or (self.carrier if sim else ""), number=pretty(field("modem.generic.own-numbers.value[1]")),
                      cell=f"{name} {kind}, {level}%" if name else "", bars=int(level or 0), kind=kind)
        run(["mmcli", "-m", "any", "-K"], got)
        return True
