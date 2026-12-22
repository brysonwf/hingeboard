# SPDX-License-Identifier: GPL-2.0-or-later
"""Bluetooth (BlueZ on the system bus): on or off, and every paired device with its battery."""
from gi.repository import Gio, GLib

BLUEZ, ADAPTER, DEVICE, BATTERY = "org.bluez", "org.bluez.Adapter1", "org.bluez.Device1", "org.bluez.Battery1"
OM, PROPS = "org.freedesktop.DBus.ObjectManager", "org.freedesktop.DBus.Properties"


def devices(objects):
    """The paired ones, by name: [{path, name, icon, on, battery}]."""
    out = []
    for path, kinds in objects.items():
        d = kinds.get(DEVICE)
        if d and d.get("Paired"):
            out.append({"path": path, "name": d.get("Alias") or d.get("Name") or d.get("Address", "Device"),
                        "icon": d.get("Icon", "bluetooth"), "on": bool(d.get("Connected")),
                        "battery": kinds.get(BATTERY, {}).get("Percentage")})
    return sorted(out, key=lambda d: (d["name"].lower(), d["path"]))


class Bluetooth:
    def __init__(self, changed):
        self.changed, self.objects, self.busy, self.waiting = changed, {}, set(), False
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        except GLib.Error:
            self.bus = None
            return
        for interface, signal in ((OM, "InterfacesAdded"), (OM, "InterfacesRemoved"), (PROPS, "PropertiesChanged")):
            self.bus.signal_subscribe(BLUEZ, interface, signal, None, None, Gio.DBusSignalFlags.NONE, lambda *_: self.look())
        self.look()

    def look(self):
        """Read everything again; many signals come together."""
        if not self.waiting:
            self.waiting = True
            GLib.timeout_add(150, self._read)

    def _read(self):
        self.waiting = False

        def got(bus, result):
            try:
                self.objects = bus.call_finish(result).unpack()[0]
            except GLib.Error:                              # no Bluetooth service on this computer
                self.objects = {}
            self.changed()
        self.bus.call(BLUEZ, "/", OM, "GetManagedObjects", None, None, Gio.DBusCallFlags.NO_AUTO_START, 5000, None, got)
        return False

    @property
    def adapter(self):
        return next((p for p, kinds in self.objects.items() if ADAPTER in kinds), None)

    @property
    def on(self):
        return bool(self.adapter and self.objects[self.adapter][ADAPTER].get("Powered"))

    def devices(self):
        return devices(self.objects)

    def power(self, on):
        value = GLib.Variant("(ssv)", (ADAPTER, "Powered", GLib.Variant("b", on)))
        self.bus.call(BLUEZ, self.adapter, PROPS, "Set", value, None, Gio.DBusCallFlags.NONE, 10000, None, None)

    def switch(self, device):
        """Connect a device, or let it go."""
        path = device["path"]
        if path in self.busy:
            return
        self.busy.add(path)

        def done(bus, result):
            self.busy.discard(path)
            try:
                bus.call_finish(result)
            except GLib.Error:
                pass                                        # out of reach: its icon stays pale
            self.look()
        self.bus.call(BLUEZ, path, DEVICE, "Disconnect" if device["on"] else "Connect", None, None,
                      Gio.DBusCallFlags.NONE, 30000, None, done)
        self.changed()
