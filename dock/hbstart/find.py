# SPDX-License-Identifier: GPL-2.0-or-later
"""Files by name: `find` in the home folder, hidden ones left out. No index to keep, always up to date."""

MOST = 8


def command(text, home):
    """The find command for a part of a name; what find would take as a pattern is meant literally."""
    literal = "".join("\\" + c if c in "*?[]\\" else c for c in text)
    return ["timeout", "3", "find", home, "-maxdepth", "8", "-mindepth", "1", "-name", ".*", "-prune", "-o",
            "-iname", f"*{literal}*", "-print"]
