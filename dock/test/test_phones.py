"""Phone apps on the desktop, and Start's shared parts: python3 -m unittest discover -s dock/test"""
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from hbstart import find, sizes  # noqa: E402

try:
    from hbdock import phones
except (ImportError, ValueError):                  # no GTK 3 here
    phones = None
WRAPPER = os.path.join(HERE, "..", "..", "session", "phone", "phone-app")


def program(folder, name, text):
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("#!/bin/sh\n" + text + "\n")
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)


class Shared(unittest.TestCase):
    def test_scale(self):
        self.assertEqual([sizes.scale(h) for h in (720, 1080, 1440, 2160)], [1, 1, 1, 2])

    def test_find_takes_a_pattern_literally(self):
        self.assertIn("*a\\*b*", find.command("a*b", "/home/x"))


@unittest.skipUnless(phones, "no GTK 3")
class Places(unittest.TestCase):
    def test_side_by_side_on_the_dock(self):
        screen, size = (3840, 2160), (840, 1680)
        first, second = (phones.home(i, size, screen, 2000) for i in (0, 1))
        self.assertEqual(first, (3840 - 840 - sizes.GAP, 2000 - 1680 - sizes.GAP))
        self.assertEqual(first[0] - second[0], 840 + sizes.GAP)

    def test_a_smaller_monitor_still_shows_all_of_it(self):
        self.assertEqual(phones.inside((2950, 268), (420, 700), (1920, 1080), 900), (1500, 200))
        self.assertEqual(phones.inside((-40, -5), (420, 700), (1920, 1080), 900), (0, 0))

    def test_the_wrapper_alone_is_no_app(self):
        with tempfile.TemporaryDirectory() as ours, tempfile.TemporaryDirectory() as system:
            program(ours, "some-app", "")
            with mock.patch.object(phones, "WRAPPERS", ours), mock.patch.dict(os.environ, PATH=f"{ours}:{system}"):
                self.assertFalse(phones.installed("some-app"))
                program(system, "some-app", "")
                self.assertTrue(phones.installed("some-app"))


@unittest.skipIf(os.name == "nt", "a shell script")
class Wrapper(unittest.TestCase):
    def ask(self, tall, **more):
        with tempfile.TemporaryDirectory() as d:
            ours, system = os.path.join(d, "ours"), os.path.join(d, "system")
            os.makedirs(ours)
            os.makedirs(system)
            os.symlink(os.path.abspath(WRAPPER), os.path.join(ours, "some-app"))
            program(system, "xrandr", f"echo 'Screen 0: minimum 16 x 16, current 3840 x {tall}, maximum 32767 x 32767'")
            program(system, "some-app", 'echo "${GDK_SCALE:-none} $*"')
            env = {"PATH": f"{ours}:{system}:/usr/bin:/bin", **more}
            return subprocess.run(["some-app", "--show", "a b"], env=env, executable=os.path.join(ours, "some-app"),
                                  capture_output=True, text=True, check=True).stdout.strip()

    def test_scale_as_the_dock_has_it(self):
        for tall in (1080, 2160):
            want = sizes.scale(tall)
            self.assertEqual(self.ask(tall), f"{want if want > 1 else 'none'} --show a b")

    def test_left_alone_on_the_phone(self):
        self.assertEqual(self.ask(2160, WAYLAND_DISPLAY="wayland-1"), "none --show a b")


if __name__ == "__main__":
    unittest.main()
