# SPDX-License-Identifier: GPL-2.0-or-later
"""The tray: programs register here (StatusNotifierItem) and get a tile in the dock."""
import gi

gi.require_version("DbusmenuGtk3", "0.4")
from gi.repository import DbusmenuGtk3, GdkPixbuf, Gio, GLib  # noqa: E402

WATCHER, ITEM, PATH = "org.kde.StatusNotifierWatcher", "org.kde.StatusNotifierItem", "/StatusNotifierWatcher"
XML = f"""<node><interface name="{WATCHER}">
<method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method>
<method name="RegisterStatusNotifierHost"><arg type="s" direction="in"/></method>
<property name="RegisteredStatusNotifierItems" type="as" access="read"/>
<property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
<property name="ProtocolVersion" type="i" access="read"/>
<signal name="StatusNotifierItemRegistered"><arg type="s"/></signal>
<signal name="StatusNotifierItemUnregistered"><arg type="s"/></signal>
<signal name="StatusNotifierHostRegistered"/>
</interface></node>"""


class Item:
    """One program's tray icon."""

    def __init__(self, bus, name, path, changed):
        self.bus, self.name, self.path, self.changed, self.props = bus, name, path, changed, {}
        self.menu = self.picture = None
        self.sub = bus.signal_subscribe(name, ITEM, None, path, None, Gio.DBusSignalFlags.NONE, lambda *_: self.load())
        self.load()

    def load(self):
        def got(bus, result):
            try:
                self.props = bus.call_finish(result).unpack()[0]
            except GLib.Error:
                return
            self.picture = self.pixbuf()
            self.changed()
        self.bus.call(self.name, self.path, "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (ITEM,)),
                      GLib.VariantType("(a{sv})"), Gio.DBusCallFlags.NONE, 5000, None, got)

    @property
    def title(self):
        tip = self.props.get("ToolTip") or ("", [], "", "")
        return tip[2] or self.props.get("Title") or self.props.get("Id") or self.name

    def pixbuf(self):
        images = self.props.get("IconPixmap") or []
        if not images:
            return None
        width, height, data = max(images, key=lambda i: i[0])
        rgba = bytearray(bytes(data))
        rgba[0::4], rgba[1::4], rgba[2::4], rgba[3::4] = rgba[1::4], rgba[2::4], rgba[3::4], rgba[0::4]
        return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(rgba)), GdkPixbuf.Colorspace.RGB, True, 8, width,
                                               height, width * 4)

    def gicon(self):
        name = self.props.get("IconName")
        return Gio.Icon.new_for_string(name) if name else self.picture

    def colourful(self):
        """Google Voice Tray's shapes are grey when nothing is new and green when something is."""
        pixbuf = self.picture
        if not pixbuf:
            return False
        data, middle = pixbuf.get_pixels(), pixbuf.get_rowstride() * (pixbuf.get_height() // 2)
        r, g, b = data[middle + 4 * (pixbuf.get_width() // 2):][:3]
        return max(r, g, b) - min(r, g, b) > 60

    def activate(self, event=None, done=None):
        """A click. Some programs only have a menu: then that."""
        def got(bus, result):
            try:
                bus.call_finish(result)
            except GLib.Error as err:
                if event and err.matches(Gio.dbus_error_quark(), Gio.DBusError.UNKNOWN_METHOD):
                    self.popup(event, done)
        if event and self.props.get("ItemIsMenu"):
            self.popup(event, done)
            return
        self.bus.call(self.name, self.path, ITEM, "Activate", GLib.Variant("(ii)", (0, 0)), None,
                      Gio.DBusCallFlags.NONE, 5000, None, got)

    def popup(self, event, done=None):
        path = self.props.get("Menu")
        if path:
            self.menu = DbusmenuGtk3.Menu.new(self.name, path)
            if done:
                self.menu.connect("deactivate", done)
            # its entries arrive over the bus: show it once they are there
            GLib.timeout_add(120, lambda: self.menu.popup_at_pointer(event) and False)

    def close(self):
        self.bus.signal_unsubscribe(self.sub)


class Tray:
    def __init__(self, changed):
        self.changed, self.items, self.bus = changed, {}, None
        self.info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
        Gio.bus_own_name(Gio.BusType.SESSION, WATCHER, Gio.BusNameOwnerFlags.REPLACE, self._bus, None, None)

    def _bus(self, bus, _name):
        self.bus = bus
        bus.register_object(PATH, self.info, self._call, self._get, None)
        bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", None, None,
                             Gio.DBusSignalFlags.NONE, self._gone)
        GLib.idle_add(lambda: self._signal("StatusNotifierHostRegistered") and False)

    def _signal(self, name, value=None):
        self.bus.emit_signal(None, PATH, WATCHER, name, value)

    def _get(self, _bus, _sender, _path, _iface, name):
        return {"RegisteredStatusNotifierItems": GLib.Variant("as", list(self.items)),
                "IsStatusNotifierHostRegistered": GLib.Variant("b", True),
                "ProtocolVersion": GLib.Variant("i", 0)}[name]

    def _call(self, bus, sender, _path, _iface, method, params, invocation):
        invocation.return_value(None)
        if method != "RegisterStatusNotifierItem":
            return
        service = params.unpack()[0]          # a bus name, or the object's path on the sender
        name, path = (sender, service) if service.startswith("/") else (service, "/StatusNotifierItem")
        if name + path not in self.items:
            self.items[name + path] = Item(bus, name, path, self.changed)
            self._signal("StatusNotifierItemRegistered", GLib.Variant("(s)", (name + path,)))

    def _gone(self, _bus, _sender, _path, _iface, _signal, params):
        name, _old, new = params.unpack()
        for key in [k for k, i in self.items.items() if i.name == name and not new]:
            self.items.pop(key).close()
            self._signal("StatusNotifierItemUnregistered", GLib.Variant("(s)", (key,)))
            self.changed()

    def named(self, *words):
        return [i for i in self.items.values() if any(w in f"{i.title} {i.props.get('Id')}".lower() for w in words)]
