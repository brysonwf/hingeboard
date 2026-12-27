# SPDX-License-Identifier: GPL-2.0-or-later
"""OpenDuo's taskbar on a monitor with the look of a dock. hingeboard-taskbar adds a few lines to the end of OpenDuo's taskbar.py that
call `look`; everything else is here. Whatever does not fit the installed OpenDuo any more: the plain taskbar shows instead.

The plain taskbar is back with an empty file ~/.config/duo-shell/plain-taskbar and a restart of the shell.
"""
import os
import traceback

PLAIN = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "duo-shell", "plain-taskbar")


def wanted(output):
    """Only on a monitor: a phone's panel in laptop mode is too narrow for so many icons."""
    from duoshell import dockmodel
    return dockmodel.is_external(output) and not os.path.exists(PLAIN)


def dock(plain):
    """The dock, built on OpenDuo's own Taskbar class."""
    from .deskdock import DeskDock

    class Dock(DeskDock, plain):
        pass

    return Dock


def look(plain, dock=dock, wanted=wanted):
    """What OpenDuo's shell calls instead of its Taskbar class. Imports late: OpenDuo's taskbar.py is only half read now."""
    made = []

    def taskbar(app, shell, monitor):
        try:
            if wanted(monitor.get_connector()):
                made[:] = made or [dock(plain)]
                return made[0](app, shell, monitor)
        except Exception:
            traceback.print_exc()
            print("duo-shell: hingeboard's dock does not fit this OpenDuo: the plain taskbar", flush=True)
        return plain(app, shell, monitor)

    return taskbar
