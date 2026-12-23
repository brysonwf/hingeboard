"""Super alone opens Start; with another key it does not: python3 -m unittest discover -s dock/test"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hbdock.panelkeys import Tap  # noqa: E402

L, R, D = 133, 134, 40


class Taps(unittest.TestCase):
    def feed(self, *events):
        tap = Tap([L, R])
        return [tap.feed(down, key) for down, key in events]

    def test_a_tap(self):
        self.assertEqual(self.feed((1, L), (0, L), (1, R), (0, R)), [False, True, False, True])

    def test_held_down_it_repeats(self):
        self.assertEqual(self.feed((1, L), (1, L), (0, L)), [False, False, True])

    def test_with_another_key(self):
        self.assertFalse(any(self.feed((1, L), (1, D), (0, D), (0, L))))
        self.assertFalse(any(self.feed((1, L), (1, D), (0, L), (0, D))))

    def test_a_key_before_it_was_let_go(self):
        self.assertEqual(self.feed((1, D), (0, D), (1, L), (0, L)), [False, False, False, True])

    def test_with_the_mouse(self):
        self.assertFalse(any(self.feed((1, L), (1, None), (0, L))))


if __name__ == "__main__":
    unittest.main()
