# SPDX-License-Identifier: GPL-2.0-or-later
"""Past notifications: a copy of what programs show, kept in memory only, and the pop-up that lists them.
The desktop's own notification program still shows each one when it comes."""
import json
import re
import time

from gi.repository import Gio, GLib, Gtk, Pango

from .panels import Card

KEEP = 50
RULE = "type='method_call',interface='org.freedesktop.Notifications',member='Notify'"


def parse(line):
    """One line of busctl's JSON: {program, title, text, when}, or None. Ones that only show a level are left out."""
    try:
        message = json.loads(line)
        program, _replaces, _icon, title, text, _actions, hints = message["payload"]["data"][:7]
    except (ValueError, KeyError, TypeError):
        return None
    if message.get("member") != "Notify" or not (title or text) or "value" in hints \
            or hints.get("transient", {}).get("data"):
        return None
    plain = GLib.markup_escape_text(re.sub(r"<[^>]*>", "", text))
    plain = re.sub(r"&amp;(lt|gt|amp|quot|apos);", r"&\1;", plain)
    return {"program": program, "title": title, "text": plain, "when": time.time()}


class Notices:
    def __init__(self, changed):
        self.changed, self.past, self.unseen = changed, [], 0
        self._listen()

    def _listen(self):
        try:
            self.watch = Gio.Subprocess.new(["busctl", "--user", "monitor", "--json=short", "--match=" + RULE],
                                            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:                                  # no busctl: no list
            return
        self.lines = Gio.DataInputStream.new(self.watch.get_stdout_pipe())
        self._next()

    def stop(self):
        if getattr(self, "watch", None):
            self.watch.force_exit()

    def _next(self):
        self.lines.read_line_async(GLib.PRIORITY_DEFAULT, None, self._line)

    def _line(self, stream, result):
        try:
            line = stream.read_line_finish_utf8(result)[0]
        except GLib.Error:
            line = None
        if line is None:                                    # it ended
            return
        notice = parse(line)
        if notice:
            self.past = [notice, *self.past][:KEEP]
            self.unseen += 1
            self.changed()
        self._next()

    def clear(self):
        self.past, self.unseen = [], 0
        self.changed()


class NoticeList(Card):
    def __init__(self, notices):
        super().__init__()
        self.notices = notices
        head = Gtk.Box(spacing=12)
        head.pack_start(Gtk.Label(label="Notifications", xalign=0), True, True, 0)
        clear = Gtk.Button(label="Clear")
        clear.connect("clicked", lambda *_: (notices.clear(), self.put_away()))
        head.pack_end(clear, False, False, 0)
        self.rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        view = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True,
                                  max_content_height=620)
        view.add(self.rows)
        view.set_size_request(420, -1)
        self.card.add(head)
        self.card.add(view)

    def toggle(self, x, bottom, stamp=0):
        for row in self.rows.get_children():
            row.destroy()
        for n in self.notices.past or [{"program": "", "title": "Nothing new", "text": "", "when": None}]:
            when = time.strftime("%I:%M %p", time.localtime(n["when"])).lstrip("0") if n["when"] else ""
            text = f"<b>{GLib.markup_escape_text(n['title'])}</b>" + (f"\n{n['text']}" if n["text"] else "")
            who = GLib.markup_escape_text(n["program"])
            text += f"\n<small><span alpha='60%'>{who}  {when}</span></small>" if when else ""
            label = Gtk.Label(xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, max_width_chars=48)
            label.set_markup(text)
            self.rows.add(label)
        self.notices.unseen = 0
        super().toggle(x, bottom, stamp)
        self.notices.changed()


class Calendar(Card):
    def __init__(self):
        super().__init__()
        self.calendar = Gtk.Calendar()
        self.calendar.set_size_request(340, 260)
        self.card.add(self.calendar)

    def toggle(self, x, bottom, stamp=0):
        now = time.localtime()                              # always opens on today
        self.calendar.select_month(now.tm_mon - 1, now.tm_year)
        self.calendar.select_day(now.tm_mday)
        super().toggle(x, bottom, stamp)
