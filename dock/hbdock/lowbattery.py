# SPDX-License-Identifier: GPL-2.0-or-later
"""The low battery warning, which MATE's power manager would give: that one also wants the lid and the power button, and
does not run without them."""
from gi.repository import Gio, GLib

LEVELS = 15, 5                                # percent


class LowBattery:
    """Warns once at each level on the way down; charging starts it over."""

    def __init__(self, tell=None):
        self.tell, self.warned = tell or notify, 101

    def feed(self, percent, charging):
        if percent is None or charging:
            self.warned = 101
            return
        level = min((n for n in LEVELS if percent <= n), default=None)
        if level and level < self.warned:
            self.warned = level
            self.tell(percent, level == LEVELS[-1])


def notify(percent, last):
    """No sound; the last one stays until it is clicked."""
    title = "Battery almost empty" if last else "Battery low"
    hints = {"urgency": GLib.Variant("y", 2 if last else 1), "suppress-sound": GLib.Variant("b", True)}
    Gio.bus_get_sync(Gio.BusType.SESSION, None).call(
        "org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "Notify",
        GLib.Variant("(susssasa{sv}i)", ("Battery", 0, "battery-caution", title, f"{percent}% left. Plug the phone in.",
                                         [], hints, 0 if last else 15000)),
        None, Gio.DBusCallFlags.NONE, -1, None, _answer)


def _answer(bus, result):
    """Waiting for it also keeps the connection open until the message is out."""
    try:
        bus.call_finish(result)
    except GLib.Error:                        # nothing shows notifications here: the dock has the battery anyway
        pass
