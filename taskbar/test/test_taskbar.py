#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""The dock's lines in OpenDuo's taskbar.py, and what happens when it does not fit. Run: python3 taskbar/test/test_taskbar.py"""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "..", "packaging", "hingeboard-taskbar")
sys.path.insert(0, os.path.join(HERE, ".."))
sys.dont_write_bytecode = True
import hbtaskbar  # noqa: E402

loader = importlib.machinery.SourceFileLoader("tool", TOOL)
tool = importlib.util.module_from_spec(importlib.util.spec_from_loader("tool", loader))
loader.exec_module(tool)
OPENDUO = "import os\n\n\nclass Taskbar:\n    size = 48\n"


class Monitor:
    def get_connector(self):
        return "DP-1"


class Plain:
    def __init__(self, *what):
        self.what = what


class TheLines(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "taskbar.py")
        self.write(OPENDUO)

    def write(self, text, name="taskbar.py"):
        with open(os.path.join(os.path.dirname(self.path), name), "w") as f:
            f.write(text)

    def run_tool(self, *more):
        said = subprocess.run([sys.executable, "-I", TOOL, self.path, *more], capture_output=True, text=True, check=True).stdout
        with open(self.path) as f:
            return f.read(), said

    def test_put_there_once_and_taken_out(self):
        os.chmod(self.path, 0o640)
        text, _said = self.run_tool()
        self.assertEqual(text, OPENDUO + tool.LINES)
        self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o640)
        when = os.stat(self.path).st_mtime_ns
        self.assertEqual(self.run_tool(), (text, ""), "a second time: not touched, or the path unit would run for ever")
        self.assertEqual(os.stat(self.path).st_mtime_ns, when)
        self.assertEqual(self.run_tool("--remove")[0], OPENDUO)

    def test_back_after_an_update(self):
        self.run_tool()
        self.write(OPENDUO + "    new = True\n")
        self.assertEqual(self.run_tool()[0], OPENDUO + "    new = True\n" + tool.LINES)

    def test_older_lines_are_replaced(self):
        self.write(OPENDUO + tool.LINES.replace("repr(e)", "e"))
        self.assertEqual(self.run_tool()[0], OPENDUO + tool.LINES)

    def test_never_two_docks(self):
        self.write("from .deskdock import dock_or_taskbar  # noqa\n", "main.py")
        self.write(OPENDUO + tool.LINES)
        self.assertEqual(self.run_tool()[0], OPENDUO)

    def test_an_openduo_without_that_class_is_left_alone(self):
        self.write("class Panel:\n    pass\n")
        text, said = self.run_tool()
        self.assertEqual(text, "class Panel:\n    pass\n")
        self.assertIn("nothing added", said)

    def test_no_openduo(self):
        os.remove(self.path)
        subprocess.run([sys.executable, "-I", TOOL, self.path], check=True)
        self.assertFalse(os.path.exists(self.path))

    def test_the_shell_starts_without_our_files(self):
        """The package gone, its lines still there: OpenDuo's own class."""
        lines = tool.LINES.replace("/usr/lib/hingeboard/taskbar", "/nowhere")
        kept, sys.path[:] = sys.path[:], [p for p in sys.path if not p.endswith("..")]
        hidden = sys.modules.pop("hbtaskbar")
        try:
            names, said = {}, io.StringIO()
            with contextlib.redirect_stdout(said):
                exec(OPENDUO + lines, names)
        finally:
            sys.path[:], sys.modules["hbtaskbar"] = kept, hidden
        self.assertIsInstance(names["Taskbar"], type)
        self.assertIn("hingeboard's dock:", said.getvalue())


class TheLook(unittest.TestCase):
    def make(self, dock, wanted=lambda _output: True):
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            return hbtaskbar.look(Plain, dock, wanted)("app", "shell", Monitor())

    def test_the_dock_on_a_monitor(self):
        class Dock(Plain):
            pass
        self.assertIsInstance(self.make(lambda _plain: Dock), Dock)
        self.assertIs(type(self.make(lambda _plain: Dock, lambda _output: False)), Plain)

    def test_what_does_not_fit_leaves_the_plain_one(self):
        def broken(*_what):
            raise AttributeError("OpenDuo changed")
        for dock in (broken, lambda _plain: broken):
            self.assertIs(type(self.make(dock)), Plain)


if __name__ == "__main__":
    unittest.main()
