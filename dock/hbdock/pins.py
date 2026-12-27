# SPDX-License-Identifier: GPL-2.0-or-later
"""One list of pinned programs. Where OpenDuo is, its own list (the dock on the phone's panels) is this dock's too: pinned or
unpinned on either, it is so on both. OpenDuo reads the list when its shell starts, and that is away while this desktop is on.
Without OpenDuo the list is only ours."""
import json
import os
import shutil

from gi.repository import Gio, GLib

from hbstart import sizes

SHARED = os.path.join(GLib.get_user_config_dir(), "duo-shell", "dock.json")
FILES = "caja-browser.desktop"
OLD = {"doorman": "doorman.desktop", "porchlight": "org.altbryson.Porchlight.desktop"}      # their keys up to 0.4.6
STEP = 2                                                    # what `first` made of an older dock.json


def read(path):
    """What is saved there; {} if nothing, or not a list of settings."""
    try:
        with open(path, encoding="utf-8") as f:
            found = json.load(f)
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def write(path, what):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as f:
        json.dump(what, f, indent=1)
    os.replace(path + ".new", path)                         # never half a file


def shared():
    """OpenDuo's list, or None: no OpenDuo, or nothing chosen there yet."""
    found = read(SHARED).get("pinned") if sizes.openduo() else None
    return [k for k in found if isinstance(k, str)] if isinstance(found, list) else None


def save(pins):
    if sizes.openduo():
        write(SHARED, {**read(SHARED), "pinned": pins})


def only_here(key):
    """OpenDuo leaves out what is meant for MATE alone, and forgets it at its next change: that is not the owner's wish."""
    try:
        return bool(Gio.DesktopAppInfo.new(key).get_string("OnlyShowIn"))
    except TypeError:                                       # not installed
        return False


def joined(own, theirs, only=only_here):
    """Theirs, and what only this desktop can show, behind the neighbour it had."""
    if theirs is None:
        return own
    out = list(dict.fromkeys(theirs))
    for i, key in enumerate(own):
        if key not in out and only(key):
            before = [out.index(k) for k in own[:i] if k in out]
            out.insert(before[-1] + 1 if before else 0, key)
    return out


def in_order(pins, order):
    """As the owner dragged them in the dock; the others behind."""
    return sorted(pins, key=lambda k: order.index(k) if k in order else len(order))


def first(own, order, there):
    """Once, from a dock.json up to 0.4.6: the phone apps had places of their own and are ordinary pins now, the hard drive
    is on the desktop. This dock's list is what both begin with. Both files are kept beside, as they were."""
    order = [OLD.get(k, k) for k in order if k not in (FILES, "trash")]
    pins = [k for k in own if k != FILES] + [k for k in OLD.values() if k not in own and there(k)]
    return in_order(pins, order), order


def keep_a_copy(path):
    if os.path.exists(path) and not os.path.exists(path + ".before-0.4.7"):
        shutil.copy2(path, path + ".before-0.4.7")
