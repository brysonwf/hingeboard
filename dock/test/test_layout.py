"""The dock's magnification: python3 -m unittest discover -s dock/test"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hbdock import layout  # noqa: E402

WIDTHS = [56] * 9 + [114, 56, 166]


class Layout(unittest.TestCase):
    def test_rest_is_centered_and_even(self):
        places, a, b = layout.place(WIDTHS, 1000, None, 1)
        self.assertAlmostEqual((a + b) / 2, 1000)
        self.assertEqual({round(q[0] - p[0] - p[1], 6) for p, q in zip(places, places[1:])}, {layout.GAP})

    def test_the_icon_under_the_pointer_stays_under_it(self):
        rest, a, b = layout.place(WIDTHS, 1000, None, 0)
        for x in range(int(a) + 1, int(b)):
            for amount in (.2, .6, 1):
                x = int(x) + .3
                self.assertEqual(layout.hit(layout.place(WIDTHS, 1000, x, amount)[0], x), layout.hit(rest, x), (x, amount))

    def test_no_jumps_while_the_pointer_moves(self):
        _rest, a, b = layout.place(WIDTHS, 1000, None, 0)
        last = None
        for x in range(int(a) + 1, int(b)):
            now = [p[0] for p in layout.place(WIDTHS, 1000, x, 1)[0]]
            if last:
                self.assertLess(max(abs(p - q) for p, q in zip(now, last)), 5, x)
            last = now

    def test_the_middle_icon_is_biggest(self):
        places, _a, _b = layout.place([56] * 9, 1000, 1000, 1)
        self.assertAlmostEqual(places[4][2], layout.ZOOM, 2)
        self.assertEqual(places[0][2], 1)

    def test_a_narrow_screen_gets_smaller_icons(self):
        size = layout.fitting(WIDTHS, 700, 56)
        self.assertLess(size, 56)
        self.assertLessEqual(sum(w * size / layout.SIZE for w in WIDTHS) + size * layout.BETWEEN * (len(WIDTHS) - 1), 700)
        self.assertEqual(layout.fitting(WIDTHS, 3840, 56), 56)

    def test_easing_starts_and_ends_softly(self):
        self.assertEqual([layout.ease(t) for t in (-1, 0, .5, 1, 2)], [0, 0, .5, 1, 1])
        self.assertLess(layout.ease(.1), .05)

    def test_magnified_it_still_fits(self):
        old = layout.SIZE
        try:
            for wanted in (56, 84, 112):
                size = layout.fitting([old] * 28, 2400, wanted)
                layout.resize(size)
                _p, a, b = layout.place([size] * 28, 1200, None, 0)
                for x in range(int(a), int(b), 7):
                    _p, left, right = layout.place([size] * 28, 1200, x, 1)
                    self.assertGreaterEqual(left, 0, (wanted, size, x))
                    self.assertLessEqual(right, 2400, (wanted, size, x))
                layout.resize(old)
        finally:
            layout.resize(old)


if __name__ == "__main__":
    unittest.main()
